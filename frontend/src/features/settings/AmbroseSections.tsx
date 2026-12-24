// Settings → Ambrose → Mail help: where a routine's brief sits in a conversation, and the short
// reply suggestions under personal mail. Both save at once with Undo.

import { Check, Radio, Section } from './common'
import { useInstantSettings } from './save'
import { t } from '../../i18n'

export function BriefsSection() {
  const { s, set } = useInstantSettings()
  return (
    <Section title={t('settings.ambroseSections.briefs')} desc={t('settings.ambroseSections.theReportAStandingOrder')}>
      {/* ACT brief.dock @web.settings */}
      <div role="radiogroup" aria-label={t('settings.ambroseSections.briefs')}>
        <Radio name="brief" value="top" current={s.brief_position ?? 'top'} onChange={(v) => set('brief_position', v)} label={t('settings.ambroseSections.aboveTheMessages')} />
        <Radio name="brief" value="side" current={s.brief_position ?? 'top'} onChange={(v) => set('brief_position', v)} label={t('settings.ambroseSections.besideTheMessages')} desc={t('settings.ambroseSections.staysInViewWhileYou')} />
      </div>
    </Section>
  )
}

/** One checkbox: on unless turned off. */
export function ReplySuggestionsSection() {
  const { s, set } = useInstantSettings()
  return (
    <Section title={t('settings.ambroseSections.replySuggestions')}>
      {/* ACT mail.reply_suggestions @web.settings */}
      <Check checked={s.reply_suggestions !== false} onChange={(v) => set('reply_suggestions', v)} label={t('settings.ambroseSections.showReplySuggestions')} desc={t('settings.ambroseSections.threeShortRepliesUnderA')} />
    </Section>
  )
}
