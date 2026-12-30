// Makes a docs video from a scene list: section cards, screen clips, captions and music.
//
//   npm run video -- overview-26.4.2            writes the video and its poster into the docs
//   npm run video -- overview-26.4.2 --preview  writes a 720p MP4 into video/preview/
//
// It needs FFmpeg and uv. It does not need a running Fluxomni.
import { spawn } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { basename, dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

import { chromium } from '@playwright/test';

const VIDEO_DIR = dirname(fileURLToPath(import.meta.url));
const REPO_DIR = resolve(VIDEO_DIR, '../..');
const FPS = 30;
const FADE_SECONDS = 0.2;
const PARALLEL = 3;
// The clips and cards come from JPEG frames, which use full-range BT.601 colors.
// Hardware decoders can fail on that in a WebM. BT.709 with the limited range is the normal format for HD video.
const HD_COLORS = ['-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv'];

const args = process.argv.slice(2);
const preview = args.includes('--preview');
const names = args.filter((arg) => !arg.startsWith('--'));
if (names.length === 0) {
  console.error('Usage: npm run video -- <scene list name> [--preview]');
  process.exit(1);
}
for (const name of names) await buildVideo(name);

async function buildVideo(name) {
  const plan = readPlan(name);
  const work = mkdtempSync(join(tmpdir(), 'docs-video-'));
  const browser = await chromium.launch();
  try {
    const scenes = plan.scenes.map(resolveScene);
    const cards = scenes.filter((scene) => scene.card);
    const captions = scenes.flatMap((scene) => scene.captions ?? []);
    captions.forEach((caption, index) => {
      caption.file = join(work, `caption-${index}.png`);
    });
    await Promise.all([
      renderCards(browser, cards, work),
      drawCaptions(browser, captions),
    ]);

    const files = [];
    await inParallel(scenes, async (scene, index) => {
      files[index] = join(work, `scene-${index}.mp4`);
      await encodeScene(scene, files[index]);
    });

    // The music has a soft tone before each card, but not before the first one.
    const cardStarts = [];
    let total = 0;
    for (const [index, scene] of scenes.entries()) {
      if (scene.card && index > 0) cardStarts.push(total.toFixed(3));
      total += await duration(files[index]);
    }

    const list = join(work, 'scenes.txt');
    writeFileSync(list, files.map((file) => `file '${file}'\n`).join(''));
    const silent = join(work, 'silent.mp4');
    await ffmpeg(['-f', 'concat', '-safe', '0', '-i', list, '-c', 'copy', silent]);
    const music = join(work, 'music.wav');
    await run('uv', ['run', '-q', join(VIDEO_DIR, 'music.py'), music, String(total), ...(cardStarts.length ? [cardStarts.join(',')] : [])]);

    const output = preview
      ? join(VIDEO_DIR, 'preview', `${name}.mp4`)
      : join(REPO_DIR, plan.output);
    mkdirSync(dirname(output), { recursive: true });
    await ffmpeg([
      '-i', silent, '-i', music, '-map', '0:v', '-map', '1:a',
      '-af', 'loudnorm=I=-22:TP=-3:LRA=7,aresample=48000',
      ...(preview
        ? ['-c:v', 'libx264', '-crf', '20', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart']
        : ['-c:v', 'libvpx-vp9', '-crf', '30', '-b:v', '0', '-row-mt', '1', '-tile-columns', '2', '-threads', '6',
           '-deadline', 'good', '-cpu-used', '4', '-g', '150', '-pix_fmt', 'yuv420p', '-c:a', 'libopus', '-b:a', '96k']),
      ...HD_COLORS, '-shortest', output,
    ]);
    if (!preview) {
      const poster = join(REPO_DIR, plan.poster);
      await ffmpeg(['-ss', String(plan.posterAt ?? 1.2), '-i', silent, '-frames:v', '1', '-vf', 'scale=in_color_matrix=bt709:out_range=pc:out_color_matrix=bt601', '-q:v', '3', poster]);
    }
    console.log(`${output}: ${total.toFixed(1)} s`);
  } finally {
    await browser.close();
    rmSync(work, { recursive: true, force: true });
  }
}

function readPlan(name) {
  const file = join(VIDEO_DIR, 'scenes', `${basename(name, '.json')}.json`);
  if (!existsSync(file)) throw new Error(`There is no scene list ${file}`);
  return JSON.parse(readFileSync(file, 'utf8'));
}

/** Fills in the clip times and captions. Captions from the recording are used when the list has none. */
function resolveScene(scene) {
  if (scene.card) return { ...scene, seconds: scene.seconds ?? 1.1 };
  const file = join(VIDEO_DIR, 'clips', `${scene.clip}.mp4`);
  if (!existsSync(file)) throw new Error(`There is no clip ${file}. Record it first.`);
  const notesFile = file.replace(/\.mp4$/, '.json');
  const notes = existsSync(notesFile) ? JSON.parse(readFileSync(notesFile, 'utf8')) : {};
  const from = scene.from ?? 0;
  const to = scene.to ?? notes.seconds;
  if (!to) throw new Error(`Scene ${scene.clip} needs "to": the clip has no notes with its length`);
  const captions = (scene.captions ?? notes.captions ?? [])
    .map((caption) => ({ ...caption, from: Math.max(caption.from, from) - from, to: Math.min(caption.to, to) - from }))
    .filter((caption) => caption.to - caption.from > 2 * FADE_SECONDS);
  return { file, from, seconds: to - from, captions };
}

async function renderCards(browser, cards, work) {
  // Two pages draw the cards at the same time.
  await Promise.all([0, 1].map(async (worker) => {
    const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
    await page.goto(pathToFileURL(join(VIDEO_DIR, 'cards.html')).href);
    await page.evaluate(() => Promise.all([document.fonts.load('500 42px Card'), document.fonts.load('700 104px Card')]));
    for (const [index, scene] of cards.entries()) {
      if (index % 2 !== worker) continue;
      scene.file = join(work, `card-${index}.mp4`);
      const encoder = spawn('ffmpeg', [
        '-v', 'error', '-y', '-f', 'image2pipe', '-r', String(FPS), '-i', '-',
        '-c:v', 'libx264', '-crf', '16', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', scene.file,
      ], { stdio: ['pipe', 'inherit', 'inherit'] });
      const done = finished(encoder, 'ffmpeg');
      for (let frame = 0; frame < Math.round(scene.seconds * FPS); frame += 1) {
        await page.evaluate(([card, time, seconds]) => window.drawCard(card, time, seconds), [scene.card, frame / FPS, scene.seconds]);
        encoder.stdin.write(await page.screenshot({ type: 'jpeg', quality: 95 }));
      }
      encoder.stdin.end();
      await done;
    }
    await page.close();
  }));
}

/** Draws each caption as a transparent 1920x1080 picture. */
async function drawCaptions(browser, captions) {
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
  await page.goto(pathToFileURL(join(VIDEO_DIR, 'cards.html')).href);
  await page.evaluate(() => {
    document.body.innerHTML = '<div id="caption"></div>';
    document.body.style.background = 'none';
    return document.fonts.load('600 44px Card');
  });
  for (const caption of captions) {
    await page.evaluate(({ text, top, minWidth }) => {
      const node = document.getElementById('caption');
      node.textContent = text;
      node.style.cssText =
        'position:absolute;left:50%;transform:translateX(-50%);white-space:nowrap;text-align:center;' +
        'background:#12081b;border:2px solid #65e6b1;border-radius:18px;font-size:44px;font-weight:600;' +
        `min-width:${minWidth ?? 0}px;` +
        // A caption with "top" covers a part of the page on purpose, so it is less high.
        (top === undefined ? 'bottom:34px;padding:16px 36px;' : `top:${top}px;padding:13px 36px;`);
      if (node.offsetWidth > 1860) throw new Error(`This caption is too long: ${text}`);
    }, caption);
    await page.screenshot({ path: caption.file, omitBackground: true });
  }
  await page.close();
}

async function encodeScene(scene, output) {
  const size = preview ? '1280:720' : '1920:1080';
  const finish =
    `scale=${size}:flags=lanczos:in_range=pc:in_color_matrix=bt601:out_range=tv:out_color_matrix=bt709,` +
    `fps=${FPS},format=yuv420p,setsar=1`;
  const inputs = scene.card
    ? ['-i', scene.file]
    : ['-ss', String(scene.from), '-t', String(scene.seconds), '-i', scene.file];
  let filter = '[0:v]setpts=PTS-STARTPTS[v0];';
  const captions = scene.captions ?? [];
  captions.forEach((caption, index) => {
    inputs.push('-loop', '1', '-framerate', String(FPS), '-t', String(scene.seconds), '-i', caption.file);
    const from = caption.from.toFixed(3);
    const to = caption.to.toFixed(3);
    const fadeOut = (caption.to - FADE_SECONDS).toFixed(3);
    filter +=
      `[${index + 1}:v]format=rgba,fade=in:st=${from}:d=${FADE_SECONDS}:alpha=1,` +
      `fade=out:st=${fadeOut}:d=${FADE_SECONDS}:alpha=1[c${index}];` +
      `[v${index}][c${index}]overlay=enable='between(t,${from},${to})'[v${index + 1}];`;
  });
  filter += `[v${captions.length}]${finish}[out]`;
  await ffmpeg([
    ...inputs, '-filter_complex', filter, '-map', '[out]', '-t', String(scene.seconds), '-an',
    '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '16', ...HD_COLORS, '-r', String(FPS), '-video_track_timescale', '15360', output,
  ]);
}

async function inParallel(items, work) {
  const queue = [...items.entries()];
  await Promise.all(Array.from({ length: PARALLEL }, async () => {
    for (let next = queue.shift(); next; next = queue.shift()) await work(next[1], next[0]);
  }));
}

async function duration(file) {
  return Number(await run('ffprobe', ['-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', file]));
}

function ffmpeg(options) {
  return run('ffmpeg', ['-v', 'error', '-y', ...options]);
}

function run(command, options) {
  const child = spawn(command, options, { stdio: ['ignore', 'pipe', 'inherit'] });
  let output = '';
  child.stdout.on('data', (chunk) => { output += chunk; });
  return finished(child, command).then(() => output);
}

function finished(child, command) {
  return new Promise((done, fail) => {
    child.once('error', (error) => fail(new Error(`${command} did not start: ${error.message}`)));
    child.once('close', (code) => (code === 0 ? done() : fail(new Error(`${command} ended with code ${code}`))));
  });
}
