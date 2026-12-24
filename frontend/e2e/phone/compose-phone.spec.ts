// Phone compose fills the screen: no Full screen (Minimise folds it to a bar, to reach the mail), and its tools
// sit on one row; the row scrolls sideways while Send and Discard stay in view.
// Covers: web.compose.
import { expect, test } from '../fixtures'

test('phone compose: no Full screen, and one row of tools with Send and Discard in view', async ({ page }) => {
  await page.goto('/mail/inbox')
  await page.locator('button[aria-label="Compose"]:visible').first().click()
  const win = page.locator('.compose-win')
  await expect(win.getByRole('textbox', { name: 'Subject' })).toBeVisible()
  await expect(win.getByRole('button', { name: 'Minimise' })).toBeVisible()
  await expect(win.getByRole('button', { name: 'Full screen' })).toBeHidden()
  await expect(win.getByRole('button', { name: 'Save & close' })).toBeVisible()
  const foot = win.locator('.compose-foot')
  const box = (await foot.boundingBox())!
  expect(box.height).toBeLessThan(70)
  const send = win.locator('.send-split')
  const discard = win.getByRole('button', { name: 'Discard draft' })
  for (const el of [send, discard]) {
    const b = (await el.boundingBox())!
    expect(b.x).toBeGreaterThanOrEqual(box.x - 1)
    expect(b.x + b.width).toBeLessThanOrEqual(box.x + box.width + 1)
  }
})
