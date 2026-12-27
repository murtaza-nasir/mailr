// ACT-SURFACES: web.list
// Every mail list stays true to the server through actions that take rows out of it, and through
// Undo (28 Nov 2026: page 2 of a one-section tab, its rows all deleted, stayed empty under "0 of
// 59"). Each test opens one kind of list, goes to one place in it, takes rows out with one action,
// and after the action and again after Undo checks every list on screen against the server
// (listCheck.ts): range text, rows, section head counts, tab badges, no empty page.
import type { Locator, Page } from '@playwright/test'
import { expect, ingest, test } from './fixtures'
import { expectConsistent, parseRange, type ScreenCheck } from './listCheck'

test.use({ bulk: 25 })
const PAGE = 10

interface Ids { layout: string; inbox: string; first: string; rest: string; bulk: string; bulkSec: string }

async function setUp(page: Page): Promise<Ids> {
  const lay = { id: 'li', name: 'Lists', tabs: [
    { name: 'Inbox', icon: 'inbox', badge: 'unread', sections: [
      { title: 'First few', base: 'inbox', filter: 'unread', limit: 3 },
      { title: 'Everything else', base: 'inbox', exclude_above: false }] },
    { name: 'Bulk', icon: 'info', badge: 'unread', sections: [{ title: 'Bulk mail', base: 'inbox', q: 'subject:"E2E Bulk"' }] }] }
  const r = await page.request.put('/api/v1/layouts', { data: { layouts: [lay], active: 'li' } })
  expect(r.ok(), await r.text()).toBeTruthy()
  expect((await page.request.patch('/api/v1/me/settings', { data: { page_size: PAGE } })).ok()).toBeTruthy()
  const saved = ((await r.json()) as { layouts: { id: string; tabs: { id: string; sections: { id: string }[] }[] }[] }).layouts.find((l) => l.id === 'li')!
  const [inbox, bulk] = saved.tabs
  return { layout: 'li', inbox: inbox.id, first: inbox.sections[0].id, rest: inbox.sections[1].id, bulk: bulk.id, bulkSec: bulk.sections[0].id }
}

const list = (page: Page) => page.locator('[data-mail-list]')
const rowsIn = (scope: Locator) => scope.locator('.conv-row[data-id]')
const section = (page: Page, title: string) => list(page).locator(`section.section[aria-label="${title}"]`)
const toolbarRange = (page: Page) => page.getByTestId('list-range')

interface Surface {
  name: string
  open: (page: Page, ids: Ids) => Promise<void>
  check: (page: Page, ids: Ids) => ScreenCheck
  /** The paged list: its rows, range text and Older button. */
  paged: (page: Page) => { rows: Locator; range: Locator; older: Locator }
}

const toolbarPaged = (page: Page) => ({
  rows: rowsIn(list(page)),
  range: toolbarRange(page),
  older: toolbarRange(page).locator('xpath=..').getByRole('button', { name: 'Older' }),
})

const SURFACES: Surface[] = [
  {
    name: 'a one-section tab',
    open: async (page) => {
      await page.goto('/mail/inbox')
      await page.getByRole('tab').filter({ hasText: 'Bulk' }).click()
      await expect(toolbarRange(page)).toContainText('1–10 of 25')
    },
    check: (page, ids) => ({ layout: ids.layout, lists: [{
      name: 'Bulk mail', api: { view: 'inbox', layout: ids.layout, tab: ids.bulk, sec: ids.bulkSec },
      rows: rowsIn(list(page)), range: toolbarRange(page), headCount: list(page).locator('.section-head .count') }] }),
    paged: toolbarPaged,
  },
  {
    name: 'a tab with two sections',
    open: async (page) => {
      await page.goto('/mail/inbox')
      await expect(section(page, 'Everything else').getByTestId('section-range')).toContainText(/1–10 of \d/)
    },
    check: (page, ids) => ({ layout: ids.layout, lists: [
      { name: 'First few', api: { view: 'inbox', layout: ids.layout, tab: ids.inbox, sec: ids.first },
        rows: rowsIn(section(page, 'First few')), headCount: section(page, 'First few').locator('.section-head .count'), cap: 3 },
      { name: 'Everything else', api: { view: 'inbox', layout: ids.layout, tab: ids.inbox, sec: ids.rest },
        rows: rowsIn(section(page, 'Everything else')), range: section(page, 'Everything else').getByTestId('section-range'),
        headCount: section(page, 'Everything else').locator('.section-head .count') }] }),
    paged: (page) => {
      const s = section(page, 'Everything else')
      return { rows: rowsIn(s), range: s.getByTestId('section-range'), older: s.locator('.section-head').getByRole('button', { name: 'Older' }) }
    },
  },
  {
    name: 'a section shown alone',
    open: async (page) => {
      await page.goto('/mail/inbox')
      await expect(section(page, 'Everything else').getByTestId('section-range')).toContainText(/1–10 of \d/)
      await expect(async () => {
        await section(page, 'Everything else').getByTestId('section-focus').click({ timeout: 2000 })
        await expect(toolbarRange(page)).toContainText(/Everything else\s*·\s*1–10/, { timeout: 2000 })
      }).toPass()
    },
    check: (page, ids) => ({ layout: ids.layout, lists: [{
      name: 'Everything else (alone)', api: { view: 'inbox', layout: ids.layout, tab: ids.inbox, sec: ids.rest },
      rows: rowsIn(list(page)), range: toolbarRange(page) }] }),
    paged: toolbarPaged,
  },
  {
    name: 'All mail',
    open: async (page) => {
      await page.goto('/mail/all')
      await expect(toolbarRange(page)).toContainText(/1–10 of \d/)
    },
    check: (page) => ({ lists: [{ name: 'All mail', api: { view: 'all' }, rows: rowsIn(list(page)), range: toolbarRange(page) }] }),
    paged: toolbarPaged,
  },
  {
    name: 'a search',
    open: async (page) => {
      await page.goto('/mail/search?q=' + encodeURIComponent('subject:"E2E Bulk"'))
      await expect(toolbarRange(page)).toContainText('1–10 of 25')
    },
    check: (page) => ({ lists: [{ name: 'Search', api: { view: 'all', q: 'subject:"E2E Bulk"' }, rows: rowsIn(list(page)), range: toolbarRange(page) }] }),
    paged: toolbarPaged,
  },
]

type Where = 'the first row of page 1' | 'every row of page 2' | 'every row of the last page' | 'one row of the last page'
const WHERE: Where[] = ['the first row of page 1', 'every row of page 2', 'every row of the last page', 'one row of the last page']

const ACTIONS = [
  { name: 'Archive', button: 'Archive' },
  { name: 'Delete', button: 'Delete' },
  { name: 'Spam', button: 'Report spam' },
] as const

async function goTo(p: ReturnType<Surface['paged']>, where: Where) {
  if (where === 'the first row of page 1') return
  await expect.poll(async () => (parseRange(await p.range.innerText())?.[0] ?? 0)).toBeGreaterThanOrEqual(1)
  for (;;) {
    const r = parseRange(await p.range.innerText())!
    if (where === 'every row of page 2') {
      if (r[0] === 11) return
      expect(r[0]).toBeLessThan(11)
    } else if (r[1] >= r[2]) {
      return
    }
    await p.older.click()
    await expect.poll(async () => parseRange(await p.range.innerText())?.[0]).toBeGreaterThan(r[0])
  }
}

async function pick(p: ReturnType<Surface['paged']>, where: Where): Promise<number[]> {
  const ids = (await p.rows.evaluateAll((els) => els.map((e) => Number(e.getAttribute('data-id')))))
  const chosen = where === 'the first row of page 1' || where === 'one row of the last page' ? ids.slice(0, 1) : ids
  for (const id of chosen) {
    const row = p.rows.and(p.rows.page().locator(`[data-id="${id}"]`))
    await row.hover()
    await row.locator('[aria-label="Select"]').first().click()
  }
  return chosen
}

for (const s of SURFACES) {
  for (const a of ACTIONS) {
    for (const where of WHERE) {
      test(`${s.name}: ${a.name} on ${where}, then Undo`, async ({ page }) => {
        const ids = await setUp(page)
        await s.open(page, ids)
        const check = s.check(page, ids)
        await expectConsistent(page, check, 'opened')
        const p = s.paged(page)
        await goTo(p, where)
        await expectConsistent(page, check, `at ${where}`)
        const before = parseRange(await p.range.innerText())!
        const chosen = await pick(p, where)
        await page.getByRole('toolbar', { name: 'Conversation actions' }).getByRole('button', { name: a.button, exact: true }).first().click()
        await expectConsistent(page, check, `after ${a.name}`)
        await page.locator('.toast').getByRole('button', { name: 'Undo' }).first().click()
        await expectConsistent(page, check, 'after Undo')
        // Undo brings back every row it took out.
        await expect.poll(async () => parseRange(await p.range.innerText())?.[2]).toBe(before[2])
        expect(chosen.length).toBeGreaterThan(0)
      })
    }
  }
}

// ---- More ways rows leave a list, on the one-section tab "Bulk" unless said otherwise.

const bulkTab = SURFACES[0]
const bar = (page: Page) => page.getByRole('toolbar', { name: 'Conversation actions' })

async function atLastPage(page: Page) {
  const ids = await setUp(page)
  await bulkTab.open(page, ids)
  const check = bulkTab.check(page, ids)
  const p = bulkTab.paged(page)
  await goTo(p, 'every row of the last page')
  await expectConsistent(page, check, 'at the last page')
  return { ids, check, p }
}

async function undo(page: Page) {
  await page.locator('.toast').getByRole('button', { name: 'Undo' }).first().click()
}

test('Snooze on every row of the last page, then Undo', async ({ page }) => {
  const { check, p } = await atLastPage(page)
  await pick(p, 'every row of the last page')
  await bar(page).getByRole('button', { name: 'Snooze' }).click()
  await page.getByRole('menuitem', { name: /Tomorrow/ }).click()
  await expectConsistent(page, check, 'after Snooze')
  await undo(page)
  await expectConsistent(page, check, 'after Undo')
})

test('Move to folder on every row of the last page, then Undo', async ({ page }) => {
  const { check, p } = await atLastPage(page)
  await pick(p, 'every row of the last page')
  await bar(page).getByRole('button', { name: 'Move to folder' }).click()
  await page.getByRole('menuitem', { name: 'E2E Other' }).click()
  await expectConsistent(page, check, 'after Move')
  await undo(page)
  await expectConsistent(page, check, 'after Undo')
})

test('"Select all 25" from page 2, Archive, then Undo', async ({ page }) => {
  const ids = await setUp(page)
  await bulkTab.open(page, ids)
  const check = bulkTab.check(page, ids)
  const p = bulkTab.paged(page)
  await goTo(p, 'every row of page 2')
  await page.getByRole('checkbox', { name: 'Select all', exact: true }).click()
  await page.getByRole('button', { name: /Select all 25 conversations/ }).click()
  await bar(page).getByRole('button', { name: 'Archive', exact: true }).first().click()
  await expect(page.getByText('Nothing in Bulk')).toBeVisible()
  await expectConsistent(page, check, 'after Archive')
  await undo(page)
  await expectConsistent(page, check, 'after Undo')
  await expect(p.range).toContainText('of 25')
})

test('a label view: Archive (takes the label off) on every row of the last page, then Undo', async ({ page, seeded }) => {
  const label = seeded.labels['E2E Label']
  const bulk = await page.request.get('/api/v1/conversations', { params: { view: 'all', q: 'subject:"E2E Bulk"', limit: 200 } })
  const bulkIds = ((await bulk.json()).items as { id: number }[]).map((c) => c.id)
  expect((await page.request.post('/api/v1/conversations/actions', { data: { ids: bulkIds, action: 'add_labels', label_ids: [label] } })).ok()).toBeTruthy()
  await setUp(page)
  await page.goto(`/mail/label:${label}`)
  const range = toolbarRange(page)
  await expect(range).toContainText(/1–10 of \d/)
  const check: ScreenCheck = { lists: [{ name: 'E2E Label', api: { view: `label:${label}` }, rows: rowsIn(list(page)), range }] }
  const p = toolbarPaged(page)
  await goTo(p, 'every row of the last page')
  await expectConsistent(page, check, 'at the last page')
  await pick(p, 'every row of the last page')
  await bar(page).getByRole('button', { name: 'Archive', exact: true }).first().click()
  await expectConsistent(page, check, 'after Archive')
  await undo(page)
  await expectConsistent(page, check, 'after Undo')
})

test('Trash: Restore on every row of the last page, then Undo', async ({ page }) => {
  const bulk = await page.request.get('/api/v1/conversations', { params: { view: 'all', q: 'subject:"E2E Bulk"', limit: 200 } })
  const bulkIds = ((await bulk.json()).items as { id: number }[]).map((c) => c.id)
  expect((await page.request.post('/api/v1/conversations/actions', { data: { ids: bulkIds, action: 'trash' } })).ok()).toBeTruthy()
  await setUp(page)
  await page.goto('/mail/trash')
  const range = toolbarRange(page)
  await expect(range).toContainText(/1–10 of \d/)
  const check: ScreenCheck = { lists: [{ name: 'Trash', api: { view: 'trash' }, rows: rowsIn(list(page)), range }] }
  const p = toolbarPaged(page)
  await goTo(p, 'every row of the last page')
  await expectConsistent(page, check, 'at the last page')
  await pick(p, 'every row of the last page')
  await bar(page).getByRole('button', { name: /Move to Inbox|Restore/ }).first().click()
  await expectConsistent(page, check, 'after Restore')
  await undo(page)
  await expectConsistent(page, check, 'after Undo')
})

test('Delete from the open conversation on page 2 keeps the list true', async ({ page }) => {
  const ids = await setUp(page)
  await bulkTab.open(page, ids)
  const check = bulkTab.check(page, ids)
  const p = bulkTab.paged(page)
  await goTo(p, 'every row of page 2')
  await p.rows.nth(3).click()
  await expect(page).toHaveURL(/\/mail\/inbox\/./)
  await page.keyboard.press('#')
  await expect.poll(async () => parseRange(await p.range.innerText())?.[2]).toBe(24)
  await page.keyboard.press('Escape')
  await expect(page).not.toHaveURL(/\/mail\/inbox\/./)
  await expectConsistent(page, check, 'after Delete')
  await expect(p.range).toContainText(/^11–20 of 24/)
})

test('new mail arriving while page 2 shows keeps page 2 true', async ({ page, seeded }) => {
  const ids = await setUp(page)
  await bulkTab.open(page, ids)
  const check = bulkTab.check(page, ids)
  const p = bulkTab.paged(page)
  await goTo(p, 'every row of page 2')
  await expectConsistent(page, check, 'at page 2')
  const raw = ['From: Dana Tester <dana@example.org>', `To: ${seeded.email}`, 'Subject: E2E Bulk arriving', `Date: ${new Date().toUTCString()}`,
    `Message-ID: <${Date.now()}-arriving@example.org>`, 'MIME-Version: 1.0', 'Content-Type: text/plain; charset=utf-8', '', 'New.', ''].join('\r\n')
  await ingest(seeded.email, raw)
  await expect.poll(async () => parseRange(await p.range.innerText())?.[2], { timeout: 20_000 }).toBe(26)
  await expectConsistent(page, check, 'after new mail')
})
