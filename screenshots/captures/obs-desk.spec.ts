import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

import { expect, test } from '@playwright/test';

import { createAuthenticatedApi } from '../helpers/auth';
import { captureUnavailableReason, gateCapture, skipIfCaptureUnavailable } from '../helpers/instance';
import { waitForPublishUrlFromApi } from '../helpers/publisher';
import {
  cleanupSeededLibraryFiles,
  cleanupSeededRoutes,
  createRoute,
  seedArtifactLibraryScenario,
} from '../helpers/seed';

/**
 * obs-desk.png — the OBS Desk dock, connected to a real OBS (user-guide/obs-desk.md)
 *
 * The browser opens the dock page at the size of an OBS dock. OBS must run on
 * this machine with its WebSocket server on, because the dock connects to
 * localhost. Set FLUXOMNI_URL to an HTTPS or localhost address, because the
 * dock needs a secure page. The capture changes the stream service of the active OBS profile,
 * so use a test profile. It does not start a stream or a recording.
 */

const __dirname = dirname(fileURLToPath(import.meta.url));
const IMAGE = resolve(__dirname, '../../docs/src/images/user-guide/obs-desk.png');
const SEED_PREFIX = 'docs-obs';
const ROUTE_LABEL = `Studio Show ${SEED_PREFIX}`;
const password = process.env.FLUXOMNI_CAPTURE_OBS_PASSWORD ?? '';
const port = process.env.FLUXOMNI_CAPTURE_OBS_PORT ?? '4455';

gateCapture();

async function cleanup() {
  const api = await createAuthenticatedApi(process.env.FLUXOMNI_URL ?? 'http://localhost');
  try {
    await cleanupSeededRoutes(api, SEED_PREFIX);
    await cleanupSeededLibraryFiles(api, SEED_PREFIX);
  } finally {
    await api.dispose();
  }
}

test.beforeAll(async () => {
  skipIfCaptureUnavailable();
  test.skip(!password, 'Set FLUXOMNI_CAPTURE_OBS_PASSWORD to capture OBS Desk with a running OBS.');
  await cleanup();
  const api = await createAuthenticatedApi(process.env.FLUXOMNI_URL ?? 'http://localhost');
  try {
    await createRoute(api, { key: `${SEED_PREFIX}-studio-show`, label: ROUTE_LABEL });
    await seedArtifactLibraryScenario(api, SEED_PREFIX);
  } finally {
    await api.dispose();
  }
  // The dock lists a Route only when it has a publish address.
  await waitForPublishUrlFromApi(ROUTE_LABEL);
});

test.afterAll(async () => {
  if (!password || captureUnavailableReason()) return;
  await cleanup();
});

test.use({ viewport: { width: 580, height: 902 }, deviceScaleFactor: 2 });

test('obs-desk.png — dock with a Route and a prepared video', async ({ page }) => {
  await page.goto('/obs-desk');
  // The connection form is open at first. A browser that closed it shows a button.
  await page.locator('#port').waitFor({ state: 'visible', timeout: 5_000 }).catch(async () => {
    await page.getByRole('button', { name: 'Connect to OBS' }).click();
  });
  await page.locator('#port').fill(port);
  await page.locator('#password').fill(password);
  await page.locator('#connect').click();
  const routes = page.getByLabel('Route', { exact: true });
  await expect(routes).toBeVisible({ timeout: 20_000 });

  await routes.selectOption({ label: ROUTE_LABEL });
  // The button is missing when the profile already has this address.
  const apply = page.getByRole('button', { name: 'Apply to OBS' });
  if (await apply.isVisible().catch(() => false)) await apply.click();
  await expect(page.getByText(/^Ready in OBS/)).toBeVisible();

  await page.locator('#Fullscreen').click();
  await page
    .locator('.library-row')
    .filter({ hasText: `${SEED_PREFIX}-intro-bumper.mp4` })
    .getByRole('button')
    .first()
    .click();
  await expect(page.locator('#take')).toBeEnabled({ timeout: 30_000 });
  // The preview shows the first frame only after the video has loaded.
  await expect
    .poll(() =>
      page.locator('#screen video').evaluate((node) => (node as HTMLVideoElement).readyState),
    )
    .toBe(4);
  // The player hides its loading ring a moment later.
  await page.waitForTimeout(1500);
  await page.evaluate(() => {
    for (const node of [document.scrollingElement, document.querySelector('main')]) {
      if (node) node.scrollTop = 0;
    }
  });
  await page.waitForTimeout(500);
  await page.screenshot({ path: IMAGE });
});
