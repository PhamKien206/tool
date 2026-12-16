import type {
  DomSolveResponse, ErrorCode, HistoryItem, Prefs, Rect, Settings, SolveInput, StartResponse, ToBackground, ToContent,
} from '../types';
import { AIError, getProvider, originPattern, toAIError } from '../lib/ai-client';
import { cropAndCompress } from '../lib/image';
import { errorText } from '../lib/i18n';
import {
  addHistory,
  getPrefs,
  getSettings,
  isConfigured,
  incrementUsage,
  setPrefs,
  setStatus,
} from '../lib/storage';

const CONTENT_SCRIPT = 'content.js';

/* ---------------- Badge ---------------- */

async function refreshBadge(state?: 'processing' | 'error'): Promise<void> {
  const prefs = await getPrefs();
  if (!prefs.enabled) {
    await chrome.action.setBadgeText({ text: 'OFF' });
    await chrome.action.setBadgeBackgroundColor({ color: '#6b7280' });
    return;
  }
  if (state === 'processing') {
    await chrome.action.setBadgeText({ text: '…' });
    await chrome.action.setBadgeBackgroundColor({ color: '#eab308' });
  } else if (state === 'error') {
    await chrome.action.setBadgeText({ text: '!' });
    await chrome.action.setBadgeBackgroundColor({ color: '#ef4444' });
  } else {
    await chrome.action.setBadgeText({ text: '' });
  }
}

chrome.runtime.onInstalled.addListener(() => void refreshBadge());
chrome.runtime.onStartup.addListener(() => void refreshBadge());
chrome.storage.onChanged.addListener((changes, area) => {
  if (area === 'local' && changes.prefs) void refreshBadge();
});

/* ---------------- Helpers ---------------- */

async function sendToTab<T = void>(tabId: number, msg: ToContent): Promise<T | undefined> {
  try {
    return (await chrome.tabs.sendMessage(tabId, msg)) as T;
  } catch {
    // Tab navigated away or closed: nothing to show.
  }
}

async function fail(code: ErrorCode, detail?: string): Promise<void> {
  await setStatus({ state: 'error', errorCode: code, errorDetail: detail });
  await refreshBadge('error');
}

/* ---------------- Start selection ---------------- */

async function inject(tabId: number, quiet: boolean): Promise<boolean> {
  try {
    await chrome.scripting.executeScript({ target: { tabId }, files: [CONTENT_SCRIPT] });
    return true;
  } catch (e) {
    if (!quiet) await fail('cannot_inject', e instanceof Error ? e.message : String(e));
    return false;
  }
}

const NO_RECT: Rect = { x: 0, y: 0, width: 0, height: 0 };

async function start(tabId: number, source: 'auto' | 'dom' | 'image' = 'auto'): Promise<StartResponse> {
  const [prefs, settings] = await Promise.all([getPrefs(), getSettings()]);
  const configured = isConfigured(settings);
  if (!prefs.enabled || (source === 'dom' && !configured)) return { ok: false };

  if (!(await inject(tabId, source === 'dom'))) {
    if (!configured) await chrome.runtime.openOptionsPage();
    return { ok: false, errorCode: 'cannot_inject' };
  }

  if (!configured) {
    // Tell the user on the page itself; opening the options tab would kick a quiz out of fullscreen.
    await fail('no_key');
    await sendToTab(tabId, {
      type: 'QH_SHOW_ERROR',
      rect: NO_RECT,
      lang: prefs.uiLang,
      display: 'corner',
      message: errorText(prefs.uiLang, 'no_key'),
    });
    return { ok: false, errorCode: 'no_key' };
  }

  if (source !== 'image') {
    const listening = await sendToTab<boolean>(tabId, {
      type: 'QH_START_DOM',
      lang: prefs.uiLang,
      // Turning the extension on only arms click-to-solve; Alt+Q / the popup button solve right away.
      solveNow: source !== 'dom',
    });
    if (listening || source === 'dom') return { ok: listening === true };
  }

  await sendToTab(tabId, { type: 'QH_START_SELECTION', lang: prefs.uiLang });
  return { ok: true };
}

/* ---------------- Solve ---------------- */

async function solve(input: SolveInput, prefs: Prefs, settings: Settings): Promise<HistoryItem> {
  if (!isConfigured(settings)) throw new AIError('no_key');
  const provider = settings.provider;
  const model = settings.models[provider][prefs.mode].trim();
  if (!model) throw new AIError('no_model');
  if (provider === 'openai_compatible') {
    const granted = await chrome.permissions.contains({ origins: [originPattern(settings.baseUrl)] });
    if (!granted) throw new AIError('permission_denied');
  }

  const result = await getProvider(provider, settings.baseUrl).solve(
    { ...input, mode: prefs.mode, answerLanguage: settings.answerLanguage },
    settings.apiKeys[provider].trim(),
    model,
  );
  return { id: crypto.randomUUID(), createdAt: Date.now(), mode: prefs.mode, provider, model, result };
}

let historyWrites = Promise.resolve();

function recordSolve(item: HistoryItem): Promise<void> {
  const write = historyWrites.then(async () => {
    await addHistory(item);
    await incrementUsage();
  });
  historyWrites = write.catch(() => {});
  return write;
}

function describeError(err: AIError, prefs: Prefs, settings: Settings): string {
  const model = settings.models[settings.provider][prefs.mode].trim();
  let suffix = err.code === 'model_not_found' && model ? ` [${model}]` : '';
  // "Unknown error" alone gives the user nothing to act on: show what actually happened.
  if (err.code === 'unknown' && err.detail) suffix = ` (${err.detail.slice(0, 200)})`;
  return errorText(prefs.uiLang, err.code) + suffix;
}

async function solveDom(
  msg: Extract<ToBackground, { type: 'QH_SOLVE_DOM' }>,
  reply: (res: DomSolveResponse) => void,
): Promise<void> {
  const [prefs, settings] = await Promise.all([getPrefs(), getSettings()]);
  if (!prefs.enabled) {
    reply({ ok: false });
    return;
  }

  let item: HistoryItem;
  try {
    item = await solve({ kind: 'text', quiz: msg.quiz }, prefs, settings);
  } catch (e) {
    reply({ ok: false, message: describeError(toAIError(e), prefs, settings) });
    return;
  }
  reply({ ok: true, result: item.result, model: item.model });
  await recordSolve(item).catch(() => {
    console.warn('Quiz Helper AI could not save a result to history.');
  });
}

async function toggle(tabId?: number): Promise<StartResponse> {
  const prefs = await getPrefs();
  const next = await setPrefs({ enabled: !prefs.enabled });
  if (!next.enabled || tabId == null) return { ok: false };
  return start(tabId, 'dom');
}

/* ---------------- Solve region ---------------- */

let busy = false;

async function solveRegion(
  tab: chrome.tabs.Tab,
  msg: Extract<ToBackground, { type: 'QH_REGION_SELECTED' }>,
): Promise<void> {
  if (tab.id == null || busy) return;
  const [prefs, settings] = await Promise.all([getPrefs(), getSettings()]);
  if (!prefs.enabled || busy) return;
  const tabId = tab.id;
  const cardRect: Rect = msg.cssRect;
  const lang = prefs.uiLang;
  const display = settings.resultDisplay;
  busy = true;
  try {
    await setStatus({ state: 'processing' });
    await refreshBadge('processing');

    // 1) Capture the visible tab. The overlay has already been removed by the content script.
    let screenshot: string;
    try {
      screenshot = await chrome.tabs.captureVisibleTab(tab.windowId, { format: 'png' });
    } catch (e) {
      throw new AIError('capture_failed', e instanceof Error ? e.message : String(e));
    }

    // 2) Show the loading card only after capturing, so it is not in the screenshot.
    await sendToTab(tabId, { type: 'QH_SHOW_LOADING', rect: cardRect, lang, display });

    // 3) Crop + compress only the selected region.
    const image = await cropAndCompress(screenshot, msg.deviceRect, msg.viewport.width * msg.dpr);

    const item = await solve({ kind: 'image', imageBase64: image.base64, mimeType: image.mimeType }, prefs, settings);
    // A failed history write must not replace an answer we already have with an error.
    await recordSolve({ ...item, thumbnail: image.thumbnail }).catch(() => {
      console.warn('Quiz Helper AI could not save a result to history.');
    });
    await setStatus({ state: 'idle' });
    await refreshBadge();
    await sendToTab(tabId, { type: 'QH_SHOW_RESULT', rect: cardRect, lang, display, result: item.result });
  } catch (e) {
    const err = toAIError(e);
    const model = settings.models[settings.provider][prefs.mode].trim();
    await fail(err.code, err.code === 'model_not_found' && model ? model : err.detail);
    await sendToTab(tabId, {
      type: 'QH_SHOW_ERROR', rect: cardRect, lang, display, message: describeError(err, prefs, settings),
    });
  } finally {
    busy = false;
  }
}

/* ---------------- Commands (keyboard shortcuts) ---------------- */

chrome.commands.onCommand.addListener(async (command, tab) => {
  let tabId = tab?.id;
  if (tabId == null) {
    const [active] = await chrome.tabs.query({ active: true, currentWindow: true });
    tabId = active?.id;
  }
  if (command === 'toggle') await toggle(tabId);
  else if (command === 'solve' && tabId != null) await start(tabId);
});

/* ---------------- Messages ---------------- */

chrome.runtime.onMessage.addListener((raw: ToBackground, sender, sendResponse) => {
  switch (raw?.type) {
    case 'QH_START':
      start(raw.tabId, raw.source).then(sendResponse, (e) => {
        void fail('unknown', String(e));
        sendResponse({ ok: false, errorCode: 'unknown' } satisfies StartResponse);
      });
      return true; // async response
    case 'QH_TOGGLE':
      toggle(raw.tabId).then(sendResponse, () => sendResponse({ ok: false, errorCode: 'unknown' } satisfies StartResponse));
      return true;
    case 'QH_SOLVE_DOM':
      if (sender.tab?.id == null || sender.frameId !== 0) return false;
      void solveDom(raw, sendResponse).catch(() => sendResponse({ ok: false } satisfies DomSolveResponse));
      return true;
    case 'QH_REGION_SELECTED':
      if (sender.tab) void solveRegion(sender.tab, raw);
      return false;
    case 'QH_SELECTION_CANCELLED':
      return false;
    default:
      return false;
  }
});
