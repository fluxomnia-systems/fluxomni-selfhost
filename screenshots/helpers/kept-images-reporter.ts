import type { Reporter, TestCase, TestResult } from '@playwright/test/reporter';

import { captureUnavailableReason } from './instance';

const IMAGE_TITLE = /^([\w-]+\.(?:jpg|png|webm)) — /;

/**
 * Lists the images that this run did not replace. A skipped or failed capture
 * leaves the old file in the docs, so without this list an image of an old
 * version can stay there for months.
 */
export default class KeptImagesReporter implements Reporter {
  private readonly kept: string[] = [];

  onTestEnd(test: TestCase, result: TestResult) {
    const image = IMAGE_TITLE.exec(test.title)?.[1];
    if (!image || result.status === 'passed') return;
    const reason =
      test.annotations.find((annotation) => annotation.type === 'skip')?.description ??
      result.error?.message?.split('\n')[0] ??
      result.status;
    this.kept.push(`  ${image}: ${reason}`);
  }

  onEnd() {
    if (this.kept.length === 0 || captureUnavailableReason()) return;
    console.log(`\nNot captured. The docs keep the old file, if there is one:\n${this.kept.join('\n')}`);
  }
}
