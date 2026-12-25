// The date-and-time field (fields.tsx) for the snooze, remind and quick-create sheets, loaded apart
// from the first page (lib/idleComponent), and the plain helpers those sheets use with it.
import { createElement, type ComponentProps } from 'react'
import { idleComponent } from '../../lib/idleComponent'
import './fields.css'

type Props = ComponentProps<typeof import('./fields').DateTimeField>

export const DateTimeField = idleComponent<Props>(
  () => import('./fields').then((m) => m.DateTimeField),
  createElement('div', { className: 'dt-field-loading', style: { minHeight: 64 } }),
)

export { dayTimeOf, instantOf, isAhead, type DayTime } from './dayTime'
