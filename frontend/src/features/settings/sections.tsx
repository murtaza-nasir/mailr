// The component of each section in groups.ts, by section id. The settings shell draws a page's
// sections in the order groups.ts gives; a section id without a component here fails the test in
// groups.test.ts.
//
// Each module loads on demand so opening Settings fetches only the sections on the visible page.

import { lazy, type ComponentType, type LazyExoticComponent } from 'react'

type Loader<M> = () => Promise<M>

function memo<M>(load: Loader<M>): Loader<M> {
  let promise: Promise<M> | null = null
  return () => (promise ??= load())
}

function lazyFrom<M, K extends keyof M>(load: Loader<M>, key: K): LazyExoticComponent<ComponentType> {
  return lazy(() => load().then((m) => ({ default: m[key] as unknown as ComponentType })))
}

const activityPage = memo(() => import('../activity/ActivityPage'))
const peopleTab = memo(() => import('../people/PeopleTab'))
const accessTab = memo(() => import('./access/AccessTab'))
const accountsTab = memo(() => import('./AccountsTab'))
const adminSpeakr = memo(() => import('./AdminSpeakr'))
const adminTab = memo(() => import('./AdminTab'))
const agentsTab = memo(() => import('./AgentsTab'))
const ambroseSections = memo(() => import('./AmbroseSections'))
const importanceReview = memo(() => import('./assistant/ImportanceReview'))
const labelLearningSection = memo(() => import('./assistant/LabelLearningSection'))
const labSection = memo(() => import('./assistant/LabSection'))
const localModelsSection = memo(() => import('./assistant/LocalModelsSection'))
const memorySection = memo(() => import('./assistant/MemorySection'))
const modelsSection = memo(() => import('./assistant/ModelsSection'))
const ordersSection = memo(() => import('./assistant/OrdersSection'))
const profileSection = memo(() => import('./assistant/ProfileSection'))
const skillsSection = memo(() => import('./assistant/SkillsSection'))
const sweepSection = memo(() => import('./assistant/SweepSection'))
const trustedAddresses = memo(() => import('./assistant/TrustedAddressesSection'))
const calendarTab = memo(() => import('./CalendarTab'))
const freeBusySection = memo(() => import('./FreeBusySection'))
const calendarPrefs = memo(() => import('./CalendarPrefs'))
const diagnosticsAdmin = memo(() => import('./DiagnosticsAdmin'))
const emailLinks = memo(() => import('./EmailLinks'))
const filtersTab = memo(() => import('./FiltersTab'))
const inboxTab = memo(() => import('./InboxTab'))
const labelsTab = memo(() => import('./LabelsTab'))
const labelColours = memo(() => import('./LabelColours'))
const lookSections = memo(() => import('./LookSections'))
const mailSections = memo(() => import('./MailSections'))
const notificationsTab = memo(() => import('./NotificationsTab'))
const phoneAppsAdmin = memo(() => import('./PhoneAppsAdmin'))
const pictureSection = memo(() => import('./PictureSection'))
const screenerTab = memo(() => import('./ScreenerTab'))
const spamTab = memo(() => import('./SpamTab'))
const speakrSection = memo(() => import('./SpeakrSection'))
const templatesTab = memo(() => import('./TemplatesTab'))
const webSearchAdmin = memo(() => import('./WebSearchAdmin'))
const pageReadersAdmin = memo(() => import('./PageReadersAdmin'))
const youSections = memo(() => import('./YouSections'))
const phoneCalendars = memo(() => import('./PhoneCalendars'))
const managedAccounts = memo(() => import('./ManagedAccounts'))

const Labels = lazy(() =>
  Promise.all([labelsTab(), labelColours()]).then(([{ LabelsTab }, { LabelColoursSetting }]) => ({
    default: function Labels() {
      return (
        <>
          <LabelsTab />
          <LabelColoursSetting />
        </>
      )
    },
  })),
)

export const SECTION_COMPONENTS: Record<string, ComponentType> = {
  // You
  picture: lazyFrom(pictureSection, 'PictureSection'),
  name: lazyFrom(youSections, 'NameSection'),
  'setup-guide': lazyFrom(youSections, 'SetupGuideSection'),
  region: lazyFrom(calendarPrefs, 'RegionSection'),
  password: lazyFrom(accountsTab, 'PasswordSection'),
  'sign-out-everywhere': lazyFrom(accountsTab, 'SignOutEverywhereSection'),
  devices: lazyFrom(accountsTab, 'DevicesSection'),
  install: lazyFrom(youSections, 'InstallSection'),
  'app-passwords': lazyFrom(accountsTab, 'AppPasswordsSection'),
  'phone-calendars': lazyFrom(phoneCalendars, 'PhoneCalendarsSection'),
  'email-links': lazyFrom(emailLinks, 'EmailLinksSection'),
  activity: lazyFrom(activityPage, 'ActivityPage'),
  'notes-export': lazyFrom(youSections, 'NotesExportSection'),
  imports: lazyFrom(youSections, 'ImportsSection'),
  // Look
  style: lazyFrom(lookSections, 'StyleSection'),
  colours: lazyFrom(lookSections, 'ColoursSection'),
  'light-dark': lazyFrom(lookSections, 'LightDarkSection'),
  'text-spacing': lazyFrom(lookSections, 'TextSpacingSection'),
  'this-layout': lazyFrom(lookSections, 'ThisLayoutSection'),
  keyboard: lazyFrom(lookSections, 'KeyboardSection'),
  // Mail
  reading: lazyFrom(mailSections, 'ReadingSection'),
  archive: lazyFrom(mailSections, 'ArchiveSection'),
  writing: lazyFrom(mailSections, 'WritingSection'),
  identities: lazyFrom(accountsTab, 'IdentitiesSection'),
  templates: lazyFrom(templatesTab, 'TemplatesTab'),
  away: lazyFrom(mailSections, 'AwaySection'),
  inbox: lazyFrom(inboxTab, 'InboxTab'),
  'importance-markers': lazyFrom(inboxTab, 'ImportanceMarkersSection'),
  vip: lazyFrom(mailSections, 'VipSection'),
  importance: lazyFrom(importanceReview, 'ImportanceReview'),
  labels: Labels,
  'label-learning': lazyFrom(labelLearningSection, 'LabelLearningSection'),
  'account-folders': lazyFrom(inboxTab, 'AccountFoldersSection'),
  filters: lazyFrom(filtersTab, 'FiltersTab'),
  spam: lazyFrom(spamTab, 'SpamTab'),
  blocked: lazyFrom(filtersTab, 'BlockedSection'),
  screener: lazyFrom(screenerTab, 'ScreenerTab'),
  people: lazyFrom(peopleTab, 'PeopleTab'),
  accounts: lazyFrom(accountsTab, 'MailAccountsSection'),
  speakr: lazyFrom(speakrSection, 'SpeakrSection'),
  // Calendar & tasks
  'calendar-accounts': lazyFrom(calendarTab, 'CalendarAccountsSection'),
  'working-hours': lazyFrom(calendarPrefs, 'WorkingHoursSection'),
  'reminder-defaults': lazyFrom(calendarPrefs, 'RemindersSection'),
  invitations: lazyFrom(calendarPrefs, 'InvitesAndTasksSection'),
  'free-busy': lazyFrom(freeBusySection, 'FreeBusySection'),
  // Notifications
  notifications: lazyFrom(notificationsTab, 'NotificationTypesSection'),
  'quiet-hours': lazyFrom(notificationsTab, 'QuietHoursSection'),
  'this-device': lazyFrom(notificationsTab, 'ThisDeviceSection'),
  reminders: lazyFrom(notificationsTab, 'ReminderNotificationsSection'),
  // Ambrose
  about: lazyFrom(profileSection, 'ProfileSection'),
  'about-memories': lazyFrom(memorySection, 'AboutYouMemories'),
  memory: lazyFrom(memorySection, 'MemorySection'),
  orders: lazyFrom(ordersSection, 'OrdersSection'),
  skills: lazyFrom(skillsSection, 'SkillsSection'),
  sweep: lazyFrom(sweepSection, 'SweepSection'),
  briefs: lazyFrom(ambroseSections, 'BriefsSection'),
  'reply-suggestions': lazyFrom(ambroseSections, 'ReplySuggestionsSection'),
  'trusted-addresses': lazyFrom(trustedAddresses, 'TrustedAddressesSection'),
  'handled-elsewhere': lazyFrom(trustedAddresses, 'HandledElsewhereSection'),
  'local-models': lazyFrom(localModelsSection, 'LocalModelsSection'),
  models: lazyFrom(modelsSection, 'ModelsSection'),
  'model-use': lazyFrom(localModelsSection, 'ModelUseSection'),
  lab: lazyFrom(labSection, 'LabSection'),
  // Agents & API
  permissions: lazyFrom(agentsTab, 'PermissionsPart'),
  tokens: lazyFrom(agentsTab, 'TokensPart'),
  audit: lazyFrom(agentsTab, 'AuditPart'),
  // Admin
  users: lazyFrom(adminTab, 'UsersSection'),
  invites: lazyFrom(adminTab, 'InvitesSection'),
  presets: lazyFrom(adminTab, 'PresetsSection'),
  access: lazyFrom(accessTab, 'AccessTab'),
  'admin-connect': lazyFrom(managedAccounts, 'AdminConnectSection'),
  'admin-model-defaults': lazyFrom(adminTab, 'DefaultsSection'),
  'admin-local-policy': lazyFrom(adminTab, 'LocalPolicySection'),
  'admin-models': lazyFrom(adminTab, 'ModelsSection'),
  'web-search': lazyFrom(webSearchAdmin, 'WebSearchSection'),
  'page-readers': lazyFrom(pageReadersAdmin, 'PageReadersSection'),
  'admin-calendars': lazyFrom(adminTab, 'CalendarsSection'),
  'admin-sharing': lazyFrom(adminTab, 'SharingSection'),
  'group-calendars': lazyFrom(adminTab, 'GroupCalendarsSection'),
  'admin-phone-access': lazyFrom(adminTab, 'PhoneAccessSection'),
  'admin-phones': lazyFrom(phoneAppsAdmin, 'PhoneAppsSection'),
  diagnostics: lazyFrom(diagnosticsAdmin, 'DiagnosticsSection'),
  'data-policies': lazyFrom(adminTab, 'PoliciesSection'),
  'image-proxy': lazyFrom(adminTab, 'ImageProxySection'),
  'admin-speakr': lazyFrom(adminSpeakr, 'AdminSpeakrSection'),
}
