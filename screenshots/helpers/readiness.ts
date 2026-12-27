import { expect, type Page } from '@playwright/test';

/**
 * Waits until the Fluxomni web app is fully rendered.
 *
 * Use this before screenshots and before any recorded video action. It checks
 * the sidebar, branding, primary nav, main area, fonts, and stable layout so
 * captures do not start from a blank or half-hydrated page.
 */
/** The main menu of the app in either look. */
const MENU = '[aria-label="Main navigation"], [data-testid="sidebar"], aside';

export async function waitForAppReady(page: Page) {
  await page.waitForLoadState('domcontentloaded');
  // The Signal look has a bar at the top. The Classic look has a side menu.
  const menu = page.locator(MENU).first();
  await menu.waitFor({ state: 'visible', timeout: 30_000 });
  // The side menu opens collapsed on a first visit. Guides show it expanded.
  const expandSidebar = menu.getByRole('button', { name: 'Expand sidebar' });
  if (await expandSidebar.isVisible()) {
    await expandSidebar.click();
  }
  await expect(menu.getByRole('link', { name: /routes/i }).first()).toBeVisible({
    timeout: 30_000,
  });
  await expect(menu.getByRole('link', { name: /artifacts/i }).first()).toBeVisible({
    timeout: 30_000,
  });
  await expect(page.locator('main')).toBeVisible({ timeout: 30_000 });
  await page.waitForLoadState('networkidle', { timeout: 10_000 }).catch(() => undefined);
  await waitForStableLayout(page);
}

export async function waitForRouteWorkspaceReady(page: Page) {
  await waitForAppReady(page);
  await expect(page.getByRole('navigation', {
    name: /route workspace sections/i,
  })).toBeVisible({ timeout: 30_000 });
  await expect(page.getByRole('heading', { name: /signal path/i })).toBeVisible({
    timeout: 30_000,
  });
  await expect(page.getByRole('heading', { name: /^queue$/i })).toBeVisible({
    timeout: 30_000,
  });
  await expect(page.getByText(/rtmp:\/\//i).first()).toBeVisible({
    timeout: 30_000,
  });
  await waitForStableLayout(page);
}

export async function waitForStableLayout(page: Page) {
  await page.waitForFunction(
    (menuSelector) => {
      const menu = document.querySelector<HTMLElement>(menuSelector);
      const main = document.querySelector<HTMLElement>('main');
      if (!menu || !main) return false;
      const menuBox = menu.getBoundingClientRect();
      const mainBox = main.getBoundingClientRect();
      return (
        menuBox.width >= 40 &&
        menuBox.height >= 20 &&
        mainBox.width >= 800 &&
        mainBox.height >= 400 &&
        document.fonts?.status !== 'loading'
      );
    },
    MENU,
    { timeout: 30_000 },
  );
}

/**
 * Waits until the library has made the thumbnails that are on the page.
 * A capture taken earlier shows loading spinners in place of pictures.
 */
export async function waitForThumbnails(page: Page, timeoutMs = 60_000) {
  const pending = page.locator(
    '[data-thumbnail-status="PENDING"], [data-thumbnail-status="QUEUED"], [data-thumbnail-status="RUNNING"], [aria-label="Preparing thumbnail"]',
  );
  // The list can render after the caller's own waits; give it a moment.
  await page
    .locator('[data-thumbnail-status]')
    .first()
    .waitFor({ state: 'attached', timeout: 5_000 })
    .catch(() => {});
  const deadline = Date.now() + timeoutMs;
  while ((await pending.count()) > 0 && Date.now() < deadline) {
    await page.waitForTimeout(1000);
  }
}

/**
 * Waits until the route Monitor plays the stream, so the capture shows a
 * picture and not the starting state. Returns without an error when no
 * stream arrives in time.
 */
export async function waitForMonitorPlaying(page: Page, timeoutMs = 30_000) {
  const hls = page.locator('main').getByRole('button', { name: 'HLS', exact: true }).first();
  // The page may still load. Wait a short time for the player controls.
  await hls.waitFor({ state: 'visible', timeout: 10_000 }).catch(() => undefined);
  if (await hls.isVisible().catch(() => false)) await hls.click();
  const video = page.locator('main video:visible').first();
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    const time = await video
      .evaluate((node) => (node as HTMLVideoElement).currentTime)
      .catch(() => 0);
    if (time > 0.4) return;
    await page.waitForTimeout(500);
  }
}

/**
 * After a route is created, newer builds show a "Route created" dialog with
 * the publish address and the stream key. Older builds return to the list.
 * Returns true when the dialog is on the page.
 */
export async function routeCreatedDialogShown(page: Page, timeoutMs = 4_000) {
  return page
    .getByTestId('route-connection-dialog')
    .waitFor({ state: 'visible', timeout: timeoutMs })
    .then(() => true)
    .catch(() => false);
}

/** Closes the "Route created" dialog when the build has it. */
export async function closeRouteCreatedDialog(page: Page, holdMs = 0) {
  if (!(await routeCreatedDialogShown(page))) return;
  if (holdMs > 0) await page.waitForTimeout(holdMs);
  await page.getByTestId('route-connection-done').click();
  await page.getByTestId('route-connection-dialog').waitFor({ state: 'hidden' });
}
