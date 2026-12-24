// ACT-SURFACES: web.table
// The table routes (lib/routes.ts), where a table citation opens (features/rail/assistant/citations.ts) and
// the open table in the assistant's screen context (assistant-context/appContext.ts). ACT table.search
import { describe, expect, it } from 'vitest'
import { appContext } from '../assistant-context/appContext'
import { appFromPath, legacyTableRedirect, parseNotesPath, parseTablePath, rememberAppPath, appHome, tableFormPath, tableRoutePath } from '../../lib/routes'
import { scopeForPath } from '../../lib/shortcuts'
import { citationRoute } from '../rail/assistant/citations'
import { useTableUI } from './store'

describe('table routes', () => {
  it('parses and builds the three forms', () => {
    expect(parseTablePath('/notes/tables/tabc123')).toEqual({ id: 'tabc123', view: null, row: null })
    expect(parseTablePath('/notes/tables/tabc123/v/v9/r/0192-ab')).toEqual({ id: 'tabc123', view: 'v9', row: '0192-ab' })
    expect(parseTablePath('/notes/tables')).toBeNull()
    // The old root is no table path: it redirects first.
    expect(parseTablePath('/tables/t/tabc123')).toBeNull()
    // The members-only "Add a row" form.
    expect(parseTablePath('/notes/tables/tabc123/add')).toEqual({ id: 'tabc123', view: null, row: null, form: true })
    expect(tableFormPath('tabc123')).toBe('/notes/tables/tabc123/add')
    expect(tableRoutePath('tabc123', 'v9', 'r1')).toBe('/notes/tables/tabc123/v/v9/r/r1')
    expect(tableRoutePath('tabc123')).toBe('/notes/tables/tabc123')
    expect(tableRoutePath('a/b c')).toBe('/notes/tables/a%2Fb%20c')
    expect(parseTablePath(tableRoutePath('a/b c'))?.id).toBe('a/b c')
  })
  it('is a table, not a view of the grid; /notes/tables is the Tables view', () => {
    expect(parseNotesPath('/notes/tables/tabc123')).toBeNull()
    expect(parseNotesPath('/notes/tables/tabc123/r/r1')).toBeNull()
    expect(parseNotesPath('/notes/tables')?.view).toBe('tables')
  })
  it('sends the old addresses to the new ones, query and hash kept', () => {
    expect(legacyTableRedirect('/tables')).toBe('/notes/tables')
    expect(legacyTableRedirect('/tables/')).toBe('/notes/tables')
    expect(legacyTableRedirect('/tables/anything')).toBe('/notes/tables')
    expect(legacyTableRedirect('/tables/t/tabc123')).toBe('/notes/tables/tabc123')
    expect(legacyTableRedirect('/tables/t/tabc123/v/v9/r/r1', '?q=x', '#c-2')).toBe('/notes/tables/tabc123/v/v9/r/r1?q=x#c-2')
    expect(legacyTableRedirect('/tables/t/tabc123/add')).toBe('/notes/tables/tabc123/add')
    expect(legacyTableRedirect('/tables', '?a=1')).toBe('/notes/tables?a=1')
    expect(legacyTableRedirect('/notes/tables/tabc123')).toBeNull()
  })
  it('belongs to the Notes app and its keys', () => {
    expect(appFromPath('/notes/tables/tabc123')).toBe('notes')
    expect(appFromPath('/tables/t/tabc123')).toBe('notes')
    expect(scopeForPath('/notes/tables/tabc123')).toBe('notes')
  })
  it('is a place to come back to in Notes; its row form is not', () => {
    rememberAppPath('/notes/tables/tabc123/r/r1')
    expect(appHome('notes')).toBe('/notes/tables/tabc123')
  })
  it('opens a cited table or row', () => {
    const base = { conversation_id: null, message_id: null, quote: null, verified: true }
    expect(citationRoute({ ...base, kind: 'table', table: 'tabc', row: null })).toBe('/notes/tables/tabc')
    expect(citationRoute({ ...base, kind: 'table', table: 'tabc', row: 'r1' })).toBe('/notes/tables/tabc/r/r1')
  })
  it('tells the assistant what the open table shows', () => {
    useTableUI.getState().set({ id: 'tabc', view: 'v1', filters: [{ col: 'c1', op: 'is', value: 'o1' }], sort: [], focused_row: 'r2', focused_column: 'c3', selected_rows: ['r2', 'r3'] })
    expect(appContext('/notes/tables/tabc', '')).toEqual({ table: {
      id: 'tabc', view: 'v1', filters: [{ col: 'c1', op: 'is', value: 'o1' }], sort: [], focused_row: 'r2', focused_column: 'c3', selected_rows: ['r2', 'r3'],
    } })
    expect(appContext('/notes/tables/tabc/r/r9', '').table?.focused_row).toBe('r9')
    expect(appContext('/notes/tables/tother', '').table?.selected_rows).toEqual([])
  })
})
