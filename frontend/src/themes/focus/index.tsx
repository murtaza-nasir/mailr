// Focus code and styles, loaded on first use (registry.ts).
import type { ThemeParts } from '../types'
import { FocusRow } from './FocusRow'
import { FocusShell } from './FocusShell'
import './focus.css'

const parts: ThemeParts = {
  Shell: FocusShell,
  list: {
    Row: FocusRow,
    rowHeight: (narrow) => (narrow ? 76 : 52),
    toolbar: 'full',
    tabsPlacement: 'top',
  },
}
export default parts
