import type { Reporter, TestCase, TestResult } from '@playwright/test/reporter';

import { captureUnavailableReason } from './instance';

/** A test title starts with the files it writes: "a.jpg, b.jpg — what they show". */
const FILE_NAME = /[\w-]+\.(?:jpg|png|webm|mp4)/g;

/**
 * Lists the images that this run did not replace. A skipped or failed capture
 * leaves the old file in the docs, so without this list an image of an old
 * version can stay there for months.
 */
export default class KeptImagesReporter implements Reporter {
  private readonly kept: string[] = [];

  onTestEnd(test: TestCase, result: TestResult) {
    if (result.status === 'passed') return;
    const files = test.title.split(' — ')[0].match(FILE_NAME) ?? [];
    const reason =
      test.annotations.find((annotation) => annotation.type === 'skip')?.description ??
      result.error?.message?.split('\n')[0] ??
      (result.status === 'skipped' ? 'skipped after an earlier error' : result.status);
    for (const file of files) this.kept.push(`  ${file}: ${reason}`);
  }

  onEnd() {
    if (this.kept.length === 0 || captureUnavailableReason()) return;
    console.log(`\nNot captured. The docs keep the old file, if there is one:\n${this.kept.join('\n')}`);
  }
}
