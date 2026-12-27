// The Outbox view (/mail/outbox): what is on its way and what was not sent, with Retry, Edit and
// Discard. Kept separate from outbox.tsx so MailList loads it lazily only when /mail/outbox opens.

import { AlertCircle, Check, Clock, Pencil, RotateCw, Settings, Trash2 } from 'lucide-react'
import { EmptyState } from '../../components/bits'
import { appNavigate } from '../../lib/appNav'
import { formatListDate } from '../../lib/format'
import { RowSkeleton } from './ConversationRow'
import {
  ACCOUNTS_PATH, inOutbox, noOutgoingServer, notSent, plainSendError, retrying, retryingText,
  useActiveOutbox, useOutboxActions, who,
} from './outbox'
import { t as tr } from '../../i18n'

/** The Outbox view (/mail/outbox): what is on its way and what was not sent, with Retry, Edit and
 * Discard. Waiting-for-approval sends live in the approvals popover. */
export function OutboxList() {
  const q = useActiveOutbox()
  const a = useOutboxActions()
  if (q.isLoading) return <RowSkeleton count={2} />
  const rows = (q.data ?? []).filter(inOutbox)
  if (!rows.length)
    return (
      <EmptyState icon={<Check />} title={tr('mail.outbox.everythingHasBeenSent')}>
        <p>{tr('mail.outbox.messagesThatAreOnTheir')}</p>
      </EmptyState>
    )
  return (
    <ul className="scheduled-list outbox-list" aria-label={tr('common.outbox')}>
      {rows.map((o) => (
        <li key={o.id} className={`scheduled-row outbox-row${notSent(o) ? ' failed' : ''}`} data-testid="outbox-row">
          <div className="who" title={o.recipients.join(', ')}>{tr('mail.outbox.to', { who: who(o) })}</div>
          <div className="what">
            <span className="subject" dir="auto">{o.subject || tr('common.noSubject')}</span>
            {notSent(o) && (
              <span className="outbox-why">
                {' · '}{plainSendError(o.error)}
                {o.error && (
                  <details className="send-status-details">
                    <summary>{tr('common.details')}</summary>
                    <code>{o.error}</code>
                  </details>
                )}
              </span>
            )}
          </div>
          <div className={`when${notSent(o) ? ' bad' : ''}`}>
            {notSent(o) ? <><AlertCircle size={14} aria-hidden />{' '}{o.status === 'uncertain' ? tr('mail.outbox.mayHaveBeenSent') : tr('common.notSent')}</>
              : <><Clock size={14} aria-hidden />{' '}{retrying(o) ? retryingText(o) : tr('common.sending')}</>}
            {o.created_at && <span className="muted"> · {formatListDate(o.created_at)}</span>}
          </div>
          <div className="actions">
            {notSent(o) && (noOutgoingServer(o.error)
              ? <button type="button" className="icon-btn sm" aria-label={tr('common.mailAccounts')} data-tip={tr('common.mailAccounts')} onClick={() => appNavigate(ACCOUNTS_PATH)}><Settings /></button>
              : <button type="button" className="icon-btn sm" aria-label={tr('common.retry')} data-tip={tr('common.retry')} onClick={() => void a.retry(o)}><RotateCw /></button>
            )}
            {o.status !== 'sending' && (
              <button type="button" className="icon-btn sm" aria-label={tr('common.edit2')} data-tip={tr('common.edit2')} onClick={() => void a.edit(o)}><Pencil /></button>
            )}
            {o.status !== 'sending' && (
              <button type="button" className="icon-btn sm" aria-label={notSent(o) ? tr('common.discard') : tr('mail.outbox.cancelSend')} data-tip={notSent(o) ? tr('common.discard') : tr('mail.outbox.cancelSend')} onClick={() => void a.discard(o)}><Trash2 /></button>
            )}
          </div>
        </li>
      ))}
    </ul>
  )
}
