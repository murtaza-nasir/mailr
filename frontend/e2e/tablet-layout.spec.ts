// A tablet in portrait (768–834 px) gets the desktop layout with the sidebar as a rail of icons;
// the phone layout (bottom tab bar, no sidebar) starts below 720 px. The main menu button opens
// the full sidebar there, and Compose sits in the sidebar, not over the list.
import { expect, test } from './fixtures'
import { openApp } from './helpers'
import { THEMES } from './matrix'

test.use({ bulk: 20 })

const ROW = '[data-mail-list] [role="row"]'

for (const theme of THEMES) {
  test(`${theme}: an 820 px tablet gets the desktop layout with a collapsed sidebar`, async ({ page }) => {
    await page.setViewportSize({ width: 820, height: 1180 })
    await openApp(page, '/mail/inbox', { theme, ready: page.locator(ROW).first() })
    await expect(page.getByTestId('phone-tabs')).toHaveCount(0)
    expect(await page.evaluate(() => document.documentElement.hasAttribute('data-phone'))).toBe(false)
    if (theme === 'classic') {
      const nav = page.getByRole('navigation', { name: 'Mailboxes' })
      await expect(nav).toBeVisible()
      await expect(nav).toHaveClass(/\bcollapsed\b/)
    }
  })
}

test('classic: below 720 px the phone layout stays', async ({ page }) => {
  await page.setViewportSize({ width: 700, height: 1000 })
  await openApp(page, '/mail/inbox', { theme: 'classic', ready: page.locator(ROW).first() })
  await expect(page.getByTestId('phone-tabs')).toBeVisible()
})

test('classic: on a tablet the main menu opens the full sidebar and closes it again', async ({ page }) => {
  await page.setViewportSize({ width: 820, height: 1180 })
  await openApp(page, '/mail/inbox', { theme: 'classic', ready: page.locator(ROW).first() })
  const nav = page.getByRole('navigation', { name: 'Mailboxes' })
  await expect(nav).toHaveClass(/\bcollapsed\b/)
  await page.getByRole('button', { name: 'Main menu' }).click()
  await expect(nav).not.toHaveClass(/\bcollapsed\b/)
  await page.getByRole('button', { name: 'Main menu' }).click()
  await expect(nav).toHaveClass(/\bcollapsed\b/)
})

test('classic: on a tablet Compose is in the sidebar, and no floating button covers the list', async ({ page }) => {
  await page.setViewportSize({ width: 820, height: 700 })
  await openApp(page, '/mail/inbox', { theme: 'classic', ready: page.locator(ROW).first() })
  await expect(page.locator('.sidebar .compose-btn')).toBeVisible()
  await expect(page.locator('.compose-fab')).toBeHidden()
})
