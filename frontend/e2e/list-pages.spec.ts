// ACT-SURFACES: web.list
// Paging after rows leave the list. 28 Nov 2026: all 9 rows of page 2 of a one-section tab were
// deleted, and the list stayed on an empty page 2 under "0 of 59" (the list held 50). A later
// page whose rows are all gone goes back a page, and the range counts what the list holds now.
import type { Page } from '@playwright/test'
import { expect, test } from './fixtures'

async function inboxTotal(page: Page): Promise<number> {
  const r = await page.request.get('/api/v1/conversations', { params: { view: 'inbox', limit: 1 } })
  expect(r.ok()).toBeTruthy()
  return (await r.json()).total as number
}

async function deleteLastPage(page: Page, total: number) {
  const range = page.getByTestId('list-range')
  const size = total - 2
  await expect(range).toContainText(`1–${size} of ${total}`)
  await page.getByRole('button', { name: 'Older' }).first().click()
  await expect(range).toContainText(`${size + 1}–${total} of ${total}`)
  await page.getByRole('checkbox', { name: /Select all/ }).click()
  await page.getByRole('toolbar', { name: 'Conversation actions' }).getByRole('button', { name: 'Delete' }).click()
  // Back on page 1, which holds the whole list now.
  await expect(range).toContainText(`1–${size} of ${size}`)
  await expect(page.locator('[data-mail-list] [role="row"]')).toHaveCount(size)
  await expect(page.getByRole('button', { name: 'Older' }).first()).toBeDisabled()
}

test('deleting every row of the last page goes back a page (plain Inbox)', async ({ page }) => {
  const total = await inboxTotal(page)
  expect(total).toBeGreaterThan(4)
  expect((await page.request.patch('/api/v1/me/settings', { data: { page_size: total - 2 } })).ok()).toBeTruthy()
  await page.goto('/mail/inbox')
  await deleteLastPage(page, total)
})

test('deleting every row of the last page goes back a page (a one-section tab)', async ({ page }) => {
  const lay = { id: 'one', name: 'One', tabs: [{ name: 'Inbox', icon: 'inbox', badge: 'unread', sections: [
    { title: 'All of it', base: 'inbox' }] }] }
  expect((await page.request.put('/api/v1/layouts', { data: { layouts: [lay], active: 'one' } })).ok()).toBeTruthy()
  const total = await inboxTotal(page)
  expect((await page.request.patch('/api/v1/me/settings', { data: { page_size: total - 2 } })).ok()).toBeTruthy()
  await page.goto('/mail/inbox')
  await deleteLastPage(page, total)
})

// 28 Nov 2026: a second Older while the next page loaded added the previous page's cursor again
// (the rows on screen were still the previous page's), and the list counted a page that was not
// there: "51–56 of 56" on a list of 46.
test('Older twice in a row moves one page at a time', async ({ page }) => {
  const total = await inboxTotal(page)
  expect((await page.request.patch('/api/v1/me/settings', { data: { page_size: 5 } })).ok()).toBeTruthy()
  await page.goto('/mail/inbox')
  const range = page.getByTestId('list-range')
  await expect(range).toContainText(`1–5 of ${total}`)
  const older = range.locator('xpath=..').getByRole('button', { name: 'Older' })
  await older.click()
  await older.click({ force: true }) // at once, while page 2 loads
  await expect(range).toContainText(/^(6–10|11–15) of /)
  // Whichever page it settles on (6–10 or 11–15), its rows must match the server's rows for that range.
  const r = await page.request.get('/api/v1/conversations', { params: { view: 'inbox', limit: 200 } })
  const allIds = ((await r.json()).items as { id: number }[]).map((c) => c.id)
  await expect.poll(async () => {
    const m = (await range.innerText()).match(/(\d+)–(\d+) of /)
    if (!m) return { ok: false, first: 0, got: [] as number[], want: [] as number[] }
    const first = Number(m[1])
    const last = Number(m[2])
    const got = await page.locator('[data-mail-list] .conv-row[data-id]').evaluateAll((els) => els.map((e) => Number(e.getAttribute('data-id'))))
    const want = allIds.slice(first - 1, last)
    return { ok: (first === 6 || first === 11) && got.length === want.length && got.every((id, i) => id === want[i]), first, got, want }
  }).toMatchObject({ ok: true })
})
