/** Browser storage that belongs to the signed-in person, not to the device: what they searched,
 *  opened, wrote or named (subjects, addresses, label and list ids). Sign-out removes it, so the
 *  next person on this browser does not see it. Device preferences (theme, language, layout, pane
 *  sizes) stay. Local draft copies carry their owner and stay for that owner (lib/draftStore.ts). */
export const USER_KEYS = [
  'mailr.panel',
  'mailr.inbox.tab',
  'mailr.recentSearches',
  'mailr.nav.collapsedLabels',
  'mailr.notes.panelList',
  'mailr.ask.draft',
  'mailr.assistant.session',
  'mailr.imagesAllowed',
  'mailr.office.tabs.v2',
  'mailr.resume',
  'mailr.composeLink',
  'mailr.tasks.last',
  'mailr.tasks.views',
  'mailr.tasks.tagColors',
]

/** Keys that start with one of these hold one item each (a conversation, a calendar draft, a label). */
export const USER_PREFIXES = [
  'mailr.nav.collapsedLabels.',
  'mailr.calendar.draft.',
  'mailr.counter.kept.',
  'mailr.inbox.focus.',
  'mailr.inbox.tab.',
  'mailr.reminders.claim.',
]

export function clearUserStorage(s: Pick<Storage, 'length' | 'key' | 'removeItem'>): void {
  const doomed: string[] = []
  for (let i = 0; i < s.length; i++) {
    const k = s.key(i)
    if (k && (USER_KEYS.includes(k) || USER_PREFIXES.some((p) => k.startsWith(p)))) doomed.push(k)
  }
  for (const k of doomed) s.removeItem(k)
}
