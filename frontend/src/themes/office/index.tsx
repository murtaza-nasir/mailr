// Workspace (Office) code and styles, loaded on first use (registry.ts).
import { arrangeByDate } from '../shared/grouping'
import type { ThemeParts } from '../types'
import { OfficeGroupHead, OfficeRow } from './OfficeRow'
import { OfficeShell } from './OfficeShell'
import './office.css'

const parts: ThemeParts = {
  Shell: OfficeShell,
  list: {
    Row: OfficeRow,
    rowHeight: () => 76,
    arrange: arrangeByDate,
    GroupHead: OfficeGroupHead,
    toolbar: 'minimal',
    tabsPlacement: 'top',
  },
}
export default parts
