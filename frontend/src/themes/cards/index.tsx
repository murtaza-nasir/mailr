// Cards code and styles, loaded on first use (registry.ts).
import { arrangeByBundle } from '../shared/grouping'
import type { ThemeParts } from '../types'
import { BundleHead, CardRow } from './CardRow'
import { CardsShell } from './CardsShell'
import './cards.css'

const parts: ThemeParts = {
  Shell: CardsShell,
  list: {
    Row: CardRow,
    rowHeight: () => 112,
    arrange: arrangeByBundle,
    GroupHead: BundleHead,
    toolbar: 'full',
    tabsPlacement: 'top',
  },
}
export default parts
