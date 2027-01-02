// An approval card's heading opens the item the card is about (agent/present.py open_target, the
// card's `open`): a conversation in the reader, a draft in a compose window. The heading is a real
// link with the app's own route (a new tab on a middle click); a plain click opens the item in place
// and closes the "Waiting" bell. Before approval a new draft does not exist yet, so its
// heading is plain text; once approved, the heading opens the draft. A reply waiting for approval has
// a "Reply to “…”" line under its heading that opens the email it answers.
import { request as pwRequest, type APIRequestContext, type Page } from '@playwright/test'
import { conv, expect, test } from './fixtures'
import { runApprovals } from './helpers'

const BASE = process.env.E2E_BASE ?? 'http://localhost:5173'

async function agent(page: Page, scopes: string[]): Promise<APIRequestContext> {
  const r = await page.request.post('/api/v1/tokens', { data: { name: 'claude-code', scopes } })
  expect(r.ok(), await r.text()).toBeTruthy()
  return pwRequest.newContext({ baseURL: BASE, extraHTTPHeaders: { Authorization: `Bearer ${(await r.json()).token as string}` } })
}

async function openBell(page: Page) {
  await page.goto('/mail/inbox')
  await page.getByTestId('waiting-bell').click()
  const approvals = page.getByRole('region', { name: 'Approvals' })
  await expect(approvals.locator('.approval').first()).toBeVisible()
  return approvals
}

/** The URL form of a conversation id (lib/pubid.ts convSlug). */
function convSlug(id: number): string {
  if (id < 2 ** 52) return String(id)
  const B62 = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'
  let v = id
  let s = ''
  while (v > 0) {
    s = B62[v % 62] + s
    v = Math.floor(v / 62)
  }
  return `c${s}`
}

test('the heading of a request to move an email to Trash opens its conversation', async ({ page, seeded }) => {
  expect(seeded.email).toBeTruthy()
  const c = await conv(page.request, 'E2E Read me')
  const a = await agent(page, ['read', 'label'])
  const r = await a.post('/api/v1/conversations/actions', { data: { ids: [c.id], action: 'trash' } })
  expect(r.status(), await r.text()).toBe(202)
  await a.dispose()

  const approvals = await openBell(page)
  const link = approvals.getByTestId('approval-open')
  await expect(link).toHaveCount(1)
  await expect(link).toHaveAttribute('href', `/mail/all/${convSlug(c.id)}`)
  await link.click()
  await expect(page).toHaveURL(new RegExp(`/mail/all/${convSlug(c.id)}$`))
  await expect(page.getByRole('heading', { name: 'E2E Read me' })).toBeVisible()
  // The bell closed; the request still waits.
  await expect(approvals).toBeHidden()
  await expect(page.getByTestId('waiting-bell')).toHaveAttribute('aria-expanded', 'false')
})

test('a new draft has no link while it waits; once approved, its heading opens the draft', async ({ page, seeded }) => {
  const a = await agent(page, ['read', 'draft'])
  const subject = 'E2E Plan for the room'
  const r = await a.post('/api/v1/drafts', {
    data: { payload: { to: [{ email: 'someone@elsewhere.example', name: '' }], cc: [], bcc: [], subject, html: '<p>Draft text</p>', attachments: [] } },
  })
  expect(r.status(), await r.text()).toBe(202)
  await a.dispose()

  const approvals = await openBell(page)
  const card = approvals.getByRole('group', { name: /Plan for the room|someone@elsewhere/ })
  await expect(card.locator('.ap-heading')).toContainText(subject)
  await expect(card.getByTestId('approval-open')).toHaveCount(0)
  await card.getByRole('button', { name: 'Approve' }).click()
  await expect.poll(() => runApprovals(seeded.email), { timeout: 10_000 }).toBe('1')
  await expect(card).toHaveAttribute('data-status', 'executed', { timeout: 20_000 })

  const link = card.getByTestId('approval-open')
  await expect(link).toHaveText(subject)
  const href = await link.getAttribute('href')
  expect(href).toMatch(/^\/mail\/drafts\/c?[0-9A-Za-z]+$/)
  // The href is the draft's conversation, as the Drafts list opens it.
  const d = await conv(page.request, subject)
  expect(href).toBe(`/mail/drafts/${convSlug(d.id)}`)
  await link.click()
  // A plain click opens the draft itself in a compose window, and the bell closes.
  await expect(approvals).toBeHidden()
  const win = page.locator('.compose-form')
  await expect(win).toHaveCount(1)
  await expect(win.getByLabel('Subject')).toHaveValue(subject)
  await expect(win.locator('.ProseMirror')).toContainText('Draft text')
})

test('a reply waiting for approval links to the email it answers on its own line, not in its heading', async ({ page }) => {
  const c = await conv(page.request, 'E2E Read me')
  const d = await (await page.request.get(`/api/v1/conversations/${c.id}`)).json()
  const a = await agent(page, ['read', 'draft'])
  const r = await a.post('/api/v1/drafts', {
    data: { payload: { to: [{ email: 'someone@elsewhere.example', name: '' }], cc: [], bcc: [], subject: 'Re: E2E Read me',
      html: '<p>Reply text</p>', attachments: [], in_reply_to_message_id: d.messages[0].id } },
  })
  expect(r.status(), await r.text()).toBe(202)
  await a.dispose()

  const approvals = await openBell(page)
  const card = approvals.getByRole('group', { name: /Re: E2E Read me|someone@elsewhere/ })
  await expect(card.getByTestId('approval-open')).toHaveCount(0)
  const replyTo = card.getByTestId('approval-reply-to')
  await expect(replyTo).toHaveText('Reply to “E2E Read me”')
  await expect(replyTo).toHaveAttribute('href', `/mail/all/${convSlug(c.id)}`)
  await replyTo.click()
  await expect(page).toHaveURL(new RegExp(`/mail/all/${convSlug(c.id)}$`))
  await expect(approvals).toBeHidden()
})
