// ACT-SURFACES: web.list
// A toast's buttons sit next to each other and to the close cross; the message keeps its distance.
// 28 Nov 2026: "View message" stood far from its cross (a 16px gap plus the cross's own padding).
import { expect, test } from './fixtures'

test('a toast keeps its action next to the close cross', async ({ page }) => {
  await page.goto('/mail/inbox')
  const row = page.locator('[data-mail-list] [role="row"]').filter({ hasText: 'E2E Archive me' }).first()
  await row.hover()
  await row.getByRole('button', { name: 'Archive' }).click()
  const toast = page.locator('.toast').filter({ has: page.getByRole('button', { name: 'Undo' }) }).first()
  await expect(toast).toBeVisible()
  const msg = (await toast.locator('.toast-msg').boundingBox())!
  const act = (await toast.locator('.toast-act').first().boundingBox())!
  const cross = (await toast.locator('.icon-btn svg').boundingBox())!
  // From the action's edge to the drawn cross: about one button padding, not three.
  expect(cross.x - (act.x + act.width)).toBeLessThanOrEqual(14)
  // The message ends well before the action.
  expect(act.x - (msg.x + msg.width)).toBeGreaterThanOrEqual(12)
})
