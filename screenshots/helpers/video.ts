import { mkdirSync, renameSync, rmSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import { dirname } from 'node:path';

import { type Browser, type Page } from '@playwright/test';

type BrowserContext = Awaited<ReturnType<Browser['newContext']>>;

const TRIM_SECONDS = Number(
  process.env.FLUXOMNI_VIDEO_TRIM_START_SECONDS ?? '5.5',
);

export async function saveRecordedVideo(
  page: Page,
  context: BrowserContext,
  outputPath: string,
) {
  mkdirSync(dirname(outputPath), { recursive: true });
  const video = page.video();
  await context.close();
  if (!video) return;

  const rawPath = `${outputPath}.raw.webm`;
  rmSync(rawPath, { force: true });
  await video.saveAs(rawPath);

  if (TRIM_SECONDS <= 0) {
    renameSync(rawPath, outputPath);
    return;
  }

  trimVideo(rawPath, outputPath, TRIM_SECONDS);
  rmSync(rawPath, { force: true });
}

/** Removes the start of the recording, where the page still loads. */
function trimVideo(inputPath: string, outputPath: string, startSeconds: number) {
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
      `select='gte(t,${startSeconds})',setpts=N/FRAME_RATE/TB`,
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
