import type { Lang } from '../../types';
import { t } from '../../lib/i18n';

interface Props {
  lang: Lang;
  enabled: boolean;
  configured: boolean;
  busy: boolean;
  onSolve: () => void;
  onOpenSettings: () => void;
}

export default function SolveButton({ lang, enabled, configured, busy, onSolve, onOpenSettings }: Props) {
  const label = !enabled ? t(lang, 'solveDisabled') : !configured ? t(lang, 'solveNeedKey') : t(lang, 'solve');
  return (
    <button
      type="button"
      disabled={!enabled || busy}
      onClick={configured ? onSolve : onOpenSettings}
      className="qh-gradient flex w-full items-center justify-center gap-3 rounded-2xl px-4 py-3.5 text-base font-semibold text-white shadow-lg shadow-purple-900/30 transition hover:brightness-110 active:scale-[0.99] disabled:cursor-not-allowed disabled:opacity-50"
    >
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" aria-hidden>
        <path d="M3 7V5a2 2 0 0 1 2-2h2M17 3h2a2 2 0 0 1 2 2v2M21 17v2a2 2 0 0 1-2 2h-2M7 21H5a2 2 0 0 1-2-2v-2" />
        <path d="M8 12h8M12 8v8" />
      </svg>
      <span>{label}</span>
      {enabled && configured && (
        <kbd className="rounded-md bg-white/20 px-1.5 py-0.5 text-[11px] font-medium">Alt + Q</kbd>
      )}
    </button>
  );
}
