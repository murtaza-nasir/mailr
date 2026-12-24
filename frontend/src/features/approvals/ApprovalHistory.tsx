// The approval history in the Waiting panel (WaitingBell): the latest decisions on what agents and
// the assistant asked to do, with their outcome. It was a part of Settings → Agents & API until
// 23 Dec 2026: a queue's history is not a setting, and members in simple mode never saw it.
// Older decisions are in the audit log (Settings → Agents & API).

import { ArrowLeft } from 'lucide-react'
import { useState } from 'react'
import { formatRelative } from '../../lib/format'
import { ACTION_LABELS } from '../settings/PermissionsSection'
import { STATUS_TEXT, actorLabel, historyLine, useApprovals } from './approvals'
import { t } from '../../i18n'

/** Recent decisions shown at first; each "Show more" adds twice as many. */
const HISTORY_STEP = 5

export function ApprovalHistory({ onBack }: { onBack: () => void }) {
  const history = useApprovals('approved,executing,executed,denied,expired,failed', { limit: 30 })
  const [shown, setShown] = useState(HISTORY_STEP * 2)
  const decided = history.data ?? []
  const rows = decided.slice(0, shown)
  return (
    <section className="wb-section wb-history" role="region" aria-label={t('waiting.waitingBell.approvalHistory')} data-testid="approval-history">
      <button type="button" className="btn text sm rm-back" onClick={onBack}>
        <ArrowLeft size={16} />{' '}{t('reminders.remindersSection.everythingWaiting')}
      </button>
      <header className="wb-section-head">
        <h3>{t('waiting.waitingBell.approvalHistory')}</h3>
      </header>
      {history.isSuccess && decided.length === 0 && <p className="wb-line muted">{t('waiting.waitingBell.noDecisionsYet')}</p>}
      <ul className="wb-list">
        {rows.map((p) => (
          <li key={p.id} className="wb-history-row" data-testid="approval-history-row">
            <span className="wb-row-text">
              <span className="wb-row-title" dir="auto">{p.display?.title || p.preview?.title || ACTION_LABELS[p.action] || p.action}</span>
              {/* The card's wording, never the raw target (an event uid, a calendar URL). */}
              {historyLine(p.display) && <span className="wb-row-sub">{historyLine(p.display)}</span>}
              <span className="wb-row-sub">
                {actorLabel(p)} · {formatRelative(p.executed_at ?? p.decided_at ?? p.created_at ?? '')}
              </span>
              {p.status === 'failed' && p.result && typeof p.result.error === 'string' && <span className="wb-row-sub wb-bad">{p.result.error}</span>}
            </span>
            <span className={`status-pill ${p.status === 'executed' ? 'idle' : p.status === 'failed' ? 'error' : ''}`}>{STATUS_TEXT[p.status] ?? p.status}</span>
          </li>
        ))}
      </ul>
      {decided.length > rows.length && (
        <button type="button" className="btn text sm wb-more" data-testid="decisions-more" onClick={() => setShown((n) => n + HISTORY_STEP * 2)}>
          {t('mail.mailList.showMore', { count: Math.min(HISTORY_STEP * 2, decided.length - rows.length) })}
        </button>
      )}
    </section>
  )
}
