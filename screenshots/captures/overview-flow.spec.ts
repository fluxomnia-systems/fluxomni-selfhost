import type { ChildProcessWithoutNullStreams } from 'node:child_process';

import { expect, test, type Locator, type Page } from '@playwright/test';

import { createAuthenticatedApi } from '../helpers/auth';
import { captureUnavailableReason, gateCapture, skipIfCaptureUnavailable } from '../helpers/instance';
import { ClipRecorder, openClipPage } from '../helpers/clip';
import { smoothClick, smoothFill } from '../helpers/pacing';
import {
  startCameraPublisher,
  stopPublisher,
  waitForPublishUrlFromApi,
  waitForRouteId,
  waitForRouteLive,
} from '../helpers/publisher';
import { closeRouteCreatedDialog, routeCreatedDialogShown, waitForAppReady, waitForMonitorPlaying } from '../helpers/readiness';
import { cleanupSeededRoutes } from '../helpers/seed';

// The viewer sees this name. The capture deletes routes with it.
const ROUTE_LABEL = 'Harbor Live demo';
const OUTPUT_LABEL = 'YouTube Live';

test.describe('Overview video', () => {
  test.describe.configure({ timeout: 180_000 });

  gateCapture();

  test.beforeAll(async () => {
    skipIfCaptureUnavailable();
    const api = await createAuthenticatedApi(process.env.FLUXOMNI_URL ?? 'http://localhost');
    try {
      await cleanupSeededRoutes(api, ROUTE_LABEL);
    } finally {
      await api.dispose();
    }
  });

  test.afterAll(async () => {
    if (captureUnavailableReason()) return;
    const api = await createAuthenticatedApi(process.env.FLUXOMNI_URL ?? 'http://localhost');
    try {
      await cleanupSeededRoutes(api, ROUTE_LABEL);
    } finally {
      await api.dispose();
    }
  });

  test('flow-create.mp4, flow-connect.mp4, flow-output.mp4 — clips of the Routes video', async () => {
    const { page, close } = await openClipPage();
    const clips: ClipRecorder[] = [];
    const record = async (name: string) => {
      const clip = await ClipRecorder.start(page, name);
      clips.push(clip);
      return clip;
    };
    let publisher: ChildProcessWithoutNullStreams | undefined;

    try {
      // Create a route.
      await page.goto('/routes');
      await waitForAppReady(page);
      const create = await record('flow-create');
      await page.waitForTimeout(500);
      await smoothClick(page, getCreateRouteButton(page));

      const dialog = page.locator('dialog[open]').last();
      await expect(dialog).toBeVisible({ timeout: 10_000 });
      const labelInput = page
        .getByTestId('add-input-modal:label-input')
        .or(dialog.getByLabel('Name'))
        .first();
      await smoothFill(page, labelInput, ROUTE_LABEL);
      await create.caption(dialog.getByText('Pull from URL').first(), 'Choose how the video comes in');
      await create.caption(
        dialog.getByText('Switch to a backup when the signal is lost').first(),
        'Add a backup source from the start',
      );
      await smoothClick(page, getCreateRouteSubmit(dialog));
      if (await routeCreatedDialogShown(page)) {
        await create.caption(
          page.getByTestId('route-connection-dialog').getByText('Publish address'),
          'Copy the address and the key into your encoder',
          3000,
        );
        await closeRouteCreatedDialog(page);
      }
      await expect(dialog).toBeHidden({ timeout: 10_000 });
      await create.save();

      // Connect a source.
      const routeId = await waitForRouteId(ROUTE_LABEL);
      await page.goto(`/routes/${routeId}`);
      await waitForAppReady(page);
      const publishUrl = await waitForPublishUrlFromApi(ROUTE_LABEL);
      const main = page.locator('main');
      const connect = await record('flow-connect');
      await connect.caption(
        main.getByText('Primary', { exact: true }).first(),
        'The route waits for the stream',
        2200,
      );
      await connect.skip(async () => {
        publisher = startCameraPublisher(publishUrl);
        await waitForRouteLive(ROUTE_LABEL);
        // A new stream has no HLS segments for some seconds. Load the page when they exist.
        await page.waitForTimeout(8000);
        for (let attempt = 0; attempt < 3; attempt += 1) {
          await page.reload();
          await waitForAppReady(page);
          if (await monitorPlays(page, 12_000)) break;
        }
      });
      await connect.caption(
        page.locator('main video:visible, main canvas:visible').first(),
        'The route is live when the stream arrives',
        3200,
      );
      await connect.save();

      // Add an output.
      const output = await record('flow-output');
      await page.waitForTimeout(400);
      await smoothClick(page, page.getByRole('button', { name: /add output/i }).first());
      const outputModal = page.getByRole('heading', { name: /add.*output destination/i });
      await expect(outputModal).toBeVisible({ timeout: 10_000 });
      await output.caption(page.getByRole('button', { name: 'YouTube', exact: true }), 'Choose a platform');
      await smoothClick(page, page.getByRole('button', { name: 'YouTube', exact: true }));
      await smoothFill(page, page.getByLabel('Stream key'), 'demo-stream-key');
      await smoothFill(page, page.getByTestId('add-output-modal:label-input'), OUTPUT_LABEL);
      await smoothClick(page, page.getByTestId('add-output-modal:confirm'));
      await expect(outputModal).toBeHidden({ timeout: 10_000 });
      await output.caption(page.getByText(OUTPUT_LABEL).first(), 'One source can feed many outputs');

      const playlistView = page
        .getByRole('group', { name: 'Show' })
        .getByRole('button', { name: 'Playlist', exact: true });
      await smoothClick(page, playlistView);
      const playlist = page.locator('#playlist-panel');
      await expect(playlist).toBeVisible({ timeout: 10_000 });
      await output.caption(playlist.getByText(/playlist/i).first(), 'Each route can also play a playlist', 2800);
      await output.save();
    } finally {
      stopPublisher(publisher);
      for (const clip of clips) clip.dispose();
      await close();
    }
  });
});

function getCreateRouteButton(page: Page) {
  return page.getByRole('button', { name: /create route|new route/i }).first();
}

function getCreateRouteSubmit(dialog: Locator) {
  return dialog
    .locator('button')
    .filter({ hasText: /create route/i })
    .or(dialog.getByRole('button', { name: /create route|add or edit/i }))
    .or(dialog.locator('button[type="submit"]'))
    .first();
}

/** Chooses HLS and says whether the Monitor video moves. */
async function monitorPlays(page: Page, timeoutMs: number) {
  await waitForMonitorPlaying(page, timeoutMs);
  const time = await page
    .locator('main video:visible')
    .first()
    .evaluate((node) => (node as HTMLVideoElement).currentTime)
    .catch(() => 0);
  return time > 0.4;
}
