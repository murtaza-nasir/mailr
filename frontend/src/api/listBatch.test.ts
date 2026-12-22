// Lists asked for in the same moment share one GET /conversation-lists; each caller gets its own
// page or its own error, and a single list goes alone as a plain GET /conversations.
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from './client'
import { MAX_LISTS, batchAddress, batchedListPage } from './listBatch'

const page = (subject: string) => ({ items: [{ id: 1, subject }], next_cursor: null, total: 1 })
const json = (body: unknown) => new Response(JSON.stringify(body), { status: 200, headers: { 'content-type': 'application/json' } })

function answering(fn: (url: string) => Response) {
  const calls: string[] = []
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    calls.push(url)
    return fn(url)
  }))
  return calls
}

afterEach(() => vi.unstubAllGlobals())

const A = '/api/v1/conversations?view=inbox&layout=default&tab=social&sec=social&limit=50'
const B = '/api/v1/conversations?view=inbox&layout=default&tab=updates&sec=updates&limit=50'

describe('batchedListPage', () => {
  it('sends the lists asked for together in one request and gives each its own page', async () => {
    const calls = answering(() => json({ results: [{ page: page('Social') }, { page: page('Updates') }] }))
    const [a, b] = await Promise.all([batchedListPage(A), batchedListPage(B)])
    expect(calls).toEqual([batchAddress([A, B])])
    expect(new URL(calls[0], 'http://x').searchParams.getAll('u')).toEqual([A, B])
    expect(a.items[0].subject).toBe('Social')
    expect(b.items[0].subject).toBe('Updates')
  })

  it('a list that failed rejects alone, with the status GET /conversations would give', async () => {
    answering(() => json({ results: [{ status: 404, detail: 'no such layout section', code: 'mail.no_layout_section' }, { page: page('Updates') }] }))
    const [a, b] = await Promise.allSettled([batchedListPage(A), batchedListPage(B)])
    expect(a.status).toBe('rejected')
    expect((a as PromiseRejectedResult).reason).toBeInstanceOf(ApiError)
    expect(((a as PromiseRejectedResult).reason as ApiError).status).toBe(404)
    expect(b.status === 'fulfilled' && b.value.items[0].subject).toBe('Updates')
  })

  it('a single list is a plain GET /conversations', async () => {
    const calls = answering(() => json(page('Social')))
    expect((await batchedListPage(A)).items[0].subject).toBe('Social')
    expect(calls).toEqual([A])
  })

  it('splits more lists than one request takes', async () => {
    const calls = answering((url) => {
      const n = new URL(url, 'http://x').searchParams.getAll('u').length
      return json({ results: Array.from({ length: n }, (_, i) => ({ page: page(String(i)) })) })
    })
    const all = await Promise.all(Array.from({ length: MAX_LISTS + 2 }, (_, i) => batchedListPage(`${A}&q=${i}`)))
    expect(all).toHaveLength(MAX_LISTS + 2)
    expect(calls.map((c) => new URL(c, 'http://x').searchParams.getAll('u').length)).toEqual([MAX_LISTS, 2])
  })

  it('a failed request rejects every list in it', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => { throw new TypeError('offline') }))
    const out = await Promise.allSettled([batchedListPage(A), batchedListPage(B)])
    expect(out.map((r) => r.status)).toEqual(['rejected', 'rejected'])
  })
})
