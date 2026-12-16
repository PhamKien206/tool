import type { Lang, Mode } from '../../types';
import { t } from '../../lib/i18n';

interface Props {
  lang: Lang;
  mode: Mode;
  onChange: (m: Mode) => void;
}

export default function ModeSelector({ lang, mode, onChange }: Props) {
  const options: Array<{ id: Mode; label: string; desc: string }> = [
    { id: 'fast', label: t(lang, 'modeFast'), desc: t(lang, 'modeFastDesc') },
    { id: 'accurate', label: t(lang, 'modeAccurate'), desc: t(lang, 'modeAccurateDesc') },
  ];
  return (
    <div role="radiogroup" aria-label={t(lang, 'mode')} className="grid grid-cols-2 gap-1 rounded-2xl border border-line bg-card p-1">
      {options.map((o) => {
        const active = o.id === mode;
        return (
          <button
            key={o.id}
            type="button"
            role="radio"
            aria-checked={active}
            onClick={() => onChange(o.id)}
            className={`rounded-xl px-3 py-2 text-left transition-colors ${
              active ? 'qh-gradient text-white shadow' : 'text-fg hover:bg-line/40'
            }`}
          >
            <div className="text-sm font-semibold">
              {o.id === 'fast' ? '⚡ ' : '🎯 '}
              {o.label}
            </div>
            <div className={`text-[11px] ${active ? 'text-white/80' : 'text-muted'}`}>{o.desc}</div>
          </button>
        );
      })}
    </div>
  );
}
