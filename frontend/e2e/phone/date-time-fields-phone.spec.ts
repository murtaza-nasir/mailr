// ACT-SURFACES: web.list
// Snooze's "Pick date & time" on a phone (ACT mail.snooze): the calendar's date and time fields
// fit the screen; a day is tapped in the mini-month and a time in the list, and both popups stay
// on the screen inside the dialog.
import type { Locator, Page } from '@playwright/test'
import { conv, expect, shot, test } from '../fixtures'
import { longPress, row, settled } from './phone'

async function onScreen(page: Page, el: Locator) {
  const b = (await el.boundingBox())!
  const v = page.viewportSize()!
  expect(b.x).toBeGreaterThanOrEqual(0)
  expect(b.y).toBeGreaterThanOrEqual(0)
  expect(b.x + b.width).toBeLessThanOrEqual(v.width + 1)
  expect(b.y + b.height).toBeLessThanOrEqual(v.height + 1)
}

test('mail.snooze: Pick date & time with a tapped day and a time from the list', async ({ page }) => {
  await page.goto('/mail/inbox')
  await expect(row(page, 'E2E Snooze me')).toBeVisible()
  await longPress(row(page, 'E2E Snooze me'))
  const sheet = page.locator('.popover.as-sheet')
  await expect(sheet).toBeVisible()
  await settled(sheet)
  await sheet.getByRole('menuitem', { name: /^Snooze/ }).click()
  await page.getByRole('menuitem', { name: /Pick date & time/ }).click()
  const dialog = page.getByRole('dialog', { name: 'Pick date & time' })
  await expect(dialog.getByRole('group', { name: 'Quick picks' })).toBeVisible()
  await onScreen(page, dialog)

  // The day after the one a week from now, tapped in the mini-month (the next month when it falls there).
  const d = new Date()
  d.setDate(d.getDate() + 8)
  await dialog.getByRole('textbox', { name: 'Date', exact: true }).click()
  const month = page.getByRole('dialog', { name: 'Date: pick a date' })
  await expect(month).toBeVisible()
  await onScreen(page, month)
  await page.waitForTimeout(200)
  await page.screenshot({ path: shot('date-time-phone-month.png') })
  if (d.getMonth() !== new Date().getMonth()) await month.getByRole('button', { name: 'Next month' }).click()
  await month.locator('.cal-mini-day:not(.out)').getByText(String(d.getDate()), { exact: true }).click()
  await expect(month).toHaveCount(0)

  await dialog.getByRole('textbox', { name: 'Time', exact: true }).click()
  const list = page.getByRole('listbox', { name: 'Time' })
  await expect(list).toBeVisible()
  await onScreen(page, list)
  await page.waitForTimeout(200)
  await page.screenshot({ path: shot('date-time-phone-times.png') })
  await list.getByRole('option', { name: /^(7:45 AM|07:45)$/ }).click()
  await dialog.getByRole('button', { name: 'Save' }).click()
  await expect(dialog).toHaveCount(0)
  const want = new Date(d.getFullYear(), d.getMonth(), d.getDate(), 7, 45).getTime()
  await expect.poll(async () => {
    const until = (await conv(page.request, 'E2E Snooze me')).snoozed_until
    return until ? new Date(until).getTime() : null
  }).toBe(want)
})
