// The layout widths, one place for the code (the CSS media queries use the same numbers).
// Below 720 px the phone layout (bottom tab bar, one pane at a time); a tablet in portrait
// (768–834 px) and anything wider gets the desktop layout. Up to 1023 px the sidebar is a rail
// of icons unless the main menu opens it.

/** The phone layout. */
export const PHONE_QUERY = '(max-width: 719px)'
/** The desktop layout on a tablet-sized screen: the sidebar starts collapsed. */
export const TABLET_QUERY = '(min-width: 720px) and (max-width: 1023px)'

export function matches(query: string): boolean {
  return typeof window !== 'undefined' && typeof window.matchMedia === 'function' && window.matchMedia(query).matches
}
