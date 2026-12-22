// The style picker in quick settings and the Workspace ribbon. Its code, thumbnails and colour
// swatches load when the picker first opens; preloadThemePicker starts that on a pointer over or
// focus on the button that opens it.

import { lazy, Suspense, type ComponentProps } from 'react'

const load = () => import('./ThemePicker')
const ThemePicker = lazy(() => load().then((m) => ({ default: m.ThemePicker })))

export function preloadThemePicker() {
  load().catch(() => undefined)
}

export function LazyThemePicker(props: ComponentProps<typeof ThemePicker>) {
  return (
    <Suspense fallback={<div className="theme-picker" aria-busy="true" style={{ minHeight: 120 }} />}>
      <ThemePicker {...props} />
    </Suspense>
  )
}
