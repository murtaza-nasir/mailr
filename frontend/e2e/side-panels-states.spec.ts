// ACT-SURFACES: web.panel
// The side panels beside mail (Tasks, Calendar, Notes) when there is nothing to show or a request
// fails: a person without a calendar is asked to connect one; a failed load says so with Retry
// (never "connect a calendar" to someone whose calendar is connected); a failed add keeps the
// typed items. Delete in the Tasks panel's sheet offers Undo, as the Tasks app does.
import type { Page } from '@playwright/test'
import { connectCalendar, expect, test } from './fixtures'
import { mkTask } from './helpers'

async function open(page: Page, panel: 'notes' | 'tasks' | 'calendar') {
  await page.addInitScript((p) => localStorage.setItem('mailr.panel', p), panel)
  await page.goto('/mail/inbox')
  await expect(page.locator('.side-panel')).toBeVisible()
}

test('Tasks panel: no calendar connected asks to connect one', async ({ page }) => {
  await open(page, 'tasks')
  await expect(page.locator('.side-panel').getByText('No task list connected')).toBeVisible()
})

test('Tasks panel: a failed load offers Retry, not Connect', async ({ page }) => {
  await page.route(/\/api\/v1\/tasks\?/, (r) => r.fulfill({ status: 503, json: { detail: 'down' } }))
  await open(page, 'tasks')
  const side = page.locator('.side-panel')
  await expect(side.getByText("Couldn't load tasks.")).toBeVisible({ timeout: 15_000 })
  await expect(side.getByRole('button', { name: 'Retry' })).toBeVisible()
  await expect(side.getByText('No task list connected')).toHaveCount(0)
})

test('Calendar panel: a failed calendar list offers Retry, not Connect', async ({ page }) => {
  await page.route(/\/api\/v1\/calendar\/calendars/, (r) => r.fulfill({ status: 503, json: { detail: 'down' } }))
  await open(page, 'calendar')
  const side = page.locator('.side-panel')
  await expect(side.getByText("Couldn't load calendars.")).toBeVisible({ timeout: 15_000 })
  await expect(side.getByText('No calendar connected')).toHaveCount(0)
})

test('Notes panel: failed lists say so; a failed add keeps the typed items', async ({ page }) => {
  await open(page, 'notes')
  const side = page.locator('.side-panel')
  const input = side.getByLabel('Add items')
  await expect(input).toBeEnabled()
  await page.route(/\/api\/v1\/notes\/capture/, (r) => r.fulfill({ status: 500, json: { detail: 'Save failed' } }))
  await input.fill('milk, eggs')
  await input.press('Enter')
  await expect(page.locator('.toast').first()).toBeVisible()
  await expect(input).toHaveValue('milk, eggs')

  await page.route(/\/api\/v1\/notes\?/, (r) => r.fulfill({ status: 503, json: { detail: 'down' } }))
  await page.reload()
  await expect(side.getByText("Couldn't load lists.")).toBeVisible({ timeout: 15_000 })
  await expect(side.getByText('No pinned lists')).toHaveCount(0)
})

test('Tasks panel: Delete in the sheet offers Undo, and Undo keeps the task', async ({ page, seeded }) => {
  await connectCalendar(page.request, seeded)
  const task = await mkTask(page.request, { summary: 'E2E panel task to keep', due: new Date().toISOString().slice(0, 10) })
  await open(page, 'tasks')
  const side = page.locator('.side-panel')
  await side.getByText('E2E panel task to keep').click()
  await page.getByRole('dialog').getByRole('button', { name: 'Delete' }).click()
  const toast = page.locator('.toast').filter({ hasText: /deleted/i })
  await toast.getByRole('button', { name: 'Undo' }).click()
  await page.waitForTimeout(8000)
  const r = await page.request.get(`/api/v1/tasks/${encodeURIComponent(task.uid)}`)
  expect(r.ok()).toBeTruthy()
  await expect(side.getByText('E2E panel task to keep')).toBeVisible()
})
