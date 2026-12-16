import { useEffect, useState } from 'react';
import type { HistoryItem, Lang, SolveResult, Status } from '../../types';
import { confidenceText, errorText, questionTypeText, t } from '../../lib/i18n';

interface Props {
  lang: Lang;
  status: Status;
  history: HistoryItem[];
}

const CONF_CLASS: Record<SolveResult['confidence'], string> = {
  high: 'bg-green-500/15 text-green-500',
  medium: 'bg-yellow-500/15 text-yellow-500',
  low: 'bg-red-500/15 text-red-500',
};

export function answerToCopy(r: SolveResult): string {
  if (r.rawText) return r.rawText;
  return r.answerText && r.answerText !== r.answer ? `${r.answer} — ${r.answerText}` : r.answer;
}

function timeLabel(ts: number, lang: Lang): string {
  return new Date(ts).toLocaleTimeString(lang === 'vi' ? 'vi-VN' : 'en-US', { hour: '2-digit', minute: '2-digit' });
}

export default function ResultPanel({ lang, status, history }: Props) {
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [toast, setToast] = useState(false);

  // When a new result arrives, jump to it.
  const latestId = history[0]?.id ?? null;
  useEffect(() => setSelectedId(latestId), [latestId]);

  const item = history.find((h) => h.id === selectedId) ?? history[0];
  const processing = status.state === 'processing';
  const showError = status.state === 'error' && status.errorCode && status.errorCode !== 'no_key';

  const copy = async () => {
    if (!item) return;
    try {
      await navigator.clipboard.writeText(answerToCopy(item.result));
      setToast(true);
      setTimeout(() => setToast(false), 1400);
    } catch {
      /* clipboard unavailable */
    }
  };

  const badge = processing
    ? { cls: 'bg-yellow-500/15 text-yellow-500', label: t(lang, 'processing') }
    : showError
      ? { cls: 'bg-red-500/15 text-red-500', label: t(lang, 'error') }
      : item
        ? { cls: CONF_CLASS[item.result.confidence], label: `${t(lang, 'confidence')}: ${confidenceText(lang, item.result.confidence)}` }
        : null;

  return (
    <section className="relative rounded-2xl border border-line bg-card p-3">
      <div className="mb-2 flex items-center justify-between">
        <h2 className="text-sm font-semibold">{t(lang, 'result')}</h2>
        {badge && <span className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${badge.cls}`}>{badge.label}</span>}
      </div>

      {showError && (
        <div className="mb-2 rounded-xl border border-red-500/30 bg-red-500/10 p-2.5 text-xs text-red-500" role="alert">
          {errorText(lang, status.errorCode)}
          {status.errorCode === 'model_not_found' && status.errorDetail && (
            <span className="font-mono"> [{status.errorDetail.slice(0, 80)}]</span>
          )}
        </div>
      )}

      {processing ? (
        <div className="space-y-2 py-1" aria-busy="true" aria-label={t(lang, 'analyzing')}>
          <div className="qh-skeleton h-6 w-1/3" />
          <div className="qh-skeleton h-3 w-full" />
          <div className="qh-skeleton h-3 w-5/6" />
          <div className="qh-skeleton h-3 w-2/3" />
        </div>
      ) : item ? (
        <button
          type="button"
          onClick={copy}
          title={t(lang, 'clickToCopy')}
          className="block w-full rounded-xl border border-transparent p-1 text-left transition-colors hover:border-line"
        >
          {item.result.rawText ? (
            <>
              <div className="text-[11px] text-muted">{t(lang, 'rawReply')}</div>
              <div className="mt-1 max-h-40 overflow-y-auto whitespace-pre-wrap break-words text-sm">{item.result.rawText}</div>
            </>
          ) : (
            <>
              <div className="text-[11px] uppercase tracking-wide text-muted">
                {t(lang, 'answer')} · {questionTypeText(lang, item.result.questionType)}
              </div>
              <div className="qh-gradient-text whitespace-pre-line break-words text-2xl font-extrabold leading-tight">{item.result.answer || '—'}</div>
              {item.result.answerText && item.result.answerText !== item.result.answer && (
                <div className="mt-0.5 break-words text-sm font-semibold">{item.result.answerText}</div>
              )}
              {item.result.explanation && (
                <>
                  <div className="mt-2.5 text-[11px] uppercase tracking-wide text-muted">{t(lang, 'explanation')}</div>
                  <div className="mt-0.5 max-h-40 overflow-y-auto whitespace-pre-wrap break-words text-[13px] leading-relaxed">
                    {item.result.explanation}
                  </div>
                </>
              )}
            </>
          )}
        </button>
      ) : (
        !showError && <p className="py-2 text-xs leading-relaxed text-muted">{t(lang, 'noResult')}</p>
      )}

      {history.length > 1 && !processing && (
        <div className="mt-3 border-t border-line pt-2">
          <div className="mb-1 text-[11px] uppercase tracking-wide text-muted">{t(lang, 'history')}</div>
          <ul className="max-h-32 space-y-0.5 overflow-y-auto">
            {history.map((h) => (
              <li key={h.id}>
                <button
                  type="button"
                  onClick={() => setSelectedId(h.id)}
                  className={`flex w-full items-center gap-2 rounded-lg px-2 py-1 text-left text-xs ${
                    h.id === item?.id ? 'bg-line/60' : 'hover:bg-line/40'
                  }`}
                >
                  {h.thumbnail ? (
                    <img src={h.thumbnail} alt="" className="h-6 w-9 shrink-0 rounded object-cover" />
                  ) : (
                    <span className="h-6 w-9 shrink-0 rounded bg-line" />
                  )}
                  <span className="min-w-0 flex-1 truncate font-semibold">
                    {h.result.rawText ? '…' : h.result.answer || '—'}
                    {h.result.answerText ? <span className="font-normal text-muted"> · {h.result.answerText}</span> : null}
                  </span>
                  <span className="shrink-0 tabular-nums text-muted">{timeLabel(h.createdAt, lang)}</span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}

      {toast && (
        <div className="pointer-events-none absolute left-1/2 top-2 -translate-x-1/2 rounded-full bg-green-600 px-3 py-1 text-xs font-semibold text-white shadow">
          ✓ {t(lang, 'copied')}
        </div>
      )}
    </section>
  );
}
