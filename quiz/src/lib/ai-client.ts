import type {
  AIProvider,
  Confidence,
  ErrorCode,
  Mode,
  Provider,
  QuestionType,
  SolveResult,
} from '../types';
import { buildSystemPrompt, buildUserText } from './prompts';
import { AGENTROUTER_BASE_URL } from './storage';

/* ------------------------------------------------------------------ */
/* Errors                                                              */
/* ------------------------------------------------------------------ */

export class AIError extends Error {
  constructor(
    public code: ErrorCode,
    public detail?: string,
  ) {
    super(detail ? `${code}: ${detail}` : code);
    this.name = 'AIError';
  }
}

export function toAIError(e: unknown): AIError {
  if (e instanceof AIError) return e;
  if (e instanceof Error) return new AIError('unknown', e.message);
  return new AIError('unknown', String(e));
}

/* ------------------------------------------------------------------ */
/* HTTP helper: timeout + 1 retry on network error / 5xx / 429         */
/* ------------------------------------------------------------------ */

export const TIMEOUT_MS: Record<Mode, number> = {
  fast: 45_000,
  // Strong models that reason before answering can need longer than 45 s.
  accurate: 90_000,
};

interface HttpResult {
  status: number;
  json: unknown;
  text: string;
}

async function requestOnce(url: string, init: RequestInit, timeoutMs: number): Promise<HttpResult> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetch(url, { ...init, signal: controller.signal });
    const text = await res.text();
    let json: unknown = null;
    try {
      json = text ? JSON.parse(text) : null;
    } catch {
      json = null;
    }
    return { status: res.status, json, text };
  } catch (e) {
    if (e instanceof DOMException && e.name === 'AbortError') throw new AIError('timeout');
    throw new AIError('network', e instanceof Error ? e.message : String(e));
  } finally {
    clearTimeout(timer);
  }
}

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

async function request(url: string, init: RequestInit, timeoutMs: number): Promise<HttpResult> {
  let res: HttpResult;
  try {
    res = await requestOnce(url, init, timeoutMs);
  } catch (e) {
    const err = toAIError(e);
    if (err.code !== 'network') throw err; // do not retry a timeout: it would double the wait
    await sleep(800);
    return requestOnce(url, init, timeoutMs);
  }
  if (res.status === 429 || res.status >= 500) {
    // A 429 that means "out of credit" will not get better with a retry.
    if (res.status === 429 && isQuotaMessage(errorMessageOf(res))) return res;
    await sleep(1200);
    return requestOnce(url, init, timeoutMs);
  }
  return res;
}

function errorMessageOf(res: HttpResult): string {
  const j = res.json as Record<string, unknown> | null;
  const err = (j?.error ?? j) as Record<string, unknown> | string | undefined;
  if (typeof err === 'string') return err;
  if (err && typeof err.message === 'string') return err.message;
  return res.text.slice(0, 300);
}

function isQuotaMessage(msg: string): boolean {
  return /quota|credit balance|insufficient|billing|exceeded your current|RESOURCE_EXHAUSTED/i.test(msg);
}

/** Map an HTTP error response to a user-friendly error code. */
function mapHttpError(res: HttpResult): AIError {
  const msg = errorMessageOf(res);
  const s = res.status;
  const payload = res.json as { type?: unknown; error?: { type?: unknown; code?: unknown } } | null;
  const errorTypes = [payload?.type, payload?.error?.type, payload?.error?.code];
  if (errorTypes.includes('unauthorized_client_error') || /unauthori[sz]ed client/i.test(msg)) {
    return new AIError('client_blocked', msg);
  }
  if (/api[ _-]?key|x-api-key|authentication|unauthori[sz]ed|permission/i.test(msg) && (s === 400 || s === 401 || s === 403))
    return new AIError('invalid_key', msg);
  if (s === 401 || s === 403) return new AIError('invalid_key', msg);
  if (s === 402 || isQuotaMessage(msg)) return new AIError('quota', msg);
  if (s === 429) return new AIError('rate_limit', msg);
  if (s === 404 || /model.*(not found|does not exist|not supported)|unknown model|invalid model/i.test(msg))
    return new AIError('model_not_found', msg);
  if (/image|media|base64|vision|could not process/i.test(msg)) return new AIError('bad_image', msg);
  if (s >= 500) return new AIError('server', msg);
  return new AIError('unknown', `HTTP ${s}: ${msg}`);
}

/* ------------------------------------------------------------------ */
/* Safe JSON extraction                                                */
/* ------------------------------------------------------------------ */

/** Return the first balanced {...} block in the text, or null. */
export function extractFirstJsonObject(text: string): string | null {
  const start = text.indexOf('{');
  if (start < 0) return null;
  let depth = 0;
  let inString = false;
  let escaped = false;
  for (let i = start; i < text.length; i++) {
    const ch = text[i];
    if (inString) {
      if (escaped) escaped = false;
      else if (ch === '\\') escaped = true;
      else if (ch === '"') inString = false;
      continue;
    }
    if (ch === '"') inString = true;
    else if (ch === '{') depth++;
    else if (ch === '}') {
      depth--;
      if (depth === 0) return text.slice(start, i + 1);
    }
  }
  return null;
}

const QUESTION_TYPES: QuestionType[] = [
  'multiple_choice', 'multiple_select', 'fill_in_the_blank', 'true_false', 'short_answer', 'essay', 'unknown',
];
const CONFIDENCES: Confidence[] = ['high', 'medium', 'low'];

export function parseSolveResult(text: string): SolveResult {
  const trimmed = text.trim();
  const candidates = [trimmed, extractFirstJsonObject(trimmed.replace(/```(?:json)?/gi, ''))];
  for (const c of candidates) {
    if (!c) continue;
    try {
      const obj = JSON.parse(c) as Record<string, unknown>;
      if (obj && typeof obj === 'object' && ('answer' in obj || 'explanation' in obj)) {
        const qt = String(obj.questionType ?? 'unknown') as QuestionType;
        const conf = String(obj.confidence ?? 'medium').toLowerCase() as Confidence;
        const answer = Array.isArray(obj.answer)
          ? obj.answer.filter((entry): entry is string => typeof entry === 'string')
            .map((entry) => entry.trim()).filter(Boolean).join('\n')
          : String(obj.answer ?? '').trim();
        const answerText = obj.answerText == null ? '' : String(obj.answerText).trim();
        return {
          questionType: QUESTION_TYPES.includes(qt) ? qt : 'unknown',
          answer,
          answerText: answerText || undefined,
          explanation: String(obj.explanation ?? '').trim(),
          confidence: CONFIDENCES.includes(conf) ? conf : 'medium',
        };
      }
    } catch {
      /* try next candidate */
    }
  }
  // Could not parse: show the raw text instead of crashing.
  return {
    questionType: 'unknown',
    answer: '',
    explanation: trimmed,
    confidence: 'low',
    rawText: trimmed || '(empty reply)',
  };
}

/* ------------------------------------------------------------------ */
/* Anthropic (Claude)                                                  */
/* ------------------------------------------------------------------ */

const ANTHROPIC_URL = 'https://api.anthropic.com/v1';

function anthropicHeaders(apiKey: string): HeadersInit {
  return {
    'content-type': 'application/json',
    'x-api-key': apiKey,
    'anthropic-version': '2023-06-01',
    'anthropic-dangerous-direct-browser-access': 'true',
  };
}

/** Models from the 4.6 generation onward accept output_config.effort. */
function claudeSupportsEffort(model: string): boolean {
  return /^claude-(opus|sonnet|haiku|fable|mythos)-(4-[6-9]|[5-9])/.test(model);
}

const anthropicProvider: AIProvider = {
  async solve(req, apiKey, model) {
    const body: Record<string, unknown> = {
      model,
      max_tokens: req.mode === 'fast' ? 4096 : 16000,
      system: buildSystemPrompt(req.mode, req.answerLanguage),
      messages: [
        {
          role: 'user',
          content: req.kind === 'text' ? buildUserText(req) : [
            { type: 'image', source: { type: 'base64', media_type: req.mimeType, data: req.imageBase64 } },
            { type: 'text', text: buildUserText(req) },
          ],
        },
      ],
    };
    if (claudeSupportsEffort(model)) {
      body.output_config = { effort: req.mode === 'fast' ? 'low' : 'high' };
    }
    const res = await request(
      `${ANTHROPIC_URL}/messages`,
      { method: 'POST', headers: anthropicHeaders(apiKey), body: JSON.stringify(body) },
      TIMEOUT_MS[req.mode],
    );
    if (res.status !== 200) throw mapHttpError(res);
    const data = res.json as {
      stop_reason?: string;
      content?: Array<{ type: string; text?: string }>;
    };
    if (data?.stop_reason === 'refusal') throw new AIError('refused');
    const text = (data?.content ?? [])
      .filter((b) => b.type === 'text' && typeof b.text === 'string')
      .map((b) => b.text)
      .join('\n');
    return parseSolveResult(text);
  },
  async testConnection(apiKey) {
    const res = await request(
      `${ANTHROPIC_URL}/models?limit=1`,
      { method: 'GET', headers: anthropicHeaders(apiKey) },
      15_000,
    );
    if (res.status !== 200) throw mapHttpError(res);
    return true;
  },
};

/* ------------------------------------------------------------------ */
/* OpenAI and OpenAI-compatible                                        */
/* ------------------------------------------------------------------ */

function normalizeBaseUrl(baseUrl: string): string {
  const trimmed = baseUrl.trim().replace(/\/+$/, '');
  try {
    const u = new URL(trimmed);
    if (u.protocol !== 'https:' && u.protocol !== 'http:') throw new Error();
  } catch {
    throw new AIError('bad_base_url', baseUrl);
  }
  return trimmed.replace(/\/chat\/completions$/, '');
}

function makeOpenAIProvider(getBaseUrl: () => string, official: boolean): AIProvider {
  const headers = (apiKey: string): HeadersInit => {
    const h: Record<string, string> = { 'content-type': 'application/json' };
    if (apiKey) h.authorization = `Bearer ${apiKey}`;
    return h;
  };
  return {
    async solve(req, apiKey, model) {
      const base = normalizeBaseUrl(getBaseUrl());
      const maxTokens = req.mode === 'fast' ? 4096 : 16000;
      const body: Record<string, unknown> = {
        model,
        messages: [
          { role: 'system', content: buildSystemPrompt(req.mode, req.answerLanguage) },
          {
            role: 'user',
            content: req.kind === 'text' ? buildUserText(req) : [
              { type: 'text', text: buildUserText(req) },
              {
                type: 'image_url',
                image_url: { url: `data:${req.mimeType};base64,${req.imageBase64}`, detail: 'high' },
              },
            ],
          },
        ],
      };
      if (official) {
        body.max_completion_tokens = maxTokens;
        body.response_format = { type: 'json_object' };
        if (/^(gpt-5|o\d)/.test(model)) body.reasoning_effort = req.mode === 'fast' ? 'low' : 'high';
      } else {
        body.max_tokens = maxTokens;
      }
      const res = await request(
        `${base}/chat/completions`,
        { method: 'POST', headers: headers(apiKey), body: JSON.stringify(body) },
        TIMEOUT_MS[req.mode],
      );
      if (res.status !== 200) throw mapHttpError(res);
      const data = res.json as {
        choices?: Array<{
          finish_reason?: string;
          message?: { content?: string | Array<{ type: string; text?: string }>; refusal?: string | null };
        }>;
      };
      const msg = data?.choices?.[0]?.message;
      if (msg?.refusal) throw new AIError('refused', msg.refusal);
      const content = msg?.content;
      const text = Array.isArray(content)
        ? content.map((p) => p.text ?? '').join('\n')
        : (content ?? '');
      return parseSolveResult(text);
    },
    async testConnection(apiKey) {
      const base = normalizeBaseUrl(getBaseUrl());
      const res = await request(`${base}/models`, { method: 'GET', headers: headers(apiKey) }, 15_000);
      if (res.status !== 200) throw mapHttpError(res);
      return true;
    },
  };
}

/* ------------------------------------------------------------------ */
/* Google Gemini                                                       */
/* ------------------------------------------------------------------ */

const GEMINI_URL = 'https://generativelanguage.googleapis.com/v1beta';

const geminiProvider: AIProvider = {
  async solve(req, apiKey, model) {
    const body = {
      systemInstruction: { parts: [{ text: buildSystemPrompt(req.mode, req.answerLanguage) }] },
      contents: [
        {
          role: 'user',
          parts: req.kind === 'text' ? [{ text: buildUserText(req) }] : [
            { inline_data: { mime_type: req.mimeType, data: req.imageBase64 } },
            { text: buildUserText(req) },
          ],
        },
      ],
      generationConfig: {
        responseMimeType: 'application/json',
        maxOutputTokens: req.mode === 'fast' ? 4096 : 16000,
      },
    };
    const res = await request(
      `${GEMINI_URL}/models/${encodeURIComponent(model.replace(/^models\//, ''))}:generateContent`,
      {
        method: 'POST',
        headers: { 'content-type': 'application/json', 'x-goog-api-key': apiKey },
        body: JSON.stringify(body),
      },
      TIMEOUT_MS[req.mode],
    );
    if (res.status !== 200) throw mapHttpError(res);
    const data = res.json as {
      promptFeedback?: { blockReason?: string };
      candidates?: Array<{ finishReason?: string; content?: { parts?: Array<{ text?: string; thought?: boolean }> } }>;
    };
    if (data?.promptFeedback?.blockReason) throw new AIError('refused', data.promptFeedback.blockReason);
    const cand = data?.candidates?.[0];
    if (cand?.finishReason === 'SAFETY') throw new AIError('refused', 'SAFETY');
    const text = (cand?.content?.parts ?? [])
      .filter((p) => !p.thought)
      .map((p) => p.text ?? '')
      .join('\n');
    return parseSolveResult(text);
  },
  async testConnection(apiKey) {
    const res = await request(
      `${GEMINI_URL}/models?pageSize=1`,
      { method: 'GET', headers: { 'x-goog-api-key': apiKey } },
      15_000,
    );
    if (res.status !== 200) throw mapHttpError(res);
    return true;
  },
};

/* ------------------------------------------------------------------ */
/* Factory                                                             */
/* ------------------------------------------------------------------ */

export function getProvider(provider: Provider, baseUrl = ''): AIProvider {
  switch (provider) {
    case 'agentrouter':
      return makeOpenAIProvider(() => AGENTROUTER_BASE_URL, false);
    case 'anthropic':
      return anthropicProvider;
    case 'openai':
      return makeOpenAIProvider(() => 'https://api.openai.com/v1', true);
    case 'openai_compatible':
      return makeOpenAIProvider(() => baseUrl, false);
    case 'gemini':
      return geminiProvider;
  }
}

/** Origin pattern to request as an optional host permission for a custom base URL. */
export function originPattern(baseUrl: string): string {
  const u = new URL(normalizeBaseUrl(baseUrl));
  return `${u.protocol}//${u.host}/*`;
}

/** List model ids from an OpenAI-style GET /models endpoint (Agent Router, OpenAI, compatible servers). */
export async function listOpenAIModels(baseUrl: string, apiKey: string): Promise<string[]> {
  const base = normalizeBaseUrl(baseUrl);
  const headers: Record<string, string> = {};
  if (apiKey) headers.authorization = `Bearer ${apiKey}`;
  const res = await request(`${base}/models`, { method: 'GET', headers }, 15_000);
  if (res.status !== 200) throw mapHttpError(res);
  const data = res.json as { data?: Array<{ id?: string }> };
  return (data?.data ?? [])
    .map((m) => m.id ?? '')
    .filter(Boolean)
    .sort((a, b) => a.localeCompare(b));
}

/** List the model ids available to this key, for any provider. */
export async function listModels(provider: Provider, baseUrl: string, apiKey: string): Promise<string[]> {
  if (provider === 'agentrouter') return listOpenAIModels(AGENTROUTER_BASE_URL, apiKey);
  if (provider === 'openai') return listOpenAIModels('https://api.openai.com/v1', apiKey);
  if (provider === 'openai_compatible') return listOpenAIModels(baseUrl, apiKey);
  if (provider === 'anthropic') {
    const res = await request(`${ANTHROPIC_URL}/models?limit=100`, { method: 'GET', headers: anthropicHeaders(apiKey) }, 15_000);
    if (res.status !== 200) throw mapHttpError(res);
    const data = res.json as { data?: Array<{ id?: string }> };
    return (data?.data ?? []).map((m) => m.id ?? '').filter(Boolean);
  }
  // Gemini: keep only models that can answer generateContent requests.
  const res = await request(`${GEMINI_URL}/models?pageSize=1000`, { method: 'GET', headers: { 'x-goog-api-key': apiKey } }, 15_000);
  if (res.status !== 200) throw mapHttpError(res);
  const data = res.json as { models?: Array<{ name?: string; supportedGenerationMethods?: string[] }> };
  return (data?.models ?? [])
    .filter((m) => m.supportedGenerationMethods?.includes('generateContent'))
    .map((m) => (m.name ?? '').replace(/^models\//, ''))
    .filter((id) => id && !/embedding|aqa|imagen|veo|tts|audio|live|image-generation/i.test(id))
    .sort((a, b) => b.localeCompare(a));
}

// Match whole name segments only ("gemini" contains "mini").
const FAST_HINT = /(^|[-_/.:])(flash|mini|haiku|lite|small|fast|nano)($|[-_/.:])/i;
const STRONG_HINT = /pro|opus|sonnet|fable|large|max|gpt-5(?!.*(mini|nano))|gpt-6(?!.*(mini|nano))/i;

/** Pick a sensible default model for a mode from a fetched list. */
export function pickModel(list: string[], mode: Mode): string {
  const usable = list.filter((m) => !/embed|whisper|tts|dall-e|moderation|transcribe|realtime|audio|search/i.test(m));
  const pool = usable.length ? usable : list;
  const hit = mode === 'fast' ? pool.find((m) => FAST_HINT.test(m)) : pool.find((m) => STRONG_HINT.test(m) && !FAST_HINT.test(m));
  return hit ?? pool[0] ?? '';
}
