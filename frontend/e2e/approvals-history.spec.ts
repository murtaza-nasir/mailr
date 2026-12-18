// ACT-SURFACES: web.settings
// Settings → Agents & API → Approvals: the recent decisions show the latest five, with "Show N
// more" and "Show fewer", so a long history does not push the sections below it down (17 Dec 2026).
import { request as pwRequest } from '@playwright/test'
import { expect, test } from './fixtures'

test('recent decisions show five at first and open more on request', async ({ page }) => {
  const tok = await (await page.request.post('/api/v1/tokens', { data: { name: 'claude-code', scopes: ['read', 'calendar'] } })).json()
  const agent = await pwRequest.newContext({
    baseURL: process.env.E2E_BASE ?? 'http://localhost:5173',
    extraHTTPHeaders: { Authorization: `Bearer ${tok.token as string}` },
  })
  for (let i = 1; i <= 8; i++) {
    const r = await agent.post('/api/v1/tasks', { data: { summary: `E2E history task ${i}` } })
    expect(r.status(), await r.text()).toBe(202)
    const j = await r.json()
    const id = (j.approval?.id ?? j.id) as number
    const d = await page.request.post(`/api/v1/approvals/${id}/decide`, { data: { decision: 'deny' } })
    expect(d.ok(), await d.text()).toBeTruthy()
  }
  await agent.dispose()

  await page.goto('/settings/agents')
  const table = page.locator('table').filter({ hasText: 'E2E history task' })
  const rows = table.locator('tbody tr')
  await expect(rows).toHaveCount(5)
  await expect(rows.first()).toContainText('E2E history task 8')
  await page.getByTestId('decisions-more').click()
  await expect(rows).toHaveCount(8)
  await expect(page.getByTestId('decisions-more')).toHaveCount(0)
  await page.getByTestId('decisions-fewer').click()
  await expect(rows).toHaveCount(5)
})
