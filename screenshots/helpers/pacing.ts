import { expect, type Locator, type Page } from '@playwright/test';

type CalloutSide = 'left' | 'right' | 'top' | 'bottom';

export async function clearCallouts(page: Page) {
  await page.evaluate(() => {
    document.querySelectorAll('.docs-callout-layer').forEach((node) => {
      node.remove();
    });
  });
}

/**
 * Marks one element for a guide picture or video: a thin frame around the
 * element and a small label beside it.
 *
 * The label and the arrow stay outside the element, so they never cover what
 * the element shows. The arrow ends at the frame. When the preferred side has
 * no room, the label moves to another side. When the label sits close to the
 * frame, no arrow is drawn.
 */
export async function addCallout(
  page: Page,
  target: Locator,
  label: string,
  side: CalloutSide = 'left',
) {
  await clearCallouts(page);
  const box = await target.first().boundingBox();
  if (!box) return;

  await page.evaluate(
    ({ box, label, side }) => {
      const viewportWidth = window.innerWidth;
      const viewportHeight = window.innerHeight;
      const framePad = 4;
      let gap = 34;
      const margin = 12;
      const frame = {
        left: box.x - framePad,
        top: box.y - framePad,
        right: box.x + box.width + framePad,
        bottom: box.y + box.height + framePad,
      };

      const layer = document.createElement('div');
      layer.className = 'docs-callout-layer';
      layer.style.cssText =
        'position:fixed;inset:0;z-index:2147483647;pointer-events:none;' +
        'font-family:Inter,ui-sans-serif,system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;';

      const bubble = document.createElement('div');
      bubble.textContent = label;
      bubble.style.cssText =
        'position:absolute;left:0;top:0;max-width:220px;box-sizing:border-box;padding:7px 12px;' +
        'border-radius:10px;color:#fff;background:#b91c1c;' +
        'box-shadow:0 8px 22px rgba(15,23,42,0.22);font-size:14px;font-weight:700;line-height:1.2;';
      layer.appendChild(bubble);
      // A modal dialog is drawn above the page. Put the layer inside it, so the label stays visible.
      const dialogs = document.querySelectorAll('dialog[open]');
      (dialogs[dialogs.length - 1] ?? document.body).appendChild(layer);
      const bubbleWidth = bubble.offsetWidth;
      const bubbleHeight = bubble.offsetHeight;

      const centerX = (frame.left + frame.right) / 2;
      const centerY = (frame.top + frame.bottom) / 2;
      const clampX = (x: number) =>
        Math.max(margin, Math.min(viewportWidth - bubbleWidth - margin, x));
      const clampY = (y: number) =>
        Math.max(margin, Math.min(viewportHeight - bubbleHeight - margin, y));

      type Side = 'left' | 'right' | 'top' | 'bottom';
      const place = (where: Side) => {
        if (where === 'left') {
          return { x: frame.left - gap - bubbleWidth, y: clampY(centerY - bubbleHeight / 2) };
        }
        if (where === 'right') {
          return { x: frame.right + gap, y: clampY(centerY - bubbleHeight / 2) };
        }
        if (where === 'top') {
          return { x: clampX(centerX - bubbleWidth / 2), y: frame.top - gap - bubbleHeight };
        }
        return { x: clampX(centerX - bubbleWidth / 2), y: frame.bottom + gap };
      };
      const fits = (spot: { x: number; y: number }) =>
        spot.x >= margin &&
        spot.y >= margin &&
        spot.x + bubbleWidth <= viewportWidth - margin &&
        spot.y + bubbleHeight <= viewportHeight - margin;

      const opposite: Record<Side, Side> = {
        left: 'right',
        right: 'left',
        top: 'bottom',
        bottom: 'top',
      };
      const order: Side[] = [...new Set<Side>([side, opposite[side], 'top', 'bottom', 'left', 'right'])];

      // Counts the sample points of the label that lie on text, pictures or controls.
      // The layer does not take pointer events, so `elementFromPoint` sees the page under it.
      const busyAt = (x: number, y: number) => {
        const element = document.elementFromPoint(x, y);
        if (!element) return false;
        if (element.closest('button,a,input,select,textarea,img,video,canvas,svg,[role="button"]')) {
          return true;
        }
        for (const node of Array.from(element.childNodes)) {
          if (node.nodeType !== Node.TEXT_NODE || !node.textContent?.trim()) continue;
          const range = document.createRange();
          range.selectNodeContents(node);
          for (const rect of Array.from(range.getClientRects())) {
            if (x >= rect.left && x <= rect.right && y >= rect.top && y <= rect.bottom) return true;
          }
        }
        return false;
      };
      const covered = (spot: { x: number; y: number }) => {
        let count = 0;
        for (let column = 0; column <= 6; column += 1) {
          for (let row = 0; row <= 3; row += 1) {
            if (busyAt(spot.x + (bubbleWidth * column) / 6, spot.y + (bubbleHeight * row) / 3)) count += 1;
          }
        }
        return count;
      };

      // Take the first place that covers nothing. If every place covers something, take the one that covers least.
      let chosen: Side | undefined;
      let chosenSpot: { x: number; y: number } | undefined;
      let chosenCovered = Infinity;
      for (const tryGap of [18, 34, 64]) {
        gap = tryGap;
        for (const where of order) {
          const candidate = place(where);
          if (!fits(candidate)) continue;
          const count = covered(candidate);
          if (count < chosenCovered) {
            chosen = where;
            chosenSpot = candidate;
            chosenCovered = count;
          }
        }
        if (chosenCovered === 0) break;
      }

      let arrow = '';
      let spot: { x: number; y: number };
      if (chosen && chosenSpot) {
        spot = chosenSpot;
        // The arrow goes from the label edge to the frame edge and stops there.
        const midX = Math.max(frame.left + 8, Math.min(frame.right - 8, spot.x + bubbleWidth / 2));
        const midY = Math.max(frame.top + 8, Math.min(frame.bottom - 8, spot.y + bubbleHeight / 2));
        const line =
          chosen === 'left'
            ? [spot.x + bubbleWidth, midY, frame.left - 3, midY]
            : chosen === 'right'
              ? [spot.x, midY, frame.right + 3, midY]
              : chosen === 'top'
                ? [midX, spot.y + bubbleHeight, midX, frame.top - 3]
                : [midX, spot.y, midX, frame.bottom + 3];
        arrow = `<line x1="${line[0]}" y1="${line[1]}" x2="${line[2]}" y2="${line[3]}" stroke="#dc2626" stroke-width="2.5" marker-end="url(#docs-callout-arrow)" />`;
      } else {
        // The element fills the page. Put the label on its top edge, without an arrow.
        spot = { x: clampX(centerX - bubbleWidth / 2), y: clampY(frame.top - bubbleHeight / 2) };
      }

      bubble.style.left = `${spot.x}px`;
      bubble.style.top = `${spot.y}px`;

      const svg = document.createElement('div');
      svg.innerHTML = `
        <svg width="100%" height="100%" style="position:absolute;inset:0;overflow:visible">
          <defs>
            <marker id="docs-callout-arrow" markerWidth="9" markerHeight="9" refX="8" refY="4.5" orient="auto" markerUnits="userSpaceOnUse">
              <path d="M 0 0 L 9 4.5 L 0 9 z" fill="#dc2626"></path>
            </marker>
          </defs>
          ${arrow}
          <rect x="${frame.left}" y="${frame.top}" width="${frame.right - frame.left}" height="${frame.bottom - frame.top}" rx="8" fill="none" stroke="#dc2626" stroke-width="2.5" />
        </svg>`;
      layer.insertBefore(svg.firstElementChild as Element, bubble);
    },
    { box, label, side },
  );
}

export async function holdCallout(
  page: Page,
  target: Locator,
  label: string,
  side: CalloutSide = 'left',
  duration = 1000,
) {
  for (let attempt = 0; attempt < 3; attempt += 1) {
    try {
      await expect(target.first()).toBeVisible({ timeout: 10_000 });
      await target.first().scrollIntoViewIfNeeded({ timeout: 10_000 });
      await addCallout(page, target, label, side);
      break;
    } catch (error) {
      if (attempt === 2) throw error;
      await page.waitForTimeout(400);
    }
  }
  await page.waitForTimeout(duration);
  await clearCallouts(page);
}

const pointerAt = new WeakMap<Page, { x: number; y: number }>();

/** Moves the pointer to the target at a speed that a viewer can follow. */
export async function glideTo(page: Page, target: Locator, durationMs = 650) {
  await target.first().scrollIntoViewIfNeeded({ timeout: 10_000 });
  const box = await target.first().boundingBox();
  if (!box) return;
  const from = pointerAt.get(page) ?? { x: 640, y: 500 };
  const to = { x: box.x + box.width / 2, y: box.y + box.height / 2 };
  const startedAt = Date.now();
  for (let part = 0; part < 1; ) {
    part = Math.min(1, (Date.now() - startedAt) / durationMs);
    const eased = part < 0.5 ? 4 * part ** 3 : 1 - (-2 * part + 2) ** 3 / 2;
    await page.mouse.move(from.x + (to.x - from.x) * eased, from.y + (to.y - from.y) * eased);
    await page.waitForTimeout(12);
  }
  pointerAt.set(page, to);
}

export async function smoothClick(page: Page, target: Locator) {
  await expect(target.first()).toBeVisible({ timeout: 10_000 });
  await glideTo(page, target);
  await page.waitForTimeout(250);
  await target.first().click();
  await page.waitForTimeout(650);
}

export async function smoothFill(page: Page, target: Locator, value: string) {
  await expect(target.first()).toBeVisible({ timeout: 10_000 });
  await glideTo(page, target);
  await page.waitForTimeout(200);
  await target.first().click();
  await page.keyboard.press(process.platform === 'darwin' ? 'Meta+A' : 'Control+A');
  await page.keyboard.type(value, { delay: 30 });
  await page.waitForTimeout(250);
}
