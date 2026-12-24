// Selecting every row on the page offers "Select all N conversations" in a banner. The banner
// lies over the top of the list area: the rows stay where they were, so the row under the pointer
// does not change while the selection grows.
// Covers: web.list.
import { expect, test } from './fixtures'
import { openApp } from './helpers'
import { THEMES } from './matrix'

test.use({ bulk: 80 })

for (const theme of THEMES) {
  test(`${theme}: the select-all banner moves no row`, async ({ page }) => {
    await openApp(page, '/mail/inbox', { theme, ready: page.locator('[data-mail-list] [role="row"]').first() })
    const row = page.locator('[data-mail-list] [role="row"]').nth(2)
    const before = (await row.boundingBox())!.y
    await page.keyboard.press('*')
    await page.keyboard.press('a')
    const banner = page.locator('.select-all-banner')
    await expect(banner).toBeVisible()
    await expect(banner.getByRole('button', { name: /^Select all \d+ conversations/ })).toBeVisible()
    expect(Math.abs((await row.boundingBox())!.y - before)).toBeLessThan(1)
  })
}
