// ACT-SURFACES: web.list web.reader
// The list stays put under the user's hand (features/mail/listRows.ts, api/inFlight.ts; 20 Dec
// 2026). With the mouse over the list, the row under the pointer stays where it is after a delete,
// also at the end of the list, where nothing can slide up and the scroller used to scroll back by
// the row it lost; the list closes up once the pointer leaves. A quick run of deletes with the
// server slow to answer opens each next conversation in order, and no deleted row comes back
// while the others are on their way. Covers: mail.delete, mail.archive.
import type { Page } from '@playwright/test'
import { expect, test } from './fixtures'
import { THEMES } from './matrix'

test.use({ bulk: 12 })

/** Two sections: the twelve bulk conversations capped at 3 (with spares behind them), then the
 *  rest of the Inbox in one list of `pageSize`. */
async function layout(page: Page, pageSize: number, pane?: string) {
  const lay = { id: 'still', name: 'Still', tabs: [{ name: 'Inbox', icon: 'inbox', badge: 'unread', sections: [
    { title: 'Bulk', base: 'inbox', q: 'subject:"E2E Bulk"', limit: 3 },
    { title: 'Everything else', base: 'inbox', exclude_above: true }] }] }
  expect((await page.request.put('/api/v1/layouts', { data: { layouts: [lay], active: 'still' } })).ok()).toBeTruthy()
  const csrf = (await (await page.request.get('/api/v1/me')).json()).csrf
  const settings = { page_size: pageSize, ...(pane ? { reading_pane: pane, reading_pane_by_theme: { classic: pane } } : {}) }
  expect((await page.request.patch('/api/v1/me/settings', { headers: { 'X-CSRF-Token': csrf }, data: settings })).ok()).toBeTruthy()
}

const scroller = (page: Page) => page.locator('[data-mail-list] .list-scroll')
const rowsOf = (page: Page, title: string) => page.locator(`[data-mail-list] section[aria-label="${title}"] [role="row"][data-id]`)
const idsOf = (page: Page, title: string) => rowsOf(page, title).evaluateAll((els) => els.map((e) => Number(e.getAttribute('data-id'))))

/** The row at a point of the page (null for none), and where the list is scrolled to. */
function at(page: Page, x: number, y: number) {
  return page.evaluate(([px, py]) => {
    const s = document.querySelector('[data-mail-list] .list-scroll') as HTMLElement
    const id = document.elementFromPoint(px, py)?.closest('[data-id]')?.getAttribute('data-id')
    return { id: id ? Number(id) : null, top: s.scrollTop, height: s.scrollHeight }
  }, [x, y])
}

/** Records every row id the list shows, frame by frame, from now on. */
async function watchRows(page: Page) {
  await page.evaluate(() => {
    const w = window as unknown as { __shown: number[][] }
    w.__shown = []
    let last = ''
    const tick = () => {
      const ids = [...document.querySelectorAll('[data-mail-list] [role="row"][data-id]')].map((e) => Number(e.getAttribute('data-id')))
      if (ids.join() !== last) {
        w.__shown.push(ids)
        last = ids.join()
      }
      requestAnimationFrame(tick)
    }
    tick()
  })
}

/** A row that left the list and showed again later, if any (null when none did). */
async function cameBack(page: Page, removed: number[]): Promise<string | null> {
  const shown = await page.evaluate(() => (window as unknown as { __shown: number[][] }).__shown)
  const left = new Set<number>()
  for (let i = 1; i < shown.length; i++) {
    for (const id of shown[i - 1]) if (!shown[i].includes(id) && removed.includes(id)) left.add(id)
    const back = shown[i].find((id) => left.has(id))
    if (back) return `${back} came back in frame ${i}: ${shown[i].join(',')}`
  }
  return null
}

/** Actions of `kinds` wait `ms` at the server's door: a quick run overlaps on the way. Returns the
 *  actions sent, in order. */
async function slowActions(page: Page, kinds: string[], ms: number) {
  const sent: { ids: number[]; action: string }[] = []
  await page.route('**/api/v1/conversations/actions', async (route) => {
    const body = JSON.parse(route.request().postData() ?? '{}') as { ids: number[]; action: string }
    if (kinds.includes(body.action)) {
      sent.push(body)
      await new Promise((r) => setTimeout(r, ms))
    }
    await route.continue().catch(() => undefined)
  })
  return sent
}

/** Opens the Inbox in a short window, scrolled to the end, with the pointer resting on `pick`'s
 *  row of Everything else; returns that section's rows and the pointer's place. */
async function atTheEnd(page: Page, pageSize: number, pick: (ids: number[]) => number) {
  await layout(page, pageSize)
  await page.setViewportSize({ width: 1280, height: 520 })
  await page.goto('/mail/inbox')
  await expect(rowsOf(page, 'Everything else').first()).toBeVisible()
  await expect(rowsOf(page, 'Bulk')).toHaveCount(3)
  await scroller(page).evaluate((s) => { s.scrollTop = s.scrollHeight })
  const ids = await idsOf(page, 'Everything else')
  const target = pick(ids)
  const box = (await rowsOf(page, 'Everything else').nth(ids.indexOf(target)).boundingBox())!
  const x = box.x + box.width / 2
  const y = box.y + box.height / 2
  await page.mouse.move(x - 10, y)
  await page.mouse.move(x, y)
  await expect.poll(async () => (await at(page, x, y)).id).toBe(target)
  return { ids, target, x, y }
}

const deleteUnder = (page: Page, id: number) =>
  page.locator(`[data-mail-list] [data-id="${id}"]`).getByRole('button', { name: 'Delete', exact: true }).click()

// One page holds the whole section: no spare can take the deleted row's place.
test('at the end of the list, the row that slides into a deleted row\'s place stays under the pointer', async ({ page }) => {
  const { ids, target, x, y } = await atTheEnd(page, 50, (ids) => ids[ids.length - 2])
  const before = await at(page, x, y)
  expect(before.top).toBeGreaterThan(0)
  await deleteUnder(page, target)
  await expect(page.locator(`[data-mail-list] [data-id="${target}"]`)).toHaveCount(0)
  // Past the exit and every frame after it: the next row under the pointer, the list unscrolled.
  for (let i = 0; i < 6; i++) {
    await page.waitForTimeout(150)
    const now = await at(page, x, y)
    expect(now.id, `frame ${i}`).toBe(ids[ids.length - 1])
    expect(now.top, `frame ${i}`).toBe(before.top)
  }
})

test('the last row deleted leaves its place empty under the pointer, and the list closes up when the pointer leaves', async ({ page }) => {
  const { ids, target, x, y } = await atTheEnd(page, 50, (ids) => ids[ids.length - 1])
  const before = await at(page, x, y)
  await deleteUnder(page, target)
  await expect(page.locator(`[data-mail-list] [data-id="${target}"]`)).toHaveCount(0)
  await page.waitForTimeout(600)
  // The row above did not come down under the pointer: the list kept its height and its place.
  const now = await at(page, x, y)
  expect(now.id).toBeNull()
  expect(now.top).toBe(before.top)
  expect(now.height).toBe(before.height)
  // A second resting second changes nothing while the pointer stays on the list.
  await page.waitForTimeout(1200)
  expect(await at(page, x, y)).toEqual(now)
  // Off the list, the space closes: the list is one row shorter, scrolled to its new end.
  await page.mouse.move(5, 5)
  await expect.poll(async () => (await at(page, x, y)).height).toBeLessThan(before.height)
  const after = await at(page, x, y)
  expect(after.top).toBeLessThan(before.top)
  expect(after.id).toBe(ids[ids.length - 2])
})

// A page of ten with spares behind it: the rows below slide up, the spare comes in at the end,
// and the list never moves, whatever the heights of the rows that leave and come. The server
// answers each delete only after the next click.
test('a quick run of deletes with the row button at the end of a page: each click deletes the next row', async ({ page }) => {
  const sent = await slowActions(page, ['trash'], 1200)
  const { ids, target } = await atTheEnd(page, 10, (ids) => ids[ids.length - 4])
  const button = (await page.locator(`[data-mail-list] [data-id="${target}"]`).getByRole('button', { name: 'Delete', exact: true }).boundingBox())!
  const bx = button.x + button.width / 2
  const by = button.y + button.height / 2
  await page.mouse.move(bx, by)
  await watchRows(page)
  const top = (await at(page, bx, by)).top
  // Everything else in list order (the Inbox without the bulk mail), from the first row deleted on.
  const inbox = (await (await page.request.get('/api/v1/conversations', { params: { view: 'inbox', limit: 200 } })).json()).items as { id: number; subject: string }[]
  const rest = inbox.filter((c) => !c.subject.startsWith('E2E Bulk')).map((c) => c.id)
  expect(rest.slice(0, ids.length)).toEqual(ids)
  const order = rest.slice(rest.indexOf(target))
  expect(order.length).toBeGreaterThan(5)
  for (let i = 0; i < 5; i++) {
    // The next row is under the pointer, its Delete button where the last one was.
    await expect.poll(async () => (await at(page, bx, by)).id, { message: `click ${i}` }).toBe(order[i])
    expect((await at(page, bx, by)).top).toBe(top)
    await page.mouse.move(bx + 1, by)
    await page.mouse.move(bx, by)
    const under = (await at(page, bx, by)).id!
    await page.mouse.click(bx, by)
    await expect(page.locator(`[data-mail-list] [data-id="${under}"]`)).toHaveCount(0)
  }
  await expect.poll(() => sent.length).toBe(5)
  expect(sent.map((a) => a.ids)).toEqual(order.slice(0, 5).map((id) => [id]))
  expect(await cameBack(page, sent.map((a) => a.ids[0]))).toBeNull()
})

// The reading pane beside the list: after each delete the next conversation opens. Five quickly,
// each before the server answered the last; the reader's Delete button, # and e alike.
for (const how of ['the reader\'s Delete', '#', 'e']) {
  test(`five quick deletes with ${how} open each next conversation in order; no deleted row comes back`, async ({ page }) => {
    await layout(page, 50, 'right')
    const action = how === 'e' ? 'archive' : 'trash'
    const sent = await slowActions(page, [action], 1500)
    // The list's order, as the server gives it.
    const all = (await (await page.request.get('/api/v1/conversations', { params: { view: 'inbox', q: 'subject:"E2E Bulk"', limit: 50 } })).json()).items as { id: number; subject: string }[]
    expect(all.length).toBe(12)
    await page.goto('/mail/inbox')
    await expect(rowsOf(page, 'Bulk')).toHaveCount(3)
    expect(await idsOf(page, 'Bulk')).toEqual(all.slice(0, 3).map((c) => c.id))
    await watchRows(page)
    await rowsOf(page, 'Bulk').first().click({ position: { x: 300, y: 10 } })
    const reader = page.locator('.conv-view')
    // The heading reads "E2E Bulk 9 Mark important Inbox": the subject, then its buttons and labels.
    const readerHead = (subject: string) => reader.getByRole('heading', { level: 1, name: new RegExp(`^${subject} `) })
    for (let i = 0; i < 5; i++) {
      await expect(readerHead(all[i].subject)).toBeVisible()
      const url = page.url()
      if (how === '#' || how === 'e') await page.locator('body').press(how)
      else await reader.getByRole('button', { name: 'Delete', exact: true }).first().click()
      await expect.poll(() => page.url()).not.toBe(url)
    }
    await expect(readerHead(all[5].subject)).toBeVisible()
    await expect.poll(() => sent.length).toBe(5)
    expect(sent.map((a) => a.ids)).toEqual(all.slice(0, 5).map((c) => [c.id]))
    // Every answer in, and the refetch after the last: the section shows the next three.
    await expect.poll(() => idsOf(page, 'Bulk'), { timeout: 15_000 }).toEqual(all.slice(5, 8).map((c) => c.id))
    expect(await cameBack(page, all.slice(0, 5).map((c) => c.id))).toBeNull()
    await expect(readerHead(all[5].subject)).toBeVisible()
  })
}

// Every theme draws its own rows (Office, Focus, Desk and Cards rows differ in height, padding and
// where the Delete button sits), and every theme has the same list under them.
for (const theme of THEMES) {
  test(`${theme}: at the end of the list, the next row stays under the pointer after a row-button delete`, async ({ page }) => {
    await page.addInitScript((t) => localStorage.setItem('mailr.uiTheme', t), theme)
    const { ids, target, x, y } = await atTheEnd(page, 50, (ids) => ids[ids.length - 3])
    const before = await at(page, x, y)
    expect(before.top).toBeGreaterThan(0)
    await deleteUnder(page, target)
    await expect(page.locator(`[data-mail-list] [data-id="${target}"]`)).toHaveCount(0)
    for (let i = 0; i < 5; i++) {
      await page.waitForTimeout(150)
      const now = await at(page, x, y)
      expect(now.id, `frame ${i}`).toBe(ids[ids.length - 2])
      expect(now.top, `frame ${i}`).toBe(before.top)
    }
    await page.mouse.move(5, 5)
    await expect.poll(async () => (await at(page, x, y)).height).toBeLessThan(before.height)
  })
}

// The top of the list, not scrolled: only the sticky section head is above the pointer, and the
// rows below slide up. Three quick deletes on the first row, the server slow to answer.
test('at the top of an unscrolled list, quick row-button deletes take each next row; the list stays at the top', async ({ page }) => {
  const sent = await slowActions(page, ['trash'], 1200)
  await layout(page, 50)
  await page.goto('/mail/inbox')
  await expect(rowsOf(page, 'Bulk')).toHaveCount(3)
  const all = (await (await page.request.get('/api/v1/conversations', { params: { view: 'inbox', q: 'subject:"E2E Bulk"', limit: 50 } })).json()).items as { id: number }[]
  const first = rowsOf(page, 'Bulk').first()
  await first.hover()
  const button = (await first.getByRole('button', { name: 'Delete', exact: true }).boundingBox())!
  const bx = button.x + button.width / 2
  const by = button.y + button.height / 2
  await page.mouse.move(bx - 5, by)
  await page.mouse.move(bx, by)
  expect((await at(page, bx, by)).top).toBe(0)
  await watchRows(page)
  for (let i = 0; i < 3; i++) {
    await expect.poll(async () => (await at(page, bx, by)).id, { message: `click ${i}` }).toBe(all[i].id)
    await page.mouse.move(bx + 1, by)
    await page.mouse.move(bx, by)
    await page.mouse.click(bx, by)
    await expect(page.locator(`[data-mail-list] [data-id="${all[i].id}"]`)).toHaveCount(0)
    expect((await at(page, bx, by)).top, `click ${i}`).toBe(0)
  }
  await expect.poll(() => sent.length).toBe(3)
  expect(sent.map((a) => a.ids)).toEqual(all.slice(0, 3).map((c) => [c.id]))
  // The section keeps three rows from the spares, in order.
  await expect.poll(() => idsOf(page, 'Bulk'), { timeout: 15_000 }).toEqual(all.slice(3, 6).map((c) => c.id))
  expect(await cameBack(page, all.slice(0, 3).map((c) => c.id))).toBeNull()
})

// The keyboard with the mouse resting on the list: the hook still holds the list's height and its
// place under the pointer, while j/# move and delete the keyboard row. The keyboard row must stay
// on screen and each # must delete the row it is on.
for (const where of ['above', 'below'] as const) {
  test(`# deletes with the mouse resting on the list, the keyboard row ${where} the pointer`, async ({ page }) => {
    const sent = await slowActions(page, ['trash'], 800)
    const { ids, x, y } = await atTheEnd(page, 50, (ids) => ids[where === 'above' ? ids.length - 1 : ids.length - 8])
    // Walk the keyboard row to its start: three rows away from the pointer.
    const startAt = where === 'above' ? ids.length - 6 : ids.length - 4
    await page.locator('body').press('j')
    const focused = page.locator('[data-mail-list] [role="row"].focused')
    await expect(focused).toHaveCount(1)
    for (let guard = 0; guard < 120; guard++) {
      const id = Number(await focused.getAttribute('data-id'))
      const pos = ids.indexOf(id)
      if (pos === startAt) break
      await page.locator('body').press(pos >= 0 && pos > startAt ? 'k' : 'j')
    }
    await expect(focused).toHaveAttribute('data-id', String(ids[startAt]))
    const s = await scroller(page).boundingBox()
    const under = (await at(page, x, y)).id
    await watchRows(page)
    const removed: number[] = []
    for (let i = 0; i < 3; i++) {
      const id = Number(await focused.getAttribute('data-id'))
      removed.push(id)
      await page.locator('body').press('#')
      await expect(page.locator(`[data-mail-list] [data-id="${id}"]`)).toHaveCount(0)
      await expect(focused).toHaveCount(1)
      // The keyboard row is wholly on screen.
      const b = (await focused.boundingBox())!
      expect(b.y, `press ${i}`).toBeGreaterThanOrEqual(s!.y - 1)
      expect(b.y + b.height, `press ${i}`).toBeLessThanOrEqual(s!.y + s!.height + 1)
      // The row under the resting mouse is never one the keyboard deleted, and it stays the same.
      await page.waitForTimeout(200)
      expect((await at(page, x, y)).id, `press ${i}`).toBe(under)
    }
    await expect.poll(() => sent.length).toBe(3)
    expect(sent.map((a) => a.ids[0])).toEqual(removed)
    // The keyboard went on to the next row each time (the one after, or the one before at the end).
    expect(removed.every((id) => ids.includes(id))).toBeTruthy()
    expect(new Set(removed).size).toBe(3)
    expect(await cameBack(page, removed)).toBeNull()
  })
}
