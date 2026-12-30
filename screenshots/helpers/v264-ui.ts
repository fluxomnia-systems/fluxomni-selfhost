import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

import { expect, type Browser, type Page } from '@playwright/test';

import { waitForAppReady, waitForThumbnails } from './readiness';
import { redactLabSecrets } from './redact';

const __dirname = dirname(fileURLToPath(import.meta.url));

export const V264_IMAGES_DIR = resolve(
  __dirname,
  '../../docs/src/images/user-guide/v264',
);

export function v264VideoDir(): string {
  return process.env.FLUXOMNI_VIDEO_OUTPUT_DIR
    ? resolve(process.env.FLUXOMNI_VIDEO_OUTPUT_DIR)
    : resolve(__dirname, '../../docs/src/videos/user-guide');
}

export async function captureStill(page: Page, name: string) {
  await page.waitForTimeout(300);
  await redactLabSecrets(page);
  // scrollIntoView can also move the outer page, which cuts the top menu.
  await page.evaluate(() => {
    let node: Element | null = document.querySelector('header');
    for (; node; node = node.parentElement) node.scrollTop = 0;
  });
  await page.screenshot({
    path: resolve(V264_IMAGES_DIR, `${name}.jpg`),
    type: 'jpeg',
    quality: 90,
  });
}

export async function openPlaylistWorkspace(page: Page, routeId: string) {
  await page.goto(`/routes/${routeId}`);
  await waitForAppReady(page);
  const viewSelector = page.locator('button.workspace-mode-trigger').first();
  if (await viewSelector.isVisible().catch(() => false)) {
    await viewSelector.click();
    const playlistOption = page
      .locator('button.workspace-mode-option')
      .filter({ hasText: 'Playlist Playout' })
      .first();
    await expect(playlistOption).toBeVisible({ timeout: 10_000 });
    await playlistOption.click();
  }
  // The Signal look has the views as words in the route header.
  const playlistView = page.getByRole('group', { name: 'Show' }).getByRole('button', { name: 'Playlist', exact: true });
  if (await playlistView.isVisible().catch(() => false)) await playlistView.click();
  await expect(page.locator('#playlist-panel')).toBeVisible({ timeout: 20_000 });
  await redactLabSecrets(page);
}

/** The planned total and the schedule stand above the queue. */
export async function waitForPlaylistTiming(page: Page) {
  await expect(page.getByTestId('playlist-timing-summary')).toBeVisible({ timeout: 10_000 });
}

/** The stinger controls are in a closed section under the queue. */
export async function openStingerSettings(page: Page) {
  const details = page.locator('details.playlist-settings').first();
  await details.scrollIntoViewIfNeeded();
  if (!(await details.evaluate((node) => (node as HTMLDetailsElement).open))) {
    await details.locator('> summary').click();
  }
  await expect(page.getByLabel('Playlist stinger', { exact: true })).toBeVisible({ timeout: 10_000 });
}

export async function openRecordedPage(browser: Browser, videoDir: string) {
  const context = await browser.newContext({
    baseURL: process.env.FLUXOMNI_URL ?? 'http://localhost',
    storageState: resolve(__dirname, '../auth-state.json'),
    viewport: { width: 1280, height: 720 },
    recordVideo: {
      dir: videoDir,
      size: { width: 1280, height: 720 },
    },
  });
  const page = await context.newPage();
  return { context, page };
}

/**
 * Loads the Library pictures before a recording, so the video shows no spinner.
 * The media node can take more than a minute to start the job for a second file.
 */
export async function warmThumbnails(browser: Browser) {
  const context = await browser.newContext({
    baseURL: process.env.FLUXOMNI_URL ?? 'http://localhost',
    storageState: resolve(__dirname, '../auth-state.json'),
  });
  try {
    const page = await context.newPage();
    await page.goto('/artifacts');
    await waitForAppReady(page);
    await waitForThumbnails(page, 180_000);
  } finally {
    await context.close();
  }
}

export function futureSchedule(timeZone: string): { date: string; time: string } {
  const target = new Date(Date.now() + 6 * 60 * 60 * 1000);
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
  }).formatToParts(target);
  const read = (type: Intl.DateTimeFormatPartTypes) =>
    parts.find((part) => part.type === type)?.value ?? '00';
  return {
    date: `${read('year')}-${read('month')}-${read('day')}`,
    time: `${read('hour')}:${read('minute')}`,
  };
}
