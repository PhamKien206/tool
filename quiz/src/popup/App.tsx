import { useState } from 'react';
import type { Mode, StartResponse } from '../types';
import { t } from '../lib/i18n';
import { isConfigured, setPrefs, setStatus } from '../lib/storage';
import { useDocumentPrefs, useStore } from '../lib/useStore';
import Header from './components/Header';
import UsageCard from './components/UsageCard';
import ModeSelector from './components/ModeSelector';
import SolveButton from './components/SolveButton';
import ResultPanel from './components/ResultPanel';

export default function App() {
  const { loaded, prefs, settings, usage, history, status } = useStore();
  const [starting, setStarting] = useState(false);
  useDocumentPrefs(prefs);

  const lang = prefs.uiLang;
  const configured = isConfigured(settings);

  const openSettings = () => {
    void chrome.runtime.openOptionsPage();
    window.close();
  };

  const solve = async (source?: 'image') => {
    setStarting(true);
    try {
      const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
      if (tab?.id == null) return;
      const res = (await chrome.runtime.sendMessage({ type: 'QH_START', tabId: tab.id, source })) as StartResponse | undefined;
      if (res?.ok) window.close();
    } finally {
      setStarting(false);
    }
  };

  const setMode = (mode: Mode) => void setPrefs({ mode });

  const toggleEnabled = async () => {
    if (status.state === 'error') await setStatus({ state: 'idle' });
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    const res = (await chrome.runtime.sendMessage({ type: 'QH_TOGGLE', tabId: tab?.id })) as StartResponse | undefined;
    if (res?.ok) window.close();
  };

  if (!loaded) return <div className="h-[420px] w-[360px] bg-bg" />;

  return (
    <div className="flex w-[360px] flex-col gap-3 bg-bg p-4 text-fg">
      <Header
        prefs={prefs}
        status={status}
        configured={configured}
        onToggleLang={() => void setPrefs({ uiLang: lang === 'vi' ? 'en' : 'vi' })}
        onToggleTheme={() => void setPrefs({ theme: prefs.theme === 'dark' ? 'light' : 'dark' })}
        onToggleEnabled={() => void toggleEnabled()}
      />
      <UsageCard lang={lang} usage={usage} onOpenSettings={openSettings} />
      <ModeSelector lang={lang} mode={prefs.mode} onChange={setMode} />
      <SolveButton
        lang={lang}
        enabled={prefs.enabled}
        configured={configured}
        busy={starting || status.state === 'processing'}
        onSolve={() => void solve()}
        onOpenSettings={openSettings}
      />
      {prefs.enabled && configured && (
        <button
          type="button"
          disabled={starting || status.state === 'processing'}
          onClick={() => void solve('image')}
          className="self-center text-xs text-muted underline-offset-2 hover:text-fg hover:underline disabled:opacity-50"
        >
          {t(lang, 'solveImage')}
        </button>
      )}
      <ResultPanel lang={lang} status={status} history={history} />
      <footer className="flex items-center justify-between text-[11px] text-muted">
        <span>
          <kbd className="rounded border border-line px-1">Alt+Q</kbd> {t(lang, 'footerSolve')} ·{' '}
          <kbd className="rounded border border-line px-1">Alt+X</kbd> {t(lang, 'footerToggle')}
        </span>
        <button
          type="button"
          className="underline-offset-2 hover:text-fg hover:underline"
          onClick={() => void chrome.tabs.create({ url: 'chrome://extensions/shortcuts' })}
        >
          {t(lang, 'changeShortcuts')}
        </button>
      </footer>
    </div>
  );
}
