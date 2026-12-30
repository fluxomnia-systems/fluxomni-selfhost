import type { ChildProcessWithoutNullStreams } from 'node:child_process';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

import { expect, test, type Browser, type Locator, type Page } from '@playwright/test';

import { createAuthenticatedApi } from '../helpers/auth';
import { captureUnavailableReason, gateCapture, skipIfCaptureUnavailable } from '../helpers/instance';
import { holdCallout } from '../helpers/pacing';
import {
  startRtmpPublisher,
  stopPublisher,
  waitForPublishUrlFromApi,
  waitForRouteId,
  waitForRouteLive,
} from '../helpers/publisher';
import { closeRouteCreatedDialog, waitForAppReady, waitForMonitorPlaying } from '../helpers/readiness';
import { cleanupSeededRoutes } from '../helpers/seed';
import { saveRecordedVideo, startRecordingClock } from '../helpers/video';

const __dirname = dirname(fileURLToPath(import.meta.url));

const VIDEOS_DIR = resolve(__dirname, '../../docs/src/videos/user-guide');
const SEED_PREFIX = 'docs-overview-flow';
const ROUTE_LABEL = `Live Overview ${SEED_PREFIX}`;
const OUTPUT_LABEL = 'YouTube Live';

test.describe('Overview video', () => {
  test.describe.configure({ timeout: 180_000 });

  gateCapture();

  test.beforeAll(async () => {
    skipIfCaptureUnavailable();
    const api = await createAuthenticatedApi(process.env.FLUXOMNI_URL ?? 'http://localhost');
    try {
      await cleanupSeededRoutes(api, SEED_PREFIX);
    } finally {
      await api.dispose();
    }
  });

  test.afterAll(async () => {
    if (captureUnavailableReason()) return;
    const api = await createAuthenticatedApi(process.env.FLUXOMNI_URL ?? 'http://localhost');
    try {
      await cleanupSeededRoutes(api, SEED_PREFIX);
    } finally {
      await api.dispose();
    }
  });

  test('flow-overview.webm — create route, publish RTMP, preview, add output', async ({
    browser,
  }) => {
    await warmAppInBrowser(browser);
    const { context, page } = await createRecordedPage(browser);
    const seconds = startRecordingClock();
    let start = 0;
    let cut: { from: number; to: number } | undefined;
    let publisher: ChildProcessWithoutNullStreams | undefined;

    try {
      await page.goto('/routes');
      await waitForAppReady(page);
      start = seconds();
      await page.waitForTimeout(1200);

      const newRouteButton = getCreateRouteButton(page);
      await holdCallout(page, newRouteButton, 'Create a route', 'left', 900);
      await smoothClick(page, newRouteButton);

      const dialog = page.locator('dialog[open]').last();
      await expect(dialog).toBeVisible({ timeout: 10_000 });

      const labelInput = page
        .getByTestId('add-input-modal:label-input')
        .or(dialog.getByLabel('Name'))
        .first();
      await smoothFill(page, labelInput, ROUTE_LABEL);
      await holdCallout(page, dialog.getByText('Pull from URL').first(), 'RTMP, SRT, WebRTC or a pull', 'bottom', 1300);
      await holdCallout(
        page,
        dialog.getByText('Switch to a backup when the signal is lost').first(),
        'A backup address from the start',
        'bottom',
        1300,
      );

      const submitButton = getCreateRouteSubmit(dialog);
      await holdCallout(page, submitButton, 'Create the route', 'left', 700);
      await smoothClick(page, submitButton);
      await closeRouteCreatedDialog(page, 2_500);
      await expect(dialog).toBeHidden({ timeout: 10_000 });

      const routeId = await waitForRouteId(ROUTE_LABEL);
      const main = page.locator('main');
      const routeName = main.getByRole('heading', { name: new RegExp(`^${ROUTE_LABEL.slice(0, 10)}`) }).first();
      await holdCallout(page, routeName, 'The route waits for a source', 'bottom', 1100);
      await smoothClick(page, routeName);
      await page.waitForURL(new RegExp(`/routes/${routeId}`), { timeout: 10_000 });

      await waitForAppReady(page);
      const publishUrl = await waitForPublishUrlFromApi(ROUTE_LABEL);
      const primaryRow = main.getByText('Primary', { exact: true }).first();
      await holdCallout(page, primaryRow, 'The publish address is here', 'right', 1300);

      // The wait for the first picture is cut from the video.
      const waitFrom = seconds();
      publisher = startRtmpPublisher(publishUrl);
      await waitForRouteLive(ROUTE_LABEL);
      // A new stream has no HLS segments for some seconds. Load the page when they exist.
      await page.waitForTimeout(8000);
      for (let attempt = 0; attempt < 3; attempt += 1) {
        await page.reload();
        await waitForAppReady(page);
        if (await monitorPlays(page, 12_000)) break;
      }
      cut = { from: waitFrom, to: seconds() };
      const monitorPanel = page.locator('main video:visible, main canvas:visible').first();
      await holdCallout(page, monitorPanel, 'The stream arrived', 'left', 1400);

      const addOutputButton = page.getByRole('button', { name: /add output/i }).first();
      await holdCallout(page, addOutputButton, 'Add destination', 'left', 800);
      await smoothClick(page, addOutputButton);

      const outputModal = page.getByRole('heading', {
        name: /add.*output destination/i,
      });
      await expect(outputModal).toBeVisible({ timeout: 10_000 });
      await smoothClick(page, page.getByRole('button', { name: 'YouTube', exact: true }));
      await smoothFill(page, page.getByLabel('Stream key'), 'demo-stream-key');
      await smoothFill(page, page.getByTestId('add-output-modal:label-input'), OUTPUT_LABEL);
      await holdCallout(
        page,
        page.getByTestId('add-output-modal:confirm'),
        'Send to YouTube',
        'left',
        700,
      );
      await smoothClick(page, page.getByTestId('add-output-modal:confirm'));
      await expect(outputModal).toBeHidden({ timeout: 10_000 });
      const outputRow = page.getByText(OUTPUT_LABEL).first();
      await expect(outputRow).toBeVisible({ timeout: 10_000 });
      await holdCallout(page, outputRow, 'One input, many outputs', 'left', 1400);
      await showPlaylistWorkspace(page);
      await page.waitForTimeout(1000);
    } finally {
      stopPublisher(publisher);
      await saveRecordedVideo(page, context, resolve(VIDEOS_DIR, 'flow-overview.webm'), {
        trimStartSeconds: start,
        cut,
      });
    }
  });
});

async function createRecordedPage(browser: Browser) {
  const context = await browser.newContext({
    baseURL: process.env.FLUXOMNI_URL ?? 'http://localhost',
    storageState: resolve(__dirname, '../auth-state.json'),
    viewport: { width: 1280, height: 720 },
    recordVideo: {
      dir: test.info().outputPath('videos'),
      size: { width: 1280, height: 720 },
    },
  });
  const page = await context.newPage();
  return { context, page };
}

async function warmAppInBrowser(browser: Browser) {
  const context = await browser.newContext({
    baseURL: process.env.FLUXOMNI_URL ?? 'http://localhost',
    storageState: resolve(__dirname, '../auth-state.json'),
    viewport: { width: 1280, height: 720 },
  });
  const page = await context.newPage();
  await page.goto('/routes');
  await waitForAppReady(page);
  await context.close();
}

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

async function showPlaylistWorkspace(page: Page) {
  // The views of the route page are words in its header.
  const playlistView = page
    .getByRole('group', { name: 'Show' })
    .getByRole('button', { name: 'Playlist', exact: true });
  await expect(playlistView).toBeVisible({ timeout: 10_000 });
  await holdCallout(page, playlistView, 'Views of the route page', 'bottom', 900);
  await smoothClick(page, playlistView);
  await page.waitForTimeout(700);
  await scrollPlaylistWorkspace(page);
}

async function scrollPlaylistWorkspace(page: Page) {
  const playlistSurface = page.locator('#playlist-panel');
  await expect(playlistSurface).toBeVisible({ timeout: 10_000 });
  await holdCallout(page, playlistSurface.getByText(/playlist/i).first(), 'Playlist queue', 'right', 900);

  await page.mouse.move(960, 520, { steps: 24 });
  for (const delta of [180, 220, 220, -120]) {
    await page.mouse.wheel(0, delta);
    await page.waitForTimeout(350);
  }
  await page.waitForTimeout(800);
}

async function bringIntoView(target: Locator) {
  await target.first().scrollIntoViewIfNeeded({ timeout: 10_000 });
}

async function moveTo(page: Page, target: Locator) {
  await bringIntoView(target);
  const box = await target.first().boundingBox();
  if (!box) return;
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2, {
    steps: 24,
  });
}

async function smoothClick(page: Page, target: Locator) {
  await expect(target.first()).toBeVisible({ timeout: 10_000 });
  await bringIntoView(target);
  await moveTo(page, target);
  await page.waitForTimeout(250);
  await target.first().click();
  await page.waitForTimeout(650);
}

async function smoothFill(page: Page, target: Locator, value: string) {
  await expect(target.first()).toBeVisible({ timeout: 10_000 });
  await bringIntoView(target);
  await moveTo(page, target);
  await page.waitForTimeout(200);
  await target.first().click();
  await page.keyboard.press(process.platform === 'darwin' ? 'Meta+A' : 'Control+A');
  await page.keyboard.type(value, { delay: 30 });
  await page.waitForTimeout(250);
}
