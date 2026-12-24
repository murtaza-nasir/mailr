import { assistantNameNow } from '../rail/assistant/useAssistantName'
// Settings → Notifications, four sections. "Notification types" is one choice per kind for
// every device: web push, the open windows and the Android app (PATCH /me/settings, backend
// core/notifyprefs.py). "Quiet hours" hold the assistant's notifications back (profile options
// quiet_from / quiet_to, assistant/notify.py). "On this device" holds what only this browser
// decides: the browser's permission, Web Push to it (asked only from these switches, which are
// user gestures) and its one override, no mail here, and a test notification. "Reminders" are the
// account's reminder switches (PUT /reminders/settings), sound and the missed notice included:
// they apply on every browser and the phone.
// ACT notification.subscribe @web.settings

import { BellRing, CheckCircle2, AlertTriangle } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { Switch } from '../../components/bits'
import type { ComponentProps } from 'react'
import { useSettings } from '../../api/hooks'
import type { MailNotify } from '../../api/types'
import { pushEventsFor } from '../onboarding/steps'
import { toast, toastError } from '../../stores/ui'
import { useReminderSettings, useSaveReminderSettings } from '../reminders/api'
import { REPEAT_CHOICES, repeatMinutes, repeatSummary } from '../reminders/logic'
import {
  notificationsSupported, permission, pushEvents, pushSupported, setPushEvents, showTest,
} from '../reminders/notify'
import { Section, SetRow } from './common'
import { Skeleton } from '../../components/bits'
import { useVisibility } from './useVisibility'
import { useAssistantProfile, useSaveProfileOptions } from './assistant/ProfileSection'
import { useSaveReminders, useSaveSettings } from './save'
import { installPlatform, isStandalone, platformInput, useInstall } from '../../lib/pwa'
import { t, tx } from '../../i18n'

/** A switch with its words beside it (a click on the words flips it too). */
function Toggle(p: ComponentProps<typeof Switch>) {
  return (
    <label className="row nt-toggle" style={{ gap: 10, cursor: p.disabled ? 'default' : 'pointer', opacity: p.disabled ? 0.6 : 1 }}>
      <Switch {...p} />
      <span>{p.label}</span>
    </label>
  )
}

/** The account's mail levels, in the order of how much they let through. */
export const MAIL_LEVELS: { id: MailNotify; label: string }[] = [
  { id: 'off', label: t('common.off') },
  { id: 'vip', label: t('settings.notificationsTab.onlyMailFromVipSenders') },
  { id: 'important', label: t('common.importantMail') },
  { id: 'primary', label: t('settings.notificationsTab.importantMailAndThePrimary') },
  { id: 'all', label: t('settings.notificationsTab.allNewMail') },
]

export function NotificationTypesSection() {
  const settings = useSettings()
  const saveS = useSaveSettings()
  const upd = { mutate: (p: Parameters<typeof saveS>[0]) => void saveS(p) }
  const v = useVisibility()
  return (
    <>
      {/* ACT notification.choose @web.settings: the account's per-kind choices */}
      <Section
        title={t('settings.notificationsTab.whatNotifiesYou')}
        id="what"
        desc={t('settings.notificationsTab.oneChoiceForEveryDevice')}
      >
        <SetRow k={t('settings.notificationsTab.newMail')} sub={<>{tx('settings.notificationsTab.vipSendersAreSetUnder', undefined, { link: (c) => <Link to="/settings/mail/importance#vip">{c}</Link> })}</>}>
          <select
            className="select" style={{ maxWidth: 300 }} aria-label={t('settings.notificationsTab.newMailNotifications')} data-testid="notify-mail"
            value={settings.mail_notifications} onChange={(e) => upd.mutate({ mail_notifications: e.target.value as MailNotify })}
          >
            {MAIL_LEVELS.map((l) => <option key={l.id} value={l.id}>{l.label}</option>)}
          </select>
        </SetRow>
        <SetRow k={t('settings.notificationsTab.approvals')} sub={t('settings.notificationsTab.anAgentOrWaitsFor', { name: assistantNameNow() })}>
          <Toggle label={t('settings.notificationsTab.approvalsAndFailedSends')} checked={settings.notify_approvals !== false} onChange={(x) => upd.mutate({ notify_approvals: x })} />
        </SetRow>
        {v.assistant && (
          <SetRow k={assistantNameNow()} sub={t('settings.notificationsTab.messagesAndResultsFromAnd', { name: assistantNameNow() })}>
            <Toggle label={t('settings.notificationsTab.messagesFrom', { name: assistantNameNow() })} checked={settings.notify_assistant !== false} onChange={(x) => upd.mutate({ notify_assistant: x })} />
          </SetRow>
        )}
        <SetRow k={t('settings.notificationsTab.accounts')} sub={t('settings.notificationsTab.onceWhenAMailAccount')}>
          <Toggle label={t('settings.notificationsTab.anAccountNeedsItsPassword')} checked={settings.notify_accounts !== false} onChange={(x) => upd.mutate({ notify_accounts: x })} />
        </SetRow>
      </Section>
    </>
  )
}

/** Quiet hours for the assistant's notifications: they wait and arrive as one summary
 *  when the quiet period ends. Profile options quiet_from / quiet_to (PUT /assistant/profile). */
export function QuietHoursSection() {
  const v = useVisibility()
  const q = useAssistantProfile()
  const put = useSaveProfileOptions()
  const [from, setFrom] = useState<string | null>(null)
  const [to, setTo] = useState<string | null>(null)
  if (!v.assistant) return null
  const o = q.data?.options
  const save = (patch: { quiet_from?: string; quiet_to?: string }) => {
    if (!o) return
    const undo = { quiet_from: o.quiet_from ?? '', quiet_to: o.quiet_to ?? '' }
    if ((patch.quiet_from ?? undo.quiet_from) === undo.quiet_from && (patch.quiet_to ?? undo.quiet_to) === undo.quiet_to) return
    put(patch, undo)
  }
  return (
    <Section title={t('settings.groups.quietHoursTitle')} desc={t('settings.notificationsTab.quietHoursDesc', { name: assistantNameNow() })}>
      {!o ? <Skeleton height={40} /> : (
        <div className="row" style={{ gap: 8, flexWrap: 'wrap', alignItems: 'center' }} data-testid="quiet-hours">
          <input type="time" className="input" style={{ width: 130 }} value={from ?? o.quiet_from ?? ''} aria-label={t('settings.assistant.profileSection.quietFrom')}
            onChange={(e) => setFrom(e.target.value)} onBlur={() => { if (from !== null) { save({ quiet_from: from }); setFrom(null) } }} />
          <span>{t('settings.assistant.profileSection.to')}</span>
          <input type="time" className="input" style={{ width: 130 }} value={to ?? o.quiet_to ?? ''} aria-label={t('settings.assistant.profileSection.quietUntil')}
            onChange={(e) => setTo(e.target.value)} onBlur={() => { if (to !== null) { save({ quiet_to: to }); setTo(null) } }} />
          <span className="muted" style={{ fontSize: 12.5 }}>{t('settings.notificationsTab.quietHoursEmpty')}</span>
        </div>
      )}
    </Section>
  )
}

/** What only this browser decides: its permission, Web Push to it, and a test notification. */
export function ThisDeviceSection() {
  const q = useReminderSettings()
  const saveDevice = useSaveReminderSettings() // this browser's switches: no Undo (they follow the subscription)
  const [perm, setPerm] = useState(permission())
  // What this browser's push subscription carries (null: none yet). Every kind shares one
  // subscription; the account settings decide what is sent.
  const [events, setEvents] = useState<string[] | null | undefined>(undefined)
  const pushOn = events === undefined ? null : !!events && events.length > 0
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    void pushEvents().then(setEvents)
  }, [])
  // iPhone and iPad: Web Push only reaches mailr added to the Home Screen (iOS 16.4 and later).
  const iosBrowser = installPlatform(platformInput()) === 'ios' && !isStandalone()
  /** Change the subscription's events; the browser asks for permission on the first one. */
  const changeEvents = async (next: string[], done?: string): Promise<boolean> => {
    setBusy(true)
    try {
      const r = await setPushEvents(next)
      setPerm(permission())
      if (!r.ok) {
        toast({ message: r.reason ?? t('settings.notificationsTab.pushCouldNotBeTurned'), error: true })
        return false
      }
      setEvents(next.length ? next : null)
      if (done) toast({ message: done })
      return true
    } catch (e) {
      toastError(e, t('settings.notificationsTab.pushNotChanged'))
      return false
    } finally {
      setBusy(false)
    }
  }
  // "Mail on this browser: Off" is the one thing a browser decides for itself.
  const mailHere = !events || events.includes('new_mail') || events.includes('important_mail')
  const s = q.data

  const ask = async (): Promise<boolean> => {
    if (!notificationsSupported()) return false
    const p = Notification.permission === 'default' ? await Notification.requestPermission() : Notification.permission
    setPerm(p)
    if (p !== 'granted') toast({ message: t('settings.notificationsTab.notificationsAreBlockedForMailr'), error: true })
    return p === 'granted'
  }

  const setDesktop = async (on: boolean) => {
    if (on && !(await ask())) return
    saveDevice.mutate({ web: { desktop: on } })
  }

  const setPush = async (on: boolean) => {
    if (await changeEvents(on ? pushEventsFor(mailHere) : [], on ? t('settings.notificationsTab.notificationsReachThisBrowserEven') : undefined)) saveDevice.mutate({ web: { push: on } })
  }

  const test = async () => {
    if (!(await ask())) return
    try {
      await showTest()
    } catch {
      toast({ message: t('settings.notificationsTab.theBrowserCouldNotShow') })
    }
  }
  const pushBlocked = busy || pushOn === null || !pushSupported() || perm === 'denied'

  return (
    <>
      <Section title={t('settings.notificationsTab.onThisComputer')} id="push-mail" desc={t('settings.notificationsTab.eachBrowserAndEachInstalled')}>
        <div className={`banner ${perm === 'denied' ? 'error' : ''}`} style={{ marginBottom: 12 }} data-testid="notif-permission">
          {perm === 'granted' ? <CheckCircle2 /> : perm === 'denied' ? <AlertTriangle /> : <BellRing />}
          <span>
            {perm === 'granted'
              ? t('settings.notificationsTab.thisBrowserMayShowNotifications')
              : perm === 'denied'
                ? t('settings.notificationsTab.notificationsAreBlockedForMailr2')
                : notificationsSupported()
                  ? t('settings.notificationsTab.thisBrowserHasNotBeen')
                  : t('settings.notificationsTab.thisBrowserCannotShowNotifications')}
          </span>
          <span className="spacer" />
          <button type="button" className="btn outlined sm" disabled={perm === 'denied' || !notificationsSupported()} onClick={() => void test()}>
            {t('settings.notificationsTab.sendATestNotification')}
          </button>
        </div>
        {iosBrowser && (
          <div className="banner" style={{ marginBottom: 12 }} data-testid="push-ios-install">
            <BellRing />
            <span style={{ flex: 1 }}>{t('settings.notificationsTab.onIphoneAndIpadNotifications')}</span>
            <button type="button" className="btn tonal sm" onClick={() => useInstall.getState().setGuide(true)}>
              {t('settings.notificationsTab.how')}
            </button>
          </div>
        )}
        <SetRow k={t('settings.notificationsTab.whileMailrIsOpen')} sub={t('settings.notificationsTab.inABackgroundTabWhat')}>
          <Toggle label={t('settings.notificationsTab.desktopNotifications')} checked={!!s?.web?.desktop && perm === 'granted'} disabled={!s || perm === 'denied'} onChange={(v) => void setDesktop(v)} />
        </SetRow>
        <SetRow k={t('settings.notificationsTab.whenMailrIsClosed')} sub={pushSupported() ? t('settings.notificationsTab.webPushToThisBrowser') : t('settings.notificationsTab.thisBrowserCannotReceivePush')}>
          <Toggle label={t('settings.notificationsTab.pushToThisBrowser')} checked={!!pushOn} disabled={pushBlocked} onChange={(v) => void setPush(v)} />
        </SetRow>
        {pushOn && (
          <SetRow k={t('settings.notificationsTab.mailOnThisBrowser')} sub={t('settings.notificationsTab.onlyThisBrowserTheOther')}>
            <select
              className="select" style={{ maxWidth: 240 }} aria-label={t('settings.notificationsTab.mailOnThisBrowser2')} data-testid="push-mail"
              value={mailHere ? 'follow' : 'off'} disabled={pushBlocked}
              onChange={(e) => void changeEvents(pushEventsFor(e.target.value === 'follow'))}
            >
              <option value="follow">{t('settings.notificationsTab.asChosenAbove')}</option>
              <option value="off">{t('common.off')}</option>
            </select>
          </SetRow>
        )}
      </Section>

    </>
  )
}

/** The account's reminder switches (PUT /reminders/settings), the same on every device. */
export function ReminderNotificationsSection() {
  const q = useReminderSettings()
  // Every choice saves at once with Undo (save.ts).
  const saveR = useSaveReminders()
  const save = { mutate: (p: Parameters<typeof saveR>[0]) => void saveR(p) }
  const s = q.data
  return (
    <>
      <Section title={t('settings.notificationsTab.whichReminders')} desc={t('settings.notificationsTab.theseSwitchesApplyToEvery')}>
        {/* ACT notification.subscribe (per-kind switches) */}
        <SetRow k={t('settings.notificationsTab.events')}>
          <Toggle label={t('settings.notificationsTab.eventReminders')} checked={s?.events ?? true} disabled={!s} onChange={(v) => save.mutate({ events: v })} />
        </SetRow>
        <SetRow k={t('settings.notificationsTab.tasks')}>
          <Toggle label={t('settings.notificationsTab.taskReminders')} checked={s?.tasks ?? true} disabled={!s} onChange={(v) => save.mutate({ tasks: v })} />
        </SetRow>
        <SetRow k={t('settings.notificationsTab.missed')} sub={t('settings.notificationsTab.remindersThatFiredWhileThis')}>
          <Toggle label={t('settings.notificationsTab.missedRemindersNotice')} checked={s?.missed ?? true} disabled={!s} onChange={(v) => save.mutate({ missed: v })} />
        </SetRow>
        {/* ACT reminder.repeat @web.settings: the server alerts this browser again; the phone repeats on its own */}
        <SetRow k={t('settings.notificationsTab.remindAgain')} sub={t('settings.notificationsTab.eventsStop15MinutesAfter', { repeatSummary: repeatSummary(s?.repeat) })}>
          <select
            className="select" style={{ maxWidth: 240 }} aria-label={t('settings.notificationsTab.remindAgain2')} data-testid="remind-again"
            value={repeatMinutes(s?.repeat)} disabled={!s}
            onChange={(e) => {
              const m = Number(e.target.value)
              save.mutate({ repeat: m ? { enabled: true, every_min: m } : { enabled: false } })
            }}
          >
            {REPEAT_CHOICES.map(([v, label]) => <option key={v} value={v}>{label}</option>)}
          </select>
        </SetRow>
        <SetRow k={t('settings.notificationsTab.sound')} sub={t('settings.notificationsTab.aShortChimeWithEach')}>
          <Toggle label={t('settings.notificationsTab.playASound')} checked={s?.sound ?? false} disabled={!s} onChange={(v) => save.mutate({ sound: v })} />
        </SetRow>
      </Section>
    </>
  )
}
