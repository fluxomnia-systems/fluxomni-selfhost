import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

import { expect, test, type Page } from '@playwright/test';

const __dirname = dirname(fileURLToPath(import.meta.url));

import { createAuthenticatedApi } from '../helpers/auth';
import { captureUnavailableReason, gateCapture, skipIfCaptureUnavailable } from '../helpers/instance';
import {
  waitForAppReady,
  waitForMonitorPlaying,
  waitForThumbnails,
} from '../helpers/readiness';
import {
  cleanupSeededRoutes,
  cleanupSeededLibraryFiles,
  seedArtifactLibraryScenario,
  type SeededRoute,
} from '../helpers/seed';
import { startSignalScenario, type SignalScenario } from '../helpers/signal-scenario';

/**
 * Captures page-level screenshots used in the selfhost user-guide
 * documentation. Each screenshot replaces one image file under
 * `docs/src/images/user-guide/`.
 *
 * Screenshots:
 *   routes-list.jpg         — Routes list, Classic look    (user-guide/overview.md)
 *   create-route.jpg        — New route form               (user-guide/routes.md)
 *   route-workspace.jpg     — Route page, Classic look     (user-guide/routes.md)
 *   routes-signal.jpg       — Routes page                  (user-guide/routes.md)
 *   route-signal.jpg        — Route page                   (user-guide/routes.md)
 *   signal-look.jpg         — Routes page, for the menu    (user-guide/overview.md)
 *   route-edit-advanced.jpg — Edit route, More settings    (user-guide/routes.md)
 *   artifacts.jpg           — Artifacts library             (user-guide/artifacts.md)
 *   artifacts-add-files.jpg — Artifacts Add files menu      (user-guide/artifacts.md)
 *   artifacts-storage.jpg   — Artifacts storage panel       (user-guide/artifacts.md)
 *   system-health.jpg       — System health panel           (user-guide/attention.md)
 *   fleet.jpg               — Fleet page                   (user-guide/fleet.md)
 *   settings.jpg            — Settings page                (user-guide/settings.md)
 *   settings-artifacts.jpg  — Settings Artifacts section   (user-guide/settings.md)
 *   settings-media-profiles.jpg — Settings Media profiles section (user-guide/settings.md)
 *   settings-security.jpg   — Settings Security section    (user-guide/settings.md)
 *   settings-users.jpg      — Settings Users section       (user-guide/settings.md)
 *   login.jpg               — Sign-in page                 (user-guide/settings.md)
 *   export-import.jpg       — Export / Import, Export      (user-guide/export-import.md)
 *   export-import-preview.jpg — Preview of an import       (user-guide/export-import.md)
 */

const IMAGES_DIR = resolve(__dirname, '../../docs/src/images/user-guide');
const SEED_PREFIX = 'docs-screenshot';

let seededRoutes: SeededRoute[] = [];
let scenario: SignalScenario | undefined;

gateCapture();

test.beforeAll(async () => {
  test.setTimeout(240_000);
  skipIfCaptureUnavailable();
  const baseURL = process.env.FLUXOMNI_URL ?? 'http://localhost';
  const api = await createAuthenticatedApi(baseURL);

  try {
    await cleanupSeededRoutes(api, SEED_PREFIX);
    await cleanupSeededLibraryFiles(api, SEED_PREFIX);
    // Two routes receive a test stream, so the pictures show routes on air.
    // Their outputs send only when the suite can use local receivers.
    scenario = await startSignalScenario(api, SEED_PREFIX);
    seededRoutes = scenario.routes;
    await seedArtifactLibraryScenario(api, SEED_PREFIX);
  } finally {
    await api.dispose();
  }
});

test.afterAll(async () => {
  scenario?.stop();
  if (captureUnavailableReason()) return;
  const baseURL = process.env.FLUXOMNI_URL ?? 'http://localhost';
  const api = await createAuthenticatedApi(baseURL);

  try {
    await cleanupSeededRoutes(api, SEED_PREFIX);
    await cleanupSeededLibraryFiles(api, SEED_PREFIX);
  } finally {
    await api.dispose();
  }
});

// ---------------------------------------------------------------------------
// Captures
// ---------------------------------------------------------------------------

/** The Classic look, for the pictures of the views that only Classic has. */
async function useClassicLook(page: Page) {
  await page.addInitScript(() => window.localStorage.setItem('fluxomni.look', 'classic'));
}

test('routes-list.jpg — Routes list in the Classic look', async ({ page }) => {
  await useClassicLook(page);
  await page.goto('/routes');
  await waitForAppReady(page);
  await page.screenshot({
    path: resolve(IMAGES_DIR, 'routes-list.jpg'),
    type: 'jpeg',
    quality: 90,
  });
});

test('create-route.jpg — New route form', async ({ page }) => {
  await page.goto('/routes');
  await waitForAppReady(page);
  await page.getByTestId('home-add-input').click();
  await page.locator('dialog[open]').last().waitFor({ state: 'visible', timeout: 10_000 });
  await page.waitForTimeout(800);

  await page.screenshot({
    path: resolve(IMAGES_DIR, 'create-route.jpg'),
    type: 'jpeg',
    quality: 90,
  });

  await page.keyboard.press('Escape');
  await page.waitForTimeout(500);
});

test('route-workspace.jpg — Route page in the Split layout of the Classic look', async ({ page }) => {
  await useClassicLook(page);
  // Open the first seeded route's workspace
  const routeId = seededRoutes[0]?.id;
  if (routeId) {
    await page.goto(`/routes/${routeId}`);
  } else {
    // Fallback: navigate to routes and click the first one
    await page.goto('/routes');
    await waitForAppReady(page);
    const workspaceLink = page.getByRole('link', { name: /open workspace/i }).first();
    await workspaceLink.click();
  }
  await waitForAppReady(page);
  await waitForMonitorPlaying(page);

  await page.screenshot({
    path: resolve(IMAGES_DIR, 'route-workspace.jpg'),
    type: 'jpeg',
    quality: 90,
  });
});

test('artifacts.jpg — Artifacts library', async ({ page }) => {
  await page.goto('/artifacts');
  await waitForAppReady(page);
  await page.getByText(`${SEED_PREFIX}-intro-bumper.mp4`).waitFor({
    timeout: 15_000,
  });
  await waitForThumbnails(page);

  await page.screenshot({
    path: resolve(IMAGES_DIR, 'artifacts.jpg'),
    type: 'jpeg',
    quality: 90,
  });
});

test('artifacts-add-files.jpg — Artifacts Add files menu', async ({ page }) => {
  await page.goto('/artifacts');
  await waitForAppReady(page);
  await page.getByTestId('artifact-picker-add-menu').click();
  await page.waitForTimeout(600);

  await page.screenshot({
    path: resolve(IMAGES_DIR, 'artifacts-add-files.jpg'),
    type: 'jpeg',
    quality: 90,
  });
});

test('artifacts-storage.jpg — Artifacts storage panel', async ({ page }) => {
  await page.goto('/artifacts');
  await waitForAppReady(page);
  await page.locator('button.storage-chip').click();
  await page.waitForTimeout(600);

  await page.screenshot({
    path: resolve(IMAGES_DIR, 'artifacts-storage.jpg'),
    type: 'jpeg',
    quality: 90,
  });
});

test('system-health.jpg — System health panel', async ({ page }) => {
  await page.goto('/routes');
  await waitForAppReady(page);
  await page.getByRole('button', { name: /^(System |Health )/ }).click();
  await page.waitForTimeout(800);

  await page.screenshot({
    path: resolve(IMAGES_DIR, 'system-health.jpg'),
    type: 'jpeg',
    quality: 90,
  });
});

test('fleet.jpg — Fleet page', async ({ page }) => {
  await page.goto('/fleet');
  await waitForAppReady(page);
  // A host with cgroup v1 cannot report the container load, and the row then
  // reads "Service load unknown" ("Service unavailable" in older builds). A
  // normal server shows numbers there, so the picture leaves that label out.
  const loadLabel = page.locator('small', { hasText: /Service (load unknown|unavailable)/ });
  // The node numbers arrive after the page is ready.
  await loadLabel.first().waitFor({ state: 'visible', timeout: 5_000 }).catch(() => {});
  await loadLabel
    .evaluateAll((nodes) => nodes.forEach((node) => node.remove()));

  await page.screenshot({
    path: resolve(IMAGES_DIR, 'fleet.jpg'),
    type: 'jpeg',
    quality: 90,
  });
});

test('settings.jpg — Settings page', async ({ page }) => {
  await page.goto('/settings');
  await waitForAppReady(page);

  await page.screenshot({
    path: resolve(IMAGES_DIR, 'settings.jpg'),
    type: 'jpeg',
    quality: 90,
  });
});

test('settings-artifacts.jpg — Settings Artifacts section', async ({ page }) => {
  await page.goto('/settings/artifacts');
  await waitForAppReady(page);

  await page.screenshot({
    path: resolve(IMAGES_DIR, 'settings-artifacts.jpg'),
    type: 'jpeg',
    quality: 90,
  });
});

test('settings-media-profiles.jpg — Settings Media profiles section', async ({ page }) => {
  await page.goto('/settings/media-profiles');
  await waitForAppReady(page);

  await page.screenshot({
    path: resolve(IMAGES_DIR, 'settings-media-profiles.jpg'),
    type: 'jpeg',
    quality: 90,
  });
});

test('settings-security.jpg — Settings Security section', async ({ page }) => {
  await page.goto('/settings/security');
  await waitForAppReady(page);

  await page.screenshot({
    path: resolve(IMAGES_DIR, 'settings-security.jpg'),
    type: 'jpeg',
    quality: 90,
  });
});

test('settings-users.jpg — Settings Users section', async ({ page }) => {
  await page.goto('/settings/users');
  await waitForAppReady(page);

  await page.screenshot({
    path: resolve(IMAGES_DIR, 'settings-users.jpg'),
    type: 'jpeg',
    quality: 90,
  });
});

test('export-import.jpg — Export of all routes', async ({ page }) => {
  await page.goto('/settings/export-import');
  await waitForAppReady(page);
  await expect(page.getByTestId('export-modal-export-textarea')).toHaveValue(/\S/, {
    timeout: 15_000,
  });

  await page.screenshot({
    path: resolve(IMAGES_DIR, 'export-import.jpg'),
    type: 'jpeg',
    quality: 90,
  });
});

test('export-import-preview.jpg — Preview of an import, not applied', async ({ page }) => {
  await page.goto('/settings/export-import');
  await waitForAppReady(page);
  const exported = page.getByTestId('export-modal-export-textarea');
  await expect(exported).toHaveValue(/\S/, { timeout: 15_000 });
  // Change one route name, so the preview has something to show.
  const label = `Backup Feed ${SEED_PREFIX}`;
  const spec = (await exported.inputValue()).replace(label, `Evening Feed ${SEED_PREFIX}`);
  await page.getByRole('tab', { name: 'Import' }).click();
  await page.getByTestId('export-modal-import-textarea').fill(spec);
  await page.getByRole('button', { name: /^Preview/ }).click();
  await expect(page.getByText('Import preview', { exact: true })).toBeVisible({ timeout: 15_000 });
  await page.waitForTimeout(500);

  await page.screenshot({
    path: resolve(IMAGES_DIR, 'export-import-preview.jpg'),
    type: 'jpeg',
    quality: 90,
  });
});

test('login.jpg — Sign-in page', async ({ browser, baseURL }) => {
  // A browser without a session. The shared one is already signed in.
  const context = await browser.newContext({
    baseURL,
    storageState: { cookies: [], origins: [] },
    viewport: { width: 1440, height: 900 },
  });
  try {
    const page = await context.newPage();
    await page.goto('/');
    const password = page.locator('input[type="password"]');
    const shown = await password
      .waitFor({ state: 'visible', timeout: 15_000 })
      .then(() => true)
      .catch(() => false);
    test.skip(!shown, 'This instance does not ask for a sign-in.');
    await page.waitForTimeout(800);
    await page.screenshot({
      path: resolve(IMAGES_DIR, 'login.jpg'),
      type: 'jpeg',
      quality: 90,
    });
  } finally {
    await context.close();
  }
});

test('routes-signal.jpg, signal-look.jpg — Routes page', async ({ page }) => {
  await page.goto('/routes');
  await waitForAppReady(page);
  // The small picture and the sound level of a live route need two measurements.
  await page.waitForTimeout(25_000);

  await page.screenshot({
    path: resolve(IMAGES_DIR, 'routes-signal.jpg'),
    type: 'jpeg',
    quality: 90,
  });
  // The overview guide shows the same page for the menu at the top.
  await page.screenshot({
    path: resolve(IMAGES_DIR, 'signal-look.jpg'),
    type: 'jpeg',
    quality: 90,
  });
});

test('route-signal.jpg — Route page', async ({ page }) => {
  const routeId = seededRoutes[0]?.id;
  if (!routeId) test.skip(true, 'No seeded route.');
  await page.goto(`/routes/${routeId}`);
  await waitForAppReady(page);
  await waitForMonitorPlaying(page);
  // The sound words under the picture need one measurement.
  await page.waitForTimeout(12_000);

  await page.screenshot({
    path: resolve(IMAGES_DIR, 'route-signal.jpg'),
    type: 'jpeg',
    quality: 90,
  });
});

test('route-edit-advanced.jpg — Edit route with More settings open', async ({ page }) => {
  const routeId = seededRoutes[0]?.id;
  if (!routeId) test.skip(true, 'No seeded route.');
  await page.goto(`/routes/${routeId}`);
  await waitForAppReady(page);
  await page.getByRole('button', { name: /edit route/i }).first().click();
  const dialog = page.locator('dialog[open]').last();
  await dialog.waitFor({ state: 'visible', timeout: 10_000 });
  await dialog.getByRole('button', { name: 'More settings' }).click();
  await page.waitForTimeout(800);

  await page.screenshot({
    path: resolve(IMAGES_DIR, 'route-edit-advanced.jpg'),
    type: 'jpeg',
    quality: 90,
  });

  await page.keyboard.press('Escape');
});
