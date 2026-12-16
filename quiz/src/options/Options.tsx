import { useEffect, useRef, useState, type ReactNode } from 'react';
import type { Lang, Provider, ResultDisplay, Settings } from '../types';
import { errorText, t, type I18nKey } from '../lib/i18n';
import { AIError, getProvider, listModels, originPattern, pickModel, toAIError } from '../lib/ai-client';
import {
  MODEL_SUGGESTIONS,
  clearHistory,
  getSettings,
  saveSettings,
  setPrefs,
} from '../lib/storage';
import { useDocumentPrefs, useStore } from '../lib/useStore';

const PROVIDERS: Array<{ id: Provider; label: string }> = [
  { id: 'agentrouter', label: 'Agent Router (agentrouter.org)' },
  { id: 'anthropic', label: 'Anthropic (Claude)' },
  { id: 'openai', label: 'OpenAI' },
  { id: 'gemini', label: 'Google Gemini' },
  { id: 'openai_compatible', label: 'OpenAI-compatible (Base URL tùy ý)' },
];

type Notice = { kind: 'ok' | 'error' | 'info'; text: string } | null;

function Card({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="rounded-2xl border border-line bg-card p-5">
      <h2 className="mb-4 text-sm font-semibold uppercase tracking-wide text-muted">{title}</h2>
      <div className="space-y-4">{children}</div>
    </section>
  );
}

function Field({ label, hint, htmlFor, children }: { label: string; hint?: string; htmlFor?: string; children: ReactNode }) {
  return (
    <div>
      <label htmlFor={htmlFor} className="mb-1.5 block text-sm font-medium">
        {label}
      </label>
      {children}
      {hint && <p className="mt-1.5 text-xs text-muted">{hint}</p>}
    </div>
  );
}

const inputCls =
  'w-full rounded-xl border border-line bg-bg px-3 py-2 text-sm text-fg outline-none transition-colors focus:border-accent2';
const btnCls =
  'rounded-xl border border-line px-3 py-2 text-sm font-semibold transition-colors hover:border-accent2 disabled:cursor-not-allowed disabled:opacity-50';

function NoticeLine({ notice }: { notice: Notice }) {
  if (!notice) return null;
  const color = notice.kind === 'ok' ? 'text-green-500' : notice.kind === 'error' ? 'text-red-500' : 'text-muted';
  return (
    <p className={`text-sm ${color}`} role={notice.kind === 'error' ? 'alert' : 'status'}>
      {notice.text}
    </p>
  );
}

/** Ensure we may call a custom base URL (optional host permission, needs a user click). */
async function ensureBaseUrlPermission(s: Settings): Promise<void> {
  if (s.provider !== 'openai_compatible') return;
  const origins = [originPattern(s.baseUrl)];
  if (await chrome.permissions.contains({ origins })) return;
  const granted = await chrome.permissions.request({ origins });
  if (!granted) throw new AIError('permission_denied');
}

export default function Options() {
  const { loaded, prefs } = useStore();
  useDocumentPrefs(prefs);
  const lang: Lang = prefs.uiLang;
  const tr = (k: I18nKey) => t(lang, k);

  const [s, setS] = useState<Settings | null>(null);
  const [showKey, setShowKey] = useState(false);
  const [testing, setTesting] = useState(false);
  const [loadingModels, setLoadingModels] = useState(false);
  const [models, setModels] = useState<string[]>([]);
  const [connNotice, setConnNotice] = useState<Notice>(null);
  const [saveNotice, setSaveNotice] = useState<Notice>(null);
  const [dataNotice, setDataNotice] = useState<Notice>(null);
  const saveTimer = useRef<number>();

  useEffect(() => {
    void getSettings().then(setS);
  }, []);

  useEffect(() => {
    setModels([]);
    setConnNotice(null);
  }, [s?.provider]);

  if (!loaded || !s) return <div className="min-h-screen bg-bg" />;

  const provider = s.provider;
  const update = (patch: Partial<Settings>) => setS({ ...s, ...patch });
  const setKey = (v: string) => update({ apiKeys: { ...s.apiKeys, [provider]: v } });
  const setModel = (mode: 'fast' | 'accurate', v: string) =>
    update({ models: { ...s.models, [provider]: { ...s.models[provider], [mode]: v } } });
  const suggestions = Array.from(new Set([...models, ...MODEL_SUGGESTIONS[provider]]));

  const persist = async (next: Settings) => {
    const clean: Settings = {
      ...next,
      baseUrl: next.baseUrl.trim(),
      apiKeys: { ...next.apiKeys, [next.provider]: next.apiKeys[next.provider].trim() },
    };
    await saveSettings(clean);
    setS(clean);
    return clean;
  };

  const save = async () => {
    try {
      await ensureBaseUrlPermission(s);
      await persist(s);
      setSaveNotice({ kind: 'ok', text: `✓ ${tr('optSaved')}` });
    } catch (e) {
      setSaveNotice({ kind: 'error', text: errorText(lang, toAIError(e).code) });
    }
    window.clearTimeout(saveTimer.current);
    saveTimer.current = window.setTimeout(() => setSaveNotice(null), 2500);
  };

  const test = async () => {
    setTesting(true);
    setConnNotice({ kind: 'info', text: tr('optTesting') });
    try {
      await ensureBaseUrlPermission(s);
      const saved = await persist(s);
      await getProvider(saved.provider, saved.baseUrl).testConnection(saved.apiKeys[saved.provider]);
      setConnNotice({ kind: 'ok', text: `✓ ${tr('optTestOk')}` });
    } catch (e) {
      const err = toAIError(e);
      setConnNotice({ kind: 'error', text: `${errorText(lang, err.code)}${err.detail ? ` (${err.detail.slice(0, 160)})` : ''}` });
    } finally {
      setTesting(false);
    }
  };

  const loadModels = async () => {
    setLoadingModels(true);
    try {
      await ensureBaseUrlPermission(s);
      const saved = await persist(s);
      const list = await listModels(saved.provider, saved.baseUrl, saved.apiKeys[saved.provider]);
      setModels(list);
      if (list.length) {
        // Replace empty or unknown model names with valid ones from the list, then save.
        const cur = saved.models[saved.provider];
        const fix = (m: string, mode: 'fast' | 'accurate') => (m && list.includes(m) ? m : pickModel(list, mode));
        await persist({
          ...saved,
          models: { ...saved.models, [saved.provider]: { fast: fix(cur.fast, 'fast'), accurate: fix(cur.accurate, 'accurate') } },
        });
      }
      setConnNotice({ kind: 'ok', text: tr('optModelsLoaded').replace('{n}', String(list.length)) });
    } catch (e) {
      const err = toAIError(e);
      setConnNotice({ kind: 'error', text: `${errorText(lang, err.code)}${err.detail ? ` (${err.detail.slice(0, 160)})` : ''}` });
    } finally {
      setLoadingModels(false);
    }
  };

  const clearKey = async () => {
    if (!confirm(tr('optConfirmClearKey'))) return;
    const next = { ...s, apiKeys: { ...s.apiKeys, [provider]: '' } };
    await persist(next);
    setDataNotice({ kind: 'ok', text: tr('optKeyCleared') });
  };

  const wipeHistory = async () => {
    if (!confirm(tr('optConfirmClearHistory'))) return;
    await clearHistory();
    setDataNotice({ kind: 'ok', text: tr('optHistoryCleared') });
  };

  return (
    <div className="min-h-screen bg-bg text-fg">
      <div className="mx-auto max-w-2xl space-y-5 px-4 py-8">
        <header className="flex items-center gap-3">
          <div className="qh-gradient grid h-10 w-10 place-items-center rounded-xl text-lg font-bold text-white">Q</div>
          <h1 className="flex-1 text-xl font-bold">{tr('optTitle')}</h1>
          <button type="button" className={btnCls} onClick={() => void setPrefs({ uiLang: lang === 'vi' ? 'en' : 'vi' })}>
            {lang === 'vi' ? 'VI' : 'EN'}
          </button>
          <button
            type="button"
            className={btnCls}
            onClick={() => void setPrefs({ theme: prefs.theme === 'dark' ? 'light' : 'dark' })}
            aria-label={tr('toggleTheme')}
          >
            {prefs.theme === 'dark' ? '🌙' : '☀️'}
          </button>
        </header>

        <Card title={tr('optProvider')}>
          <Field label={tr('optProvider')} htmlFor="provider">
            <select
              id="provider"
              className={inputCls}
              value={provider}
              onChange={(e) => update({ provider: e.target.value as Provider })}
            >
              {PROVIDERS.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.label}
                </option>
              ))}
            </select>
          </Field>

          {provider === 'openai_compatible' && (
            <Field label={tr('optBaseUrl')} hint={tr('optBaseUrlHint')} htmlFor="baseurl">
              <input
                id="baseurl"
                className={inputCls}
                value={s.baseUrl}
                placeholder="https://…/v1"
                onChange={(e) => update({ baseUrl: e.target.value })}
              />
            </Field>
          )}

          <Field
            label={tr('optApiKey')}
            hint={provider === 'agentrouter' ? `${tr('optAgentRouterHint')}. ${tr('optApiKeyHint')}` : tr('optApiKeyHint')}
            htmlFor="apikey"
          >
            <div className="flex gap-2">
              <input
                id="apikey"
                type={showKey ? 'text' : 'password'}
                autoComplete="off"
                spellCheck={false}
                className={`${inputCls} font-mono`}
                value={s.apiKeys[provider]}
                placeholder="sk-…"
                onChange={(e) => setKey(e.target.value)}
              />
              <button type="button" className={btnCls} onClick={() => setShowKey((v) => !v)}>
                {showKey ? tr('optHide') : tr('optShow')}
              </button>
            </div>
          </Field>

          <div className="flex flex-wrap items-center gap-2">
            <button type="button" className={`${btnCls} qh-gradient border-transparent text-white`} disabled={testing} onClick={() => void test()}>
              {testing ? tr('optTesting') : tr('optTest')}
            </button>
            <button type="button" className={btnCls} disabled={loadingModels} onClick={() => void loadModels()}>
              {loadingModels ? tr('optLoadingModels') : tr('optLoadModels')}
            </button>
          </div>
          <NoticeLine notice={connNotice} />
        </Card>

        <Card title={tr('optModels')}>
          <datalist id="model-suggestions">
            {suggestions.map((m) => (
              <option key={m} value={m} />
            ))}
          </datalist>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={`⚡ ${tr('optModelFast')}`} htmlFor="model-fast">
              <input
                id="model-fast"
                list="model-suggestions"
                className={`${inputCls} font-mono`}
                value={s.models[provider].fast}
                onChange={(e) => setModel('fast', e.target.value)}
              />
              {models.length > 0 && (
                <select
                  aria-label={tr('optPickFromList')}
                  className={`${inputCls} mt-2`}
                  value={models.includes(s.models[provider].fast) ? s.models[provider].fast : ''}
                  onChange={(e) => e.target.value && setModel('fast', e.target.value)}
                >
                  <option value="">{tr('optPickFromList')}</option>
                  {models.map((m) => (
                    <option key={m} value={m}>
                      {m}
                    </option>
                  ))}
                </select>
              )}
            </Field>
            <Field label={`🎯 ${tr('optModelAccurate')}`} htmlFor="model-accurate">
              <input
                id="model-accurate"
                list="model-suggestions"
                className={`${inputCls} font-mono`}
                value={s.models[provider].accurate}
                onChange={(e) => setModel('accurate', e.target.value)}
              />
              {models.length > 0 && (
                <select
                  aria-label={tr('optPickFromList')}
                  className={`${inputCls} mt-2`}
                  value={models.includes(s.models[provider].accurate) ? s.models[provider].accurate : ''}
                  onChange={(e) => e.target.value && setModel('accurate', e.target.value)}
                >
                  <option value="">{tr('optPickFromList')}</option>
                  {models.map((m) => (
                    <option key={m} value={m}>
                      {m}
                    </option>
                  ))}
                </select>
              )}
            </Field>
          </div>
          <p className="text-xs text-muted">{tr('optModelHint')}</p>

          <Field label={tr('optAnswerLang')} htmlFor="answer-lang">
            <select
              id="answer-lang"
              className={inputCls}
              value={s.answerLanguage}
              onChange={(e) => update({ answerLanguage: e.target.value as Lang })}
            >
              <option value="vi">{tr('langVi')}</option>
              <option value="en">{tr('langEn')}</option>
            </select>
          </Field>
        </Card>

        <Card title={tr('optDisplay')}>
          <div className="space-y-2" role="radiogroup" aria-label={tr('optDisplay')}>
            {(
              [
                ['corner', tr('optDisplayCorner')],
                ['near', tr('optDisplayNear')],
              ] as Array<[ResultDisplay, string]>
            ).map(([id, label]) => (
              <label
                key={id}
                className={`flex cursor-pointer items-center gap-3 rounded-xl border px-3 py-2.5 text-sm ${
                  s.resultDisplay === id ? 'border-accent2' : 'border-line'
                }`}
              >
                <input
                  type="radio"
                  name="display"
                  className="accent-purple-600"
                  checked={s.resultDisplay === id}
                  onChange={() => update({ resultDisplay: id })}
                />
                {label}
              </label>
            ))}
          </div>
          <p className="text-xs text-muted">{tr('optDisplayHint')}</p>
        </Card>

        <div className="flex items-center gap-3">
          <button type="button" className={`${btnCls} qh-gradient border-transparent px-5 text-white`} onClick={() => void save()}>
            {tr('optSave')}
          </button>
          <NoticeLine notice={saveNotice} />
        </div>

        <Card title={tr('optDanger')}>
          <div className="flex flex-wrap gap-2">
            <button type="button" className={btnCls} onClick={() => void wipeHistory()}>
              {tr('optClearHistory')}
            </button>
            <button type="button" className={`${btnCls} text-red-500`} onClick={() => void clearKey()}>
              {tr('optClearKey')}
            </button>
          </div>
          <NoticeLine notice={dataNotice} />
          <p className="text-xs text-muted">{tr('optPrivacy')}</p>
        </Card>
      </div>
    </div>
  );
}
