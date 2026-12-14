// ACT-SURFACES: web.panel
// Links in Ambrose's chat on the phone layout (features/rail/assistant/
// ambroseNav.ts). Ambrose covers the page on a phone, so an item opened from the chat used to open
// under the panel and stay hidden. Now Ambrose steps aside and the item shows; "Back to Ambrose", the
// Ambrose tab and the back gesture bring the same chat back (no new request, the reply still there).
// Web links still open in a new tab. A subject on a review card does the same, and the card comes back
// with the moves changed on it. The heading of an approval card is a link too: in the chat it does the
// same, and in the "Waiting for you" bell the bell closes. The model is faked (a canned event stream).
import type { Page } from '@playwright/test'
import { connectCalendar, conv, expect, test } from '../fixtures'

const SHOTS = process.env.AMBROSE_SHOTS

const sse = (events: [string, unknown][]) => events.map(([name, data]) => `event: ${name}\ndata: ${JSON.stringify(data)}\n\n`).join('')

/** Answers the chat with `events`; returns how many chat requests the page made. */
async function fakeChat(page: Page, events: () => [string, unknown][]): Promise<() => number> {
  let n = 0
  await page.route('**/api/v1/agent/chat', async (route) => {
    if (route.request().method() !== 'POST') return route.fallback()
    n += 1
    await route.fulfill({ status: 200, headers: { 'Content-Type': 'text/event-stream' }, body: sse(events()) })
  })
  // A chat opened again from the server would come back empty: the tests see whether it stayed.
  await page.route('**/api/v1/agent/sessions/e2e-links', (route) => route.fulfill({ json: { id: 'e2e-links', turns: [] } }))
  return () => n
}

const mailCite = (id: number, subject: string) => ({
  n: 1, kind: 'message', conversation_id: id, message_id: null, subject, from: 'E2E Sender', date: null,
  quote: null, verified: true,
})

async function ask(page: Page, text: string) {
  await page.addInitScript(() => localStorage.setItem('mailr.uiTheme', 'classic'))
  await page.goto('/mail/inbox')
  await page.getByTestId('phone-tabs').locator('[data-tab="assistant"]').click()
  await expect(page.locator('.side-panel .chat')).toBeVisible()
  await page.getByLabel('Message Ambrose').fill(text)
  await page.getByLabel('Message Ambrose').press('Enter')
}

const panel = (page: Page) => page.locator('.side-panel')
const back = (page: Page) => page.getByTestId('ambrose-return')

test('a citation opens the email over Ambrose; Back to Ambrose and the back gesture return to the chat', async ({ page }) => {
  const c = await conv(page.request, 'E2E Read me')
  const requests = await fakeChat(page, () => [
    ['session', { session_id: 'e2e-links' }],
    ['final', { content: 'The email you asked about [1](mailr-cite:1).', citations: [mailCite(c.id, 'E2E Read me')] }],
    ['done', {}],
  ])
  await ask(page, 'Find the email I should read')
  const answer = panel(page).locator('.chat-turn').last()
  await expect(answer).toContainText('The email you asked about')
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/1-chat.png` })

  // The chip: Ambrose steps aside and the conversation has the screen.
  await answer.locator('.cite-chip').first().click()
  await expect(page).toHaveURL(/\/mail\/[^/]+\/[0-9A-Za-z]+/)
  await expect(panel(page)).toHaveCount(0)
  await expect(page.locator('.conv-view').getByText('E2E Read me').first()).toBeVisible()
  await expect(back(page)).toBeVisible()
  await expect(back(page)).toHaveText('Back to Ambrose')
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/2-conversation.png` })

  // Back to Ambrose: the same chat, as it was (no new request, no reload from the server).
  await back(page).click()
  await expect(panel(page)).toBeVisible()
  await expect(panel(page).locator('.chat-turn').last()).toContainText('The email you asked about')
  await expect(back(page)).toHaveCount(0)
  expect(requests()).toBe(1)

  // The Sources row does the same; the browser's back then returns to the chat, on the page it was
  // open over (here the conversation the chip opened).
  const over = page.url()
  await panel(page).locator('.sources .source').first().click()
  await expect(panel(page)).toHaveCount(0)
  await expect(page.locator('.conv-view').getByText('E2E Read me').first()).toBeVisible()
  await page.goBack()
  await expect(panel(page)).toBeVisible()
  await expect(panel(page).locator('.chat-turn').last()).toContainText('The email you asked about')
  expect(page.url()).toBe(over)
  expect(requests()).toBe(1)
})

test('the Ambrose tab returns to the chat; another tab ends the way back', async ({ page }) => {
  const c = await conv(page.request, 'E2E Read me')
  await fakeChat(page, () => [
    ['session', { session_id: 'e2e-links' }],
    ['final', { content: 'Here [1](mailr-cite:1), and the week in [your calendar](/calendar/week). More on [the web](https://example.org/page).', citations: [mailCite(c.id, 'E2E Read me')] }],
    ['done', {}],
  ])
  await ask(page, 'Where is it')
  const answer = panel(page).locator('.chat-turn').last()
  await expect(answer).toContainText('Here')

  // A web link leaves mailr in a new tab.
  const web = answer.getByRole('link', { name: 'the web' })
  await expect(web).toHaveAttribute('target', '_blank')
  await expect(web).toHaveAttribute('href', 'https://example.org/page')

  // A link to one of mailr's own pages opens in the app, with Ambrose aside.
  const pages = page.context().pages().length
  await answer.getByRole('link', { name: 'your calendar' }).click()
  await expect(page).toHaveURL(/\/calendar\/week$/)
  await expect(panel(page)).toHaveCount(0)
  expect(page.context().pages().length).toBe(pages)
  await expect(back(page)).toBeVisible()
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/3-calendar.png` })

  // The Ambrose tab shows the same chat.
  await page.getByTestId('phone-tabs').locator('[data-tab="assistant"]').click()
  await expect(panel(page).locator('.chat-turn').last()).toContainText('Here')
  await expect(back(page)).toHaveCount(0)

  // Leaving again, then choosing another app: the pill goes.
  await panel(page).locator('.chat-turn').last().getByRole('link', { name: 'your calendar' }).click()
  await expect(back(page)).toBeVisible()
  await page.getByTestId('phone-tabs').locator('[data-tab="mail"]').click()
  await expect(back(page)).toHaveCount(0)
  await expect(panel(page)).toHaveCount(0)
})

test('a task citation opens the task over Ambrose; back returns to the chat', async ({ page, seeded }) => {
  await connectCalendar(page.request, seeded)
  const r = await page.request.post('/api/v1/tasks', { data: { summary: 'E2E Cited task' } })
  expect(r.ok(), await r.text()).toBeTruthy()
  const task = (await r.json()) as { uid: string }
  await fakeChat(page, () => [
    ['session', { session_id: 'e2e-links' }],
    ['final', { content: 'You have one task [1](mailr-cite:1).', citations: [{ n: 1, kind: 'task', uid: task.uid, title: 'E2E Cited task', subject: 'E2E Cited task', from: 'Tasks', conversation_id: null, message_id: null, quote: null, verified: true, date: null }] }],
    ['done', {}],
  ])
  await ask(page, 'What tasks do I have')
  const answer = panel(page).locator('.chat-turn').last()
  await answer.locator('.cite-chip').first().click()
  await expect(page).toHaveURL(/\/tasks\/.*task\//)
  await expect(panel(page)).toHaveCount(0)
  await expect(page.getByTestId('tasks-app')).toBeVisible()
  await expect(page.getByTestId('task-pane')).toBeVisible()
  await expect(page.getByTestId('task-pane').getByRole('textbox').first()).toHaveValue('E2E Cited task')
  // The task's sheet has the bottom of the screen: the pill is hidden there; the Ambrose tab stays.
  await expect(back(page)).toBeHidden()
  await expect(page.getByTestId('phone-tabs').locator('[data-tab="assistant"]')).toBeVisible()
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/4-task.png` })
  await page.goBack()
  await expect(panel(page)).toBeVisible()
  await expect(panel(page).locator('.chat-turn').last()).toContainText('You have one task')
})

test('a subject on a review card opens the email over Ambrose; Back to Ambrose returns to the card as it was', async ({ page }) => {
  const c = await conv(page.request, 'E2E Read me')
  const review = {
    review_id: 7, scope: 'Inbox', total: 2,
    groups: [{ move: 'trash', count: 1, senders: [{ from: 'Stridewell', count: 1, conversation_ids: [c.id], subjects: ['E2E Read me'] }] }],
    set_aside: {}, kept: [{ conversation_id: 107, from: 'REI', subject: 'Member dividend', reason: 'money to claim' }],
    kept_count: 1, unsure: [], unsure_count: 0,
  }
  const card = {
    id: 52, action: 'mail.trash', status: 'pending', target: '1 conversation(s)', expires_at: null,
    preview: { title: 'Make 1 change from the review of Inbox', kind: 'review', lines: [], review },
    display: { icon: 'action', title: 'Make 1 change from the review of Inbox', fields: [] },
  }
  await page.route('**/api/v1/agent/reviews/7', (route) => route.fulfill({ json: {
    review_id: 7, status: 'done', scope: 'Inbox', total: 2, done: 2, set_aside: 0, decided: { trash: 1 }, approval_id: 52, error: null,
  } }))
  await page.route('**/api/v1/approvals/52', (route) => route.fulfill({ json: card }))
  const requests = await fakeChat(page, () => [
    ['session', { session_id: 'e2e-links' }],
    ['review', { review_id: 7, segment: 0 }],
    ['final', { segment: 0, content: 'The review card is below.', citations: [] }],
    ['done', {}],
  ])
  await ask(page, 'Clean up this view')
  const ap = panel(page).locator('.approval')
  await expect(ap.locator('.rv-group.trash h4')).toHaveText('Move to Trash 1')
  await ap.getByRole('button', { name: '1 kept: still useful' }).click()
  await ap.getByRole('combobox', { name: 'What happens to REI: Member dividend' }).selectOption('archive')
  await expect(ap.locator('.rv-changed')).toHaveText('1 changed by you')

  await ap.getByRole('link', { name: 'E2E Read me' }).click()
  await expect(panel(page)).toHaveCount(0)
  await expect(page.locator('.conv-view').getByText('E2E Read me').first()).toBeVisible()
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/5-review-conversation.png` })
  await back(page).click()
  await expect(panel(page)).toBeVisible()
  await expect(panel(page).locator('.approval .rv-changed')).toHaveText('1 changed by you')
  expect(requests()).toBe(1)
})

test('the heading of an approval card opens its email over Ambrose; Back to Ambrose returns to the card', async ({ page }) => {
  const c = await conv(page.request, 'E2E Read me')
  const card = {
    id: 53, action: 'mail.label', status: 'pending', target: '1 message(s)', expires_at: null,
    preview: { title: 'Archive 1 message', kind: 'mail', lines: [] },
    display: { icon: 'archive', title: 'Archive 1 message', fields: [] },
    head: { kind: 'mail_organise', kind_label: 'Organise mail', name: 'E2E Read me', reason_short: null },
    open: { kind: 'conversation', id: c.id },
  }
  await page.route('**/api/v1/approvals/53', (route) => route.fulfill({ json: card }))
  const requests = await fakeChat(page, () => [
    ['session', { session_id: 'e2e-links' }],
    ['approval_required', { approval_id: 53, approval: card, action: card.action, segment: 0 }],
    ['final', { segment: 0, content: 'Allow the archive below.', citations: [] }],
    ['done', {}],
  ])
  await ask(page, 'Archive the email I should read')
  const link = panel(page).locator('.approval').getByTestId('approval-open')
  await expect(link).toHaveText('E2E Read me')
  await expect(link).toHaveAttribute('href', /^\/mail\/all\/c?[0-9A-Za-z]+$/)
  await link.click()
  await expect(panel(page)).toHaveCount(0)
  await expect(page.locator('.conv-view').getByText('E2E Read me').first()).toBeVisible()
  await back(page).click()
  await expect(panel(page)).toBeVisible()
  await expect(panel(page).locator('.approval[data-approval-id="53"]')).toBeVisible()
  expect(requests()).toBe(1)
})

test('in the bell on a phone, the heading of a request opens its email and the bell closes', async ({ page }) => {
  const c = await conv(page.request, 'E2E Read me')
  const tok = await (await page.request.post('/api/v1/tokens', { data: { name: 'claude-code', scopes: ['read', 'label'] } })).json()
  const r = await page.request.post('/api/v1/conversations/actions', {
    headers: { Authorization: `Bearer ${tok.token as string}` }, data: { ids: [c.id], action: 'trash' },
  })
  expect(r.status(), await r.text()).toBe(202)
  await page.addInitScript(() => localStorage.setItem('mailr.uiTheme', 'classic'))
  await page.goto('/mail/inbox')
  await page.getByTestId('waiting-bell').click()
  const approvals = page.getByRole('region', { name: 'Approvals' })
  const link = approvals.getByTestId('approval-open')
  await expect(link).toBeVisible()
  await link.click()
  await expect(approvals).toBeHidden()
  await expect(page).toHaveURL(/\/mail\/all\/c?[0-9A-Za-z]+$/)
  await expect(page.locator('.conv-view').getByText('E2E Read me').first()).toBeVisible()
})
