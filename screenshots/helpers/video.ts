import { mkdirSync, renameSync, rmSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import { dirname } from 'node:path';

import { type Browser, type Page } from '@playwright/test';

type BrowserContext = Awaited<ReturnType<Browser['newContext']>>;

const DEFAULT_TRIM_SECONDS = Number(
  process.env.FLUXOMNI_VIDEO_TRIM_START_SECONDS ?? '5.5',
);

/** Call it when the recorded page opens. The result gives the current second of the recording. */
export function startRecordingClock() {
  const startedAt = Date.now();
  return () => (Date.now() - startedAt) / 1000;
}

export async function saveRecordedVideo(
  page: Page,
  context: BrowserContext,
  outputPath: string,
  options: { trimStartSeconds?: number; cut?: { from: number; to: number } } = {},
) {
  mkdirSync(dirname(outputPath), { recursive: true });
  const video = page.video();
  await context.close();
  if (!video) return;

  const rawPath = `${outputPath}.raw.webm`;
  rmSync(rawPath, { force: true });
  await video.saveAs(rawPath);

  const trimStartSeconds = options.trimStartSeconds ?? DEFAULT_TRIM_SECONDS;
  if (trimStartSeconds <= 0 && !options.cut) {
    renameSync(rawPath, outputPath);
    return;
  }

  trimVideo(rawPath, outputPath, trimStartSeconds, options.cut);
  rmSync(rawPath, { force: true });
}

/** Removes the start of the recording and, when given, one waiting part inside it. */
function trimVideo(
  inputPath: string,
  outputPath: string,
  startSeconds: number,
  cut?: { from: number; to: number },
) {
  const keep = `gte(t,${startSeconds})` + (cut ? `*not(between(t,${cut.from},${cut.to}))` : '');
  const result = spawnSync(
    'ffmpeg',
    [
      '-y',
      '-hide_banner',
      '-loglevel',
      'error',
      '-i',
      inputPath,
      '-vf',
      `select='${keep}',setpts=N/FRAME_RATE/TB`,
      '-c:v',
      'libvpx',
      '-crf',
      '10',
      '-b:v',
      '1M',
      '-deadline',
      'good',
      '-cpu-used',
      '4',
      '-c:a',
      'libopus',
      outputPath,
    ],
    { encoding: 'utf8' },
  );

  if (result.status !== 0) {
    throw new Error(
      `ffmpeg could not trim the video: ${result.stderr || result.stdout}`,
    );
  }
}
