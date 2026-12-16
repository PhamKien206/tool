import type { HistoryItem, Prefs, Provider, Settings, Status, Usage } from '../types';

export const HISTORY_LIMIT = 10;

export const AGENTROUTER_BASE_URL = 'https://agentrouter.org/v1';

export const DEFAULT_MODELS: Settings['models'] = {
  agentrouter: { fast: 'gpt-5.6-sol', accurate: 'gpt-6-astra' },
  anthropic: { fast: 'claude-haiku-5-5', accurate: 'claude-opus-5-5' },
  openai: { fast: 'gpt-5-mini', accurate: 'gpt-5' },
  gemini: { fast: 'gemini-2.5-flash', accurate: 'gemini-2.5-pro' },
  openai_compatible: { fast: '', accurate: '' },
};

/** Suggestions shown in the model input (user may type anything). */
export const MODEL_SUGGESTIONS: Record<Provider, string[]> = {
  agentrouter: ['gpt-5.6-sol', 'gpt-6-astra', 'glm-5.3', 'deepseek-v4-flash'],
  anthropic: ['claude-haiku-5-5', 'claude-sonnet-5-5', 'claude-opus-5-5', 'claude-fable-5-2'],
  openai: ['gpt-5-mini', 'gpt-5', 'gpt-4o-mini', 'gpt-4o'],
  gemini: ['gemini-2.5-flash', 'gemini-2.5-pro', 'gemini-2.0-flash'],
  openai_compatible: [],
};

export const DEFAULT_SETTINGS: Settings = {
  provider: 'agentrouter',
  apiKeys: { agentrouter: '', anthropic: '', openai: '', gemini: '', openai_compatible: '' },
  baseUrl: '',
  models: DEFAULT_MODELS,
  answerLanguage: 'vi',
  resultDisplay: 'corner',
};

export const DEFAULT_PREFS: Prefs = {
  uiLang: 'vi',
  theme: 'dark',
  mode: 'fast',
  enabled: true,
};

export const DEFAULT_STATUS: Status = { state: 'idle', updatedAt: 0 };

interface StoreShape {
  settings: Settings;
  prefs: Prefs;
  usage: Usage;
  history: HistoryItem[];
  status: Status;
}

export function todayKey(d = new Date()): string {
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${d.getFullYear()}-${m}-${day}`;
}

async function getKey<K extends keyof StoreShape>(key: K): Promise<StoreShape[K] | undefined> {
  const res = await chrome.storage.local.get(key);
  return res[key] as StoreShape[K] | undefined;
}

async function setKey<K extends keyof StoreShape>(key: K, value: StoreShape[K]): Promise<void> {
  await chrome.storage.local.set({ [key]: value });
}

export async function getSettings(): Promise<Settings> {
  const s = await getKey('settings');
  const agentrouter = { ...DEFAULT_MODELS.agentrouter, ...s?.models?.agentrouter };
  // Older installs can have the display names from the original defaults saved.
  if (agentrouter.fast === 'GPT-5.6-Sol') {
    agentrouter.fast = DEFAULT_MODELS.agentrouter.fast;
    if (agentrouter.accurate === 'GPT-6.2-Sol') agentrouter.accurate = DEFAULT_MODELS.agentrouter.accurate;
  }
  return {
    ...DEFAULT_SETTINGS,
    ...s,
    apiKeys: { ...DEFAULT_SETTINGS.apiKeys, ...s?.apiKeys },
    models: {
      agentrouter,
      anthropic: { ...DEFAULT_MODELS.anthropic, ...s?.models?.anthropic },
      openai: { ...DEFAULT_MODELS.openai, ...s?.models?.openai },
      gemini: { ...DEFAULT_MODELS.gemini, ...s?.models?.gemini },
      openai_compatible: { ...DEFAULT_MODELS.openai_compatible, ...s?.models?.openai_compatible },
    },
  };
}

export async function saveSettings(s: Settings): Promise<void> {
  await setKey('settings', s);
}

export async function getPrefs(): Promise<Prefs> {
  return { ...DEFAULT_PREFS, ...(await getKey('prefs')) };
}

export async function setPrefs(patch: Partial<Prefs>): Promise<Prefs> {
  const next = { ...(await getPrefs()), ...patch };
  await setKey('prefs', next);
  return next;
}

export async function getUsage(): Promise<Usage> {
  const u = await getKey('usage');
  const day = todayKey();
  if (!u) return { day, today: 0, total: 0 };
  return u.day === day ? u : { day, today: 0, total: u.total };
}

export async function incrementUsage(): Promise<Usage> {
  const u = await getUsage();
  const next: Usage = { day: u.day, today: u.today + 1, total: u.total + 1 };
  await setKey('usage', next);
  return next;
}

export async function getHistory(): Promise<HistoryItem[]> {
  return (await getKey('history')) ?? [];
}

export async function addHistory(item: HistoryItem): Promise<void> {
  const list = await getHistory();
  await setKey('history', [item, ...list].slice(0, HISTORY_LIMIT));
}

export async function clearHistory(): Promise<void> {
  await setKey('history', []);
}

export async function getStatus(): Promise<Status> {
  return (await getKey('status')) ?? DEFAULT_STATUS;
}

export async function setStatus(status: Omit<Status, 'updatedAt'>): Promise<void> {
  await setKey('status', { ...status, updatedAt: Date.now() });
}

export function hasApiKey(s: Settings): boolean {
  return s.apiKeys[s.provider].trim().length > 0;
}

/** Ready to call the AI: a key for hosted providers, a base URL for OpenAI-compatible (key optional, e.g. local servers). */
export function isConfigured(s: Settings): boolean {
  return s.provider === 'openai_compatible' ? s.baseUrl.trim().length > 0 : hasApiKey(s);
}
