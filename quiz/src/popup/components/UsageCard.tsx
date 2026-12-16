import type { Lang, Usage } from '../../types';
import { t } from '../../lib/i18n';

interface Props {
  lang: Lang;
  usage: Usage;
  onOpenSettings: () => void;
}

export default function UsageCard({ lang, usage, onOpenSettings }: Props) {
  return (
    <section className="flex items-center gap-3 rounded-2xl border border-line bg-card p-3">
      <div className="flex flex-1 gap-5">
        <div>
          <div className="text-[11px] uppercase tracking-wide text-muted">{t(lang, 'usageToday')}</div>
          <div className="text-lg font-bold tabular-nums">
            {usage.today} <span className="text-xs font-normal text-muted">{t(lang, 'usageUnit')}</span>
          </div>
        </div>
        <div>
          <div className="text-[11px] uppercase tracking-wide text-muted">{t(lang, 'usageTotal')}</div>
          <div className="text-lg font-bold tabular-nums">
            {usage.total} <span className="text-xs font-normal text-muted">{t(lang, 'usageUnit')}</span>
          </div>
        </div>
      </div>
      <button
        type="button"
        onClick={onOpenSettings}
        className="flex items-center gap-1.5 rounded-xl border border-line px-3 py-2 text-xs font-semibold hover:border-accent2"
      >
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden>
          <circle cx="12" cy="12" r="3" />
          <path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z" />
        </svg>
        {t(lang, 'settings')}
      </button>
    </section>
  );
}
