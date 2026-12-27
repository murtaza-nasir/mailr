// Small list-row chip showing a conversation is linked to a Speakr recording.
// Kept separate from MailCard.tsx so the mail list does not statically pull in reader-only
// recording cards and follow-up actions.

import { Play } from 'lucide-react'
import './speakr.css'
import { t } from '../../i18n'
import { useListRowEnv } from '../mail/rowEnv'
import { useLinkedConversations, useSpeakrStatus } from './api'

function RecordingChipBadge() {
  return (
    <span className="chip-mini rec-chip" data-tip={t('speakr.mailCard.linkedToARecording')} aria-label={t('speakr.mailCard.linkedToARecording')} data-testid="recording-chip">
      <Play size={10} aria-hidden />
    </span>
  )
}

function RecordingChipStandalone({ id }: { id: number }) {
  const status = useSpeakrStatus()
  const linked = useLinkedConversations(!!status.data?.connected)
  if (!linked.data?.has(id)) return null
  return <RecordingChipBadge />
}

// ACT recording.search @web.list (the list chip)
export function RecordingChip({ id }: { id: number }) {
  const env = useListRowEnv()
  if (env) return env.linkedRecordings?.has(id) ? <RecordingChipBadge /> : null
  return <RecordingChipStandalone id={id} />
}
