// Desk code and styles, loaded on first use (registry.ts).
import { arrangeSorted } from '../shared/grouping'
import type { ThemeParts } from '../types'
import { DeskHeader, DeskRow } from './DeskTable'
import { DeskShell } from './DeskShell'
import './desk.css'

const parts: ThemeParts = {
  Shell: DeskShell,
  list: {
    Row: DeskRow,
    rowHeight: (narrow) => (narrow ? 44 : 26),
    arrange: arrangeSorted,
    ListHeader: DeskHeader,
    toolbar: 'minimal',
    tabsPlacement: 'top',
    tabIndicators: 'compact',
  },
}
export default parts
