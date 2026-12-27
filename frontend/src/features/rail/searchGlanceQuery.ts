// Query layer for SearchGlance: kept separate from SearchGlance.tsx, features/tasks and
// features/notes so MailList can ask whether other apps have search hits without bundling those
// features into the main mail entry chunk.

import { useQuery } from '@tanstack/react-query'
import { api, request } from '../../api/client'
import { qk } from '../../api/hooks'
import type { Note } from '../notes/types'
import type { Table } from '../tables/types'

const PERSON = /^-?(from|to|cc|bcc|with):/i
const DROP = /^-?(in|label|is|has|category|filename|larger|smaller|older_than|newer_than|after|before|subject|list|deliveredto|rfc822msgid|size|recording):/i

/** A mail query as a calendar query: free words and quoted phrases stay, people become `with:`. */
export function toCalendarQuery(q: string): string {
  const parts = q.match(/-?\w+:"[^"]*"|-?\w+:\S+|"[^"]*"|\S+/g) ?? []
  const out: string[] = []
  for (const p of parts) {
    if (PERSON.test(p)) {
      const neg = p.startsWith('-')
      const v = p.slice(p.indexOf(':') + 1)
      if (v) out.push(`${neg ? '-' : ''}with:${v}`)
    } else if (!DROP.test(p) && !/^(OR|AND)$/.test(p)) out.push(p)
  }
  return out.join(' ').trim()
}

export interface GlanceHit {
  kind: 'event' | 'task'
  uid: string
  summary: string
  start?: string
  end?: string | null
  all_day?: boolean
  occurrence?: string
  location?: string
  due?: string | null
  status?: string
  completed?: boolean
  calendar_color?: string | null
  color?: string | null
}

function useHits(q: string, kind: 'event' | 'task') {
  const query = kind === 'task' ? `${q} -is:done` : q // i18n-ignore: search operator, not prose
  return useQuery<GlanceHit[]>({
    queryKey: [...qk.calendar.search(query), kind],
    queryFn: async ({ signal }) => {
      const r = await api.get<{ items: GlanceHit[] }>('/calendar/search', { q: query, kind, limit: 3 }, signal)
      return (r.items ?? []).filter((h) => (kind === 'task' ? !(h.completed === true || h.status === 'completed') : true)).slice(0, 3)
    },
    enabled: !!q,
    staleTime: 30_000,
    retry: false,
  })
}

function useNotesGlance(q: string, limit: number, enabled: boolean) {
  return useQuery<{ notes: Note[]; tables: Table[] }>({
    queryKey: ['notes', 'search', q, limit] as const,
    queryFn: async ({ signal }) => {
      const r = await request<{ notes?: Note[]; tables?: Table[] }>('/notes/search', { query: { q, limit }, signal })
      return { notes: r.notes ?? [], tables: r.tables ?? [] }
    },
    enabled: enabled && !!q.trim(),
    staleTime: 10_000,
  })
}

/** The groups' hits for a mail query (shared with the mail list, which says "No mail matches" when
 * only these have hits). */
export function useGlance(q: string, enabled = true) {
  const cq = enabled ? toCalendarQuery(q) : ''
  const ev = useHits(cq, 'event')
  const tk = useHits(cq, 'task')
  const nt = useNotesGlance(cq, 3, !!cq)
  const events = ev.data ?? []
  const tasks = tk.data ?? []
  const notes = (nt.data?.notes ?? []).slice(0, 3)
  // Tables share the Notes section: the top 3 of both.
  const tables = (nt.data?.tables ?? []).slice(0, Math.max(0, 3 - notes.length))
  return { cq, events, tasks, notes, tables, total: events.length + tasks.length + notes.length + tables.length }
}
