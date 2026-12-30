import { spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

import { chromium, expect, type CDPSession, type Locator, type Page } from '@playwright/test';

import { glideTo } from './pacing';

const __dirname = dirname(fileURLToPath(import.meta.url));

export const CLIPS_DIR = resolve(__dirname, '../video/clips');

const PAGE_WIDTH = 1280;
const PAGE_HEIGHT = 720;
const SCALE = 1.5;

type Caption = { text: string; from: number; to: number };

/**
 * Opens the app for a video clip. The page is 1280x720 and Chrome draws it at
 * 1.5 scale, so the frames are real 1920x1080 pictures.
 *
 * Playwright's own `recordVideo` and `deviceScaleFactor` give 1280x720 frames,
 * so this starts a separate browser.
 */
export async function openClipPage() {
  const browser = await chromium.launch({
    channel: process.env.FLUXOMNI_CAPTURE_BROWSER ?? 'chrome',
    args: [
      '--autoplay-policy=no-user-gesture-required',
      `--force-device-scale-factor=${SCALE}`,
      `--window-size=${PAGE_WIDTH},${PAGE_HEIGHT + 87}`,
    ],
  });
  try {
    const context = await browser.newContext({
      baseURL: process.env.FLUXOMNI_URL ?? 'http://localhost',
      storageState: resolve(__dirname, '../auth-state.json'),
      viewport: null,
      colorScheme: 'dark',
    });
    context.setDefaultTimeout(15_000);
    await context.addInitScript(drawPointer);
    const page = await context.newPage();
    await fitWindow(page);
    return { page, close: () => browser.close() };
  } catch (error) {
    await browser.close();
    throw error;
  }
}

/** The height of the browser bar is not the same in every Chrome version. */
async function fitWindow(page: Page) {
  const session = await page.context().newCDPSession(page);
  const size = () =>
    page.evaluate(() => ({ width: innerWidth, height: innerHeight, scale: devicePixelRatio }));
  const now = await size();
  const { windowId, bounds } = await session.send('Browser.getWindowForTarget');
  await session.send('Browser.setWindowBounds', {
    windowId,
    bounds: {
      width: (bounds.width ?? PAGE_WIDTH) + PAGE_WIDTH - now.width,
      height: (bounds.height ?? PAGE_HEIGHT) + PAGE_HEIGHT - now.height,
    },
  });
  await expect.poll(size).toEqual({ width: PAGE_WIDTH, height: PAGE_HEIGHT, scale: SCALE });
  await session.detach();
}

/**
 * Records one clip. Nothing is drawn over the page except the mouse pointer.
 * Captions are saved beside the clip, and `npm run video` adds them later.
 */
export class ClipRecorder {
  private readonly dir = mkdtempSync(join(tmpdir(), 'docs-clip-'));
  private readonly frames: Array<{ file: string; seconds: number }> = [];
  private readonly captions: Caption[] = [];
  private recording = false;
  /** Seconds of finished parts, without the skipped waits. */
  private doneSeconds = 0;
  private partStart = 0;

  private constructor(
    private readonly page: Page,
    private readonly session: CDPSession,
    private readonly name: string,
  ) {
    session.on('Page.screencastFrame', (frame) => {
      session.send('Page.screencastFrameAck', { sessionId: frame.sessionId }).catch(() => {});
      if (!this.recording) return;
      const file = join(this.dir, `${String(this.frames.length).padStart(5, '0')}.jpg`);
      writeFileSync(file, Buffer.from(frame.data, 'base64'));
      this.frames.push({ file, seconds: this.seconds() });
    });
  }

  static async start(page: Page, name: string) {
    const recorder = new ClipRecorder(page, await page.context().newCDPSession(page), name);
    await recorder.resume();
    return recorder;
  }

  /** Moves the pointer to the target and shows a caption for some time. */
  async caption(target: Locator, text: string, durationMs = 2200) {
    await expect(target.first()).toBeVisible();
    const from = this.seconds();
    await glideTo(this.page, target);
    const left = durationMs - (this.seconds() - from) * 1000;
    if (left > 0) await this.page.waitForTimeout(left);
    this.captions.push({ text, from: round(from), to: round(this.seconds()) });
  }

  /** Runs a long wait that the clip does not show. */
  async skip<T>(work: () => Promise<T>): Promise<T> {
    await this.pause();
    const result = await work();
    await this.resume();
    return result;
  }

  /** Writes the clip and its notes. Call it only when every step passed. */
  async save() {
    await this.pause();
    if (this.frames.length === 0) throw new Error(`No frames were recorded for ${this.name}`);
    mkdirSync(CLIPS_DIR, { recursive: true });
    const list = this.frames
      .map(({ file, seconds }, index) => {
        const next = this.frames[index + 1]?.seconds ?? this.doneSeconds;
        return `file '${file}'\nduration ${Math.max(0.001, next - seconds).toFixed(4)}\n`;
      })
      .join('');
    const listFile = join(this.dir, 'frames.txt');
    // FFmpeg ignores the last duration unless the last file is named again.
    writeFileSync(listFile, `${list}file '${this.frames[this.frames.length - 1].file}'\n`);
    const result = spawnSync(
      'ffmpeg',
      [
        '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', listFile,
        '-vf', 'fps=30,scale=1920:1080:flags=lanczos', '-t', this.doneSeconds.toFixed(3),
        '-c:v', 'libx264', '-preset', 'medium', '-crf', '17', '-pix_fmt', 'yuv420p',
        join(CLIPS_DIR, `${this.name}.mp4`),
      ],
      { encoding: 'utf8' },
    );
    if (result.status !== 0) {
      throw new Error(`ffmpeg could not write the clip: ${result.stderr || result.error?.message}`);
    }
    writeFileSync(
      join(CLIPS_DIR, `${this.name}.json`),
      `${JSON.stringify({ seconds: round(this.doneSeconds), captions: this.captions }, null, 2)}\n`,
    );
  }

  /** Removes the single frames. */
  dispose() {
    this.recording = false;
    rmSync(this.dir, { recursive: true, force: true });
  }

  private seconds() {
    return this.doneSeconds + (this.recording ? (Date.now() - this.partStart) / 1000 : 0);
  }

  private async resume() {
    this.partStart = Date.now();
    this.recording = true;
    // Chrome sends the current picture at once, also when nothing moves.
    await this.session.send('Page.startScreencast', {
      format: 'jpeg',
      quality: 92,
      maxWidth: PAGE_WIDTH * SCALE,
      maxHeight: PAGE_HEIGHT * SCALE,
      everyNthFrame: 1,
    });
  }

  private async pause() {
    if (!this.recording) return;
    this.doneSeconds = this.seconds();
    this.recording = false;
    await this.session.send('Page.stopScreencast');
  }
}

function round(value: number) {
  return Math.round(value * 100) / 100;
}

/** Headless Chrome records no mouse pointer, so the page draws one. */
function drawPointer() {
  const add = () => {
    if (document.getElementById('docs-pointer')) return;
    const pointer = document.createElement('div');
    pointer.id = 'docs-pointer';
    // A popover stays above open dialogs.
    pointer.setAttribute('popover', 'manual');
    pointer.style.cssText =
      'position:fixed;inset:auto;left:0;top:0;margin:0;padding:0;border:0;background:none;overflow:visible;' +
      'pointer-events:none;width:26px;height:26px;transform:translate(640px,500px);z-index:2147483647';
    pointer.innerHTML =
      '<svg width="26" height="26" viewBox="0 0 24 24"><path d="M4 2l15 11.5-6.6.9 3.8 7-2.9 1.5-3.7-7L4.6 20z" ' +
      'fill="#fff" stroke="#1b1023" stroke-width="1.4"/></svg>';
    document.documentElement.append(pointer);
    const raise = () => {
      if (pointer.matches(':popover-open')) pointer.hidePopover();
      pointer.showPopover();
    };
    raise();
    addEventListener(
      'mousemove',
      (event) => {
        pointer.style.transform = `translate(${event.clientX - 4}px,${event.clientY - 2}px)`;
      },
      true,
    );
    addEventListener(
      'mousedown',
      () => pointer.animate([{ scale: 1 }, { scale: 0.8 }, { scale: 1 }], 220),
      true,
    );
    new MutationObserver((changes) => {
      const dialogChanged = changes.some(
        (change) =>
          (change.target as Element).tagName === 'DIALOG' ||
          Array.from(change.addedNodes).some(
            (node) => node instanceof Element && (node.tagName === 'DIALOG' || node.querySelector('dialog')),
          ),
      );
      if (dialogChanged) setTimeout(raise, 0);
    }).observe(document.documentElement, {
      subtree: true,
      childList: true,
      attributes: true,
      attributeFilter: ['open'],
    });
  };
  if (document.readyState === 'loading') addEventListener('DOMContentLoaded', add);
  else add();
}
