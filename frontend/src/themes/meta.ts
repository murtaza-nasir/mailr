// What the first page needs to know about every theme: its name and words for the picker, and the
// settings it forces. The themes' code (frame, rows, stylesheet) is in each theme's folder and
// loads on first use (registry.ts).

import type { ThemeId, ThemeMeta } from './types'
import { t } from '../i18n'

export const THEME_META: Record<ThemeId, ThemeMeta> = {
  classic: {
    id: 'classic',
    name: t('themes.classic.index.classic'),
    tagline: t('themes.classic.index.roomyWithLabelsInA'),
    description: t('themes.classic.index.labelsInASidebarOne'),
    apps: { eventDetail: 'popover', taskDetail: 'pane', noteDetail: 'popover', taskList: 'list' },
  },
  office: {
    id: 'office',
    name: t('themes.office.index.workspace'),
    tagline: t('themes.office.index.threePanesARibbonAnd'),
    description: t('themes.office.index.folderTreeARibbonOf'),
    apps: { eventDetail: 'pane', taskDetail: 'pane', noteDetail: 'pane', taskList: 'list' },
    // The reading pane is the shell's own (tabbed); on phones conversations open full screen.
    readingPane: () => 'right',
    externalReader: true,
  },
  focus: {
    id: 'focus',
    name: t('themes.focus.index.focus'),
    tagline: t('themes.focus.index.keyboardFirstOneCalmColumn'),
    description: t('themes.focus.index.noSidebarGoAnywhereAnd'),
    apps: { eventDetail: 'card', taskDetail: 'card', noteDetail: 'card', taskList: 'list' },
    // One column: conversations replace the list.
    readingPane: () => 'none',
  },
  desk: {
    id: 'desk',
    name: t('themes.desk.index.desk'),
    tagline: t('themes.desk.index.denseWithASortableTable'),
    description: t('themes.desk.index.folderPaneWithUnreadAnd'),
    apps: { eventDetail: 'popover', taskDetail: 'below', noteDetail: 'below', taskList: 'table' },
    // Preview below the table on wide screens; phones open conversations full screen.
    readingPane: () => 'below',
    paneChoices: ['below', 'right', 'none'],
  },
  cards: {
    id: 'cards',
    name: t('themes.cards.index.cards'),
    tagline: t('themes.cards.index.bundledCardsAndColour'),
    description: t('themes.cards.index.peopleFirstNotificationsAndNewsletters'),
    apps: { eventDetail: 'sheet', taskDetail: 'sheet', noteDetail: 'sheet', taskList: 'list' },
    // A reading card beside the list on wide screens; one at a time on smaller ones.
    readingPane: (wide) => (wide ? 'right' : 'none'),
    paneChoices: ['right', 'none'],
  },
}
