import { useCallback, useState } from 'react'
import { uploadFile, type UploadResult } from '../../api/client'
import type { ComposeAttachment } from '../../api/types'
import { toast } from '../../stores/ui'
import { attKey, heldAttachment, type PendingAttachment } from './composeModel'
import { t } from '../../i18n'

/** The server's limit for one attachment until GET /auth/session has said (MAILR_MAX_ATTACHMENT_BYTES). */
export const DEFAULT_MAX_ATTACHMENT = 35 * 1024 * 1024

/** The attachments' total size, when it is over the one-file limit: mail servers often refuse it. */
export function overTotal(atts: { size?: number | null }[], limit: number): number | null {
  const total = atts.reduce((n, a) => n + (a.size ?? 0), 0)
  return total > limit ? total : null
}

/** The compose form's attachment list: the draft's files, and uploads with their progress.
 *  `onUploaded` runs when an upload finishes (the draft then needs saving). */
export function useAttachments(initial: ComposeAttachment[] | undefined, onUploaded: () => void, limit = DEFAULT_MAX_ATTACHMENT) {
  const [atts, setAtts] = useState<PendingAttachment[]>(() => (initial ?? []).map(heldAttachment))
  // One upload into the row `key` (a new row, or a failed one again: Retry).
  const start = useCallback((file: File, key: string) => {
    const up = uploadFile(file, (f) => setAtts((list) => list.map((a) => (a.key === key ? { ...a, progress: f } : a))))
    setAtts((list) => {
      const row: PendingAttachment = { key, filename: file.name, type: file.type || 'application/octet-stream', size: file.size, progress: 0, abort: up.abort, file }
      return list.some((a) => a.key === key) ? list.map((a) => (a.key === key ? row : a)) : [...list, row]
    })
    up.promise
      .then((r: UploadResult) => {
        setAtts((list) => list.map((a) => (a.key === key ? { ...a, blob: r.blob, filename: r.filename || a.filename, type: r.type || a.type, size: r.size || a.size, progress: 1, abort: undefined, file: undefined } : a)))
        onUploaded()
      })
      .catch((e: Error) => {
        setAtts((list) => list.map((a) => (a.key === key ? { ...a, error: e.message, abort: undefined } : a)))
      })
    // The form passes a function that only sets state, so the first one serves for good.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])
  const addFiles = useCallback((files: File[]) => {
    for (const file of files) {
      if (file.size > limit) {
        toast({ message: t('compose.useAttachments.isLargerThanLimit', { fileName: file.name, max: Math.floor(limit / 1048576) }), error: true })
        continue
      }
      start(file, attKey())
    }
  }, [start, limit])
  /** Upload a failed row's file again. */
  const retry = useCallback((a: PendingAttachment) => {
    if (a.file) start(a.file, a.key)
  }, [start])
  const uploading = atts.some((a) => !a.blob && !a.error)
  return { atts, setAtts, addFiles, retry, uploading }
}
