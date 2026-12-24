// Whether the sidebar shows as a rail of icons: the user's choice on a wide window; on a
// tablet-sized one (lib/breakpoints) a rail until the main menu opens it.
import { useMediaQuery } from '../../hooks/useMediaQuery'
import { TABLET_QUERY } from '../../lib/breakpoints'
import { useUI } from '../../stores/ui'

export function useSidebarCollapsed(): boolean {
  const tablet = useMediaQuery(TABLET_QUERY)
  const stored = useUI((s) => s.sidebarCollapsed)
  const open = useUI((s) => s.tabletNavOpen)
  return tablet ? !open : stored
}
