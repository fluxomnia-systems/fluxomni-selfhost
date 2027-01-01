import { existsSync, readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

import { expect, test, type APIRequestContext, type Page } from '@playwright/test';

import { createAuthenticatedApi } from '../helpers/auth';
import { gateCapture } from '../helpers/instance';
import { waitForAppReady, waitForThumbnails } from '../helpers/readiness';
import { redactLabSecrets } from '../helpers/redact';
import {
  createRoute,
  deleteLibraryFiles,
  removeRoute,
  uploadLibraryFile,
  type SeededRoute,
} from '../helpers/seed';
import { openPlaylistWorkspace } from '../helpers/v264-ui';

const __dirname = dirname(fileURLToPath(import.meta.url));
const IMAGES = resolve(__dirname, '../../docs/src/images/user-guide/after-2642');
// Set FLUXOMNI_CAPTURE_TRY_DIR to try the captures without changing the docs.
const OUT = process.env.FLUXOMNI_CAPTURE_TRY_DIR ?? IMAGES;
const VIDEO_DIR = process.env.FLUXOMNI_CAPTURE_VIDEO_DIR ?? '/tmp/cap';
const NAMES = ['morning-show.mp4', 'city-walk.mp4', 'evening-news.mp4'];

gateCapture();

let api: APIRequestContext;
let route: SeededRoute | undefined;
const fileIds: string[] = [];
const missingVideo = NAMES.find((name) => !existsSync(resolve(VIDEO_DIR, name)));

async function still(page: Page, name: string) {
  await page.waitForTimeout(400);
  await redactLabSecrets(page);
  await page.screenshot({ path: resolve(OUT, `${name}.jpg`), type: 'jpeg', quality: 90 });
}

test.beforeAll(async () => {
  test.skip(Boolean(missingVideo), `test video ${missingVideo} is not in ${VIDEO_DIR}`);
  api = await createAuthenticatedApi(process.env.FLUXOMNI_URL ?? 'http://localhost');
  for (const name of NAMES) {
    fileIds.push(
      await uploadLibraryFile(api, {
        name,
        contentType: 'video/mp4',
        body: readFileSync(resolve(VIDEO_DIR, name)),
      }),
    );
  }
  route = await createRoute(api, { key: 'docs-video-channel', label: 'Video channel' });
});

test.describe.configure({ mode: 'serial' });

test('first playlist: add, queue, play', async ({ page }) => {
  test.setTimeout(900_000);
  if (!route) throw new Error('the route was not created');
  await openPlaylistWorkspace(page, route.id);
  await page.locator('#playlist-panel').getByRole('button', { name: 'Add files' }).first().click();
  const dialog = page.getByRole('dialog');
  await expect(dialog).toBeVisible();
  await page.waitForTimeout(1500);
  // The node can need some minutes for the small pictures.
  await waitForThumbnails(page, 360_000).catch(() => undefined);
  await dialog.getByText('Select all').click();
  await page.waitForTimeout(800);
  await still(page, 'first-playlist-add');
  await dialog.getByRole('button', { name: /Add to playlist/ }).click();
  await expect(dialog).toBeHidden();
  // "3 local" says that the media node has fetched its copies.
  await expect(page.locator('#playlist-panel').getByText('3 local')).toBeVisible({ timeout: 360_000 });
  await page.waitForTimeout(1000);
  await still(page, 'first-playlist-queue');
  await page.getByRole('button', { name: 'Play queue on air' }).click();
  const confirm = page.getByRole('dialog');
  await expect(confirm).toBeVisible();
  await still(page, 'first-playlist-play-confirm');
  await confirm.getByRole('button', { name: 'Play on air' }).click();
  await expect(page.getByText('Running', { exact: true }).first()).toBeVisible({ timeout: 90_000 });
  await page.waitForTimeout(6000);
  await still(page, 'first-playlist-running');

  await page.getByRole('button', { name: 'Route actions' }).click();
  await page.waitForTimeout(500);
  await page.getByText('Disable route', { exact: true }).click();
  await page.waitForTimeout(600);
  await page.locator('dialog[open] button', { hasText: 'Disable route' }).last().click();
  await page.waitForTimeout(5000);
  await page.getByRole('button', { name: 'Route actions' }).click();
  await page.waitForTimeout(400);
  await page.getByRole('button', { name: 'Enable route' }).first().click();
  const start = page.getByTestId('route-playlist-stopped-start');
  await expect(start).toBeVisible({ timeout: 40_000 });
  await page.mouse.move(700, 600);
  await page.waitForTimeout(1500);
  await still(page, 'playlist-stopped-notice');

  await page.getByRole('button', { name: /System (healthy|at risk)|Health/ }).first().click();
  await page.waitForTimeout(1500);
  await still(page, 'system-health-playlist-stopped');
  await page.keyboard.press('Escape');

  await page.goto('/routes');
  await waitForAppReady(page);
  await page.waitForTimeout(2000);
  await still(page, 'routes-list-playlist-stopped');
  await page.getByRole('button', { name: 'Route actions' }).first().click();
  await page.waitForTimeout(500);
  await page.locator('button', { hasText: /^\s*Delete/ }).first().click();
  const win = page.locator('dialog[open]').last();
  await expect(win.getByText('Also delete the files of this route')).toBeVisible();
  await still(page, 'route-delete-files');
  await win.getByRole('button', { name: 'Cancel' }).click();
});

test.afterAll(async () => {
  if (!api) return;
  // Delete only what this run created. The guide tells readers to use the same names.
  if (route) await removeRoute(api, route.id);
  await deleteLibraryFiles(api, fileIds);
  await api.dispose();
});
