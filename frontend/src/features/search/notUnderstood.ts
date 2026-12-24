// The search operators the server could not read ("is:bogus", "before:2026/13/45"), from the list
// pages already loaded for this search (GET /conversations `not_understood`). The search chips name
// them, so a search that finds nothing because of a typing slip says so.
import { useQueryClient } from '@tanstack/react-query'
import { useCallback, useSyncExternalStore } from 'react'

export function notUnderstoodIn(entries: [readonly unknown[], unknown][], q: string): string[] {
  for (const [key, data] of entries) {
    const p = key[1] as { q?: string } | undefined
    const bad = (data as { not_understood?: unknown } | undefined)?.not_understood
    if (p?.q === q && Array.isArray(bad) && bad.length) return bad.filter((x): x is string => typeof x === 'string')
  }
  return []
}

export function useNotUnderstood(q: string): string[] {
  const qc = useQueryClient()
  const subscribe = useCallback((cb: () => void) => qc.getQueryCache().subscribe(cb), [qc])
  // A string snapshot, so the component renders again only when the list of terms changes.
  const joined = useSyncExternalStore(subscribe, () => notUnderstoodIn(qc.getQueriesData({ queryKey: ['conversations'] }), q).join('\u0000'), () => '')
  return joined ? joined.split('\u0000') : []
}
