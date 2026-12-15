// ACT-SURFACES: web.list
// A capped inbox section keeps spare rows behind the ones it shows (features/mail/listRows.ts):
// a deleted row's place is taken by the next row in the same moment, before the server answers,
// and the section below does not move. A change made elsewhere waits while the pointer moves
// over the list, and shows once the pointer leaves it. Covers: mail.delete.
import type { APIRequestContext, Browser, Page } from '@playwright/test'
import { expect, test, type Seed } from './fixtures'

async function layout(request: APIRequestContext) {
  const lay = { id: 'spares', name: 'Spares', tabs: [{ name: 'Inbox', icon: 'inbox', badge: 'unread', sections: [
    { title: 'First few', base: 'inbox', limit: 3 },
    { title: 'Everything else', base: 'inbox', exclude_above: true }] }] }
  expect((await request.put('/api/v1/layouts', { data: { layouts: [lay], active: 'spares' } })).ok()).toBeTruthy()
}

const sectionRows = (page: Page, title: string) => page.locator(`[data-mail-list] section[aria-label="${title}"] [role="row"][data-id]`)
const head = (page: Page, title: string) =>
  page.locator('[data-mail-list] .section-head').filter({ has: page.locator('.title', { hasText: title }) })

test('mail.delete: the next row takes a deleted row\'s place at once, and the section below stays put', async ({ page }) => {
  await layout(page.request)
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.goto('/mail/inbox')
  const rows = sectionRows(page, 'First few')
  await expect(rows).toHaveCount(3)
  const before = await rows.evaluateAll((els) => els.map((e) => e.getAttribute('data-id')))
  const below = head(page, 'Everything else')
  await expect(below).toBeVisible()

  // The server's answer waits until the test lets it go: what the list shows meanwhile is its own.
  let release: () => void = () => {}
  const held = new Promise<void>((r) => { release = r })
  await page.route('**/api/v1/conversations/actions', async (route) => {
    await held
    await route.continue()
  })
  // The next section's head is measured on every frame from the click on.
  await below.evaluate((el) => {
    const w = window as unknown as { __tops?: number[]; __stop?: boolean }
    w.__tops = []
    w.__stop = false
    const tick = () => {
      w.__tops!.push(el.getBoundingClientRect().top)
      if (!w.__stop) requestAnimationFrame(tick)
    }
    tick()
  })
  const first = rows.first()
  await first.hover()
  await first.getByRole('button', { name: 'Delete' }).click()
  await expect(page.locator(`[data-mail-list] [data-id="${before[0]}"]`)).toHaveCount(0)
  // Three rows again, the third a new one, while the action is still waiting for the server.
  await expect(rows).toHaveCount(3)
  const after = await rows.evaluateAll((els) => els.map((e) => e.getAttribute('data-id')))
  expect(after.slice(0, 2)).toEqual(before.slice(1))
  expect(before).not.toContain(after[2])
  await page.waitForTimeout(400) // past the exit and the kept height
  const tops = await page.evaluate(() => {
    const w = window as unknown as { __tops: number[]; __stop: boolean }
    w.__stop = true
    return w.__tops
  })
  expect(Math.max(...tops) - Math.min(...tops), `head tops ${tops.join(',')}`).toBeLessThan(1)

  // The answer comes; the refetch after it keeps the same rows where they are.
  release()
  await page.waitForResponse((r) => r.url().includes('/api/v1/conversations?') && r.url().includes('sec='))
  await expect.poll(() => rows.evaluateAll((els) => els.map((e) => e.getAttribute('data-id')))).toEqual(after)
  await page.unroute('**/api/v1/conversations/actions')
})

test('Show more counts the rows on screen, not the spares', async ({ page }) => {
  await layout(page.request)
  await page.goto('/mail/inbox')
  const rows = sectionRows(page, 'First few')
  await expect(rows).toHaveCount(3)
  const total = Number((await head(page, 'First few').locator('.count').innerText()).replace(/\D/g, ''))
  expect(total).toBeGreaterThan(3)
  await expect(page.getByTestId('section-show-more')).toHaveText(new RegExp(`Show ${Math.min(total, 50) - 3} more`))
  // Select all of the section takes the three rows on screen only.
  await head(page, 'First few').getByRole('checkbox', { name: 'Select all in First few' }).check()
  await expect(page.locator('[data-mail-list] section[aria-label="First few"] [role="row"][aria-selected="true"]')).toHaveCount(3)
  await expect(page.locator('[data-mail-list] section[aria-label="Everything else"] [role="row"][aria-selected="true"]')).toHaveCount(0)
})

async function archiveElsewhere(browser: Browser, seeded: Seed, id: number) {
  const other = await browser.newContext({ baseURL: process.env.E2E_BASE ?? 'http://localhost:5175' })
  const r = await other.request.post('/api/v1/auth/login', { data: { email: seeded.email, password: seeded.password } })
  const csrf = (await r.json()).csrf
  const a = await other.request.post('/api/v1/conversations/actions', { data: { ids: [id], action: 'archive' }, headers: { 'X-CSRF-Token': csrf } })
  expect(a.ok()).toBeTruthy()
  await other.close()
}

test('a change made elsewhere waits while the pointer moves over the list', async ({ page, browser, seeded }) => {
  await layout(page.request)
  await page.goto('/mail/inbox')
  const rows = sectionRows(page, 'First few')
  await expect(rows).toHaveCount(3)
  const id = Number(await rows.nth(1).getAttribute('data-id'))
  const box = (await page.locator('[data-mail-list] .list-scroll').boundingBox())!
  // The pointer keeps moving over the list (a move every 300 ms, under the 1 s it must rest).
  let moving = true
  const wiggle = (async () => {
    let i = 0
    while (moving) {
      await page.mouse.move(box.x + box.width / 2 + (i++ % 2 ? 20 : -20), box.y + 120, { steps: 2 })
      await page.waitForTimeout(300)
    }
  })()
  try {
    const refetch = page.waitForResponse((r) => r.url().includes('/api/v1/conversations?') && r.url().includes('sec='), { timeout: 10_000 })
    await archiveElsewhere(browser, seeded, id)
    await refetch
    await page.waitForTimeout(800)
    await expect(page.locator(`[data-mail-list] [data-id="${id}"]`)).toHaveCount(1)
  } finally {
    moving = false
    await wiggle
  }
  // Off the list, the change shows.
  await page.mouse.move(5, 5)
  await expect(page.locator(`[data-mail-list] [data-id="${id}"]`)).toHaveCount(0, { timeout: 5000 })
  await expect(rows).toHaveCount(3)
})

test('a row removed elsewhere shows as gone under a moving pointer, does nothing, and closes up after', async ({ page, browser, seeded }) => {
  await layout(page.request)
  await page.goto('/mail/inbox')
  const rows = sectionRows(page, 'First few')
  await expect(rows).toHaveCount(3)
  const id = Number(await rows.nth(1).getAttribute('data-id'))
  const row = page.locator(`[data-mail-list] [data-id="${id}"]`)
  const box = (await page.locator('[data-mail-list] .list-scroll').boundingBox())!
  let moving = true
  const wiggle = (async () => {
    let i = 0
    while (moving) {
      await page.mouse.move(box.x + box.width / 2 + (i++ % 2 ? 20 : -20), box.y + 120, { steps: 2 })
      await page.waitForTimeout(300)
    }
  })()
  try {
    const refetch = page.waitForResponse((r) => r.url().includes('/api/v1/conversations?') && r.url().includes('sec='), { timeout: 10_000 })
    await archiveElsewhere(browser, seeded, id)
    await refetch
    // In its place, gone: neither a click nor the keyboard reaches it.
    await expect(row).toHaveAttribute('aria-disabled', 'true')
    await expect(row).toHaveAttribute('tabindex', '-1')
    await expect(rows).toHaveCount(3)
    await row.click({ force: true })
    await page.waitForTimeout(300)
    await expect(page).toHaveURL(/\/mail\/inbox$/)
    // The keyboard steps over it: j from the first row lands on the third.
    await page.keyboard.press('j')
    await expect(rows.nth(0)).toHaveAttribute('tabindex', '0')
    await page.keyboard.press('j')
    await expect(rows.nth(2)).toHaveAttribute('tabindex', '0')
    await expect(row).toHaveAttribute('aria-selected', 'false')
    await expect(row).toHaveAttribute('aria-disabled', 'true')
  } finally {
    moving = false
    await wiggle
  }
  await page.mouse.move(5, 5)
  await expect(row).toHaveCount(0, { timeout: 5000 })
  await expect(rows).toHaveCount(3)
})

// 15 Dec 2026: with a spare in a deleted row's place, Older waited 1–3 s for the server. It now
// starts right after the rows on screen (listRows.ts cursorAfter): no row twice, none skipped.
test('Older right after a delete pages on from the spare: every conversation once', async ({ page }) => {
  const lay = { id: 'one', name: 'One', tabs: [{ name: 'Inbox', icon: 'inbox', badge: 'unread', sections: [
    { title: 'All of it', base: 'inbox' }] }] }
  expect((await page.request.put('/api/v1/layouts', { data: { layouts: [lay], active: 'one' } })).ok()).toBeTruthy()
  expect((await page.request.patch('/api/v1/me/settings', { data: { page_size: 5 } })).ok()).toBeTruthy()
  const all = ((await (await page.request.get('/api/v1/conversations', { params: { view: 'inbox', limit: 200 } })).json()).items as { id: number }[]).map((c) => c.id)
  expect(all.length).toBeGreaterThan(10)

  // The spares: the first rows of page 2, fetched after page 1.
  const spares = page.waitForResponse((r) => r.url().includes('/api/v1/conversations?') && r.url().includes('limit=10') && r.url().includes('cursor='))
  await page.goto('/mail/inbox')
  const rows = page.locator('[data-mail-list] [role="row"][data-id]')
  const ids = () => rows.evaluateAll((els) => els.map((e) => Number(e.getAttribute('data-id'))))
  await expect.poll(ids).toEqual(all.slice(0, 5))
  await spares

  // The server's answer to the delete waits: the spare stays on screen meanwhile.
  let release: () => void = () => {}
  const held = new Promise<void>((r) => { release = r })
  await page.route('**/api/v1/conversations/actions', async (route) => {
    await held
    await route.continue()
  })
  const gone = all[1]
  const target = page.locator(`[data-mail-list] [data-id="${gone}"]`)
  await target.hover()
  await target.getByRole('button', { name: 'Delete' }).click()
  const left = all.filter((id) => id !== gone)
  await expect.poll(ids).toEqual(left.slice(0, 5))

  // Older at once, and on to the last page: each conversation once, in order.
  const range = page.getByTestId('list-range')
  const older = range.locator('xpath=..').getByRole('button', { name: 'Older' })
  await expect(older).toBeEnabled()
  const seen = [...left.slice(0, 5)]
  for (let p = 1; seen.length < left.length; p++) {
    await older.click()
    const want = left.slice(p * 5, p * 5 + 5)
    await expect.poll(ids).toEqual(want)
    seen.push(...want)
  }
  expect(seen).toEqual(left)
  await expect(older).toBeDisabled()
  const answered = page.waitForResponse((r) => r.url().includes('/api/v1/conversations/actions'))
  release()
  await answered
  await page.unroute('**/api/v1/conversations/actions')
})
