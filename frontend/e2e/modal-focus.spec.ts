// Focus in modal drawers and menus.
// - the narrow-screen drawers (Tasks, Calendar, Recordings, Cards' mailbox drawer) are modal
//     dialogs: the focus moves in, Tab stays inside, Escape closes, and the focus returns to the
//     button that opened them. Global shortcuts stand down while one is open.
// - closing a top-level menu puts the focus back on the button that opened it.
// Covers: web.focus.
import type { Locator, Page } from '@playwright/test'
import { connectCalendar, expect, ingest, test } from './fixtures'

/** Tab many times: the focus never leaves the drawer. */
async function tabStaysIn(page: Page, drawer: Locator) {
  for (let i = 0; i < 25; i++) {
    await page.keyboard.press(i % 7 === 6 ? 'Shift+Tab' : 'Tab')
    expect(await drawer.evaluate((el) => el.contains(document.activeElement))).toBe(true)
  }
}

test('Cards: the mailbox drawer is a modal dialog', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('mailr.uiTheme', 'cards'))
  await page.goto('/mail/inbox')
  const more = page.locator('.c-dest:visible').filter({ hasText: 'More' }).first()
  await more.click()
  const drawer = page.getByRole('dialog', { name: 'All mailboxes' })
  await expect(drawer).toBeVisible()
  await expect.poll(() => drawer.evaluate((el) => el.contains(document.activeElement))).toBe(true)
  await tabStaysIn(page, drawer)
  // A mail key does nothing behind the drawer.
  await page.keyboard.press('c')
  await expect(page.getByRole('dialog', { name: /New message/i })).toHaveCount(0)
  await page.keyboard.press('Escape')
  await expect(drawer).toHaveCount(0)
  await expect(more).toBeFocused()
})

test('Tasks and Calendar at 600 px: the drawers are modal dialogs', async ({ page, seeded }) => {
  await connectCalendar(page.request, seeded)
  await page.setViewportSize({ width: 600, height: 800 })
  await page.goto('/tasks')
  const lists = page.getByRole('button', { name: 'Lists' })
  await lists.click()
  const tasksDrawer = page.getByRole('dialog', { name: 'Task lists' })
  await expect(tasksDrawer).toBeVisible()
  await tabStaysIn(page, tasksDrawer)
  await page.keyboard.press('Escape')
  await expect(tasksDrawer).toHaveCount(0)
  await expect(lists).toBeFocused()

  await page.goto('/calendar')
  const toggle = page.getByRole('button', { name: 'Calendars and mini-month' })
  await toggle.click()
  const calDrawer = page.getByRole('dialog', { name: 'Calendar navigation' })
  await expect(calDrawer).toBeVisible()
  await tabStaysIn(page, calDrawer)
  await page.keyboard.press('Escape')
  await expect(calDrawer).toHaveCount(0)
  await expect(toggle).toBeFocused()
})

test('F7: Escape on a menu returns the focus to its button', async ({ page }) => {
  await page.goto('/mail/inbox')
  await expect(page.locator('[data-mail-list] [role="row"][data-id]').first()).toBeVisible()
  const more = page.locator('[data-mail-list]').getByRole('button', { name: 'More', exact: true }).first()
  await more.focus()
  await page.keyboard.press('Enter')
  await expect(page.getByRole('menu')).toBeVisible()
  await expect.poll(() => page.evaluate(() => !!document.activeElement?.closest('[role="menu"]'))).toBe(true)
  await page.keyboard.press('Escape')
  await expect(page.getByRole('menu')).toHaveCount(0)
  await expect(more).toBeFocused()
})

// Dialogs give the focus back to the control that opened them, also when a field inside takes the
// focus on its own (autoFocus) before the dialog's own focus handling runs.
test('a dialog with a focused field gives the focus back to its opener on Escape', async ({ page }) => {
  await page.goto('/mail/inbox')
  await expect(page.locator('[data-mail-list] [role="row"][data-id]').first()).toBeVisible()
  const opener = page.locator('nav, aside').getByRole('button', { name: 'Create new label' }).first()
  await opener.focus()
  await page.keyboard.press('Enter')
  const dialog = page.getByRole('dialog')
  await expect(dialog).toBeVisible()
  await expect.poll(() => dialog.evaluate((el) => el.contains(document.activeElement))).toBe(true)
  await page.keyboard.press('Escape')
  await expect(dialog).toHaveCount(0)
  await expect(opener).toBeFocused()
})

test('a click outside closes an untouched dialog, and keeps one with typed text', async ({ page }) => {
  await page.goto('/mail/inbox')
  await expect(page.locator('[data-mail-list] [role="row"][data-id]').first()).toBeVisible()
  const opener = page.locator('nav, aside').getByRole('button', { name: 'Create new label' }).first()
  await opener.click()
  const dialog = page.getByRole('dialog')
  await expect(dialog).toBeVisible()
  // A press on the scrim beside the dialog (dispatched there: a real click's release would land
  // on whatever is under the scrim once it has gone).
  const outside = () => page.locator('.scrim').last().dispatchEvent('mousedown')
  await outside()
  await expect(dialog).toHaveCount(0)
  await opener.click()
  await expect(dialog).toBeVisible()
  await dialog.getByRole('textbox').first().fill('Clients/Harbor project')
  await outside()
  await expect(dialog).toBeVisible()
  await expect(dialog.getByRole('textbox').first()).toHaveValue('Clients/Harbor project')
  await page.keyboard.press('Escape')
  await expect(dialog).toHaveCount(0)
})

test('the command palette keeps the focus while open and gives it back on close', async ({ page }) => {
  await page.goto('/mail/inbox')
  await expect(page.locator('[data-mail-list] [role="row"][data-id]').first()).toBeVisible()
  const opener = page.locator('nav, aside').getByRole('button', { name: 'Create new label' }).first()
  await opener.focus()
  await page.keyboard.press('Control+k')
  const palette = page.getByRole('dialog', { name: 'Command palette' })
  await expect(palette).toBeVisible()
  await expect(palette.getByRole('combobox')).toBeFocused()
  await tabStaysIn(page, palette)
  await page.keyboard.press('Escape')
  await expect(palette).toHaveCount(0)
  await expect(opener).toBeFocused()
})

test('the attachment viewer keeps the focus while open and gives it back on close', async ({ page, seeded }) => {
  const b = `b${Date.now()}`
  await ingest(seeded.email, [
    'From: Dana Tester <dana@example.org>', `To: ${seeded.email}`, 'Subject: E2E viewer focus', `Date: ${new Date().toUTCString()}`,
    `Message-ID: <${Date.now()}-viewer@example.org>`, 'MIME-Version: 1.0', `Content-Type: multipart/mixed; boundary="${b}"`, '',
    `--${b}`, 'Content-Type: text/plain; charset=utf-8', '', 'Notes attached.',
    `--${b}`, 'Content-Type: text/plain; charset=utf-8; name="notes.txt"', 'Content-Disposition: attachment; filename="notes.txt"', '', 'First line.',
    `--${b}--`, '',
  ].join('\r\n'))
  await page.goto('/mail/inbox')
  await page.locator('[data-mail-list] [role="row"]').filter({ hasText: 'E2E viewer focus' }).first().click()
  const open = page.getByRole('button', { name: 'Preview notes.txt' })
  await open.focus()
  await page.keyboard.press('Enter')
  const viewer = page.getByRole('dialog', { name: 'Preview of notes.txt' })
  await expect(viewer).toBeVisible()
  await expect(viewer.getByRole('button', { name: 'Close preview' })).toBeFocused()
  await tabStaysIn(page, viewer)
  await page.keyboard.press('Escape')
  await expect(viewer).toHaveCount(0)
  await expect(open).toBeFocused()
})
