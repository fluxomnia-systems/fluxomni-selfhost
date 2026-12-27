import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

import { expect, test, type Page } from '@playwright/test';

import { createAuthenticatedApi } from '../helpers/auth';
import { captureUnavailableReason, gateCapture, skipIfCaptureUnavailable } from '../helpers/instance';
import { holdCallout, smoothClick } from '../helpers/pacing';
import { waitForAppReady, waitForMonitorPlaying } from '../helpers/readiness';
import { cleanupSeededRoutes } from '../helpers/seed';
import { startSignalScenario, type SignalScenario } from '../helpers/signal-scenario';
import { openRecordedPage } from '../helpers/v264-ui';
import { saveRecordedVideo } from '../helpers/video';

const __dirname = dirname(fileURLToPath(import.meta.url));

/**
 * Records the overview video of release 26.4.2:
 *   docs/src/videos/user-guide/v2642-overview.webm   (README.md, user-guide/overview.md)
 *
 * The video is built around Signal: every route from its source to every
 * output, with live bitrates and the place where delivery stops. Then it shows
 * the Signal look, System health and Color themes. Title cards are drawn in
 * the page, so the video needs no editing after the capture.
 *
 * Set `FLUXOMNI_CAPTURE_MEDIA_NODE_CONTAINER`, so the outputs really send to
 * local receivers. Without it the outputs stay disabled and the video shows
 * no bitrates.
 */

const VIDEOS_DIR = resolve(__dirname, '../../docs/src/videos/user-guide');
const SEED_PREFIX = 'docs-overview-2642';

let scenario: SignalScenario | undefined;

gateCapture();

test.beforeAll(async () => {
  test.setTimeout(240_000);
  skipIfCaptureUnavailable();
  const api = await createAuthenticatedApi(process.env.FLUXOMNI_URL ?? 'http://localhost');
  try {
    await cleanupSeededRoutes(api, SEED_PREFIX);
    scenario = await startSignalScenario(api, SEED_PREFIX);
  } finally {
    await api.dispose();
  }
});

test.afterAll(async () => {
  scenario?.stop();
  if (captureUnavailableReason()) return;
  const api = await createAuthenticatedApi(process.env.FLUXOMNI_URL ?? 'http://localhost');
  try {
    await cleanupSeededRoutes(api, SEED_PREFIX);
  } finally {
    await api.dispose();
  }
});

test('v2642-overview.webm — Signal, System health, Color themes and the Classic look', async ({
  browser,
}) => {
  test.setTimeout(300_000);
  const routeId = scenario?.routes[0]?.id;
  if (!scenario || !routeId) test.skip(true, 'No seeded route.');
  const outputsLive = scenario?.outputsLive ?? false;

  // Load the app once before the recording, so the video starts on a ready page.
  const warm = await browser.newContext({
    baseURL: process.env.FLUXOMNI_URL ?? 'http://localhost',
    storageState: resolve(__dirname, '../auth-state.json'),
  });
  const warmPage = await warm.newPage();
  await warmPage.goto('/routes');
  await waitForAppReady(warmPage);
  await warm.close();

  const { context, page } = await openRecordedPage(browser, test.info().outputPath('videos'));
  const main = page.locator('main');

  try {
    // Routes. The page gets ready under the first title card.
    await page.goto('/routes');
    await showTitleCard(page, 'Fluxomni 26.4.2', 'See every stream, from the source to every output');
    await waitForAppReady(page);
    // The small picture of a live route comes with the next measurement.
    await page.waitForTimeout(12_000);
    await hideTitleCard(page);
    await page.waitForTimeout(1800);

    await holdCallout(page, main.getByRole('button', { name: /on air/ }).first(), 'Counts filter the list', 'bottom', 2200);
    await holdCallout(page, main.getByRole('heading', { name: /^Main Broadcast/ }).first(), 'A live route shows its picture', 'bottom', 2400);
    if (outputsLive) {
      await holdCallout(page, main.getByText('YouTube', { exact: true }).first(), 'One line for each platform', 'right', 2400);
      await holdCallout(page, main.getByText(/Mbps/).first(), 'Measured bitrate', 'right', 2400);
      await holdCallout(page, main.getByText(/1\/2 live/).last(), 'One Twitch output does not send', 'right', 2800);
    }
    await holdCallout(page, main.getByText(/output not sending/).first(), 'This route waits for its source', 'bottom', 2200);
    await page.waitForTimeout(1200);

    // One route. A title card covers the page while it loads.
    await page.goto(`/routes/${routeId}`);
    await showTitleCard(page, 'One route, every output', 'Sources, the Program picture and all outputs');
    await waitForAppReady(page);
    await waitForMonitorPlaying(page);
    // The sound words under the picture need one measurement.
    await page.waitForTimeout(9000);
    await hideTitleCard(page);
    await page.waitForTimeout(1800);
    await holdCallout(page, main.getByText('Backup', { exact: true }).first(), 'One list of sources', 'right', 2400);
    if (outputsLive) {
      await holdCallout(page, main.getByText(/outputs live/).first(), 'Live outputs and the time on air', 'bottom', 2600);
      await holdCallout(page, main.getByText('Sound OK').first(), 'Sound and picture in words', 'bottom', 2600);
      await holdCallout(page, main.getByText(/1 of 2 live/).last(), 'Each platform has its own sum', 'top', 2600);
      await holdCallout(page, main.getByText('Events', { exact: true }).first(), 'This output does not send', 'bottom', 2800);
    } else {
      await holdCallout(page, page.getByRole('heading', { name: 'Outputs' }), 'All outputs of the route', 'left', 2600);
    }
    await page.waitForTimeout(1500);

    // System health.
    await page.goto('/routes');
    await showTitleCard(page, 'System health', 'Route, node and storage problems in one place');
    await waitForAppReady(page);
    await page.waitForTimeout(1600);
    await hideTitleCard(page);
    const healthButton = page.getByRole('button', { name: /^(System |\d+ )/ }).first();
    await holdCallout(page, healthButton, 'System health', 'bottom', 1300);
    await smoothClick(page, healthButton);
    await page.waitForTimeout(3000);
    await page.keyboard.press('Escape');
    await page.waitForTimeout(500);

    // Color themes.
    await titleCard(page, 'Color themes', 'Ready themes, or make your own', 2200);
    const themesButton = page.getByRole('button', { name: 'Color themes' }).first();
    await smoothClick(page, themesButton);
    const themes = page.getByTestId('color-themes');
    await expect(themes).toBeVisible({ timeout: 10_000 });
    await page.waitForTimeout(1200);
    // The video ends on Plum, the theme a new browser starts with.
    for (const name of ['Petrol', 'Light', 'Plum']) {
      await smoothClick(page, themes.getByText(name, { exact: true }));
      await page.waitForTimeout(1200);
      await page.keyboard.press('Escape');
      // Failed outputs stay red and live lines stay readable in every theme.
      await page.waitForTimeout(2600);
      if (name !== 'Plum') await smoothClick(page, themesButton);
    }

    // Classic look: the side menu and the old views are one switch away.
    await titleCard(page, 'Classic look', 'One switch brings the side menu back', 2200);
    const lookSwitch = page.getByRole('switch', { name: 'Signal look' }).first();
    await holdCallout(page, lookSwitch, 'Signal look', 'bottom', 1500);
    await smoothClick(page, lookSwitch);
    await page.waitForTimeout(3500);
    await smoothClick(page, page.getByRole('switch', { name: 'Signal look' }).first());
    await page.waitForTimeout(2000);

    await titleCard(page, 'Fluxomni 26.4.2', 'Back up before you upgrade. The database upgrade goes one way.', 3200);
  } catch (error) {
    // Keep the last good video. A failed run saves its part beside the test results.
    await saveRecordedVideo(page, context, test.info().outputPath('failed-overview.webm'), {
      trimStartSeconds: 0,
    });
    throw error;
  }
  // The first title card covers the wait for the live pictures. Keep its last seconds only.
  await saveRecordedVideo(page, context, resolve(VIDEOS_DIR, 'v2642-overview.webm'), {
    trimStartSeconds: 11,
  });
});

/** Shows a full-page title card for some time, then removes it. */
async function titleCard(page: Page, title: string, subtitle: string, durationMs: number) {
  await showTitleCard(page, title, subtitle);
  await page.waitForTimeout(durationMs);
  await hideTitleCard(page);
}

/** Draws a full-page title card over the app. It stays until `hideTitleCard`. */
async function showTitleCard(page: Page, title: string, subtitle: string) {
  await page.waitForLoadState('domcontentloaded');
  await page.evaluate(
    ({ title, subtitle }) => {
      const card = document.createElement('div');
      card.className = 'docs-title-card';
      card.style.cssText =
        'position:fixed;inset:0;z-index:2147483647;display:flex;flex-direction:column;pointer-events:none;' +
        'align-items:center;justify-content:center;gap:14px;color:#fff;text-align:center;' +
        'background:linear-gradient(135deg,#092733,#0075a8);' +
        'font-family:Inter,ui-sans-serif,system-ui,sans-serif;';
      const heading = document.createElement('div');
      heading.textContent = title;
      heading.style.cssText = 'font-size:44px;font-weight:700;';
      const text = document.createElement('div');
      text.textContent = subtitle;
      text.style.cssText = 'font-size:20px;opacity:0.9;max-width:760px;';
      card.append(heading, text);
      document.body.appendChild(card);
    },
    { title, subtitle },
  );
}

async function hideTitleCard(page: Page) {
  await page.evaluate(() => {
    document.querySelectorAll('.docs-title-card').forEach((node) => node.remove());
  });
  await page.waitForTimeout(300);
}
