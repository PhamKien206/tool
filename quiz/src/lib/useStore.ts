import { useEffect, useState } from 'react';
import type { HistoryItem, Prefs, Settings, Status, Usage } from '../types';
import {
  DEFAULT_PREFS,
  DEFAULT_SETTINGS,
  DEFAULT_STATUS,
  getHistory,
  getPrefs,
  getSettings,
  getStatus,
  getUsage,
} from './storage';

export interface StoreState {
  loaded: boolean;
  prefs: Prefs;
  settings: Settings;
  usage: Usage;
  history: HistoryItem[];
  status: Status;
}

/** Live view of chrome.storage.local for the popup / options pages. */
export function useStore(): StoreState {
  const [state, setState] = useState<StoreState>({
    loaded: false,
    prefs: DEFAULT_PREFS,
    settings: DEFAULT_SETTINGS,
    usage: { day: '', today: 0, total: 0 },
    history: [],
    status: DEFAULT_STATUS,
  });

  useEffect(() => {
    let alive = true;
    const load = async () => {
      const [prefs, settings, usage, history, status] = await Promise.all([
        getPrefs(),
        getSettings(),
        getUsage(),
        getHistory(),
        getStatus(),
      ]);
      if (alive) setState({ loaded: true, prefs, settings, usage, history, status });
    };
    void load();
    const onChange = (_: unknown, area: string) => {
      if (area === 'local') void load();
    };
    chrome.storage.onChanged.addListener(onChange);
    return () => {
      alive = false;
      chrome.storage.onChanged.removeListener(onChange);
    };
  }, []);

  return state;
}

/** Apply theme + lang to <html>. */
export function useDocumentPrefs(prefs: Prefs): void {
  useEffect(() => {
    document.documentElement.classList.toggle('dark', prefs.theme === 'dark');
    document.documentElement.lang = prefs.uiLang;
  }, [prefs.theme, prefs.uiLang]);
}
