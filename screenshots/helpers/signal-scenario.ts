import { spawn, spawnSync, type ChildProcess } from 'node:child_process';

import { createServer } from 'node:net';

import type { APIRequestContext } from '@playwright/test';

import { requestGraphql } from './graphql';
import { startRtmpPublisher, stopPublisher, waitForPublishUrlFromApi, waitForRouteLive } from './publisher';
import { addOutput, createRoute, type SeededRoute } from './seed';

/**
 * The Signal scenario: routes with many outputs, where most outputs really send.
 *
 * Signal is about seeing where delivery works and where it stops. So the
 * captures need live outputs with a bitrate, and one output that fails.
 *
 * Nothing leaves this machine. The platform host names are pointed at this
 * host inside the media node container, and one local FFmpeg receiver takes
 * each output. This needs the name of the media node container in
 * `FLUXOMNI_CAPTURE_MEDIA_NODE_CONTAINER` and a local Docker. Without it the
 * routes are created the same way, but the outputs stay disabled.
 */

const ENABLE_OUTPUT = `
  mutation EnableSeedOutput($id: OutputId!, $routeId: RouteId!) {
    routes { enableOutput(id: $id, routeId: $routeId) { status } }
  }
`;

type PlannedOutput = {
  label: string;
  host: string;
  /** `false` leaves the output without a receiver, so it fails. */
  received?: boolean;
};

type PlannedRoute = {
  key: string;
  label: string;
  live: boolean;
  outputs: PlannedOutput[];
};

const FIRST_RECEIVER_PORT = 19450;

function plan(prefix: string): PlannedRoute[] {
  return [
    {
      key: `${prefix}-main-broadcast`,
      label: `Main Broadcast ${prefix}`,
      live: true,
      outputs: [
        { label: 'YouTube Main', host: 'a.rtmp.youtube.com' },
        { label: 'YouTube Backup', host: 'b.rtmp.youtube.com' },
        { label: 'Twitch', host: 'live.twitch.tv' },
        { label: 'Facebook Live', host: 'live-api-s.facebook.com' },
        { label: 'TikTok', host: 'push.tiktok.com' },
        { label: 'Instagram', host: 'live-upload.instagram.com' },
        { label: 'Partner CDN', host: 'ingest.partner-cdn.example.com' },
        { label: 'Office screen', host: 'screen.office.example.com' },
        { label: 'Twitch Events', host: 'live.twitch.tv', received: false },
      ],
    },
    {
      key: `${prefix}-event-stream`,
      label: `Event Stream ${prefix}`,
      live: true,
      outputs: [
        { label: 'YouTube Events', host: 'a.rtmp.youtube.com' },
        { label: 'Facebook Events', host: 'live-api-s.facebook.com' },
        { label: 'Twitch Events', host: 'live.twitch.tv' },
      ],
    },
    {
      key: `${prefix}-backup-feed`,
      label: `Backup Feed ${prefix}`,
      live: false,
      outputs: [{ label: 'CDN Backup', host: 'ingest.partner-cdn.example.com' }],
    },
  ];
}

export type SignalScenario = {
  routes: SeededRoute[];
  /** True when the outputs of the live routes really send to local receivers. */
  outputsLive: boolean;
  stop: () => void;
};

export async function startSignalScenario(
  api: APIRequestContext,
  prefix: string,
): Promise<SignalScenario> {
  const container = process.env.FLUXOMNI_CAPTURE_MEDIA_NODE_CONTAINER?.trim();
  const routesPlan = plan(prefix);
  const hosts = [...new Set(routesPlan.flatMap((route) => route.outputs.map((output) => output.host)))];
  let receiverAddress = container ? pointHostsAtThisMachine(container, hosts) : undefined;
  if (receiverAddress && !(await canListenOn(receiverAddress, FIRST_RECEIVER_PORT))) {
    console.warn(`Outputs stay disabled: this machine cannot listen on ${receiverAddress}.`);
    receiverAddress = undefined;
  }
  let outputsLive = Boolean(receiverAddress);

  const routes: SeededRoute[] = [];
  const children: ChildProcess[] = [];
  const stop = () => {
    for (const child of children) stopChild(child);
    children.length = 0;
  };

  try {
    let port = FIRST_RECEIVER_PORT;
    const toEnable: Array<{ id: string; routeId: string }> = [];
    for (const planned of routesPlan) {
      const route = await createRoute(api, { key: planned.key, label: planned.label });
      routes.push(route);
      for (const output of planned.outputs) {
        port += 1;
        const id = await addOutput(api, {
          restreamId: route.id,
          dst: `rtmp://${output.host}:${port}/live/${prefix}`,
          label: output.label,
        });
        if (!receiverAddress || !planned.live) continue;
        if (output.received !== false) children.push(track(startReceiver(receiverAddress, port, prefix)));
        toEnable.push({ id, routeId: route.id });
      }
    }

    try {
      for (const planned of routesPlan.filter((route) => route.live)) {
        const publisher = startRtmpPublisher(await waitForPublishUrlFromApi(planned.label));
        children.push(track(publisher));
        await waitForRouteLive(planned.label);
      }
    } catch (error) {
      // No FFmpeg, or the RTMP port is closed. The pictures are still useful without a live stream.
      console.warn(`The routes are not on air: ${error instanceof Error ? error.message : error}`);
      stop();
      outputsLive = false;
    }
    if (outputsLive) {
      for (const output of toEnable) {
        await requestGraphql(api, ENABLE_OUTPUT, output);
      }
      // Give the outputs time to connect and report their first bitrate.
      await new Promise((resolveWait) => setTimeout(resolveWait, 20_000));
    }
  } catch (error) {
    stop();
    throw error;
  }

  return { routes, outputsLive, stop };
}

/**
 * Adds the platform host names to `/etc/hosts` of the media node container.
 * They point at the Docker gateway, which is this machine. Returns the gateway
 * address. Returns undefined when Docker or FFmpeg cannot do the job, so the
 * caller leaves the outputs disabled.
 */
function pointHostsAtThisMachine(container: string, hosts: string[]): string | undefined {
  if (spawnSync('ffmpeg', ['-version'], { stdio: 'ignore', timeout: 10_000 }).status !== 0) {
    console.warn('Outputs stay disabled: ffmpeg is not installed on this machine.');
    return undefined;
  }
  const gateway = spawnSync(
    'docker',
    ['inspect', container, '--format', '{{range .NetworkSettings.Networks}}{{.Gateway}} {{end}}'],
    { encoding: 'utf8', timeout: 20_000 },
  );
  const address = gateway.stdout?.trim().split(/\s+/)[0];
  if (gateway.status !== 0 || !address) {
    console.warn(`Outputs stay disabled: no gateway address for container "${container}".`);
    return undefined;
  }
  const script = hosts
    .map((host) => `grep -q " ${host}$" /etc/hosts || echo "${address} ${host}" >> /etc/hosts`)
    .join('; ');
  const result = spawnSync('docker', ['exec', '-u', '0', container, 'sh', '-c', script], {
    encoding: 'utf8',
    timeout: 20_000,
  });
  if (result.status !== 0) {
    console.warn(`Outputs stay disabled: ${result.stderr?.trim() ?? 'docker exec failed'}`);
    return undefined;
  }
  return address;
}

/** Children of every scenario in this process. They are stopped when the process ends. */
const running = new Set<ChildProcess>();
const receivers = new WeakSet<ChildProcess>();

function track(child: ChildProcess): ChildProcess {
  running.add(child);
  return child;
}

// A hook timeout skips `stop()`. Do not leave receivers on their ports.
process.once('exit', () => {
  for (const child of running) stopChild(child);
});

/** True when this machine can listen on the address. On Docker Desktop the gateway is not a local address. */
function canListenOn(address: string, port: number): Promise<boolean> {
  return new Promise((resolveProbe) => {
    const server = createServer();
    server.once('error', () => resolveProbe(false));
    server.listen(port, address, () => server.close(() => resolveProbe(true)));
  });
}

/** One local receiver. It takes the stream and drops it. It listens again after a disconnect. */
function startReceiver(address: string, port: number, key: string): ChildProcess {
  const command =
    `while true; do ffmpeg -hide_banner -loglevel error -listen 1 ` +
    `-i rtmp://${address}:${port}/live/${key} -f null - ; sleep 0.3; done`;
  const child = spawn('sh', ['-c', command], { detached: true, stdio: 'ignore' });
  child.once('error', (error) => {
    console.error(`FFmpeg receiver did not start: ${error.message}`);
  });
  receivers.add(child);
  return child;
}

function stopChild(child: ChildProcess) {
  running.delete(child);
  if (child.killed) return;
  if (receivers.has(child) && child.pid) {
    // The receiver runs a shell loop. Stop the whole process group.
    try {
      process.kill(-child.pid, 'SIGTERM');
    } catch {
      // The group is already gone.
    }
    return;
  }
  stopPublisher(child as Parameters<typeof stopPublisher>[0]);
}
