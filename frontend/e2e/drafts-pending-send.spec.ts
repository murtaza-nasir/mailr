// A draft whose send waits to go out (the undo window, a scheduled send). The seeded identity's
// connector is disabled and its undo window is 30 s, so a send only queues; each test cancels
// what it queued.
// Editing a scheduled reply used to save a draft that was then deleted after the earlier
// text went out. Now the reply is not in Drafts, and Edit draft in the thread cancels the
// scheduled send first, so the edited text is what stays.
// Undo of a message sent before its first autosave now saves it as a draft, so a reload
// keeps it.
// Covers: draft.schedule, draft.send.
import type { Page } from '@playwright/test'
import { conv, expect, outbox, test } from './fixtures'

const SUBJECT = 'E2E Reply to me'

async function reply(page: Page, text: string) {
  await page.goto('/mail/inbox')
  await page.locator('[data-mail-list] [role="row"]').filter({ hasText: SUBJECT }).first().click()
  await page.locator('.reply-bar').getByRole('button', { name: 'Reply', exact: true }).click()
  const box = page.locator('[data-inline-reply]')
  await box.locator('[contenteditable="true"]').first().click()
  await page.keyboard.type(text)
  return box
}

async function draftsList(page: Page): Promise<string[]> {
  const r = await page.request.get('/api/v1/conversations', { params: { view: 'drafts' } })
  return ((await r.json()).items as { subject: string }[]).map((c) => c.subject)
}

test('a scheduled reply is not in Drafts, and Edit draft cancels the scheduled send before the change', async ({ page }) => {
  const box = await reply(page, 'E2E first version')
  await expect(box.getByText('Draft saved')).toBeVisible()
  await box.getByRole('button', { name: 'More send options' }).click()
  await page.getByRole('menuitem').filter({ hasText: /Tomorrow/ }).first().click()
  await expect(box).toHaveCount(0)
  await expect.poll(async () => (await outbox(page.request)).filter((o) => o.subject === `Re: ${SUBJECT}` && o.status === 'queued').length).toBe(1)
  const ob = (await outbox(page.request)).find((o) => o.subject === `Re: ${SUBJECT}` && o.status === 'queued')!

  // Listed in Scheduled only.
  await expect.poll(() => draftsList(page)).not.toContain(SUBJECT)
  await page.goto('/mail/drafts')
  await expect(page.locator('[data-mail-list]')).toBeVisible()
  await expect(page.locator('[data-mail-list] [role="row"]').filter({ hasText: SUBJECT })).toHaveCount(0)

  // In the thread the draft says when it goes, and its Edit cancels the scheduled send and
  // opens the draft.
  const c = await conv(page.request, SUBJECT)
  await page.goto(`/mail/all/${c.id}`)
  const line = page.getByTestId('send-status').filter({ hasText: /Scheduled for / })
  await expect(line).toBeVisible()
  await line.getByRole('button', { name: 'Edit' }).click()
  await expect(page.locator('.toast').filter({ hasText: 'Scheduled send cancelled.' })).toBeVisible()
  const editor = page.locator('[contenteditable="true"]').filter({ hasText: 'E2E first version' }).first()
  await expect(editor).toBeVisible()
  await expect.poll(async () => (await outbox(page.request)).find((o) => o.id === ob.id)?.status).toBe('cancelled')

  // The change is saved, and the draft is back in Drafts.
  await editor.click()
  await page.keyboard.press('End')
  await page.keyboard.type(' EDITED AFTER SCHEDULING.')
  await expect.poll(async () => {
    const j = await (await page.request.get(`/api/v1/conversations/${c.id}`)).json()
    const d = (j.messages as { id: number; draft: boolean }[]).filter((m) => m.draft).pop()
    if (!d) return ''
    return ((await (await page.request.get(`/api/v1/drafts/${d.id}`)).json()).payload.html as string)
  }, { timeout: 15_000 }).toContain('EDITED AFTER SCHEDULING.')
  await expect.poll(() => draftsList(page)).toContain(SUBJECT)
})

test('Undo of a message sent before its first autosave keeps it as a draft after a reload', async ({ page }) => {
  await page.goto('/mail/inbox')
  await page.getByRole('button', { name: 'Compose', exact: true }).first().click()
  const win = page.locator('.compose-win')
  await win.getByLabel('To recipients').fill('pat@example.net')
  await page.keyboard.press('Enter')
  await win.getByLabel('Subject').fill('E2E undo before autosave')
  await page.keyboard.press('Tab')
  await page.keyboard.type('Typed quickly.')
  // Sent at once: no draft exists yet.
  await page.keyboard.press('Control+Enter')
  await expect(win).toHaveCount(0)
  await page.locator('.toast').filter({ hasText: 'Sending' }).getByRole('button', { name: 'Undo' }).click()
  await expect(page.locator('.toast').filter({ hasText: 'Sending undone.' })).toBeVisible()
  await expect(page.locator('.compose-win [contenteditable="true"]').filter({ hasText: 'Typed quickly.' })).toBeVisible()

  // Saved on the server at once, so a reload keeps it.
  await expect.poll(() => draftsList(page)).toContain('E2E undo before autosave')
  await page.reload()
  await page.goto('/mail/drafts')
  await expect(page.locator('[data-mail-list] [role="row"]').filter({ hasText: 'E2E undo before autosave' })).toHaveCount(1)
})
