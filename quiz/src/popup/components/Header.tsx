import type { Lang, Prefs, Status } from '../../types';
import { t } from '../../lib/i18n';

interface Props {
  prefs: Prefs;
  status: Status;
  configured: boolean;
  onToggleLang: () => void;
  onToggleTheme: () => void;
  onToggleEnabled: () => void;
}

function statusInfo(lang: Lang, prefs: Prefs, status: Status, configured: boolean) {
  if (!prefs.enabled) return { color: 'bg-gray-500', label: t(lang, 'disabled') };
  if (!configured) return { color: 'bg-red-500', label: t(lang, 'noKey') };
  if (status.state === 'processing') return { color: 'bg-yellow-400 animate-pulse', label: t(lang, 'processing') };
  if (status.state === 'error') return { color: 'bg-red-500', label: t(lang, 'error') };
  return { color: 'bg-green-500', label: t(lang, 'ready') };
}

export default function Header({ prefs, status, configured, onToggleLang, onToggleTheme, onToggleEnabled }: Props) {
  const lang = prefs.uiLang;
  const s = statusInfo(lang, prefs, status, configured);
  const iconBtn =
    'h-8 min-w-8 px-2 rounded-lg border border-line bg-card text-xs font-semibold text-fg hover:border-accent2 transition-colors';

  return (
    <header className="flex items-center gap-2">
      <div className="qh-gradient grid h-9 w-9 shrink-0 place-items-center rounded-xl text-base font-bold text-white shadow">
        Q
      </div>
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-1.5">
          <span className="truncate text-[15px] font-semibold">{t(lang, 'appName')}</span>
          <span className="qh-gradient rounded-md px-1.5 py-px text-[10px] font-bold text-white">AI</span>
        </div>
        <div className="flex items-center gap-1.5 text-xs text-muted" role="status" aria-live="polite">
          <span className={`inline-block h-2 w-2 rounded-full ${s.color}`} aria-hidden />
          {s.label}
        </div>
      </div>

      <button type="button" className={iconBtn} onClick={onToggleLang} title={t(lang, 'toggleLang')}>
        {lang === 'vi' ? 'VI' : 'EN'}
      </button>

      <button
        type="button"
        className={`${iconBtn} grid place-items-center`}
        onClick={onToggleTheme}
        title={t(lang, 'toggleTheme')}
        aria-label={t(lang, 'toggleTheme')}
      >
        {prefs.theme === 'dark' ? (
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden>
            <path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z" />
          </svg>
        ) : (
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden>
            <circle cx="12" cy="12" r="4" />
            <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
          </svg>
        )}
      </button>

      <button
        type="button"
        role="switch"
        aria-checked={prefs.enabled}
        onClick={onToggleEnabled}
        title={t(lang, 'toggleEnabled')}
        className={`relative h-6 w-11 shrink-0 rounded-full transition-colors ${
          prefs.enabled ? 'qh-gradient' : 'bg-gray-500/50'
        }`}
      >
        <span
          className={`absolute top-0.5 h-5 w-5 rounded-full bg-white shadow transition-all ${
            prefs.enabled ? 'left-[22px]' : 'left-0.5'
          }`}
        />
        <span className="sr-only">{prefs.enabled ? t(lang, 'enable') : t(lang, 'disable')}</span>
      </button>
    </header>
  );
}
