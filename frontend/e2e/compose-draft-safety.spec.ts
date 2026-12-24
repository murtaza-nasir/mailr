// ACT-SURFACES: web.reader
// What the compose form keeps when the user leaves it in a hurry or a step fails. The seeded
// identity's connector is disabled and its undo window is 30 s, so a send only queues; each test
// cancels what it queued.
// - Discard while the first autosave is still on its way deletes the draft that save makes.
// - Signature off stays off when the draft is opened again.
// - A file whose upload failed holds the send back with a question, and the row offers Retry.
// - An inline reply left by Back (the focus still in the editor) is saved as a draft.
// - Send and archive leaves the conversation in the Inbox when the send is undone.
// - Undo of a send from a saved draft reopens it without an "Updated by" notice.
// Covers: draft.save, draft.discard, draft.send.
import type { Page } from '@playwright/test'
import { conv, expect, outbox, test } from './fixtures'

const SUBJECT = 'E2E Reply to me'

async function openThread(page: Page) {
  await page.goto('/mail/inbox')
  await page.locator('[data-mail-list] [role="row"]').filter({ hasText: SUBJECT }).first().click()
}

async function reply(page: Page, text: string) {
  await openThread(page)
  await page.locator('.reply-bar').getByRole('button', { name: 'Reply', exact: true }).click()
  const box = page.locator('[data-inline-reply]')
  await box.locator('[contenteditable="true"]').first().click()
  await page.keyboard.type(text)
  return box
}

/** The drafts in the conversation, as the API sees them now. */
async function drafts(page: Page) {
  const id = (await conv(page.request, SUBJECT)).id
  const j = await (await page.request.get(`/api/v1/conversations/${id}`)).json()
  return (j.messages as { id: number; draft: boolean }[]).filter((m) => m.draft)
}

async function compose(page: Page, subject: string) {
  await page.goto('/mail/inbox')
  await page.getByRole('button', { name: 'Compose', exact: true }).first().click()
  const win = page.locator('.compose-form')
  await win.getByLabel('To recipients').fill('pat@example.net')
  await page.keyboard.press('Enter')
  await win.getByLabel('Subject').fill(subject)
  return win
}

async function cancelQueued(page: Page, subject: string) {
  for (const o of (await outbox(page.request)).filter((x) => x.subject === subject && x.status === 'queued')) {
    await page.request.post(`/api/v1/outbox/${o.id}/cancel`)
  }
}

test('Discard during the first autosave deletes the draft that save creates', async ({ page }) => {
  // The first save answers late, so Discard comes while it is on its way.
  let held = false
  await page.route(/\/api\/v1\/drafts$/, async (r) => {
    if (r.request().method() === 'POST' && !held) {
      held = true
      await new Promise((res) => setTimeout(res, 2500))
    }
    await r.continue()
  })
  const box = await reply(page, 'E2E discard me quickly')
  await page.waitForRequest((q) => q.method() === 'POST' && /\/api\/v1\/drafts$/.test(q.url()))
  const created = page.waitForResponse((r) => r.request().method() === 'POST' && /\/api\/v1\/drafts$/.test(r.url()))
  await box.getByRole('button', { name: 'Discard draft' }).click()
  await expect(box).toHaveCount(0)
  // The late save has made the draft; the discard deletes it after that.
  await created
  await expect.poll(async () => (await drafts(page)).length, { timeout: 15_000 }).toBe(0)
  await page.waitForTimeout(1500)
  expect((await drafts(page)).length).toBe(0)
})

test('Signature off is kept when the draft is opened again', async ({ page }) => {
  const ids = (await (await page.request.get('/api/v1/identities')).json()) as { id: number; email: string; name: string; connector_id: number | null; is_default: boolean }[]
  const me = ids.find((i) => i.is_default) ?? ids[0]
  expect((await page.request.patch(`/api/v1/identities/${me.id}`, { data: { ...me, signature_html: '<p>E2E signature line</p>' } })).ok()).toBeTruthy()
  const win = await compose(page, 'E2E signature off')
  await win.locator('.ProseMirror').click()
  await page.keyboard.type('No signature here.')
  const sig = win.getByRole('button', { name: 'Signature', exact: true })
  await expect(sig).toHaveAttribute('aria-pressed', 'true')
  await sig.click()
  await expect(sig).toHaveAttribute('aria-pressed', 'false')
  await expect(win.getByText('Draft saved')).toBeVisible()
  const c = await conv(page.request, 'E2E signature off')
  const j = await (await page.request.get(`/api/v1/conversations/${c.id}`)).json()
  const d = (j.messages as { id: number; draft: boolean }[]).find((m) => m.draft)!
  expect((await (await page.request.get(`/api/v1/drafts/${d.id}`)).json()).payload.signature).toBe(false)

  // Opened again from the thread: the signature is still off.
  await page.goto(`/mail/all/${c.id}`)
  await page.getByRole('button', { name: 'Edit draft' }).first().click()
  const again = page.locator('.compose-form').filter({ has: page.locator('[contenteditable="true"]', { hasText: 'No signature here.' }) }).first()
  await expect(again.getByRole('button', { name: 'Signature', exact: true })).toHaveAttribute('aria-pressed', 'false')
})

test('A failed upload holds the send back and offers Retry', async ({ page }) => {
  let fail = true
  await page.route(/\/api\/v1\/uploads$/, (r) => (fail ? r.fulfill({ status: 500, json: { detail: 'Upload broke' } }) : r.continue()))
  const win = await compose(page, 'E2E failed upload')
  await win.locator('.ProseMirror').click()
  await page.keyboard.type('Here is the list.')
  await win.locator('input[type="file"]').first().setInputFiles({ name: 'list.txt', mimeType: 'text/plain', buffer: Buffer.from('tent, stove\n') })
  const row = win.locator('.compose-att').filter({ hasText: 'list.txt' })
  await expect(row.getByRole('button', { name: 'Retry upload of list.txt' })).toBeVisible()

  await win.getByRole('button', { name: 'Send', exact: true }).click()
  const dlg = page.getByRole('dialog').filter({ hasText: 'Send without the failed file?' })
  await expect(dlg).toBeVisible()
  await expect(dlg).toContainText('list.txt')
  await dlg.getByRole('button', { name: 'Cancel' }).click()
  await expect(win).toBeVisible()

  // Retry succeeds, and the send goes ahead with the file.
  fail = false
  await row.getByRole('button', { name: 'Retry upload of list.txt' }).click()
  await expect(row.getByRole('button', { name: 'Retry upload of list.txt' })).toHaveCount(0)
  await expect(row).toContainText('(')
  await win.getByRole('button', { name: 'Send', exact: true }).click()
  await expect(win).toHaveCount(0)
  await expect.poll(async () => ((await outbox(page.request)).find((o) => o.subject === 'E2E failed upload') as { payload?: { attachments?: unknown[] } } | undefined)?.payload?.attachments?.length ?? 0).toBe(1)
  await cancelQueued(page, 'E2E failed upload')
})

test('An inline reply left by Back is saved as a draft', async ({ page }) => {
  await reply(page, 'E2E typed then left')
  // No pause, no blur: the reader goes away with the focus still in the editor.
  await page.goBack()
  await expect(page.locator('[data-inline-reply]')).toHaveCount(0)
  await expect.poll(async () => {
    const d = (await drafts(page)).pop()
    if (!d) return ''
    return (await (await page.request.get(`/api/v1/drafts/${d.id}`)).json()).payload.html as string
  }, { timeout: 15_000 }).toContain('E2E typed then left')
})

test('Send and archive keeps the conversation in the Inbox when the send is undone', async ({ page }) => {
  expect((await page.request.patch('/api/v1/me/settings', { data: { send_and_archive: true } })).ok()).toBeTruthy()
  const box = await reply(page, 'E2E reply then undo')
  await expect(box.getByText('Draft saved')).toBeVisible()
  await box.getByRole('button', { name: 'Send', exact: true }).click()
  await page.locator('.toast').filter({ hasText: 'Sending' }).getByRole('button', { name: 'Undo' }).click()
  await expect(page.locator('.toast').filter({ hasText: 'Sending undone.' })).toBeVisible()
  await page.waitForTimeout(1000)
  const c = await conv(page.request, SUBJECT)
  const r = await page.request.get('/api/v1/conversations', { params: { view: 'inbox', q: `subject:"${SUBJECT}"` } })
  expect(((await r.json()).items as { id: number }[]).some((x) => x.id === c.id)).toBe(true)
  // Undo of a saved draft's send reopens it as it was sent, with no "Updated by" notice.
  await expect(page.locator('[contenteditable="true"]').filter({ hasText: 'E2E reply then undo' }).first()).toBeVisible()
  await page.waitForTimeout(1500)
  await expect(page.locator('.toast').filter({ hasText: 'Updated by' })).toHaveCount(0)
})

test('Send right after typing sends every letter typed', async ({ page }) => {
  // The form follows the editor a moment after typing stops; Send reads the editor itself.
  const subject = 'E2E Typed then sent at once'
  const win = await compose(page, subject)
  await win.locator('[contenteditable="true"]').first().click()
  await page.keyboard.type('The last words count')
  await page.keyboard.press('Control+Enter')
  await expect.poll(async () => (await outbox(page.request)).find((x) => x.subject === subject)?.status ?? null).not.toBeNull()
  const sent = (await outbox(page.request)).find((x) => x.subject === subject) as unknown as { payload: { html?: string } }
  expect(sent.payload.html ?? '').toContain('The last words count')
  await cancelQueued(page, subject)
})
