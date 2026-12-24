// Short screens: at 200 % zoom on a 1440 × 900 laptop (720 × 450
// CSS pixels) the fixed bars left one conversation in view. Scrolling down now moves the top bar
// and the tab bar away; scrolling back to the top brings them back.
// At 720 px the desktop layout applies (Desk's one-line toolbar is about 28 px tall).
// Covers: web.layout.
import { expect, test } from './fixtures'
import { openApp } from './helpers'
import { THEMES } from './matrix'

test.use({ bulk: 20 })

for (const theme of THEMES) {
  test(`${theme}: on a 720 × 450 screen the bars move away while the list scrolls down`, async ({ page }) => {
    await page.setViewportSize({ width: 720, height: 450 })
    const list = page.locator('.list-scroll').first()
    await openApp(page, '/mail/inbox', { theme, ready: page.locator('[data-mail-list] [role="row"]').first() })
    const header = page.locator('.app > header, .app > .d-toolbar')
    await expect(header).toBeVisible()
    const before = (await list.boundingBox())!.height
    await list.hover()
    await page.mouse.wheel(0, 600)
    await expect(header).toBeHidden()
    await expect.poll(async () => (await list.boundingBox())!.height).toBeGreaterThan(before + 20)
    await list.evaluate((el) => el.scrollTo({ top: 0 }))
    await expect(header).toBeVisible()
  })
}

// At 200 % zoom (700 × 450) the floating Compose button sat on the second row's time in Classic
// and Office; on a short phone-width screen Compose moves into the top bar.
for (const theme of ['classic', 'office']) {
  test(`${theme}: on a 700 × 450 screen Compose is in the top bar, not over the rows`, async ({ page }) => {
    await page.setViewportSize({ width: 700, height: 450 })
    await openApp(page, '/mail/inbox', { theme, ready: page.locator('[data-mail-list] [role="row"]').first() })
    await expect(page.locator('.compose-fab')).toBeHidden()
    const top = page.locator('.app > header')
    await top.getByRole('button', { name: 'Compose', exact: true }).click()
    await expect(page.getByRole('textbox', { name: 'Subject' })).toBeVisible()
  })
  test(`${theme}: a tall phone-width screen keeps the floating Compose button`, async ({ page }) => {
    await page.setViewportSize({ width: 700, height: 900 })
    await openApp(page, '/mail/inbox', { theme, ready: page.locator('[data-mail-list] [role="row"]').first() })
    await expect(page.locator('.compose-fab')).toBeVisible()
    await expect(page.locator('.app > header').getByRole('button', { name: 'Compose', exact: true })).toBeHidden()
  })
}
