import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

import type { ChildProcessWithoutNullStreams } from 'node:child_process';

import { expect, test, type Page } from '@playwright/test';

import { createAuthenticatedApi } from '../helpers/auth';
import { captureUnavailableReason, gateCapture, skipIfCaptureUnavailable } from '../helpers/instance';
import { holdCallout, smoothClick } from '../helpers/pacing';
import {
  startRtmpPublisher,
  stopPublisher,
  waitForPublishUrlFromApi,
  waitForRouteLive,
} from '../helpers/publisher';
import { waitForAppReady, waitForMonitorPlaying } from '../helpers/readiness';
import { cleanupSeededRoutes, seedRoutesListScenario, type SeededRoute } from '../helpers/seed';
import { openRecordedPage } from '../helpers/v264-ui';
import { saveRecordedVideo } from '../helpers/video';

const __dirname = dirname(fileURLToPath(import.meta.url));

/**
 * Records the overview video of release 26.4.2:
 *   docs/src/videos/user-guide/v2642-overview.webm   (README.md, user-guide/overview.md)
 *
 * The video shows the new design, System health, the Signal view, the Signal
 * layout of one route, the Signal look on Routes and on a route page, and Color themes. Title cards are drawn
 * in the page, so the video needs no editing after the capture.
 */

const VIDEOS_DIR = resolve(__dirname, '../../docs/src/videos/user-guide');
const SEED_PREFIX = 'docs-overview-2642';
const LIVE_LABEL = `Main Broadcast ${SEED_PREFIX}`;

let seededRoutes: SeededRoute[] = [];
let publisher: ChildProcessWithoutNullStreams | undefined;

gateCapture();

test.beforeAll(async () => {
  test.setTimeout(180_000);
  skipIfCaptureUnavailable();
  const api = await createAuthenticatedApi(process.env.FLUXOMNI_URL ?? 'http://localhost');
  try {
    await cleanupSeededRoutes(api, SEED_PREFIX);
    seededRoutes = await seedRoutesListScenario(api, SEED_PREFIX);
  } finally {
    await api.dispose();
  }
  // One route receives a test stream. Its outputs stay disabled.
  publisher = startRtmpPublisher(await waitForPublishUrlFromApi(LIVE_LABEL));
  await waitForRouteLive(LIVE_LABEL);
});

test.afterAll(async () => {
  stopPublisher(publisher);
  if (captureUnavailableReason()) return;
  const api = await createAuthenticatedApi(process.env.FLUXOMNI_URL ?? 'http://localhost');
  try {
    await cleanupSeededRoutes(api, SEED_PREFIX);
  } finally {
    await api.dispose();
  }
});

test('v2642-overview.webm — new design, System health, Signal and Color themes', async ({
  browser,
}) => {
  test.setTimeout(240_000);
  const routeId = seededRoutes[0]?.id;
  if (!routeId) test.skip(true, 'No seeded route.');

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

  try {
    await page.goto('/routes');
    await waitForAppReady(page);
    await titleCard(page, 'Fluxomni 26.4.2', 'What is new for operators', 2600);

    // New design.
    await titleCard(page, 'A new design', 'One side menu for every page', 2000);
    await holdCallout(page, page.getByRole('link', { name: 'Routes', exact: true }), 'Pages', 'right', 1300);
    await holdCallout(
      page,
      page.getByRole('group', { name: 'Home view mode' }),
      'Compact, Expanded or Signal',
      'left',
      1500,
    );

    // System health.
    const healthButton = page.getByRole('button', { name: /^(System |Health )/ }).first();
    await holdCallout(page, healthButton, 'System health', 'right', 1200);
    await smoothClick(page, healthButton);
    await page.waitForTimeout(2200);
    await page.keyboard.press('Escape');
    await page.waitForTimeout(500);

    // Signal view of Routes.
    await titleCard(page, 'Signal', 'See every route from source to outputs', 2200);
    const viewMode = page.getByRole('group', { name: 'Home view mode' });
    await smoothClick(page, viewMode.getByRole('button', { name: 'Signal' }));
    // The small picture of the live route comes with the next measurement.
    await page.waitForTimeout(12_000);
    const liveRow = page.getByText(/Main Broadc/).first();
    await holdCallout(page, liveRow, 'A live route shows its picture', 'bottom', 2200);

    // Signal layout of one route. A title card covers the page while it loads.
    await page.goto(`/routes/${routeId}`);
    await showTitleCard(page, 'Signal on a route page', 'Sources, Monitor and outputs in one picture');
    await waitForAppReady(page);
    const layout = page.getByRole('group', { name: 'Workspace layout' });
    await layout.getByRole('button', { name: 'Signal' }).click();
    await waitForMonitorPlaying(page);
    await page.waitForTimeout(1200);
    await hideTitleCard(page);
    await holdCallout(page, page.getByRole('heading', { name: 'Monitor' }), 'Sources, Monitor, outputs', 'top', 2600);
    await page.waitForTimeout(1500);

    // Signal look: Routes and every route page open in Signal.
    await page.goto('/routes');
    await showTitleCard(page, 'Signal look', 'One switch puts Signal on Routes and on every route page');
    await waitForAppReady(page);
    await viewMode.getByRole('button', { name: 'Compact' }).click();
    await page.waitForTimeout(1600);
    await hideTitleCard(page);
    const lookSwitch = page.getByRole('switch', { name: 'Signal look' });
    await holdCallout(page, lookSwitch, 'Signal look', 'right', 1300);
    await smoothClick(page, lookSwitch);
    await page.locator('[aria-checked="true"][aria-label="Signal look"]').waitFor();
    await page.waitForTimeout(3000);
    await page.goto(`/routes/${routeId}`);
    await showTitleCard(page, 'Signal look', 'A route page opens in Signal too');
    await waitForMonitorPlaying(page);
    await page.waitForTimeout(800);
    await hideTitleCard(page);
    await page.waitForTimeout(3500);
    await page.goto('/routes');
    await page.waitForTimeout(1200);
    await smoothClick(page, lookSwitch);
    await waitForAppReady(page);

    // Color themes.
    await titleCard(page, 'Color themes', 'Four ready themes, or make your own', 2200);
    const themesButton = page.getByRole('button', { name: 'Color themes' }).first();
    await smoothClick(page, themesButton);
    const themes = page.getByTestId('color-themes');
    await expect(themes).toBeVisible({ timeout: 10_000 });
    await page.waitForTimeout(1200);
    for (const name of ['Petrol', 'Plum']) {
      await smoothClick(page, themes.getByText(name, { exact: true }));
      await page.waitForTimeout(1400);
    }
    await page.keyboard.press('Escape');
    await page.waitForTimeout(2500);

    // End the video on the plain light theme.
    await smoothClick(page, themesButton);
    await smoothClick(page, themes.getByText('Light', { exact: true }));
    await page.keyboard.press('Escape');

    await titleCard(page, 'Fluxomni 26.4.2', 'Back up before you upgrade. The database upgrade goes one way.', 3200);
  } catch (error) {
    // Keep the last good video. A failed run saves its part beside the test results.
    await saveRecordedVideo(page, context, test.info().outputPath('failed-overview.webm'), {
      trimStartSeconds: 0,
    });
    throw error;
  }
  await saveRecordedVideo(page, context, resolve(VIDEOS_DIR, 'v2642-overview.webm'), {
    trimStartSeconds: 1,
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
