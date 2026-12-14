// ACT-SURFACES: web.list web.reader
// The date and time pickers outside the event editor use the calendar's own fields
// (DateTimeField in features/calendar/fields.tsx): snooze's "Pick date & time" (ACT mail.snooze)
// with a typed date and a time from the list, and with a quick pick; Escape closes an open popup
// before the dialog; schedule send at a typed date and time (ACT draft.schedule).
import type { Page } from '@playwright/test'
import { conv, expect, outbox, shot, test } from './fixtures'

const row = (page: Page, subject: string) => page.locator('[data-mail-list] [role="row"]').filter({ hasText: subject }).first()

async function pickDialog(page: Page, subject: string) {
  await page.goto('/mail/inbox')
  const r = row(page, subject)
  await r.hover()
  await r.locator('[aria-label="Select"]').first().click()
  await page.getByRole('toolbar', { name: 'Conversation actions' }).getByRole('button', { name: 'Snooze' }).click()
  await page.getByRole('menuitem', { name: /Pick date & time/ }).click()
  return page.getByRole('dialog', { name: 'Pick date & time' })
}

const MONTHS = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec']

/** A local day `n` days from today, and how it is typed ("dec 21"). */
function dayAhead(n: number) {
  const d = new Date()
  d.setDate(d.getDate() + n)
  return { d, typed: `${MONTHS[d.getMonth()]} ${d.getDate()}` }
}

const at = (d: Date, h: number, m: number) => new Date(d.getFullYear(), d.getMonth(), d.getDate(), h, m).getTime()

test('mail.snooze: Pick date & time takes a typed date and a time from the list', async ({ page }) => {
  const dialog = await pickDialog(page, 'E2E Snooze me')
  const { d, typed } = dayAhead(9)
  const date = dialog.getByRole('textbox', { name: 'Date', exact: true })
  await date.click()
  // The mini-month opens under the field, inside the dialog's reach.
  await expect(page.getByRole('dialog', { name: 'Date: pick a date' })).toBeVisible()
  await page.waitForTimeout(200)
  await page.screenshot({ path: shot('date-time-dialog-month.png') })
  await date.fill(typed)
  await date.press('Enter')
  await expect(page.getByRole('dialog', { name: 'Date: pick a date' })).toHaveCount(0)
  await dialog.getByRole('textbox', { name: 'Time', exact: true }).click()
  const list = page.getByRole('listbox', { name: 'Time' })
  await page.waitForTimeout(200)
  await page.screenshot({ path: shot('date-time-dialog-times.png') })
  await list.getByRole('option', { name: /^(3:30 PM|15:30)$/ }).click()
  await expect(dialog.getByRole('textbox', { name: 'Time', exact: true })).toHaveValue(/^(3:30 PM|15:30)$/)
  await dialog.getByRole('button', { name: 'Save' }).click()
  await expect(dialog).toHaveCount(0)
  await expect.poll(async () => {
    const until = (await conv(page.request, 'E2E Snooze me')).snoozed_until
    return until ? new Date(until).getTime() : null
  }).toBe(at(d, 15, 30))
})

test('mail.snooze: a quick pick fills the fields; Escape closes the popup before the dialog', async ({ page }) => {
  const dialog = await pickDialog(page, 'E2E Snooze me')
  const picks = dialog.getByRole('group', { name: 'Quick picks' })
  await picks.getByRole('button', { name: /^Tomorrow/ }).click()
  await expect(picks.getByRole('button', { name: /^Tomorrow/ })).toHaveAttribute('aria-pressed', 'true')
  await expect(dialog.getByRole('textbox', { name: 'Time', exact: true })).toHaveValue(/^(8:00 AM|08:00)$/)

  // Escape: the open time list first, then the dialog.
  await dialog.getByRole('textbox', { name: 'Time', exact: true }).click()
  await expect(page.getByRole('listbox', { name: 'Time' })).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(page.getByRole('listbox', { name: 'Time' })).toHaveCount(0)
  await expect(dialog).toBeVisible()

  // A past day (typed as a date: "dec 10" means the next one): Save is off and the fields say why.
  const date = dialog.getByRole('textbox', { name: 'Date', exact: true })
  const past = dayAhead(-2).d
  await date.fill(`${past.getFullYear()}-${String(past.getMonth() + 1).padStart(2, '0')}-${String(past.getDate()).padStart(2, '0')}`)
  await date.press('Enter')
  await expect(dialog.getByRole('alert')).toHaveText('Pick a time in the future.')
  await expect(dialog.getByRole('button', { name: 'Save' })).toBeDisabled()
  await picks.getByRole('button', { name: /^Tomorrow/ }).click()
  await expect(dialog.getByRole('alert')).toHaveCount(0)
  await dialog.getByRole('button', { name: 'Save' }).click()
  const tomorrow = dayAhead(1).d
  await expect.poll(async () => {
    const until = (await conv(page.request, 'E2E Snooze me')).snoozed_until
    return until ? new Date(until).getTime() : null
  }).toBe(at(tomorrow, 8, 0))

  // Escape with no popup open closes the dialog.
  const again = await pickDialog(page, 'E2E Read me')
  await again.getByRole('button', { name: 'Cancel' }).focus()
  await page.keyboard.press('Escape')
  await expect(again).toHaveCount(0)
})

test('draft.schedule: Pick date & time sends at a typed date and time', async ({ page }) => {
  const subject = 'E2E Reply to me'
  await page.goto('/mail/inbox')
  await row(page, subject).click()
  await page.locator('.reply-bar').getByRole('button', { name: 'Reply', exact: true }).click()
  const box = page.locator('[data-inline-reply]')
  await box.locator('[contenteditable="true"]').first().click()
  await page.keyboard.type('E2E scheduled at a set time')
  await box.getByRole('button', { name: 'More send options' }).click()
  await page.getByRole('menuitem', { name: 'Pick date & time' }).click()
  const dialog = page.getByRole('dialog', { name: 'Pick date & time' })
  await expect(dialog.getByRole('group', { name: 'Quick picks' })).toBeVisible()
  const date = dialog.getByRole('textbox', { name: 'Date', exact: true })
  await date.click()
  await date.fill('tom')
  await date.press('Enter')
  const time = dialog.getByRole('textbox', { name: 'Time', exact: true })
  await time.click()
  await time.fill('4:15 pm')
  await time.press('Enter')
  await expect(time).toHaveValue(/^(4:15 PM|16:15)$/)
  await dialog.getByRole('button', { name: 'Schedule send' }).click()
  await expect(box).toHaveCount(0)
  await expect.poll(async () => (await outbox(page.request)).filter((o) => o.subject === `Re: ${subject}`).length).toBe(1)
  const ob = (await outbox(page.request)).find((o) => o.subject === `Re: ${subject}`)!
  expect(new Date(ob.send_at).getTime()).toBe(at(dayAhead(1).d, 16, 15))
  expect((await page.request.post(`/api/v1/outbox/${ob.id}/cancel`)).ok()).toBeTruthy()
})
