// Small controls on a phone get a 44 px touch target: the task tick, a recipient's ×, Cc and Bcc,
// and the settings tabs (a visible size, or an invisible overlay around a small mark).
// Covers: web.phone.
import type { Locator } from '@playwright/test'
import { connectCalendar, expect, test } from '../fixtures'

/** The touch target: the box plus an overlay (::before or ::after) that reaches past it. */
async function target(el: Locator): Promise<{ w: number; h: number }> {
  return el.evaluate((n) => {
    const r = n.getBoundingClientRect()
    let w = r.width
    let h = r.height
    for (const pseudo of ['::before', '::after']) {
      const s = getComputedStyle(n, pseudo)
      if (s.content === 'none' || s.position !== 'absolute') continue
      const out = (v: string) => Math.max(0, -parseFloat(v) || 0)
      w = Math.max(w, r.width + out(s.left) + out(s.right))
      h = Math.max(h, r.height + out(s.top) + out(s.bottom))
    }
    return { w, h }
  })
}

test('small controls have a 44 px touch target', async ({ page, seeded }) => {
  await connectCalendar(page.request, seeded)
  await page.request.post('/api/v1/tasks', { data: { summary: 'E2E Touch tick', due: new Date().toLocaleDateString('sv') } })
  await page.goto('/tasks')
  const tick = page.locator('.tk-check-ring').first()
  await expect(tick).toBeVisible()
  const t = await target(tick)
  expect(Math.min(t.w, t.h)).toBeGreaterThanOrEqual(44)

  await page.goto('/mail/inbox')
  await page.locator('button[aria-label="Compose"]:visible').first().click()
  const to = page.getByRole('textbox', { name: 'To recipients' })
  await to.fill('pat@example.net')
  await page.keyboard.press('Enter')
  const x = page.getByRole('button', { name: 'Remove pat@example.net' })
  await expect(x).toBeVisible()
  const xt = await target(x)
  expect(Math.min(xt.w, xt.h)).toBeGreaterThanOrEqual(44)
  const cc = page.locator('.cc-links button').first()
  expect((await cc.boundingBox())!.height).toBeGreaterThanOrEqual(44)

  await page.goto('/settings')
  const tab = page.locator('.settings-tab').first()
  await expect(tab).toBeVisible()
  expect((await tab.boundingBox())!.height).toBeGreaterThanOrEqual(44)
})
