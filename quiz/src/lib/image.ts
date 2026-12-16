import type { MimeType, Rect } from '../types';

export const MAX_SIDE = 1568;
const THUMB_SIDE = 320;

export interface ProcessedImage {
  base64: string;
  mimeType: MimeType;
  /** Small JPEG data URL for the history list. */
  thumbnail: string;
}

function arrayBufferToBase64(buf: ArrayBuffer): string {
  const bytes = new Uint8Array(buf);
  let binary = '';
  const chunk = 0x8000;
  for (let i = 0; i < bytes.length; i += chunk) {
    binary += String.fromCharCode(...bytes.subarray(i, i + chunk));
  }
  return btoa(binary);
}

async function blobToBase64(blob: Blob): Promise<string> {
  return arrayBufferToBase64(await blob.arrayBuffer());
}

function fit(w: number, h: number, max: number): { w: number; h: number } {
  const scale = Math.min(1, max / Math.max(w, h));
  return { w: Math.max(1, Math.round(w * scale)), h: Math.max(1, Math.round(h * scale)) };
}

/**
 * Crop the screenshot to the selected region and compress it.
 * Runs in the service worker (OffscreenCanvas, no DOM).
 *
 * @param screenshotDataUrl  result of chrome.tabs.captureVisibleTab
 * @param deviceRect         region in device pixels (CSS px × devicePixelRatio)
 * @param viewportDeviceWidth viewport width in device pixels, used to correct for
 *                           any mismatch between the capture size and the page (e.g. zoom)
 */
export async function cropAndCompress(
  screenshotDataUrl: string,
  deviceRect: Rect,
  viewportDeviceWidth: number,
): Promise<ProcessedImage> {
  const blob = await (await fetch(screenshotDataUrl)).blob();
  const bitmap = await createImageBitmap(blob);
  try {
    const k = viewportDeviceWidth > 0 ? bitmap.width / viewportDeviceWidth : 1;
    const sx = Math.max(0, Math.round(deviceRect.x * k));
    const sy = Math.max(0, Math.round(deviceRect.y * k));
    const sw = Math.max(1, Math.min(bitmap.width - sx, Math.round(deviceRect.width * k)));
    const sh = Math.max(1, Math.min(bitmap.height - sy, Math.round(deviceRect.height * k)));

    const { w, h } = fit(sw, sh, MAX_SIDE);
    const canvas = new OffscreenCanvas(w, h);
    const ctx = canvas.getContext('2d');
    if (!ctx) throw new Error('OffscreenCanvas 2D context unavailable');
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(0, 0, w, h);
    ctx.imageSmoothingQuality = 'high';
    ctx.drawImage(bitmap, sx, sy, sw, sh, 0, 0, w, h);
    const out = await canvas.convertToBlob({ type: 'image/jpeg', quality: 0.88 });

    const t = fit(w, h, THUMB_SIDE);
    const thumbCanvas = new OffscreenCanvas(t.w, t.h);
    const tctx = thumbCanvas.getContext('2d');
    let thumbnail = '';
    if (tctx) {
      tctx.drawImage(canvas, 0, 0, t.w, t.h);
      const tb = await thumbCanvas.convertToBlob({ type: 'image/jpeg', quality: 0.6 });
      thumbnail = `data:image/jpeg;base64,${await blobToBase64(tb)}`;
    }

    return { base64: await blobToBase64(out), mimeType: 'image/jpeg', thumbnail };
  } finally {
    bitmap.close();
  }
}
