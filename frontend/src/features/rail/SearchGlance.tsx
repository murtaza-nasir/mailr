// Mail search with events, tasks and notes: above the mail results in the All scope, the top three matching events (upcoming
// first), the top three open tasks and the top three notes, each with "See all", in the order of the
// app the search started in (features/search/scope.ts).
// Mail operators that mean a person pass through as `with:`; other mail-only operators drop out.
// ACT event.search @web.list, ACT task.search @web.list, ACT note.search @web.list

import { CalendarDays, CircleCheck, ListChecks, StickyNote, Table2 } from 'lucide-react'
import { Fragment, useMemo, type ReactNode } from 'react'
import { Link } from 'react-router'
import { useSettings } from '../../api/hooks'
import { formatDate, formatTime, parseISO, isISODate, resolveDatePrefs } from '../../lib/dates'
import { calendarSearchPath, eventPath, notePath, notesPath, tableRoutePath, taskPath, taskSearchPath } from '../../lib/routes'
import type { GlanceGroup } from '../search/scope'
import { toCalendarQuery, useGlance } from './searchGlanceQuery'
import './panels.css'
import { t as tr } from '../../i18n'

export { toCalendarQuery, useGlance }

export function SearchGlance({ q, order = ['notes', 'events', 'tasks'] }: { q: string; order?: GlanceGroup[] }) {
  const s = useSettings() as unknown as { timezone?: string; week_start?: number | string; time_format?: string }
  const prefs = useMemo(() => resolveDatePrefs(s), [s])
  const { cq, events, tasks, notes, tables, total } = useGlance(q)
  if (!cq || !total) return null
  const when = (s: string | null | undefined, allDay?: boolean) => {
    if (!s) return ''
    if (allDay || isISODate(s)) return formatDate(s.slice(0, 10), 'day')
    const d = parseISO(s, prefs.zone)
    return d ? `${formatDate(d, 'day', prefs.zone)}, ${formatTime(d, prefs, { compact: true })}` : ''
  }
  const cols: Record<GlanceGroup, ReactNode> = {
    notes: (
      <>
      {notes.length + tables.length > 0 && (
        <div className="sg-col" data-testid="search-notes">
          <div className="sg-head">
            <StickyNote size={16} aria-hidden /> <b>{tr('common.notes')}</b>
            <Link className="btn text sm" to={notesPath('search', cq)}>{tr('rail.searchGlance.seeAllInNotes')}</Link>
          </div>
          {notes.map((n) => (
            <Link key={n.id} className="sg-row" to={notePath(n.id, n.matches?.find((m) => m.item_id)?.item_id ?? null)}>
              {n.kind === 'checklist' ? <ListChecks size={14} aria-hidden /> : <StickyNote size={14} aria-hidden />}
              <span className="sg-title">{n.title || (n.kind === 'checklist' ? tr('common.untitledList') : tr('common.untitledNote'))}</span>
              <span className="sg-when">{n.matches?.[0]?.text ?? (n.kind === 'text' ? n.body.slice(0, 80) : '')}</span>
            </Link>
          ))}
          {/* Tables that match, after the notes. */}
          {tables.map((t) => (
            <Link key={t.id} className="sg-row" to={tableRoutePath(t.id, null, t.matches?.[0]?.row_id ?? null)}>
              <Table2 size={14} aria-hidden />
              <span className="sg-title">{t.name || tr('common.untitledTable')}</span>
              <span className="sg-when">{t.matches?.[0]?.text ?? ''}</span>
            </Link>
          ))}
        </div>
      )}
      </>
    ),
    events: (
      <>
      {events.length > 0 && (
        <div className="sg-col">
          <div className="sg-head">
            <CalendarDays size={16} aria-hidden /> <b>{tr('common.events')}</b>
            <Link className="btn text sm" to={calendarSearchPath(cq)}>{tr('rail.searchGlance.seeAllInCalendar')}</Link>
          </div>
          {events.map((h) => (
            <Link key={`${h.uid}|${h.occurrence ?? h.start}`} className="sg-row" to={eventPath(h.uid, h.occurrence ?? h.start ?? '')}>
              <i className="sg-dot" style={{ background: h.color || h.calendar_color || 'var(--primary)' }} />
              <span className="sg-title">{h.summary || tr('rail.searchGlance.noTitle')}</span>
              <span className="sg-when">{when(h.start, h.all_day)}{h.location ? ` · ${h.location}` : ''}</span>
            </Link>
          ))}
        </div>
      )}
      </>
    ),
    tasks: (
      <>
      {tasks.length > 0 && (
        <div className="sg-col">
          <div className="sg-head">
            <CircleCheck size={16} aria-hidden /> <b>{tr('common.tasks')}</b>
            <Link className="btn text sm" to={taskSearchPath(cq)}>{tr('rail.searchGlance.seeAllInTasks')}</Link>
          </div>
          {tasks.map((h) => (
            <Link key={h.uid} className="sg-row" to={taskPath(h.uid)}>
              <i className="sg-ring" />
              <span className="sg-title">{h.summary}</span>
              <span className="sg-when">{h.due ? tr('rail.searchGlance.due', { when: when(h.due) }) : ''}</span>
            </Link>
          ))}
        </div>
      )}
      </>
    ),
  }
  return (
    <section className="sg" role="region" aria-label={tr('rail.searchGlance.eventsTasksAndNotes')}>
      {order.map((g) => <Fragment key={g}>{cols[g]}</Fragment>)}
    </section>
  )
}
