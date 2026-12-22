import { ConversationRow } from '../../features/mail/ConversationRow'
import type { ThemeParts } from '../types'
import { ClassicShell } from './ClassicShell'

/** Classic's code. It is part of the first page: the theme most people use, and the one shown
 *  when another theme's code cannot load (registry.ts). Its styles are the base styles. */
export const classicParts: ThemeParts = {
  Shell: ClassicShell,
  list: {
    Row: ConversationRow,
    rowHeight: (narrow) => (narrow ? 72 : 40),
    toolbar: 'full',
    tabsPlacement: 'inside',
  },
}
