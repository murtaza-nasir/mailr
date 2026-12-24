// Settings → You: the name, the setup guide, installing the app, the notes export and the recent
// imports. The picture, password and devices come from PictureSection.tsx and AccountsTab.tsx;
// Region from CalendarPrefs.tsx.

import { Sparkles } from 'lucide-react'
import { useNavigate } from 'react-router'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../../api/client'
import { qk, useMe, useSettings } from '../../api/hooks'
import type { Me } from '../../api/types'
import { toast, toastError } from '../../stores/ui'
import { LoadFailed, Skeleton, failedEmpty } from '../../components/bits'
import { formatRelative } from '../../lib/format'
import { doneText, type ImportBatch } from '../imports/ImportDialog'
import { NameFields } from './assistant/ProfileSection'
import { useVisibility } from './useVisibility'
import { useRestartGuide } from '../onboarding/api'
import { InstallAppSetting } from '../pwa/DeviceSettings'
import { Section } from './common'
import { savedToast, useTextDraft } from './save'
import { t } from '../../i18n'

/** Your name, as other people see it on your mail and on shared calendars (PATCH /me). */
export function NameSection() {
  const qc = useQueryClient()
  const v = useVisibility()
  const me = useMe().data
  const saved = me?.user.name ?? ''
  const rename = (name: string, undo?: string): void => {
    const prev = qc.getQueryData<Me>(qk.me)
    if (prev) qc.setQueryData<Me>(qk.me, { ...prev, user: { ...prev.user, name } })
    api
      .patch('/me', { name })
      .then(() => savedToast(undo === undefined ? t('common.changeUndone') : t('settings.youSections.nameSaved'), undo === undefined ? undefined : () => rename(undo)))
      .catch((e) => {
        if (prev) qc.setQueryData(qk.me, prev)
        toastError(e, t('settings.youSections.nameNotSaved'))
      })
      .finally(() => void qc.invalidateQueries({ queryKey: qk.me }))
  }
  const text = useTextDraft(saved, (v) => {
    const name = v.trim()
    if (name && name !== saved) rename(name, saved)
  })
  return (
    <Section title={t('common.name')} desc={t('settings.youSections.shownToThePeopleYou')}>
      <input className="input" style={{ maxWidth: 360 }} value={text.value} aria-label={t('settings.youSections.accountName')} maxLength={200}
        onChange={(e) => text.set(e.target.value)} onBlur={text.flush} />
      {me && <p className="muted" style={{ margin: '6px 0 0', fontSize: 13 }}>{t('settings.youSections.youSignInAs', { email: me.user.email })}</p>}
      {/* The names drafts use, from the assistant's profile. */}
      {v.assistant && <NameFields />}
    </Section>
  )
}

/** Open the guided setup again (features/onboarding). */
export function SetupGuideSection() {
  // ACT settings.setup_guide @web.settings
  const restart = useRestartGuide()
  const navigate = useNavigate()
  const st = useSettings().onboarding
  return (
    <Section title={t('settings.youSections.setupGuide')} desc={st?.status === 'done' ? t('settings.youSections.youFinishedTheGuideOpen') : t('settings.youSections.connectYourEmailChooseYour')}>
        <button
          type="button"
          className="btn tonal"
          disabled={restart.isPending}
          onClick={() =>
            st?.status === 'active' ? navigate('/setup') : restart.mutate(undefined, { onSuccess: () => navigate('/setup/welcome'), onError: (e) => toastError(e) })
          }
        >
          <Sparkles /> {st?.status === 'active' ? t('settings.youSections.continueTheSetupGuide') : t('settings.youSections.openTheSetupGuide')}
        </button>
    </Section>
  )
}

export function InstallSection() {
  return (
    <Section title={t('settings.youSections.installTheApp')}>
      <InstallAppSetting />
    </Section>
  )
}

/** Settings → You → Data → Notes export: every note and list in one zip. */
export function NotesExportSection() {
  return (
    <Section title={t('settings.youSections.exportYourNotes')} desc={t('settings.youSections.everyNoteAndListAs')}>
      {/* ACT note.export @web.settings */}
      <a className="btn outlined sm" href="/api/v1/notes/export" download data-testid="notes-export">{t('settings.youSections.exportAllNotes')}</a>
    </Section>
  )
}

/** Settings → You → Data → Recent imports: the last imports of notes, events and
 *  contacts (GET /imports), each with Undo until it is undone. */
export function ImportsSection() {
  const qc = useQueryClient()
  const q = useQuery<{ items: ImportBatch[] }>({ queryKey: ['imports'], queryFn: ({ signal }) => api.get('/imports', undefined, signal) })
  const undo = useMutation({
    mutationFn: (id: number) => api.post(`/imports/${id}/undo`),
    onSuccess: () => {
      // What the undo took back: notes, events or people, wherever they are shown.
      for (const k of [['imports'], ['notes'], ['calendar'], ['people'], ['labels']]) void qc.invalidateQueries({ queryKey: k })
      toast({ message: t('imports.importDialog.importUndone') })
    },
    onError: (e) => toastError(e, t('imports.importDialog.notUndone')),
  })
  const items = q.data?.items ?? []
  return (
    <Section title={t('settings.groups.recentImports')} desc={t('settings.youSections.recentImportsDesc')}>
      {q.isLoading ? <Skeleton height={40} /> : failedEmpty(q) ? <LoadFailed what={t('settings.groups.recentImports')} q={q} /> : items.length === 0 ? (
        <p className="muted" style={{ margin: 0 }} data-testid="imports-none">{t('settings.youSections.noImports')}</p>
      ) : (
        <div className="table-wrap"><table className="table" data-testid="imports-list">
          <tbody>
            {items.map((b) => (
              <tr key={b.id}>
                <td>{doneText(b)}</td>
                <td className="muted" style={{ whiteSpace: 'nowrap' }}>{b.created_at ? formatRelative(b.created_at) : ''}</td>
                <td style={{ width: 120, textAlign: 'end' }}>
                  {b.undone_at ? <span className="pill">{t('settings.youSections.undone')}</span> : (
                    <button type="button" className="btn text sm" disabled={undo.isPending} onClick={() => undo.mutate(b.id)}>
                      {t('common.undo')}
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table></div>
      )}
    </Section>
  )
}
