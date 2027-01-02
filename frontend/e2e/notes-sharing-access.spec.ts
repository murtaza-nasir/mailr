// When access to a shared note, list or table ends while it is open, and what a sharee who cannot
// share sees of the others (backend notes/sharing.py), with two people in separate browser
// contexts: an admin ("E2E Admin") and a user in a group ("E2E Family") from
// `mailr e2e-seed --access`.
import type { APIRequestContext, Browser, Page } from '@playwright/test'
import { accessTest as test, expect, type SeedAccount, signIn } from './fixtures'

// In order, one worker: the tests change group membership, which the whole instance shares.
test.describe.configure({ mode: 'default' })
const BASE = process.env.E2E_BASE ?? 'http://localhost:5175'

async function person(browser: Browser, who: SeedAccount): Promise<{ page: Page; close: () => Promise<void> }> {
  const ctx = await browser.newContext({ baseURL: BASE })
  const page = await ctx.newPage()
  await signIn(page, who)
  return { page, close: () => ctx.close() }
}

async function ok(r: Promise<import('@playwright/test').APIResponse>) {
  const res = await r
  expect(res.ok(), await res.text()).toBeTruthy()
  return res.json()
}

const groups = (request: APIRequestContext, id: number, list: string[]) =>
  ok(request.put(`/api/v1/admin/users/${id}/groups`, { data: { groups: list } }))

test('a group list open on a member’s screen closes when an admin takes them out of the group', async ({ page, browser, access }) => {
  await signIn(page, access.admin)
  await groups(page.request, access.admin.id, [access.group])
  const g = (await ok(page.request.post('/api/v1/notes', { data: { kind: 'checklist', title: 'Party plates', lines: 'plates', group: access.group } }))).note as { id: string }
  const dana = await person(browser, access.family)
  try {
    const p = dana.page
    await p.goto(`/notes/n/${g.id}`)
    await expect(p.getByTestId('note-editor').getByRole('checkbox', { name: 'Check plates' })).toBeVisible()
    await groups(page.request, access.family.id, [])
    await expect(p.getByText('“Party plates” is no longer shared with you')).toBeVisible()
    await expect(p.getByTestId('note-editor')).toContainText('This list is no longer shared with you.')
  } finally {
    await groups(page.request, access.family.id, [access.group])
    await dana.close()
  }
})

test('stopping a share closes its “shared with you” toast', async ({ page, browser, access }) => {
  await signIn(page, access.admin)
  const n = (await ok(page.request.post('/api/v1/notes', { data: { kind: 'text', title: 'Gift ideas', body: 'a kite' } }))).note as { id: string }
  const dana = await person(browser, access.family)
  try {
    const p = dana.page
    await p.goto('/notes')
    await expect(p.getByTestId('notes-sidebar')).toBeVisible()
    await ok(page.request.put(`/api/v1/notes/${n.id}/shares/${access.family.id}`, { data: { level: 'view', email: access.family.email } }))
    const shared = p.getByText(/shared “Gift ideas” with you/)
    await expect(shared).toBeVisible()
    const r = await page.request.delete(`/api/v1/notes/${n.id}/shares/${access.family.id}`)
    expect(r.ok()).toBeTruthy()
    await expect(p.getByText(/stopped sharing “Gift ideas” with you/)).toBeVisible()
    // At once, well before its own 8 s are up.
    await expect(shared).toHaveCount(0, { timeout: 2000 })
  } finally {
    await dana.close()
  }
})

test('a view-only sharee of a table sees the people on it by name, without addresses', async ({ page, browser, access }) => {
  await signIn(page, access.admin)
  const t = (await ok(page.request.post('/api/v1/tables', { data: { name: 'Trip costs' } }))).table as { id: string }
  await ok(page.request.put(`/api/v1/tables/${t.id}/shares/${access.family.id}`, { data: { level: 'view', email: access.family.email } }))
  const dana = await person(browser, access.family)
  try {
    const p = dana.page
    await p.goto(`/notes/tables/${t.id}`)
    await expect(p.getByTestId('table-view-only')).toBeVisible()
    await p.getByTestId('table-share').click()
    const d = p.getByTestId('note-share-dialog')
    await expect(d.getByTestId('share-owner')).toBeVisible()
    await expect(d.getByTestId('share-person').first()).toBeVisible()
    await expect(d).not.toContainText('@')
    await expect(d.getByTestId('share-search')).toHaveCount(0)
  } finally {
    await dana.close()
  }
})
