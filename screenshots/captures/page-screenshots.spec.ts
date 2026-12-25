import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

import type { ChildProcessWithoutNullStreams } from 'node:child_process';

import { test } from '@playwright/test';

const __dirname = dirname(fileURLToPath(import.meta.url));

import { createAuthenticatedApi } from '../helpers/auth';
import { captureUnavailableReason, gateCapture, skipIfCaptureUnavailable } from '../helpers/instance';
import {
  startRtmpPublisher,
  stopPublisher,
  waitForPublishUrlFromApi,
  waitForRouteLive,
} from '../helpers/publisher';
import {
  waitForAppReady,
  waitForMonitorPlaying,
  waitForThumbnails,
} from '../helpers/readiness';
import {
  cleanupSeededRoutes,
  seedRoutesListScenario,
  cleanupSeededLibraryFiles,
  seedArtifactLibraryScenario,
  type SeededRoute,
} from '../helpers/seed';

/**
 * Captures page-level screenshots used in the selfhost user-guide
 * documentation. Each screenshot replaces one image file under
 * `docs/src/images/user-guide/`.
 *
 * Screenshots:
 *   routes-list.jpg         — Routes list page           (user-guide/overview.md)
 *   create-route.jpg        — Create Route dialog         (user-guide/routes.md)
 *   route-workspace.jpg     — Route workspace              (user-guide/routes.md)
 *   routes-signal.jpg       — Routes list, Signal view     (user-guide/routes.md)
 *   route-signal.jpg        — Route page, Signal layout    (user-guide/routes.md)
 *   signal-look.jpg         — Routes in the Signal look    (user-guide/overview.md)
 *   signal-look-route.jpg   — Route page in the Signal look (user-guide/overview.md)
 *   route-edit-advanced.jpg — Edit Route advanced routing   (user-guide/routes.md)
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
 */

const IMAGES_DIR = resolve(__dirname, '../../docs/src/images/user-guide');
const SEED_PREFIX = 'docs-screenshot';

let seededRoutes: SeededRoute[] = [];
let publisher: ChildProcessWithoutNullStreams | undefined;

gateCapture();

test.beforeAll(async () => {
  test.setTimeout(180_000);
  skipIfCaptureUnavailable();
  const baseURL = process.env.FLUXOMNI_URL ?? 'http://localhost';
  const api = await createAuthenticatedApi(baseURL);

  try {
    await cleanupSeededRoutes(api, SEED_PREFIX);
    await cleanupSeededLibraryFiles(api, SEED_PREFIX);
    seededRoutes = await seedRoutesListScenario(api, SEED_PREFIX);
    await seedArtifactLibraryScenario(api, SEED_PREFIX);
  } finally {
    await api.dispose();
  }

  // Send a test stream to the first route, so the pictures show a route on air.
  // The outputs stay disabled. Nothing is sent to a platform.
  const liveLabel = `Main Broadcast ${SEED_PREFIX}`;
  try {
    publisher = startRtmpPublisher(await waitForPublishUrlFromApi(liveLabel));
    await waitForRouteLive(liveLabel);
  } catch (error) {
    stopPublisher(publisher);
    publisher = undefined;
    console.warn(`The route is not on air in these captures: ${String(error)}`);
  }
});

test.afterAll(async () => {
  stopPublisher(publisher);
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

test('routes-list.jpg — Routes list page', async ({ page }) => {
  await page.goto('/');
  await waitForAppReady(page);
  // Navigate to routes if not already there
  await page.goto('/routes');
  await waitForAppReady(page);
  await page.screenshot({
    path: resolve(IMAGES_DIR, 'routes-list.jpg'),
    type: 'jpeg',
    quality: 90,
  });
});

test('create-route.jpg — Create Route dialog', async ({ page }) => {
  await page.goto('/routes');
  await waitForAppReady(page);

  // Click the "+ New Route" button to open the create-route dialog
  const newRouteButton = page.getByRole('button', { name: /new route/i });
  if (await newRouteButton.isVisible()) {
    await newRouteButton.click();
  } else {
    // Fallback: look for a "Create Route" or "+" button
    const createButton = page.getByRole('button', {
      name: /create.*route|add.*route/i,
    });
    await createButton.click();
  }

  // Wait for the modal/dialog to appear
  await page.waitForSelector('dialog[open], [role="dialog"], .modal, [data-testid="create-route-modal"]', {
    timeout: 10_000,
  });
  await page.waitForTimeout(800);

  await page.screenshot({
    path: resolve(IMAGES_DIR, 'create-route.jpg'),
    type: 'jpeg',
    quality: 90,
  });

  // Close the dialog so it does not interfere with subsequent captures
  await page.keyboard.press('Escape');
  await page.waitForTimeout(500);
});

test('route-workspace.jpg — Route workspace', async ({ page }) => {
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

test('routes-signal.jpg — Routes list in the Signal view', async ({ page }) => {
  await page.goto('/routes');
  await waitForAppReady(page);
  const viewMode = page.getByRole('group', { name: 'Home view mode' });
  await viewMode.getByRole('button', { name: 'Signal' }).click();
  // The small picture and the sound level of a live route need two measurements.
  await page.waitForTimeout(25_000);

  await page.screenshot({
    path: resolve(IMAGES_DIR, 'routes-signal.jpg'),
    type: 'jpeg',
    quality: 90,
  });

  // The browser remembers the view. Return to the default for later captures.
  await viewMode.getByRole('button', { name: 'Compact' }).click();
});

test('signal-look.jpg — Routes and a route page in the Signal look', async ({ page }) => {
  const routeId = seededRoutes[0]?.id;
  if (!routeId) test.skip(true, 'No seeded route.');
  await page.goto('/routes');
  await waitForAppReady(page);

  // Signal look: a bar at the top replaces the side menu, and the pages open in Signal.
  const lookSwitch = page.getByRole('switch', { name: 'Signal look' });
  await lookSwitch.click();
  await page.locator('[aria-checked="true"][aria-label="Signal look"]').waitFor();
  await page.waitForTimeout(12_000);
  await page.screenshot({
    path: resolve(IMAGES_DIR, 'signal-look.jpg'),
    type: 'jpeg',
    quality: 90,
  });

  await page.goto(`/routes/${routeId}`);
  await waitForMonitorPlaying(page);
  await page.waitForTimeout(800);
  await page.screenshot({
    path: resolve(IMAGES_DIR, 'signal-look-route.jpg'),
    type: 'jpeg',
    quality: 90,
  });

  await page.goto('/routes');
  await lookSwitch.click();
  await waitForAppReady(page);
});

test('route-signal.jpg — Route page in the Signal layout', async ({ page }) => {
  const routeId = seededRoutes[0]?.id;
  if (!routeId) test.skip(true, 'No seeded route.');
  await page.goto(`/routes/${routeId}`);
  await waitForAppReady(page);
  const layout = page.getByRole('group', { name: 'Workspace layout' });
  await layout.getByRole('button', { name: 'Signal' }).click();
  await waitForMonitorPlaying(page);
  await page.waitForTimeout(800);

  await page.screenshot({
    path: resolve(IMAGES_DIR, 'route-signal.jpg'),
    type: 'jpeg',
    quality: 90,
  });

  await layout.getByRole('button', { name: 'Split layout' }).click();
});

test('route-edit-advanced.jpg — Edit Route advanced routing', async ({ page }) => {
  const routeId = seededRoutes[0]?.id;
  if (routeId) {
    await page.goto(`/routes/${routeId}`);
  } else {
    await page.goto('/routes');
    await waitForAppReady(page);
    const workspaceLink = page.getByRole('link', { name: /open workspace/i }).first();
    await workspaceLink.click();
  }
  await waitForAppReady(page);

  // Click "Edit route" button
  const editButton = page.getByRole('button', { name: /edit route/i });
  if (await editButton.isVisible()) {
    await editButton.click();
    await page.waitForSelector(
      'dialog[open], [role="dialog"], .modal, [data-testid="edit-route-modal"]',
      { timeout: 10_000 },
    );
    await page.waitForTimeout(800);

    // Expand "Advanced routing" section
    const advancedToggle = page.getByText(/advanced routing/i);
    if (await advancedToggle.isVisible()) {
      // Look for a Show/expand trigger near the advanced routing heading
      const showButton = page.getByText('Show', { exact: true }).first();
      if (await showButton.isVisible()) {
        await showButton.click();
        await page.waitForTimeout(600);
      }
    }

    // Scroll the dialog to show the advanced routing options
    await page.getByText(/advanced routing/i).first().evaluate((el) =>
      el.scrollIntoView({ block: 'start' }),
    );
    await page.waitForTimeout(600);
  }

  await page.screenshot({
    path: resolve(IMAGES_DIR, 'route-edit-advanced.jpg'),
    type: 'jpeg',
    quality: 90,
  });

  // Close the dialog
  await page.keyboard.press('Escape');
  await page.waitForTimeout(500);
});
