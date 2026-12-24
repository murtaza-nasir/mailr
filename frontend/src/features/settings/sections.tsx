// The component of each section in groups.ts, by section id. The settings shell draws a page's
// sections in the order groups.ts gives; a section id without a component here fails the test in
// groups.test.ts.

import type { ComponentType } from 'react'
import { ActivityPage } from '../activity/ActivityPage'
import { PeopleTab } from '../people/PeopleTab'
import { AccessTab } from './access/AccessTab'
import { AppPasswordsSection, DevicesSection, IdentitiesSection, MailAccountsSection, PasswordSection, SignOutEverywhereSection } from './AccountsTab'
import { AdminSpeakrSection } from './AdminSpeakr'
import { CalendarsSection, DefaultsSection, GroupCalendarsSection, ImageProxySection, InvitesSection, LocalPolicySection, ModelsSection as AdminModelsSection, PhoneAccessSection, PoliciesSection, PresetsSection, SharingSection, UsersSection } from './AdminTab'
import { AuditPart, PermissionsPart, TokensPart } from './AgentsTab'
import { BriefsSection, ReplySuggestionsSection } from './AmbroseSections'
import { ImportanceReview } from './assistant/ImportanceReview'
import { LabelLearningSection } from './assistant/LabelLearningSection'
import { LabSection } from './assistant/LabSection'
import { LocalModelsSection, ModelUseSection } from './assistant/LocalModelsSection'
import { AboutYouMemories, MemorySection } from './assistant/MemorySection'
import { ModelsSection } from './assistant/ModelsSection'
import { OrdersSection } from './assistant/OrdersSection'
import { ProfileSection } from './assistant/ProfileSection'
import { SkillsSection } from './assistant/SkillsSection'
import { SweepSection } from './assistant/SweepSection'
import { HandledElsewhereSection, TrustedAddressesSection } from './assistant/TrustedAddressesSection'
import { CalendarAccountsSection } from './CalendarTab'
import { FreeBusySection } from './FreeBusySection'
import { InvitesAndTasksSection, RegionSection, RemindersSection, WorkingHoursSection } from './CalendarPrefs'
import { DiagnosticsSection } from './DiagnosticsAdmin'
import { EmailLinksSection } from './EmailLinks'
import { BlockedSection, FiltersTab } from './FiltersTab'
import { AccountFoldersSection, ImportanceMarkersSection, InboxTab } from './InboxTab'
import { LabelColoursSetting } from './LabelColours'
import { LabelsTab } from './LabelsTab'
import { ColoursSection, KeyboardSection, LightDarkSection, StyleSection, TextSpacingSection, ThisLayoutSection } from './LookSections'
import { ArchiveSection, AwaySection, ReadingSection, VipSection, WritingSection } from './MailSections'
import { NotificationTypesSection, QuietHoursSection, ReminderNotificationsSection, ThisDeviceSection } from './NotificationsTab'
import { PhoneAppsSection as AdminPhoneAppsSection } from './PhoneAppsAdmin'
import { PictureSection } from './PictureSection'
import { ScreenerTab } from './ScreenerTab'
import { SpamTab } from './SpamTab'
import { SpeakrSection } from './SpeakrSection'
import { TemplatesTab } from './TemplatesTab'
import { WebSearchSection } from './WebSearchAdmin'
import { PageReadersSection } from './PageReadersAdmin'
import { ImportsSection, InstallSection, NameSection, NotesExportSection, SetupGuideSection } from './YouSections'
import { PhoneCalendarsSection } from './PhoneCalendars'
import { AdminConnectSection } from './ManagedAccounts'

function Labels() {
  return (
    <>
      <LabelsTab />
      <LabelColoursSetting />
    </>
  )
}

export const SECTION_COMPONENTS: Record<string, ComponentType> = {
  // You
  picture: PictureSection,
  name: NameSection,
  'setup-guide': SetupGuideSection,
  region: RegionSection,
  password: PasswordSection,
  'sign-out-everywhere': SignOutEverywhereSection,
  devices: DevicesSection,
  install: InstallSection,
  'app-passwords': AppPasswordsSection,
  'phone-calendars': PhoneCalendarsSection,
  'email-links': EmailLinksSection,
  activity: ActivityPage,
  'notes-export': NotesExportSection,
  imports: ImportsSection,
  // Look
  style: StyleSection,
  colours: ColoursSection,
  'light-dark': LightDarkSection,
  'text-spacing': TextSpacingSection,
  'this-layout': ThisLayoutSection,
  keyboard: KeyboardSection,
  // Mail
  reading: ReadingSection,
  archive: ArchiveSection,
  writing: WritingSection,
  identities: IdentitiesSection,
  templates: TemplatesTab,
  away: AwaySection,
  inbox: InboxTab,
  'importance-markers': ImportanceMarkersSection,
  vip: VipSection,
  importance: ImportanceReview,
  labels: Labels,
  'label-learning': LabelLearningSection,
  'account-folders': AccountFoldersSection,
  filters: FiltersTab,
  spam: SpamTab,
  blocked: BlockedSection,
  screener: ScreenerTab,
  people: PeopleTab,
  accounts: MailAccountsSection,
  speakr: SpeakrSection,
  // Calendar & tasks
  'calendar-accounts': CalendarAccountsSection,
  'working-hours': WorkingHoursSection,
  'reminder-defaults': RemindersSection,
  invitations: InvitesAndTasksSection,
  'free-busy': FreeBusySection,
  // Notifications
  notifications: NotificationTypesSection,
  'quiet-hours': QuietHoursSection,
  'this-device': ThisDeviceSection,
  reminders: ReminderNotificationsSection,
  // Ambrose
  about: ProfileSection,
  'about-memories': AboutYouMemories,
  memory: MemorySection,
  orders: OrdersSection,
  skills: SkillsSection,
  sweep: SweepSection,
  briefs: BriefsSection,
  'reply-suggestions': ReplySuggestionsSection,
  'trusted-addresses': TrustedAddressesSection,
  'handled-elsewhere': HandledElsewhereSection,
  'local-models': LocalModelsSection,
  models: ModelsSection,
  'model-use': ModelUseSection,
  lab: LabSection,
  // Agents & API
  permissions: PermissionsPart,
  tokens: TokensPart,
  audit: AuditPart,
  // Admin
  users: UsersSection,
  invites: InvitesSection,
  presets: PresetsSection,
  access: AccessTab,
  'admin-connect': AdminConnectSection,
  'admin-model-defaults': DefaultsSection,
  'admin-local-policy': LocalPolicySection,
  'admin-models': AdminModelsSection,
  'web-search': WebSearchSection,
  'page-readers': PageReadersSection,
  'admin-calendars': CalendarsSection,
  'admin-sharing': SharingSection,
  'group-calendars': GroupCalendarsSection,
  'admin-phone-access': PhoneAccessSection,
  'admin-phones': AdminPhoneAppsSection,
  diagnostics: DiagnosticsSection,
  'data-policies': PoliciesSection,
  'image-proxy': ImageProxySection,
  'admin-speakr': AdminSpeakrSection,
}
