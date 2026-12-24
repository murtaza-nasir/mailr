import { describe, expect, it } from 'vitest'
import { catchUpChanges, type ChangesGet } from './changesCursor'
import type { Changes } from './types'

const page = (cursor: number, entities: string[], more = false, reset?: boolean): Changes => ({
  cursor, more, server_time: '', changes: entities.map((entity, i) => ({ entity, id: i, op: 'upsert' })) as Changes['changes'], ...(reset ? { reset } : {}),
})

function server(answers: Record<string, Changes>) {
  const asked: string[] = []
  const get: ChangesGet = async (params) => {
    const key = 'head' in params ? 'head' : `since=${params.since}`
    asked.push(key)
    const a = answers[key]
    if (!a) throw new Error(`unexpected ${key}`)
    return a
  }
  return { get, asked }
}

describe('catchUpChanges', () => {
  it('starts a new tab at the head of the log, not at its oldest change', async () => {
    const s = server({ head: page(707, []) })
    expect(await catchUpChanges(s.get, null)).toEqual({ cursor: 707, entities: new Set() })
    expect(s.asked).toEqual(['head'])
  })

  it('walks forward from the cursor and names what changed', async () => {
    const s = server({ 'since=10': page(20, ['conversation'], true), 'since=20': page(25, ['label']) })
    expect(await catchUpChanges(s.get, 10)).toEqual({ cursor: 25, entities: new Set(['conversation', 'label']) })
  })

  it('a pruned cursor resyncs everything and takes the head', async () => {
    const s = server({ 'since=3': page(3, [], false, true), head: page(900, []) })
    expect(await catchUpChanges(s.get, 3)).toEqual({ cursor: 900, entities: 'all' })
  })

  it('a failed request resyncs everything and starts again from the head next time', async () => {
    const s = server({})
    expect(await catchUpChanges(s.get, 5)).toEqual({ cursor: null, entities: 'all' })
  })
})
