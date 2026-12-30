import { spawn, type ChildProcessWithoutNullStreams } from 'node:child_process';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

import { createAuthenticatedApi } from './auth';
import { requestGraphql } from './graphql';

// Helpers that send a test stream to a route, so captures can show it on air.

const FIND_ROUTE_BY_LABEL = `
  query FindRouteByLabel {
    routes {
      allRoutes {
        id
        label
        presentation { phase label }
        assignedMediaNode { publicHost rtmpPort }
        publishCredentials { token }
        routeSources {
          sources {
            id
            presentation { phase label }
          }
        }
      }
    }
  }
`;

type ListedRoute = {
  id: string;
  label: string | null;
  presentation: { phase: string; label: string };
  assignedMediaNode: { publicHost: string | null; rtmpPort: number | null } | null;
  publishCredentials: Array<{ token: string | null }>;
  routeSources: {
    sources: Array<{
      id: string;
      presentation: { phase: string; label: string };
    }>;
  };
};

export async function waitForRouteId(label: string): Promise<string> {
  const api = await createAuthenticatedApi(process.env.FLUXOMNI_URL ?? 'http://localhost');
  try {
    const deadline = Date.now() + 20_000;
    while (Date.now() < deadline) {
      const route = await findRoute(api, label);
      if (route) return route.id;
      await new Promise((resolveWait) => setTimeout(resolveWait, 500));
    }
  } finally {
    await api.dispose();
  }
  throw new Error(`Route "${label}" was not created`);
}

export async function waitForRouteLive(label: string): Promise<void> {
  const api = await createAuthenticatedApi(process.env.FLUXOMNI_URL ?? 'http://localhost');
  try {
    const deadline = Date.now() + 45_000;
    while (Date.now() < deadline) {
      const route = await findRoute(api, label);
      const sourceLive = route?.routeSources.sources.some(
        (source) => source.presentation.phase === 'LIVE',
      );
      if (route?.presentation.phase === 'RUNNING' || sourceLive) return;
      await new Promise((resolveWait) => setTimeout(resolveWait, 1000));
    }
  } finally {
    await api.dispose();
  }
  throw new Error(`Route "${label}" did not become live`);
}

async function findRoute(
  api: Awaited<ReturnType<typeof createAuthenticatedApi>>,
  label: string,
): Promise<ListedRoute | undefined> {
  const data = await requestGraphql<{ routes: { allRoutes: ListedRoute[] } }>(
    api,
    FIND_ROUTE_BY_LABEL,
  );
  return data.routes.allRoutes.find((route) => route.label === label);
}

export async function waitForPublishUrlFromApi(label: string): Promise<string> {
  const api = await createAuthenticatedApi(process.env.FLUXOMNI_URL ?? 'http://localhost');
  try {
    const deadline = Date.now() + 45_000;
    while (Date.now() < deadline) {
      const route = await findRoute(api, label);
      const token = route?.publishCredentials.find((credential) => credential.token)?.token;
      const host =
        process.env.FLUXOMNI_PUBLISH_HOST ??
        route?.assignedMediaNode?.publicHost ??
        new URL(process.env.FLUXOMNI_URL ?? 'http://localhost').hostname;
      const port = route?.assignedMediaNode?.rtmpPort ?? 1935;
      if (token && host) {
        return `rtmp://${host}:${port}/live/${token}`;
      }
      await new Promise((resolveWait) => setTimeout(resolveWait, 1000));
    }
  } finally {
    await api.dispose();
  }
  throw new Error(`Could not build an RTMP publish URL for route "${label}"`);
}

const CAMERA_FILE = resolve(dirname(fileURLToPath(import.meta.url)), '../video/camera.mp4');

/** Sends a drawn camera picture in a loop. Use it for videos. */
export function startCameraPublisher(url: string): ChildProcessWithoutNullStreams {
  return startPublisher([
    '-hide_banner', '-loglevel', 'error', '-re', '-stream_loop', '-1',
    '-i', CAMERA_FILE, '-c', 'copy', '-f', 'flv', url,
  ]);
}

/** Sends a test pattern with a tone. */
export function startRtmpPublisher(url: string): ChildProcessWithoutNullStreams {
  return startPublisher([
    '-hide_banner',
    '-loglevel',
    'error',
    '-re',
    '-f',
    'lavfi',
    '-i',
    'testsrc2=size=1280x720:rate=30',
    '-f',
    'lavfi',
    '-i',
    'sine=frequency=880:sample_rate=48000',
    '-c:v',
    'libx264',
    '-preset',
    'veryfast',
    '-pix_fmt',
    'yuv420p',
    '-g',
    '60',
    '-c:a',
    'aac',
    '-b:a',
    '128k',
    '-f',
    'flv',
    url,
  ]);
}

function startPublisher(options: string[]): ChildProcessWithoutNullStreams {
  const publisher = spawn('ffmpeg', options);

  // Without this listener a missing ffmpeg stops the whole run.
  publisher.once('error', (error) => {
    console.error(`FFmpeg publisher did not start: ${error.message}`);
  });

  let stopping = false;
  let stderr = '';
  publisher.stderr.on('data', (chunk: Buffer) => {
    stderr += chunk.toString('utf8');
  });
  publisher.once('exit', (code, signal) => {
    if (!stopping && code !== 0 && signal !== 'SIGTERM') {
      console.error(
        `FFmpeg publisher exited with code ${code ?? signal}: ${stderr.trim()}`,
      );
    }
  });
  publisher.once('close', () => {
    stopping = true;
  });
  return publisher;
}

export function stopPublisher(publisher: ChildProcessWithoutNullStreams | undefined) {
  if (!publisher || publisher.killed) return;
  publisher.removeAllListeners('exit');
  publisher.kill('SIGTERM');
}
