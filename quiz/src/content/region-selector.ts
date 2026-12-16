/**
 * Content script, injected on demand with chrome.scripting.executeScript.
 * - Watches the visible quiz question and choices when direct reading is enabled.
 * - Draws the drag-to-select overlay and reports the selected rect.
 * - Shows quiz answers in a floating box or card.
 * Fullscreen-aware: when the page uses the Fullscreen API, only the fullscreen element's
 * subtree is rendered, so every UI host is mounted *inside* document.fullscreenElement.
 * Nothing here calls document.exitFullscreen or opens a tab, so fullscreen is kept.
 * Everything lives inside shadow roots and is removed completely when done.
 */
import css from './region-selector.css?inline';
import { confidenceText, questionTypeText, t } from '../lib/i18n';
import type { DomSolveResponse, Lang, Rect, ResultDisplay, SolveResult, ToBackground, ToContent } from '../types';
import {
  findQuizContainer, QUESTION_STEM, QUIZ_CONTAINER, QUIZ_SCREEN, readQuizQuestion,
} from './quiz-dom';
import { getPrefs } from '../lib/storage';

/** Sites where manifest.json loads this script with the page (keep both lists in sync). */
const AUTO_START_HOSTS = /(^|\.)(quizizz|wayground)\.com$/i;

declare global {
  interface Window {
    __quizHelperLoaded?: boolean;
  }
}

const ANSWER_VISIBLE_MS = 3_000;
const AUTO_HIDE_MS = 30_000;
const MIN_SIZE = 12;
const OVERLAY_ID = 'quiz-helper-ai-overlay';
const CARD_ID = 'quiz-helper-ai-card';
const QUIZ_SETTLE_MS = 90;

/* ------------------------------------------------------------------ */
/* DOM helpers                                                         */
/* ------------------------------------------------------------------ */

/** Elements that cannot host children: fall back to <html> for those. */
function isContainer(node: Element): boolean {
  return !(
    node instanceof HTMLIFrameElement ||
    node instanceof HTMLVideoElement ||
    node instanceof HTMLCanvasElement ||
    node instanceof HTMLImageElement ||
    node instanceof HTMLObjectElement ||
    node instanceof HTMLEmbedElement
  );
}

function mountTarget(): Element {
  const fs = document.fullscreenElement;
  if (fs && isContainer(fs)) return fs;
  return document.documentElement || document.body;
}

function isFullscreen(): boolean {
  return document.fullscreenElement != null;
}

function createHost(id: string): { host: HTMLElement; root: ShadowRoot } {
  const host = document.createElement('div');
  host.id = id;
  host.style.cssText = 'all:initial;position:fixed;top:0;left:0;width:0;height:0;z-index:2147483647;';
  const root = host.attachShadow({ mode: 'open' });
  const style = document.createElement('style');
  style.textContent = css;
  root.appendChild(style);
  mountTarget().appendChild(host);
  return { host, root };
}

/** Keep our UI visible when the page enters or leaves fullscreen. */
function remountHosts(): void {
  const target = mountTarget();
  for (const id of [OVERLAY_ID, CARD_ID]) {
    const host = document.getElementById(id);
    if (host && host.parentElement !== target) target.appendChild(host);
  }
}

function el<K extends keyof HTMLElementTagNameMap>(
  tag: K,
  className?: string,
  text?: string,
): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text != null) node.textContent = text; // textContent only: AI output is never parsed as HTML
  return node;
}

function send(msg: ToBackground): void {
  chrome.runtime.sendMessage(msg).catch(() => {
    /* extension reloaded: ignore */
  });
}

/* ------------------------------------------------------------------ */
/* Region selector                                                     */
/* ------------------------------------------------------------------ */

let selecting = false;

function startSelection(lang: Lang): void {
  if (selecting) return;
  stopDom();
  selecting = true;
  removeCard(); // never capture an old answer box in the screenshot

  const { host, root } = createHost(OVERLAY_ID);
  const overlay = el('div', 'qh-overlay');
  overlay.tabIndex = -1;
  const hint = el('div', 'qh-hint', t(lang, 'selectHint'));
  const box = el('div', 'qh-box');
  const size = el('div', 'qh-size');
  box.appendChild(size);
  overlay.append(hint, box);
  root.appendChild(overlay);
  overlay.focus({ preventScroll: true });

  let startX = 0;
  let startY = 0;
  let current: Rect | null = null;
  let dragging = false;

  const cancel = () => {
    cleanup();
    send({ type: 'QH_SELECTION_CANCELLED' });
  };

  const cleanup = () => {
    window.removeEventListener('keydown', onKey, true);
    overlay.removeEventListener('pointerdown', onDown);
    overlay.removeEventListener('pointermove', onMove);
    overlay.removeEventListener('pointerup', onUp);
    overlay.removeEventListener('contextmenu', onContext);
    host.remove();
    selecting = false;
  };

  // In fullscreen the browser uses Esc to leave fullscreen, so right-click also cancels.
  const onKey = (e: KeyboardEvent) => {
    if (e.key === 'Escape') {
      e.preventDefault();
      e.stopPropagation();
      cancel();
    }
  };

  const onContext = (e: MouseEvent) => {
    e.preventDefault();
    cancel();
  };

  const onDown = (e: PointerEvent) => {
    if (e.button !== 0) return;
    e.preventDefault();
    dragging = true;
    startX = e.clientX;
    startY = e.clientY;
    current = { x: startX, y: startY, width: 0, height: 0 };
    overlay.setPointerCapture(e.pointerId);
    overlay.classList.add('qh-dragging');
    hint.style.display = 'none';
    draw();
  };

  const onMove = (e: PointerEvent) => {
    if (!dragging) return;
    const x = Math.max(0, Math.min(e.clientX, window.innerWidth));
    const y = Math.max(0, Math.min(e.clientY, window.innerHeight));
    current = {
      x: Math.min(startX, x),
      y: Math.min(startY, y),
      width: Math.abs(x - startX),
      height: Math.abs(y - startY),
    };
    draw();
  };

  const onUp = (e: PointerEvent) => {
    if (!dragging) return;
    dragging = false;
    try {
      overlay.releasePointerCapture(e.pointerId);
    } catch {
      /* ignore */
    }
    const rect = current;
    if (!rect || rect.width < MIN_SIZE || rect.height < MIN_SIZE) {
      // Too small (probably a click): keep the overlay and let the user try again.
      box.style.display = 'none';
      overlay.classList.remove('qh-dragging');
      hint.style.display = '';
      return;
    }
    cleanup();
    const dpr = window.devicePixelRatio || 1;
    // Wait two frames so the overlay is gone from the screen before the tab is captured.
    requestAnimationFrame(() =>
      requestAnimationFrame(() =>
        setTimeout(() => {
          send({
            type: 'QH_REGION_SELECTED',
            cssRect: rect,
            deviceRect: {
              x: rect.x * dpr,
              y: rect.y * dpr,
              width: rect.width * dpr,
              height: rect.height * dpr,
            },
            dpr,
            viewport: { width: window.innerWidth, height: window.innerHeight },
          });
        }, 30),
      ),
    );
  };

  const draw = () => {
    if (!current) return;
    box.style.display = 'block';
    box.style.left = `${current.x}px`;
    box.style.top = `${current.y}px`;
    box.style.width = `${current.width}px`;
    box.style.height = `${current.height}px`;
    size.textContent = `${Math.round(current.width)} × ${Math.round(current.height)}`;
  };

  window.addEventListener('keydown', onKey, true);
  overlay.addEventListener('pointerdown', onDown);
  overlay.addEventListener('pointermove', onMove);
  overlay.addEventListener('pointerup', onUp);
  overlay.addEventListener('contextmenu', onContext);
}

/* ------------------------------------------------------------------ */
/* Shared bits for the answer UI                                       */
/* ------------------------------------------------------------------ */

let hideTimer: number | undefined;

function removeCard(): void {
  window.clearTimeout(hideTimer);
  hideTimer = undefined;
  document.getElementById(CARD_ID)?.remove();
}

function armAutoHide(node: HTMLElement): void {
  const arm = () => {
    if (hideTimer) window.clearTimeout(hideTimer);
    hideTimer = window.setTimeout(removeCard, AUTO_HIDE_MS);
  };
  const pause = () => {
    if (hideTimer) window.clearTimeout(hideTimer);
  };
  arm();
  node.addEventListener('mouseenter', pause);
  node.addEventListener('focusin', pause);
  node.addEventListener('mouseleave', arm);
}

async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.style.cssText = 'position:fixed;opacity:0;top:0;left:0;';
    mountTarget().appendChild(ta);
    ta.select();
    const ok = document.execCommand('copy');
    ta.remove();
    return ok;
  }
}

function answerToCopy(r: SolveResult): string {
  if (r.rawText) return r.rawText;
  return r.answerText && r.answerText !== r.answer ? `${r.answer} — ${r.answerText}` : r.answer;
}

function copyButton(lang: Lang, r: SolveResult): HTMLButtonElement {
  const btn = el('button', 'qh-btn', t(lang, 'copy'));
  btn.addEventListener('click', async (e) => {
    e.stopPropagation();
    if (await copyText(answerToCopy(r))) {
      btn.textContent = `✓ ${t(lang, 'copied')}`;
      setTimeout(() => (btn.textContent = t(lang, 'copy')), 1500);
    }
  });
  return btn;
}

function closeButton(lang: Lang, onClose: () => void, className = 'qh-btn'): HTMLButtonElement {
  const btn = el('button', className, '✕');
  btn.title = t(lang, 'close');
  btn.setAttribute('aria-label', t(lang, 'close'));
  btn.addEventListener('click', (e) => {
    e.stopPropagation();
    onClose();
  });
  return btn;
}

/** Answer + explanation + confidence, used by both the full card and the expanded corner box. */
function fillResultBody(body: HTMLElement, lang: Lang, r: SolveResult): void {
  if (r.rawText) {
    body.append(el('div', 'qh-label', t(lang, 'rawReply')), el('div', 'qh-expl', r.rawText));
    return;
  }
  body.appendChild(el('div', 'qh-label', `${t(lang, 'answer')} · ${questionTypeText(lang, r.questionType)}`));
  body.appendChild(el('div', 'qh-answer', r.answer || '—'));
  if (r.answerText && r.answerText !== r.answer) body.appendChild(el('div', 'qh-answer-text', r.answerText));
  if (r.explanation) {
    body.append(el('div', 'qh-label', t(lang, 'explanation')), el('div', 'qh-expl', r.explanation));
  }
  const row = el('div', 'qh-row');
  const label = el('span', 'qh-label', t(lang, 'confidence'));
  label.style.marginTop = '0';
  row.append(label, el('span', `qh-badge qh-conf-${r.confidence}`, confidenceText(lang, r.confidence)));
  body.appendChild(row);
}

/* ------------------------------------------------------------------ */
/* Corner mode: a small box with just the answer                       */
/* ------------------------------------------------------------------ */

type View =
  | { kind: 'loading' }
  | { kind: 'result'; result: SolveResult; model?: string }
  | { kind: 'error'; message: string };

function renderCorner(lang: Lang, view: View): HTMLElement {
  removeCard();
  const { root } = createHost(CARD_ID);
  const wrap = el('div', 'qh-corner');
  const pill = el('div', 'qh-mini');

  wrap.appendChild(pill);
  root.appendChild(wrap);

  if (view.kind === 'loading') {
    pill.setAttribute('role', 'status');
    pill.append(el('div', 'qh-spinner qh-spinner-sm'), el('span', 'qh-mini-muted', t(lang, 'analyzing')));
  } else if (view.kind === 'error') {
    pill.classList.add('qh-mini-error');
    pill.append(el('span', 'qh-mini-dot qh-dot-low'), el('span', 'qh-mini-text', view.message));
  } else {
    pill.classList.add('qh-mini-result');
    const r = view.result;
    const answer = r.rawText ? r.rawText.split('\n')[0] : answerToCopy(r) || '—';
    const dot = el('span', `qh-mini-dot qh-dot-${r.confidence}`);
    const summary = el('span', 'qh-mini-summary');
    summary.appendChild(el('span', 'qh-mini-answer', answer));
    if (view.model) summary.appendChild(el('span', 'qh-mini-model', view.model));
    const reveal = el('span', undefined, t(lang, 'showAnswer'));
    const trigger = el('button', 'qh-mini-trigger');
    trigger.type = 'button';
    trigger.append(dot, summary, reveal);
    pill.appendChild(trigger);

    const details = el('div', 'qh-card qh-card-corner');
    details.id = 'qh-result-details';
    const setDetails = (show: boolean) => {
      if (!show && details.contains(root.activeElement)) trigger.focus({ preventScroll: true });
      details.hidden = !show;
      trigger.setAttribute('aria-expanded', String(show));
    };
    const head = el('div', 'qh-card-head');
    head.append(
      el('div', 'qh-logo', 'Q'),
      el('div', 'qh-title', 'Quiz Helper AI'),
      copyButton(lang, r),
      closeButton(lang, () => setDetails(false)),
    );
    const body = el('div', 'qh-card-body');
    fillResultBody(body, lang, r);
    details.append(head, body);
    setDetails(false);
    wrap.prepend(details);

    const showAnswer = () => {
      window.clearTimeout(hideTimer);
      summary.hidden = false;
      dot.hidden = false;
      reveal.hidden = true;
      trigger.title = t(lang, 'expandHint');
      trigger.setAttribute('aria-controls', details.id);
      hideTimer = window.setTimeout(() => {
        hideTimer = undefined;
        setDetails(false);
        summary.hidden = true;
        dot.hidden = true;
        reveal.hidden = false;
        trigger.removeAttribute('title');
        trigger.removeAttribute('aria-controls');
        trigger.removeAttribute('aria-expanded');
      }, ANSWER_VISIBLE_MS);
    };

    trigger.addEventListener('click', () => {
      const openDetails = !summary.hidden && details.hidden;
      showAnswer();
      setDetails(openDetails);
    });
    showAnswer();
  }

  if (view.kind !== 'loading') pill.appendChild(closeButton(lang, removeCard, 'qh-btn qh-mini-close'));
  return wrap;
}

/* ------------------------------------------------------------------ */
/* Near mode: full card next to the selected region                    */
/* ------------------------------------------------------------------ */

function positionCard(card: HTMLElement, rect: Rect): void {
  const margin = 8;
  const width = Math.min(340, window.innerWidth - 16);
  let left = rect.x + rect.width - width;
  left = Math.max(margin, Math.min(left, window.innerWidth - width - margin));
  const spaceBelow = window.innerHeight - (rect.y + rect.height);
  card.style.left = `${left}px`;
  if (spaceBelow >= 180) {
    card.style.top = `${rect.y + rect.height + margin}px`;
  } else if (rect.y >= 180) {
    card.style.bottom = `${window.innerHeight - rect.y + margin}px`;
  } else {
    card.style.bottom = `${margin * 2}px`;
    card.style.left = `${window.innerWidth - width - margin * 2}px`;
  }
}

function renderNear(rect: Rect, lang: Lang, view: View): void {
  removeCard();
  const { root } = createHost(CARD_ID);
  const card = el('div', 'qh-card');
  card.setAttribute('role', 'dialog');
  card.setAttribute('aria-label', 'Quiz Helper AI');

  const head = el('div', 'qh-card-head');
  head.append(el('div', 'qh-logo', 'Q'), el('div', 'qh-title', 'Quiz Helper AI'));
  const body = el('div', 'qh-card-body');

  if (view.kind === 'loading') {
    const row = el('div', 'qh-loading');
    row.append(el('div', 'qh-spinner'), el('span', undefined, t(lang, 'analyzing')));
    body.appendChild(row);
  } else if (view.kind === 'error') {
    body.appendChild(el('div', 'qh-error', view.message));
  } else {
    head.appendChild(copyButton(lang, view.result));
    fillResultBody(body, lang, view.result);
  }
  head.appendChild(closeButton(lang, removeCard));
  card.append(head, body);
  root.appendChild(card);
  positionCard(card, rect);
  if (view.kind !== 'loading') armAutoHide(card);
}

function show(rect: Rect, lang: Lang, display: ResultDisplay, view: View): void {
  if (display === 'corner' || isFullscreen() || rect.width === 0) {
    const wrap = renderCorner(lang, view);
    if (view.kind === 'error') armAutoHide(wrap);
  } else {
    renderNear(rect, lang, view);
  }
}

let domWatcher: { stop: () => void; solveAgain: () => void } | undefined;

function stopDom(): void {
  domWatcher?.stop();
  domWatcher = undefined;
}

/** Clicking here (outside the answer choices) solves the question on screen. */
const QUESTION_AREA = '[data-testid="question-container"], [data-cy="question-container"], [data-cy="question-container-base"]';

/**
 * Follows the quiz on the page. Nothing is sent to the AI until the user clicks the question
 * (or presses the solve shortcut), so moving to the next question costs no tokens.
 */
function startDom(lang: Lang, solveNow: boolean): boolean {
  if (selecting || (!document.querySelector(QUIZ_SCREEN) && !findQuizContainer())) return false;
  if (domWatcher) {
    if (solveNow) domWatcher.solveAgain();
    return true;
  }
  removeCard();

  let currentKey: string | undefined;
  let watchedContainer: HTMLElement | undefined;
  let requestId = 0;
  let pendingKey: string | undefined;
  /** Last successful answer, reused when the user clicks the same question. */
  let cached: { key: string; view: Extract<View, { kind: 'result' }> } | undefined;
  let timer: number | undefined;
  let stopped = false;

  /** Track which question is on screen; drop the old answer when it changes. Never calls the AI. */
  const scan = () => {
    window.clearTimeout(timer);
    timer = undefined;
    const container = findQuizContainer();
    watchedContainer = container;
    const question = container && readQuizQuestion(container);
    const key = question ? question.key : undefined;
    if (key === currentKey) return;
    currentKey = key;
    pendingKey = undefined;
    requestId++; // ignore a reply that arrives for the previous question
    removeCard();
  };

  const solve = async (force: boolean) => {
    scan();
    const container = findQuizContainer();
    const question = container && readQuizQuestion(container);
    if (!container || !question) return; // not readable as text: stay silent
    const { key } = question;
    if (!force && pendingKey === key) return;
    if (!force && cached?.key === key) {
      renderCorner(lang, cached.view);
      return;
    }
    pendingKey = key;
    const request = ++requestId;
    removeCard();

    let response: DomSolveResponse;
    try {
      response = (await chrome.runtime.sendMessage({ type: 'QH_SOLVE_DOM', quiz: question.quiz } satisfies ToBackground))
        ?? { ok: false };
    } catch (e) {
      const detail = e instanceof Error ? e.message : String(e);
      // After the extension is reloaded, this old copy of the script can no longer reach it.
      const orphaned = /context invalidated/i.test(detail) || !chrome.runtime?.id;
      response = { ok: false, message: orphaned ? t(lang, 'reloadPage') : `${t(lang, 'err_unknown')} (${detail})` };
    }
    if (stopped || request !== requestId) return;
    pendingKey = undefined;
    const view: View | undefined = response.ok
      ? { kind: 'result', result: response.result, model: response.model }
      : response.message ? { kind: 'error', message: response.message } : undefined;
    const active = findQuizContainer();
    const latest = active && readQuizQuestion(active);
    if (!active || latest?.key !== key) return;
    if (view) {
      renderCorner(lang, view);
      if (view.kind === 'result') cached = { key, view };
    } else {
      removeCard(); // extension was turned off meanwhile
    }
  };

  const onClick = (e: MouseEvent) => {
    if (e.button !== 0 || selecting || stopped) return;
    const target = e.target instanceof Element ? e.target : null;
    // Clicks inside our own box arrive retargeted to its host.
    if (!target || target.closest('#' + CARD_ID)) return;
    const container = findQuizContainer();
    if (!container?.contains(target)) return;
    const question = readQuizQuestion(container);
    if (!question || question.answerControls.some((control) => control.contains(target))) return;
    if (!target.closest(QUESTION_AREA) && !question.anchor.contains(target)) return;
    void solve(false);
  };
  // Capture phase: still sees the click if the page stops it; the page's own handling is untouched.
  document.addEventListener('click', onClick, true);

  const schedule = () => {
    if (timer === undefined) timer = window.setTimeout(scan, QUIZ_SETTLE_MS);
  };
  const quizSelector = [QUIZ_SCREEN, QUIZ_CONTAINER, QUESTION_STEM].join(', ');
  const observer = new MutationObserver((mutations) => {
    const quizChanged = mutations.some(({ type, target, addedNodes, removedNodes }) => {
      const element = target instanceof Element ? target : target.parentElement;
      const withinQuiz = watchedContainer?.contains(target) || element?.closest(QUIZ_CONTAINER);
      if (type === 'attributes') return withinQuiz || element?.matches(quizSelector) || element?.querySelector(quizSelector);
      if (type === 'characterData') return withinQuiz;

      return [...addedNodes, ...removedNodes].some((node) => {
        if (node instanceof HTMLElement && node.id === CARD_ID) return false;
        return withinQuiz || (node instanceof Element && (node.matches(quizSelector) || node.querySelector(quizSelector)));
      });
    });
    if (quizChanged) schedule();
  });
  // Watch the surrounding page so the listener follows quiz containers replaced during transitions.
  observer.observe(document.body, {
    subtree: true,
    childList: true,
    characterData: true,
    attributes: true,
    attributeFilter: ['class', 'style', 'hidden', 'aria-hidden', 'data-quesid', 'data-testid', 'data-cy', 'data-highlight-block', 'role'],
  });
  domWatcher = {
    stop() {
      stopped = true;
      observer.disconnect();
      document.removeEventListener('click', onClick, true);
      window.clearTimeout(timer);
      removeCard();
    },
    solveAgain() {
      void solve(true);
    },
  };
  scan();
  if (solveNow) void solve(false);
  return true;
}

/**
 * On supported quiz sites: arm click-to-solve as soon as the quiz screen appears,
 * without pressing a shortcut. Nothing is sent to the AI until the user clicks a question.
 */
function autoStart(): void {
  if (!AUTO_START_HOSTS.test(location.hostname)) return;
  let config: { enabled: boolean; lang: Lang } | undefined;

  const check = () => {
    if (!config?.enabled || domWatcher) return;
    startDom(config.lang, false);
  };
  const load = async () => {
    try {
      const { enabled, uiLang: lang } = await getPrefs();
      config = { enabled, lang };
      check();
    } catch {
      config = undefined; // extension was reloaded: this copy of the script is no longer usable
    }
  };

  chrome.storage.onChanged.addListener((changes, area) => {
    if (area === 'local' && changes.prefs) void load();
  });
  // The quiz page is a single-page app: the quiz screen shows up after clicking start.
  new MutationObserver(check).observe(document.documentElement, { childList: true, subtree: true });
  void load();
}

/* ------------------------------------------------------------------ */
/* Wiring (guarded: the script may be injected more than once)         */
/* ------------------------------------------------------------------ */

if (!window.__quizHelperLoaded) {
  window.__quizHelperLoaded = true;
  chrome.runtime.onMessage.addListener((msg: ToContent, _sender, reply) => {
    switch (msg?.type) {
      case 'QH_START_DOM':
        reply(startDom(msg.lang, msg.solveNow));
        break;
      case 'QH_START_SELECTION':
        startSelection(msg.lang);
        break;
      // These come from an action the user just took (screenshot region, solve shortcut),
      // so show them even while the quiz watcher runs (it restarts on its own after a selection).
      case 'QH_SHOW_LOADING':
        show(msg.rect, msg.lang, msg.display, { kind: 'loading' });
        break;
      case 'QH_SHOW_RESULT':
        show(msg.rect, msg.lang, msg.display, { kind: 'result', result: msg.result });
        break;
      case 'QH_SHOW_ERROR':
        show(msg.rect, msg.lang, msg.display, { kind: 'error', message: msg.message });
        break;
    }
    return false;
  });
  chrome.storage.onChanged.addListener((changes, area) => {
    if (area === 'local' && changes.prefs?.newValue?.enabled === false) stopDom();
  });
  document.addEventListener('fullscreenchange', remountHosts);
  window.addEventListener('keydown', (e) => {
    // Outside fullscreen, Esc also closes the answer box.
    if (e.key === 'Escape' && !selecting && !isFullscreen() && document.getElementById(CARD_ID)) removeCard();
  });
  autoStart();
}
