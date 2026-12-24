// Desk: the folder pane's column heads fit (the unread column is a mail icon named "Unread", not
// a cut-off "Unr…"), and at phone width the quick-settings gear leaves the toolbar so the search
// box has the room (Settings stays in the account menu).
// Covers: web.layout.
import { expect, test } from './fixtures'
import { openApp } from './helpers'

test('desk: the folder pane heads fit their columns', async ({ page }) => {
  await openApp(page, '/mail/inbox', { theme: 'desk', ready: page.locator('[data-mail-list] [role="row"]').first() })
  const heads = page.locator('.d-folders-head > span')
  await expect(heads).toHaveCount(3)
  for (const h of await heads.all()) expect(await h.evaluate((e) => e.scrollWidth <= e.clientWidth)).toBe(true)
  await expect(page.locator('.d-folders-head').getByRole('img', { name: 'Unread' })).toBeVisible()
})

test('desk: at phone width the search box has the room of the gear', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await openApp(page, '/mail/inbox', { theme: 'desk', ready: page.locator('[data-mail-list] [role="row"]').first() })
  await expect(page.locator('.d-toolbar').getByRole('button', { name: 'Settings', exact: true })).toBeHidden()
})
