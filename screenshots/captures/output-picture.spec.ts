import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

import { expect, test, type APIRequestContext, type Page } from '@playwright/test';

import { createAuthenticatedApi } from '../helpers/auth';
import { gateCapture } from '../helpers/instance';
import { waitForAppReady } from '../helpers/readiness';
import { redactLabSecrets } from '../helpers/redact';
import { createRoute, removeRoute, type SeededRoute } from '../helpers/seed';

const __dirname = dirname(fileURLToPath(import.meta.url));
const IMAGES = resolve(__dirname, '../../docs/src/images/user-guide/after-2642');
// Set FLUXOMNI_CAPTURE_TRY_DIR to try the captures without changing the docs.
const OUT = process.env.FLUXOMNI_CAPTURE_TRY_DIR ?? IMAGES;

gateCapture();

let api: APIRequestContext;
let route: SeededRoute | undefined;

async function still(page: Page, name: string) {
  await page.waitForTimeout(400);
  await redactLabSecrets(page);
  await page.screenshot({ path: resolve(OUT, `${name}.jpg`), type: 'jpeg', quality: 90 });
}

test.beforeAll(async () => {
  api = await createAuthenticatedApi(process.env.FLUXOMNI_URL ?? 'http://localhost');
  route = await createRoute(api, { key: 'docs-output-picture', label: 'Evening show' });
});

/** Opens the output form, chooses the service and fills the key and the name. */
async function startOutput(page: Page, service: string, label: string, value = 'my-stream-key') {
  await page.getByRole('button', { name: 'Add output' }).first().click();
  await page.getByRole('button', { name: service, exact: true }).click();
  await page.getByLabel(/Stream key|Full RTMP/).first().fill(value);
  await page.getByTestId('add-output-modal:label-input').fill(label);
}

async function saveOutput(page: Page, label: string) {
  await page.getByTestId('add-output-modal:confirm').click();
  await expect(page.getByText(label).first()).toBeVisible({ timeout: 10_000 });
  await page.waitForTimeout(800);
}

test('output picture: Horizontal or Vertical, and the layouts on the lines', async ({ page }) => {
  test.setTimeout(240_000);
  if (!route) throw new Error('the route was not created');
  await page.goto(`/routes/${route.id}`);
  await waitForAppReady(page);

  await startOutput(page, 'YouTube', 'YouTube');
  await saveOutput(page, 'YouTube');

  // TikTok and Instagram take a whole address. The host is an example, nothing is sent.
  await startOutput(page, 'TikTok', 'TikTok', 'rtmps://push.example.com/live/my-stream-key');
  await expect(page.getByRole('button', { name: 'Vertical', exact: true })).toHaveAttribute('aria-pressed', 'true');
  await still(page, 'output-picture-vertical');
  await saveOutput(page, 'TikTok');

  await startOutput(page, 'Instagram', 'Instagram', 'rtmps://live.example.com/rtmp/my-stream-key');
  await page.getByRole('button', { name: 'Keep the left part' }).click();
  await saveOutput(page, 'Instagram');

  await page.mouse.move(700, 850);
  await page.waitForTimeout(1500);
  await still(page, 'output-layouts-on-lines');

  await page.locator('button.node').first().click();
  const win = page.getByTestId('signal-page-layout-dialog');
  await expect(win).toBeVisible();
  await still(page, 'output-layout-window');
  await win.getByRole('button', { name: 'Cancel' }).click();
});

test.afterAll(async () => {
  if (!api) return;
  // Delete only what this run created.
  if (route) await removeRoute(api, route.id);
  await api.dispose();
});
