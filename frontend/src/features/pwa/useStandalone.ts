// Standalone display-mode check shared by TopBar and InstallGuide without pulling InstallGuide UI
// into the initial entry bundle.

import { useSyncExternalStore } from 'react'
import { isStandalone, useInstall } from '../../lib/pwa'

function subscribeDisplayMode(cb: () => void) {
  const mq = window.matchMedia('(display-mode: standalone)')
  mq.addEventListener?.('change', cb)
  return () => mq.removeEventListener?.('change', cb)
}

/** True while mailr runs as the installed app. */
export function useStandalone(): boolean {
  const installedNow = useInstall((s) => s.installed)
  const standalone = useSyncExternalStore(subscribeDisplayMode, isStandalone, () => false)
  return standalone || (installedNow && isStandalone())
}
