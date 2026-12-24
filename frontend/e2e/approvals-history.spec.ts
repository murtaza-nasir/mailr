// ACT-SURFACES: web.nav
// The Waiting panel's approval history (features/approvals/ApprovalHistory.tsx): the latest ten
// decisions, newest first, and "Show more" for the rest. Until 23 Dec 2026 it was in Settings.
import { request as pwRequest } from '@playwright/test'
import { expect, test } from './fixtures'

test('recent decisions show ten at first and open more on request', async ({ page }) => {
  const tok = await (await page.request.post('/api/v1/tokens', { data: { name: 'claude-code', scopes: ['read', 'calendar'] } })).json()
  const agent = await pwRequest.newContext({
    baseURL: process.env.E2E_BASE ?? 'http://localhost:5173',
    extraHTTPHeaders: { Authorization: `Bearer ${tok.token as string}` },
  })
  for (let i = 1; i <= 12; i++) {
    const r = await agent.post('/api/v1/tasks', { data: { summary: `E2E history task ${i}` } })
    expect(r.status(), await r.text()).toBe(202)
    const j = await r.json()
    const id = (j.approval?.id ?? j.id) as number
    const d = await page.request.post(`/api/v1/approvals/${id}/decide`, { data: { decision: 'deny' } })
    expect(d.ok(), await d.text()).toBeTruthy()
  }
  await agent.dispose()

  await page.goto('/mail/inbox')
  await page.getByTestId('waiting-bell').click()
  await page.getByTestId('bell-history').click()
  const history = page.getByTestId('approval-history')
  const rows = history.getByTestId('approval-history-row').filter({ hasText: 'E2E history task' })
  await expect(rows.first()).toContainText('E2E history task 12')
  await expect(history.getByTestId('approval-history-row')).toHaveCount(10)
  await history.getByTestId('decisions-more').click()
  await expect(rows).toHaveCount(12)
})
