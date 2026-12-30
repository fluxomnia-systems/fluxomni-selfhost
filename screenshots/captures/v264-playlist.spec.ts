import { expect, test, type Page } from '@playwright/test';

import { createAuthenticatedApi } from '../helpers/auth';
import { ClipRecorder, openClipPage } from '../helpers/clip';
import { captureUnavailableReason, gateCapture, skipIfCaptureUnavailable } from '../helpers/instance';
import { smoothClick } from '../helpers/pacing';
import { waitForThumbnails } from '../helpers/readiness';
import {
  captureStill,
  futureSchedule,
  openPlaylistWorkspace,
  openStingerSettings,
  waitForPlaylistTiming,
  warmThumbnails,
} from '../helpers/v264-ui';
import {
  cleanupV264,
  probeV264Api,
  seedV264Scenario,
  type V264Scenario,
} from '../helpers/v264-seed';

/**
 * Playlist programming on a suite-owned route: stinger, planned timing,
 * a future weekday schedule, readiness, and the timestamp cue when it is enabled.
 * Playback is not started, and preparation jobs are not submitted.
 */

gateCapture();

let scenario: V264Scenario | undefined;
let seeded = false;

test.beforeAll(async () => {
  skipIfCaptureUnavailable();
  const api = await createAuthenticatedApi(process.env.FLUXOMNI_URL ?? 'http://localhost');
  try {
    try {
      await probeV264Api(api);
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      test.skip(
        /cannot query field .rundowns/i.test(message),
        'This instance has no v26.4.0 playlist API. Regenerate captures against Fluxomni v26.4.0.',
      );
      throw error;
    }
    await cleanupV264(api);
    scenario = await seedV264Scenario(api);
    seeded = true;
  } finally {
    await api.dispose();
  }
});

test.afterAll(async () => {
  if (!seeded || captureUnavailableReason()) return;
  const api = await createAuthenticatedApi(process.env.FLUXOMNI_URL ?? 'http://localhost');
  try {
    await cleanupV264(api);
  } finally {
    await api.dispose();
  }
});

test('playlist-timing.jpg — planned durations and total', async ({ page }) => {
  const data = requiredScenario();
  await openPlaylistWorkspace(page, data.programRoute.id);
  await waitForPlaylistTiming(page);
  await expect(page.getByTestId('playlist-item-timing').first()).toBeVisible({ timeout: 15_000 });
  await captureStill(page, 'playlist-timing');
});

test('playlist-stinger.jpg — choose a boundary clip', async ({ page }) => {
  const data = requiredScenario();
  await openPlaylistWorkspace(page, data.programRoute.id);
  await openStingerSettings(page);
  const stinger = page.getByLabel('Playlist stinger', { exact: true });
  await stinger.scrollIntoViewIfNeeded();
  await expect(stinger).toBeVisible({ timeout: 15_000 });
  const choose = stinger.getByRole('button', { name: /choose clip|change clip/i });
  await choose.click();
  const picker = page.getByTestId('playlist-stinger-picker');
  await expect(picker).toBeVisible();
  await picker.getByText(data.videoNames[0], { exact: true }).first().click();
  await expect(stinger.getByText(data.videoNames[0]).first()).toBeVisible({ timeout: 15_000 });
  const enable = stinger.getByLabel('Enable playlist stinger');
  if (!(await enable.isChecked())) await enable.check();
  await expect(enable).toBeChecked();
  await stinger.evaluate((node) => node.scrollIntoView({ block: 'center' }));
  await captureStill(page, 'playlist-stinger');
});

test('playlist-schedule.jpg — weekday schedule, zone, and next start', async ({ page }) => {
  const data = requiredScenario();
  await openPlaylistWorkspace(page, data.programRoute.id);
  await waitForPlaylistTiming(page);
  await armWeekdaySchedule(page, data.programRoute.id);
  await expect(page.getByTestId('route-playlist-schedule-banner')).toBeVisible({
    timeout: 15_000,
  });
  await expect(page.getByText(/next:/i).first()).toBeVisible();
  // Keep the schedule form clear of the sticky section bar.
  await page
    .locator('details.playlist-schedule-details')
    .first()
    .evaluate((node) => node.scrollIntoView({ block: 'center' }));
  await page.waitForTimeout(400);
  await captureStill(page, 'playlist-schedule');
});

test('route-readiness.jpg — checklist without starting streams', async ({ page }) => {
  const data = requiredScenario();
  await openPlaylistWorkspace(page, data.programRoute.id);
  const checklist = await openReadinessChecklist(page);
  const flow = page.getByLabel('Intended flow');
  if (await flow.isVisible().catch(() => false)) {
    await flow.selectOption({ label: 'Playlist' });
  }
  await expect(checklist.getByRole('status')).toBeVisible();
  await captureStill(page, 'route-readiness');
});

test('playlist-cue.jpg — timestamp editor when playback cueing is enabled', async ({ page }) => {
  const data = requiredScenario();
  await openPlaylistWorkspace(page, data.programRoute.id);
  const editTime = page.getByRole('button', { name: 'Edit playback time' });
  const progress = page.getByTestId('playlist-progress').first();
  await expect(progress).toBeVisible({ timeout: 15_000 });
  if (!(await editTime.isVisible().catch(() => false)) || !(await editTime.isEnabled())) {
    test.info().annotations.push({
      type: 'gap',
      description:
        'Timestamp cue stayed disabled because playback is not confirmed. The suite does not start playout to force it.',
    });
    await captureStill(page, 'playlist-cue');
    return;
  }
  await editTime.click();
  const editor = page.getByRole('form', { name: 'Edit playback time' });
  await expect(editor).toBeVisible();
  await editor.getByLabel('Playback timestamp').fill('00:01.000');
  await editor.evaluate((node) => node.scrollIntoView({ block: 'center' }));
  await page.waitForTimeout(400);
  await captureStill(page, 'playlist-cue');
  await page.getByRole('button', { name: 'Cancel time edit' }).click();
});

test('playlist-prepare.jpg — preparation option, job not started', async ({ page }) => {
  const data = requiredScenario();
  await openPlaylistWorkspace(page, data.programRoute.id);
  await page.getByTestId('playlist-expand-picker').click();
  await expect(page.getByRole('heading', { name: 'Add to playlist' })).toBeVisible({
    timeout: 10_000,
  });
  const preparation = page.getByTestId('artifact-picker-preparation');
  await expect(preparation).toBeVisible({ timeout: 10_000 });
  await expect(preparation.getByRole('checkbox')).not.toBeChecked();
  // Signal and Classic name the option differently.
  await expect(preparation.getByText(/^Prepare selected videos for /)).toBeVisible();
  await waitForThumbnails(page);
  await preparation.scrollIntoViewIfNeeded();
  await captureStill(page, 'playlist-prepare');
  await page.keyboard.press('Escape');
});

test('playlist-programming.mp4 — clip of the playlist video: stinger, schedule, readiness', async ({ browser }) => {
  test.setTimeout(600_000);
  const data = requiredScenario();
  await warmThumbnails(browser);
  const { page, close } = await openClipPage();
  let clip: ClipRecorder | undefined;
  try {
    await openPlaylistWorkspace(page, data.programRoute.id);
    // The health and the planned length load after the page.
    await expect(page.getByText('System healthy').first()).toBeVisible({ timeout: 30_000 });
    await expect(page.getByTestId('playlist-timing-summary')).toContainText(/\d:\d\d/, { timeout: 30_000 });
    clip = await ClipRecorder.start(page, 'playlist-programming');
    await clip.caption(page.getByTestId('playlist-timing-summary'), 'See the planned length of the program');
    await openStingerSettings(page);
    const stinger = page.getByLabel('Playlist stinger', { exact: true });
    const choose = stinger.getByRole('button', { name: /choose clip|change clip/i });
    await clip.caption(choose, 'A stinger plays between the videos');
    await smoothClick(page, choose);
    const picker = page.getByTestId('playlist-stinger-picker');
    await expect(picker).toBeVisible();
    const video = picker.getByText(data.videoNames[0], { exact: true }).first();
    await expect(video).toBeVisible({ timeout: 15_000 });
    await clip.skip(() => waitForThumbnails(page));
    await clip.caption(video, 'Choose it from the Library');
    await video.click();
    await expect(stinger.getByText(data.videoNames[0]).first()).toBeVisible({ timeout: 15_000 });
    if (await picker.isVisible().catch(() => false)) await page.keyboard.press('Escape');
    const enable = stinger.getByLabel('Enable playlist stinger');
    await clip.caption(enable, 'Turn it on', 1600);
    if (!(await enable.isChecked())) await enable.check();
    await expect(enable).toBeChecked();
    await page.waitForTimeout(900);
    await armWeekdaySchedule(page, data.programRoute.id, clip);
    await clip.caption(page.getByTestId('route-playlist-schedule-banner'), 'The route shows the next start', 2600);
    const checklist = await openReadinessChecklist(page);
    await clip.caption(checklist, 'Check that the route is ready', 2800);
    await clip.save();
  } finally {
    clip?.dispose();
    await close();
  }
});

function requiredScenario(): V264Scenario {
  if (!scenario) throw new Error('v26.4.0 scenario was not seeded');
  return scenario;
}

async function openReadinessChecklist(page: Page) {
  // In the Signal look the checklist opens from a link under the picture.
  const link = page.getByRole('button', { name: 'Ready to go live?' }).first();
  if (await link.isVisible().catch(() => false)) await link.click();
  const details = page.locator('details.readiness-panel').first();
  await expect(details).toBeVisible({ timeout: 15_000 });
  await details.scrollIntoViewIfNeeded();
  if (!(await details.evaluate((node) => (node as HTMLDetailsElement).open))) {
    await details.locator('> summary').click();
  }
  const checklist = page.getByLabel('Route readiness checklist');
  await expect(checklist).toBeVisible({ timeout: 15_000 });
  await checklist.scrollIntoViewIfNeeded();
  return checklist;
}

async function armWeekdaySchedule(page: Page, routeId: string, clip?: ClipRecorder) {
  const details = page.locator('details.playlist-schedule-details').first();
  await details.scrollIntoViewIfNeeded();
  if (!(await details.evaluate((node) => (node as HTMLDetailsElement).open))) {
    await details.locator('summary').click();
  }
  const repeat = page.locator(`[id="schedule-repeat-${cssAttr(routeId)}"]`);
  await expect(repeat).toBeVisible({ timeout: 10_000 });
  if (clip) await clip.caption(repeat, 'Start it on the days you choose');
  await repeat.selectOption({ label: 'Selected weekdays' });
  const zone = page.locator(`[id="playlist-schedule-zone-${cssAttr(routeId)}"]`);
  const preferredZone = 'Europe/Bratislava';
  const timeZone = await zone.evaluate((select, preferred) => {
    const options = Array.from((select as HTMLSelectElement).options);
    const found =
      options.find((option) => option.value === preferred || option.text.trim() === preferred) ??
      options.find((option) => option.value.includes('/')) ??
      options.find((option) => option.value.trim());
    return found?.value ?? '';
  }, preferredZone);
  if (!timeZone) throw new Error('Playlist schedule did not offer a time zone');
  await zone.selectOption(timeZone);
  const when = futureSchedule(timeZone);
  const date = page.locator(`[id="playlist-schedule-date-${cssAttr(routeId)}"]`);
  if (await date.isVisible().catch(() => false)) await date.fill(when.date);
  await page.locator(`[id="playlist-schedule-time-${cssAttr(routeId)}"]`).fill(when.time);
  const weekdays = page.getByRole('group', { name: 'Weekdays' });
  if (await weekdays.isVisible().catch(() => false)) {
    const monday = weekdays.getByRole('checkbox').first();
    if (!(await monday.isChecked())) await monday.check();
  }
  const save = details.getByRole('button', { name: /^(Schedule|Save changes)$/ });
  if (clip) await smoothClick(page, save);
  else await save.click();
  await expect(page.getByText(/unable to update the schedule/i)).toHaveCount(0);
}

function cssAttr(value: string): string {
  return value.replace(/\\/g, '\\\\').replace(/"/g, '\\"');
}
