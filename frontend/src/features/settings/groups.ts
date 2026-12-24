// The one map of Settings: group → pages → sections.
// The settings shell (SettingsPage.tsx) draws the groups, the pages and their sections from it,
// the palette's "Settings: …" entries come from it, and the old tab addresses (/settings/general,
// /settings/inbox, /settings/ambrose/skills …) redirect through LEGACY_TABS below.
//
// To go back to the old layout, change this map, or check out the tag
// pre-regroup-2026-10-06.
//
// A section's id is also its anchor (/settings/mail/inbox#vip) and the key of its component in
// sections.tsx. `keys` are the settings it holds (tools/registry/settings), so a search for any
// setting finds its page; `words` are more words a search should match. Each key is in one
// section only (groups.test.ts).

import { t } from '../../i18n'
import { assistantNameNow, DEFAULT_ASSISTANT_NAME } from '../rail/assistant/assistantName'

export type GroupId = 'you' | 'look' | 'mail' | 'calendar' | 'notifications' | 'ambrose' | 'agents' | 'admin'

export interface SettingsSection {
  id: string
  title: string
  keys?: string[]
  words?: string[]
}

export interface SettingsPageDef {
  id: string
  title: string
  sections: SettingsSection[]
}

export interface SettingsGroup {
  id: GroupId
  title: string
  /** One line under the group's name. */
  desc?: string
  pages: SettingsPageDef[]
}

// Eight groups since 23 Dec 2026 (audit A1, owner's decision): personal first, then each app, then
// the assistant, then the technical groups. docs/dev/settings-groups.md says how to go back.
export const SETTINGS_GROUPS: SettingsGroup[] = [
  {
    id: 'you',
    title: t('common.you'),
    pages: [
      {
        id: 'profile',
        title: t('settings.groups.profile'),
        sections: [
          { id: 'picture', title: t('settings.groups.picture'), words: ['photo', 'avatar', 'gravatar'] },
          // The account name and the two names drafts use (preferred, sign-off): all of a person's names.
          { id: 'name', title: t('common.name'), words: ['name', t('settings.groups.preferredName'), 'sign-off'] },
          { id: 'setup-guide', title: t('settings.groups.setupGuide'), words: ['onboarding', t('settings.groups.startAgain')] },
        ],
      },
      {
        id: 'region',
        title: t('settings.groups.region'),
        sections: [
          {
            id: 'region',
            title: t('settings.groups.region'),
            keys: ['language', 'timezone', 'time_format', 'week_start', 'date_order', 'currency'],
            words: [t('settings.groups.timeZone'), 'clock', '12-hour', '24-hour', t('settings.groups.weekStarts'), t('settings.groups.dateOrder'), t('settings.groups.datesLike1210'), 'currency', 'language'],
          },
        ],
      },
      {
        id: 'sign-in',
        title: t('settings.groups.signInPage'),
        sections: [
          { id: 'password', title: t('settings.groups.changePassword'), words: ['password', t('settings.groups.signIn')] },
          { id: 'sign-out-everywhere', title: t('settings.accountsTab.signOutEverywhere'), words: [t('settings.groups.signOut'), 'lost', 'stolen'] },
        ],
      },
      // Everything that can sign in: browsers and phones, the installed app, app passwords for
      // mail and calendar apps, the phone's calendars and this browser's email links.
      {
        id: 'devices',
        title: t('settings.groups.devicesAndApps'),
        sections: [
          { id: 'devices', title: t('settings.groups.signedInDevices'), words: ['sessions', t('settings.groups.signOut'), 'phone'] },
          { id: 'install', title: t('settings.groups.installTheApp'), words: ['install', t('settings.groups.homeScreen'), 'pwa'] },
          { id: 'app-passwords', title: t('settings.groups.appPasswords'), words: ['imap', 'caldav', 'carddav', 'davx5', 'thunderbird', t('settings.groups.appPassword')] },
          { id: 'phone-calendars', title: t('settings.phoneCalendars.title'), words: ['android', 'busy'] },
          // Make mailr the browser's app for email links (EmailLinks.tsx).
          { id: 'email-links', title: t('settings.emailLinks.title'), words: ['mailto', t('settings.groups.defaultEmailApp'), t('settings.groups.emailLinks')] },
        ],
      },
      // What you, Ambrose and your agents changed, with Undo (features/activity), the notes export
      // and the recent imports. Under You so every member has them.
      {
        id: 'data',
        title: t('settings.groups.data'),
        sections: [
          { id: 'activity', title: t('common.activity'), words: [t('settings.groups.recentChanges'), 'undo', 'history', t('settings.groups.whatChanged'), 'administrator'] },
          { id: 'notes-export', title: t('settings.groups.exportYourNotes'), words: ['notes', 'lists', 'backup', 'markdown', 'tables'] },
          { id: 'imports', title: t('settings.groups.recentImports'), words: ['import', 'undo', 'contacts', 'calendar', 'csv', 'ics', 'vcf'] },
        ],
      },
    ],
  },
  {
    id: 'look',
    title: t('settings.groups.look'),
    pages: [
      {
        id: 'look',
        title: t('settings.groups.look'),
        sections: [
          { id: 'style', title: t('common.style'), keys: ['ui_theme'], words: ['theme', 'layout', 'classic'] },
          { id: 'colours', title: t('colour.picker.title'), keys: ['ui_accent'], words: ['accent', 'colour', 'color', 'palette', 'harmony', t('colour.picker.custom')] },
          { id: 'light-dark', title: t('common.lightOrDark'), keys: ['theme'], words: [t('settings.groups.darkMode'), t('settings.groups.colourMode'), t('settings.groups.colorMode')] },
          { id: 'text-spacing', title: t('common.textAndSpacing'), keys: ['density'], words: ['density', 'compact', 'roomy'] },
          { id: 'this-layout', title: t('settings.groups.thisLayout'), keys: ['reading_pane', 'reading_pane_by_theme', 'card_bundles'], words: [t('settings.groups.readingPane'), 'split', 'bundles'] },
          { id: 'keyboard', title: t('common.keyboardShortcuts'), keys: ['keyboard_shortcuts'], words: ['keys', 'hotkeys'] },
        ],
      },
    ],
  },
  {
    id: 'mail',
    title: t('common.mail2'),
    pages: [
      {
        id: 'reading',
        title: t('common.reading'),
        sections: [
          {
            id: 'reading',
            title: t('common.reading'),
            keys: ['conversation_view', 'page_size', 'auto_advance', 'images', 'sender_pictures'],
            words: [t('settings.groups.conversationView'), 'threads', t('settings.groups.pageSize'), 'auto-advance', 'images', t('settings.groups.senderPictures'), 'swipe'],
          },
          { id: 'archive', title: t('common.archive'), keys: ['archive_removes_current_label', 'archive_also_removes'], words: ['archiving'] },
        ],
      },
      {
        id: 'writing',
        title: t('settings.groups.writing'),
        sections: [
          {
            id: 'writing',
            title: t('settings.groups.writing'),
            keys: ['default_reply', 'undo_send_seconds', 'send_and_archive', 'signature_placement'],
            words: [t('settings.groups.replyAll'), t('settings.groups.undoSend'), t('settings.groups.sendAndArchive'), 'signature'],
          },
          { id: 'identities', title: t('settings.groups.sendMailAs'), words: ['identities', 'signature', t('settings.groups.fromAddress'), 'reply-to'] },
          { id: 'templates', title: t('common.templates'), words: [t('settings.groups.cannedResponses'), 'snippets'] },
          { id: 'away', title: t('settings.groups.awayMessage'), keys: ['vacation'], words: ['vacation', t('settings.groups.outOfOffice'), t('settings.groups.autoReply')] },
        ],
      },
      {
        // One choice of inbox shape: the built-in types and the custom layouts, the count, categories.
        id: 'inbox',
        title: t('common.inbox'),
        sections: [
          {
            id: 'inbox',
            title: t('common.inbox'),
            keys: ['inbox_type', 'inbox_count', 'priority_sections', 'multiple_inboxes', 'categories'],
            words: [t('settings.groups.inboxType'), 'layouts', 'tabs', 'sections', 'categories', t('settings.groups.priorityInbox'), t('settings.groups.multipleInboxes')],
          },
        ],
      },
      {
        // Importance in one place: the markers, VIP senders and the review that trains the inbox.
        id: 'importance',
        title: t('settings.groups.importance'),
        sections: [
          { id: 'importance-markers', title: t('settings.inboxTab.importanceMarkers'), keys: ['importance_markers'], words: [t('settings.groups.importanceMarkers'), 'important'] },
          { id: 'vip', title: t('settings.groups.vipSenders'), keys: ['vip'], words: [t('settings.groups.importantSenders')] },
          { id: 'importance', title: t('common.reviewImportance'), words: ['important', 'importance'] },
        ],
      },
      {
        id: 'labels',
        title: t('settings.groups.labelsAndFolders'),
        sections: [
          { id: 'labels', title: t('common.labels'), keys: ['label_scheme'], words: [t('settings.groups.labelColours'), t('settings.groups.labelColors'), 'folders'] },
          { id: 'label-learning', title: t('settings.groups.learnFromMyChoices'), keys: ['auto_label', 'auto_label_precision', 'auto_label_min_examples', 'label_recency'], words: [t('settings.groups.autoLabel'), t('settings.groups.suggestedLabels')] },
          { id: 'account-folders', title: t('settings.groups.accountsInTheNavigation'), keys: ['account_folders', 'account_folders_show_unread'], words: [t('settings.groups.eachAccountSeparately'), 'folders', 'navigation'] },
        ],
      },
      {
        id: 'filters',
        title: t('settings.filtersTab.filters'),
        sections: [{ id: 'filters', title: t('settings.filtersTab.filters'), words: ['rules', 'import', 'export', 'gmail'] }],
      },
      {
        // Everything that keeps senders out: spam scores, blocked addresses and the Screener.
        id: 'spam',
        title: t('settings.groups.junkAndScreener'),
        sections: [
          { id: 'spam', title: t('common.spam'), keys: ['spam_classifier', 'spam_junk_score', 'spam_upstream_unknown_threshold', 'spam_suspect_score'], words: ['junk', 'phishing'] },
          { id: 'blocked', title: t('settings.filtersTab.blockedAddresses'), words: ['block', t('settings.groups.blockedSenders'), 'unblock'] },
          { id: 'screener', title: t('common.screener'), keys: ['screener', 'screener_accounts'], words: ['first-time senders', t('settings.groups.newSenders')] },
        ],
      },
      {
        id: 'people',
        title: t('settings.groups.peopleAndGroups'),
        sections: [{ id: 'people', title: t('settings.groups.peopleAndGroups'), words: ['contacts', t('common.addressBook'), t('settings.groups.contactGroups')] }],
      },
      {
        // The accounts that feed Mailr: mail accounts, and the Speakr account behind Recordings.
        id: 'accounts',
        title: t('settings.groups.accounts'),
        sections: [
          { id: 'accounts', title: t('common.mailAccounts'), words: ['connect', 'imap', 'gmail', 'outlook', t('settings.groups.addAccount')] },
          { id: 'speakr', title: t('settings.groups.speakr'), words: ['recordings', 'transcripts'] },
        ],
      },
    ],
  },
  {
    id: 'calendar',
    title: t('settings.groups.calendarTasks'),
    pages: [
      {
        id: 'accounts',
        title: t('settings.groups.accounts'),
        sections: [
          { id: 'calendar-accounts', title: t('settings.groups.calendarAndTaskAccounts'), words: ['caldav', 'calendars', t('settings.groups.taskLists')] },
        ],
      },
      {
        id: 'preferences',
        title: t('settings.groups.preferences'),
        sections: [
          { id: 'working-hours', title: t('settings.groups.workingHoursAndNewEvents'), keys: ['calendar_working_hours', 'calendar_default_duration'], words: [t('settings.groups.eventLength'), t('settings.groups.workingDays')] },
          {
            id: 'reminder-defaults',
            title: t('settings.groups.reminderDefaults'),
            keys: ['reminders.default_timed_event', 'reminders.default_all_day_event', 'reminders.default_task', 'reminders.morning_hour', 'morning_hour'],
            words: [t('settings.groups.defaultReminder'), t('settings.groups.morningHour')],
          },
          { id: 'invitations', title: t('settings.groups.invitationsAndRepeatingTasks'), keys: ['calendar_add_new_invites'], words: ['invites', t('settings.groups.repeatingTasks')] },
          { id: 'free-busy', title: t('settings.groups.findATimeWithYour'), keys: ['calendar_share_free_busy'], words: ['free/busy', t('settings.groups.freeBusy'), 'household', 'family', t('settings.groups.shareMyCalendar'), t('settings.groups.findATime')] },
        ],
      },
    ],
  },
  {
    id: 'notifications',
    title: t('common.notifications'),
    pages: [
      {
        id: 'notifications',
        title: t('common.notifications'),
        sections: [
          {
            id: 'notifications',
            title: t('settings.notificationsTab.whatNotifiesYou'),
            keys: ['mail_notifications', 'notify_approvals', 'notify_assistant', 'notify_accounts'],
            words: ['push', 'mail', 'approvals'],
          },
          { id: 'quiet-hours', title: t('settings.groups.quietHoursTitle'), words: [t('settings.groups.quietHours'), 'night', 'summary'] },
          { id: 'this-device', title: t('settings.notificationsTab.onThisComputer'), keys: ['reminders.web'], words: [t('settings.groups.desktopNotifications'), 'push', 'browser', 'test'] },
          {
            id: 'reminders',
            title: t('settings.notificationsTab.whichReminders'),
            keys: ['reminders.events', 'reminders.tasks', 'reminders.missed', 'reminders.sound', 'reminders.repeat'],
            words: ['reminders', 'sound', t('settings.groups.remindAgain')],
          },
        ],
      },
    ],
  },
  {
    id: 'ambrose',
    get title() { return t('settings.groups.text', { name: assistantNameNow() }) },
    get desc() { return t('settings.groups.whatKnowsAboutYouHow', { name: assistantNameNow() }) },
    pages: [
      {
        id: 'about',
        title: t('settings.groups.aboutYou'),
        sections: [
          { id: 'about', title: t('settings.groups.aboutYou'), words: [t('settings.groups.writingPreferences'), 'role', 'languages', t('settings.groups.assistantName')] },
          { id: 'about-memories', title: t('memory.page.aboutYouMemories'), words: ['memories', 'remember'] },
        ],
      },
      // One Memory page: People & memories joined it; /ambrose/people redirects.
      { id: 'memory', title: t('settings.groups.memory'), sections: [{ id: 'memory', title: t('settings.groups.memory'), words: ['memories', 'remember', 'people', 'topics', 'suggestions', 'learn'] }] },
      {
        // Three kinds of saved instruction: the routines that run by themselves, the skills run with
        // /name, and the sweep rules of every bulk review.
        id: 'routines',
        title: t('settings.groups.standingOrdersRoutines'),
        sections: [
          { id: 'orders', title: t('settings.groups.automaticRoutines'), keys: ['meeting_prep_digest'], words: ['routines', 'schedule', 'digest', 'forward', 'note', t('settings.assistant.ordersSection.builtinForwardsName')] },
          { id: 'skills', title: t('common.skills'), words: [t('settings.groups.slashCommands')] },
          { id: 'sweep', title: t('settings.groups.sweepRules'), keys: ['sweep_rules'], words: ['sweep', 'review', 'cleanup', 'rules', t('settings.assistant.sweepSection.pastChoices')] },
        ],
      },
      {
        // What Ambrose does on incoming mail: briefs, reply suggestions, whose forwards it trusts.
        id: 'mail-help',
        title: t('settings.groups.mailHelp'),
        sections: [
          { id: 'briefs', title: t('settings.ambroseSections.briefs'), keys: ['brief_position'], words: ['brief'] },
          { id: 'reply-suggestions', title: t('settings.ambroseSections.replySuggestions'), keys: ['reply_suggestions'], words: [t('settings.groups.suggestedReplies')] },
          { id: 'trusted-addresses', title: t('settings.assistant.trustedSection.title'), words: ['forward', 'trusted', t('settings.assistant.trustedSection.wordsWork'), t('settings.assistant.trustedSection.wordsCode')] },
          { id: 'handled-elsewhere', title: t('settings.assistant.trustedSection.elsewhereTitle'), keys: ['handled_elsewhere'], words: ['alias', 'memory'] },
        ],
      },
      {
        id: 'models',
        title: t('common.models'),
        sections: [
          { id: 'local-models', title: t('settings.groups.localModelsOnlyForMe'), keys: ['local_models_only'], words: [t('common.localOnly'), t('settings.groups.hostedModels'), 'privacy'] },
          { id: 'models', title: t('common.models'), keys: ['models', 'assistant_images'], words: [t('settings.groups.modelChoice'), t('settings.assistant.modelsSection.images'), 'vision', 'photos'] },
          { id: 'model-use', title: t('settings.groups.modelUse'), words: ['usage', t('settings.groups.tokensUsed')] },
        ],
      },
      { id: 'lab', title: t('settings.groups.lab'), sections: [{ id: 'lab', title: t('settings.groups.decisionsLab'), words: ['experiments'] }] },
    ],
  },
  {
    // Agent access. Approvals and failed messages are queues, not settings: they are in the
    // Waiting panel and the Outbox.
    id: 'agents',
    title: t('settings.groups.agentsApi'),
    pages: [
      {
        id: 'agents',
        title: t('settings.groups.agentsApi'),
        sections: [
          { id: 'permissions', title: t('settings.groups.permissions'), words: [t('settings.groups.whatAgentsMayDo')] },
          { id: 'tokens', title: t('settings.groups.apiTokens'), words: ['token', 'mcp', t('settings.groups.claudeCode')] },
          { id: 'audit', title: t('settings.groups.auditLog'), words: ['log'] },
        ],
      },
    ],
  },
  {
    id: 'admin',
    title: t('settings.groups.admin'),
    pages: [
      {
        id: 'users',
        title: t('common.users'),
        sections: [
          { id: 'users', title: t('common.users'), words: ['people', 'members', t('settings.groups.addUser'), t('settings.groups.resetPassword'), 'organisation'] },
          { id: 'invites', title: t('settings.inviteMember.invites'), words: ['invite', 'link'] },
          { id: 'presets', title: t('settings.prepareUser.preparedForNewUsers'), words: ['prepare', 'onboarding'] },
        ],
      },
      {
        id: 'access',
        title: t('settings.groups.accessPolicies'),
        sections: [
          { id: 'access', title: t('settings.groups.groupPolicies'), words: ['groups', 'access', 'policies'] },
          { id: 'admin-connect', title: t('settings.groups.adminConnect'), keys: ['accounts.admin_connect'], words: [t('settings.groups.connectMailAccountsForMembers'), 'organisation'] },
        ],
      },
      {
        id: 'models',
        title: t('common.models'),
        sections: [
          { id: 'admin-model-defaults', title: t('settings.groups.whichModelDoesWhat'), words: [t('settings.groups.modelDefaults')] },
          { id: 'admin-local-policy', title: t('settings.groups.hostedModelsForEveryone'), keys: ['models.local_policy'], words: [t('settings.groups.localOnlyForEveryone')] },
          { id: 'admin-models', title: t('settings.groups.modelEndpoints'), words: ['vllm', 'ollama', 'openai', 'endpoint'] },
        ],
      },
      {
        id: 'web-search',
        title: t('settings.groups.webSearch'),
        sections: [
          { id: 'web-search', title: t('settings.groups.webSearch'), words: [t('settings.groups.searchProviders'), 'searxng', 'jina', 'firecrawl'] },
          { id: 'page-readers', title: t('settings.groups.pageReaders'), words: ['browserless', 'firecrawl', 'jina', 'reddit'] },
        ],
      },
      {
        id: 'calendars',
        title: t('settings.groups.calendarsAndSharing'),
        sections: [
          { id: 'admin-calendars', title: t('settings.groups.builtInCalendars'), keys: ['calendars.builtin', 'calendars.builtin_who'], words: ['built-in calendars', 'caldav'] },
          // The one sharing policy: calendars, notes and tables (calendar/sharing.py, notes/sharing.py).
          { id: 'admin-sharing', title: t('settings.groups.sharing'), keys: ['calendars.sharing'], words: ['sharing', 'notes', 'tables'] },
          { id: 'group-calendars', title: t('settings.groupCalendars.groupCalendars'), words: ['groups', 'shared'] },
        ],
      },
      {
        // Every phone setting on one page: DAV access for any app, and the Android apps Mailr serves.
        id: 'phones',
        title: t('settings.groups.phonesAndApps'),
        sections: [
          { id: 'admin-phone-access', title: t('settings.groups.phoneAccess'), keys: ['calendars.phone_access', 'calendars.phone_url'], words: ['davx5', 'caldav', 'carddav', 'ios'] },
          { id: 'admin-phones', title: t('settings.groups.androidApps'), keys: ['phone_apps.notes_min_version'], words: ['android', 'apk', t('settings.groups.oldestVersion'), 'update', 'push', 'ntfy'] },
        ],
      },
      {
        id: 'integrations',
        title: t('settings.groups.integrations'),
        sections: [{ id: 'admin-speakr', title: t('settings.groups.speakrForEveryone'), words: ['speakr', 'recordings', 'single sign-on', 'sso'] }],
      },
      { id: 'diagnostics', title: t('settings.groups.diagnostics'), sections: [{ id: 'diagnostics', title: t('settings.groups.diagnostics'), words: ['health', 'status', 'problems'] }] },
      {
        id: 'data',
        title: t('settings.groups.dataAndPrivacy'),
        sections: [
          { id: 'data-policies', title: t('settings.groups.dataPolicies'), words: ['local-only domains', 'edu', 'forwarding'] },
          { id: 'image-proxy', title: t('settings.groups.imageProxy'), words: ['images', 'egress'] },
        ],
      },
    ],
  },
]

/** Settings that live outside Settings, with where (the search test reads this). */
export const OUTSIDE_SETTINGS: Record<string, string> = {
  advanced_settings: t('settings.groups.theAdvancedSettingsSwitchAt'),
  nav_favorites: t('settings.groups.theNavigationAddToFavorites'),
  images_from: t('settings.groups.theReaderAlwaysDisplayImages'),
  account_folder_pins: t('settings.groups.theNavigationPinToAccount'),
  account_folders_more_open: t('settings.groups.theNavigationMoreFolders'),
  account_folders_hint_dismissed: t('settings.groups.theNavigationAccountsHint'),
  side_panel: t('settings.groups.theSidePanelButtons'),
  calendar_snap: t('settings.groups.theCalendarsOwnViewMenu'),
  calendar_dim_past: t('settings.groups.theCalendarsOwnViewMenu'),
  calendar_week_numbers: t('settings.groups.theCalendarsOwnViewMenu'),
  calendar_conflicts: t('settings.groups.theCalendarsOwnViewMenu'),
  calendar_video_template: t('settings.groups.theCalendarsOwnViewMenu'),
  calendar_view: t('settings.groups.theCalendarsOwnViewMenu2'),
  get llm_triage() { return t('settings.groups.andTheApiOnly', { name: assistantNameNow() }) },
}

/** Where each old tab went (before 7 Oct 2026 Settings had 15 tabs), and the pages that moved
 *  to another group or were folded into one (23 Dec 2026, A1). An old page that became a section
 *  of its group (/settings/ambrose/skills) needs no entry: legacyTarget finds the section. */
export const LEGACY_TABS: Record<string, string> = {
  general: 'mail/reading',
  labels: 'mail/labels',
  inbox: 'mail/inbox',
  accounts: 'mail/accounts',
  templates: 'mail/writing#templates',
  people: 'mail/people',
  filters: 'mail/filters',
  spam: 'mail/spam',
  screener: 'mail/spam#screener',
  assistant: 'ambrose',
  access: 'admin/access',
  activity: 'you/data#activity',
  notes: 'you/data#notes-export',
  'agents/activity': 'you/data#activity',
  'ambrose/people': 'ambrose/memory#memory-people',
  'you/security': 'you/sign-in',
  'ambrose/orders': 'ambrose/routines#orders',
  'ambrose/forwards': 'ambrose/mail-help#trusted-addresses',
  'calendar/calendar': 'calendar/accounts',
}

/** Old anchors, to the section that has them now (a section that was renamed, or an anchor
 *  inside a section). */
const LEGACY_ANCHORS: Record<string, string> = {
  speakr: 'speakr', what: 'notifications', 'push-mail': 'this-device',
  imap: 'app-passwords', 'phone-apps': 'app-passwords', 'set-account-folders': 'account-folders',
}

/** Queues that left Settings: approvals for the Waiting panel, failed messages for the Outbox. */
const LEFT_SETTINGS: Record<string, string> = { approvals: '/approvals', failed: '/mail/outbox' }

export function groupById(id: string | undefined): SettingsGroup | undefined {
  return SETTINGS_GROUPS.find((g) => g.id === id)
}

/** The page and group that hold a section. */
export function findSection(id: string): { group: SettingsGroup; page: SettingsPageDef; section: SettingsSection } | null {
  for (const group of SETTINGS_GROUPS)
    for (const page of group.pages)
      for (const section of page.sections) if (section.id === id) return { group, page, section }
  return null
}

/**
 * The new address for an old one, or null when the address is already new. `tab` is the first
 * part after /settings/, `sub` the second; `search` and `hash` come along, so a link such as
 * /settings/filters?new=… or /settings/agents#approvals keeps working.
 */
export function legacyTarget(tab: string | undefined, sub: string | undefined, search: string, hash: string): string | null {
  if (!tab) return null
  const params = new URLSearchParams(search)
  const old = hash.replace(/^#/, '')
  // Approvals and failed messages are no longer in Settings (/settings/agents#approvals).
  const left = LEFT_SETTINGS[old] ?? (sub ? LEFT_SETTINGS[sub] : undefined)
  if (left && tab === 'agents') return left
  if (tab === 'assistant') {
    // /settings/assistant?section=models (and ?part=lab) → /settings/ambrose/models
    const part = params.get('section') ?? params.get('part')
    params.delete('section')
    params.delete('part')
    const q = params.toString()
    const found = part ? legacyTarget('ambrose', part, q ? `?${q}` : '', hash) : null
    if (found) return found
    const ambrose = groupById('ambrose')!
    const page = ambrose.pages.find((p) => p.id === part)?.id ?? ambrose.pages[0].id
    return `/settings/ambrose/${page}${q ? `?${q}` : ''}${hash}`
  }
  // A page that moved to another group or into another page (/settings/agents/activity → /settings/you/data#activity).
  const moved = sub ? LEGACY_TABS[`${tab}/${sub}`] : undefined
  if (moved) {
    const [path, anchor] = moved.split('#')
    return `/settings/${path}${search}${hash || (anchor ? `#${anchor}` : '')}`
  }
  const g = groupById(tab)
  // An anchor that names a section of another page, or a renamed one (/settings/mail/accounts#imap,
  // /settings/mail/inbox#vip).
  const named = old ? findSection(LEGACY_ANCHORS[old] ?? old) : null
  if (g) {
    if (named && (named.group.id !== g.id || named.page.id !== sub || (LEGACY_ANCHORS[old] ?? old) !== old)) return `/settings/${named.group.id}/${named.page.id}${search}#${named.section.id}`
    // A page id that is really a section (/settings/ambrose/skills), or an old anchor.
    if (sub && !g.pages.some((p) => p.id === sub)) {
      const f = findSection(sub)
      if (f) return `/settings/${f.group.id}/${f.page.id}${search}#${f.section.id}`
      return `/settings/${g.id}${search}${hash}`
    }
    return null
  }
  const to = LEGACY_TABS[tab]
  if (!to) return `/settings${search}`
  const [path, anchor] = to.split('#')
  // An anchor of the old tab wins: it names a section, wherever that is now.
  if (named) return `/settings/${named.group.id}/${named.page.id}${search}#${named.section.id}`
  return `/settings/${path}${search}${anchor ? `#${anchor}` : hash}`
}

/**
 * Former names of renamed sections (UI-text sweep, October 2026),
 * kept as search words so older docs, notes and habits still find them. English only, as they were.
 */
export const FORMER_NAMES: Record<string, string[]> = {
  'admin-model-defaults': ['which model does what'], // i18n-ignore
  'trusted-addresses': ['addresses that speak for you'], // i18n-ignore
  'handled-elsewhere': ['addresses another assistant handles'], // i18n-ignore
  memory: ['what ambrose knows'], // i18n-ignore
  about: ['get to know you'], // i18n-ignore
  'free-busy': ['find a time with your groups'], // i18n-ignore
  filters: ['filters and blocked', 'filters and blocking', 'filters and blocked addresses'], // i18n-ignore
  blocked: ['filters and blocking', 'filters and blocked addresses'], // i18n-ignore
  password: ['change password', 'password and devices'], // i18n-ignore
  'sign-out-everywhere': ['password and devices'], // i18n-ignore
  devices: ['password and devices'], // i18n-ignore
  install: ['install the app', 'password and devices'], // i18n-ignore
  'app-passwords': ['phone and desktop apps', 'phones and other apps'], // i18n-ignore
  'account-folders': ['show each account separately'], // i18n-ignore
  orders: ['standing orders', 'routines'], // i18n-ignore
  sweep: ['sweep'], // i18n-ignore
  lab: ['decisions lab'], // i18n-ignore
  'this-layout': ['this layout'], // i18n-ignore
  'admin-calendars': ['calendars'], // i18n-ignore
  'admin-phones': ['phone apps'], // i18n-ignore
  name: ['your name'], // i18n-ignore
  picture: ['your picture'], // i18n-ignore
  // Titles that said "and" before they took "&".
  'text-spacing': ['text and spacing'], // i18n-ignore
  spam: ['spam and screener', 'spam & screener'], // i18n-ignore
  screener: ['spam and screener', 'spam & screener'], // i18n-ignore
  people: ['people and groups'], // i18n-ignore
  'calendar-accounts': ['calendar and task accounts'], // i18n-ignore
  'working-hours': ['working hours and new events'], // i18n-ignore
  invitations: ['invitations and repeating tasks'], // i18n-ignore
  briefs: ['briefs and replies', 'briefs and reply suggestions'], // i18n-ignore
  'reply-suggestions': ['briefs and replies', 'briefs and reply suggestions'], // i18n-ignore
  'data-policies': ['data and privacy'], // i18n-ignore
  'image-proxy': ['data and privacy'], // i18n-ignore
  'notes-export': ['export your notes'], // i18n-ignore
  'local-models': ['local models only for me'], // i18n-ignore
  notifications: ['what notifies you'], // i18n-ignore
  reminders: ['which reminders'], // i18n-ignore
  'this-device': ['on this computer'], // i18n-ignore
}

/** Every section with its group and page, for search (the palette's "Settings: …" entries). */
export function allSections(): { group: SettingsGroup; page: SettingsPageDef; section: SettingsSection }[] {
  return SETTINGS_GROUPS.flatMap((group) => group.pages.flatMap((page) => page.sections.map((section) => ({ group, page, section }))))
}

/** The words a search matches for a section: its title, its page and group, its words and the
 *  plain names of its settings, and its former names. */
export function sectionSearchText(s: { group: SettingsGroup; page: SettingsPageDef; section: SettingsSection }): string {
  const keys = (s.section.keys ?? []).map((k) => k.replace(/^reminders\./, '').replace(/[._]/g, ' '))
  // The assistant's group keeps its default name as a search word: "Ambrose" still finds it after a rename.
  const former = s.group.id === 'ambrose' ? [DEFAULT_ASSISTANT_NAME] : []
  return [s.section.title, s.page.title, s.group.title, ...(s.section.words ?? []), ...(FORMER_NAMES[s.section.id] ?? []), ...former, ...keys].join(' ').toLowerCase()
}
