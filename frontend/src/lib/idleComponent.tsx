// A component whose code is a chunk of its own, fetched while the browser is idle after the first
// page: the first page does not wait for it, and by the time someone opens the sheet or dialog
// that shows it the code is almost always there. If not, `fallback` holds its place for the moment
// it takes to arrive.
import { createElement, useEffect, useState, type ComponentType, type ReactNode } from 'react'

export function idleComponent<P extends object>(load: () => Promise<ComponentType<P>>, fallback: ReactNode = null): ComponentType<P> & { preload: () => Promise<ComponentType<P>> } {
  let loaded: ComponentType<P> | null = null
  let loading: Promise<ComponentType<P>> | null = null
  const preload = () => (loading ??= load().then((c) => (loaded = c)))
  if (typeof window !== 'undefined') {
    if ('requestIdleCallback' in window) window.requestIdleCallback(() => void preload(), { timeout: 3000 })
    else setTimeout(() => void preload(), 500)
  }
  function Idle(props: P) {
    const [C, setC] = useState<ComponentType<P> | null>(() => loaded)
    useEffect(() => {
      if (C) return
      let live = true
      void preload().then((c) => live && setC(() => c))
      return () => { live = false }
    }, [C])
    return C ? createElement(C, props) : fallback
  }
  return Object.assign(Idle, { preload })
}
