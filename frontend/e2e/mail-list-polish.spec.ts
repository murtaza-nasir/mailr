// ACT-SURFACES: web.list
// Small things in the mail list and the reader beside it: the message count has room after the
// names, Outbox and Scheduled show no "0 of 0" counter, every theme says the same thing when no
// conversation is open, the Focus key bar leaves the last row visible, and the People search
// field fits a phone screen. The reader's "to" line says "me" for the user's own address.
import { expect, ingest, test } from './fixtures'

test.use({ bulk: 30 })

test('the message count has a gap after the names', async ({ page }) => {
  await page.goto('/mail/inbox')
  const count = page.locator('.conv-row .sender .count').first()
  await expect(count).toBeVisible()
  const gap = await count.evaluate((el) => parseFloat(getComputedStyle(el).marginInlineStart))
  expect(gap).toBeGreaterThanOrEqual(4)
})

test('Outbox and Scheduled show no paging counter', async ({ page }) => {
  for (const v of ['outbox', 'scheduled']) {
    await page.goto(`/mail/${v}`)
    await expect(page.locator('.list-pane')).toBeVisible()
    await page.waitForTimeout(300)
    await expect(page.getByTestId('list-range')).toHaveCount(0)
  }
  await page.goto('/mail/inbox')
  await expect(page.getByTestId('list-range')).toBeVisible()
})

for (const theme of ['office', 'desk', 'cards']) {
  test(`${theme}: the reader says "No conversation open" when nothing is open`, async ({ page }) => {
    await page.addInitScript((t) => localStorage.setItem('mailr.uiTheme', t), theme)
    await page.goto('/mail/inbox')
    await expect(page.locator('.reader-empty')).toContainText('No conversation open')
  })
}

test('Focus: the key bar leaves the last row visible at the end of the list', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('mailr.uiTheme', 'focus'))
  await page.goto('/mail/inbox')
  await expect(page.getByText('E2E Bulk 1', { exact: false }).first()).toBeVisible()
  const bar = page.locator('.f-hints')
  await expect(bar).toBeVisible()
  // Scroll whichever box holds the rows to its end.
  await page.evaluate(() => {
    for (const el of Array.from(document.querySelectorAll<HTMLElement>('*'))) {
      if (el.scrollHeight > el.clientHeight + 4 && /(auto|scroll)/.test(getComputedStyle(el).overflowY)) el.scrollTop = el.scrollHeight
    }
    window.scrollTo(0, document.body.scrollHeight)
  })
  await page.waitForTimeout(300)
  const rows = page.locator('[data-mail-list] [role="row"][data-id]')
  const last = rows.last()
  const r = await last.boundingBox()
  const b = await bar.boundingBox()
  expect(r!.y + r!.height, JSON.stringify({ r, b })).toBeLessThanOrEqual(b!.y + 1)
})

test('phone width: the People search field fits the screen', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 800 })
  await page.goto('/settings/mail/people')
  const field = page.getByRole('textbox', { name: 'Search people' })
  await expect(field).toBeVisible()
  const box = await field.boundingBox()
  expect(box!.x + box!.width).toBeLessThanOrEqual(390)
})

test('the reader\'s "to" line says "me" for my own address', async ({ page, seeded }) => {
  const raw = ['From: Ana <ana@example.org>', `To: ${seeded.email}, Bo <bo@example.org>`, 'Cc: Cy <cy@example.org>',
    'Subject: E2E To me line', `Date: ${new Date().toUTCString()}`, `Message-ID: <tome-${Date.now()}@example.org>`,
    'Content-Type: text/plain; charset=utf-8', '', 'Hello.', ''].join('\r\n')
  const ids = await ingest(seeded.email, raw)
  await page.goto(`/mail/inbox/${ids.conversation_id}`)
  await expect(page.locator('.conv-view')).toContainText('to me, Bo, Cy')
})

test('a remote image that does not load shows a muted placeholder, not a broken image', async ({ page, seeded }) => {
  const b = `b${Date.now()}`
  const raw = ['From: Shop <news@shop.example>', `To: ${seeded.email}`, 'Subject: E2E Held image', `Date: ${new Date().toUTCString()}`,
    `Message-ID: <img-${Date.now()}@shop.example>`, 'MIME-Version: 1.0', `Content-Type: multipart/alternative; boundary="${b}"`, '',
    `--${b}`, 'Content-Type: text/plain; charset=utf-8', '', 'Sale.',
    `--${b}`, 'Content-Type: text/html; charset=utf-8', '',
    '<p>Sale END</p><img src="https://images.shop.example/banner.png" width="200" height="80" alt="">', `--${b}--`, ''].join('\r\n')
  const ids = await ingest(seeded.email, raw)
  await page.goto(`/mail/inbox/${ids.conversation_id}`)
  const frame = page.locator('.conv-view iframe').first()
  await expect.poll(() => frame.evaluate((f: HTMLIFrameElement) => f.contentDocument?.body?.textContent ?? '')).toContain('END')
  // The image box is drawn (visible, at its size) with the placeholder background, not as a broken image.
  await expect.poll(() => frame.evaluate((f: HTMLIFrameElement) => {
    const img = f.contentDocument!.querySelector('img')
    if (!img) return 'none'
    const cs = f.contentDocument!.defaultView!.getComputedStyle(img)
    const r = img.getBoundingClientRect()
    return `${cs.visibility} ${Math.round(r.width)}x${Math.round(r.height)} ${cs.backgroundImage.startsWith('url(') ? 'sign' : 'nosign'}`
  })).toBe('visible 200x80 sign')
})

test('phone width: the inline reply takes the whole width (no avatar gap)', async ({ page, seeded }) => {
  const raw = ['From: Ana <ana@example.org>', `To: ${seeded.email}`, 'Subject: E2E Phone reply', `Date: ${new Date().toUTCString()}`,
    `Message-ID: <pr-${Date.now()}@example.org>`, 'Content-Type: text/plain; charset=utf-8', '', 'Hello.', ''].join('\r\n')
  const ids = await ingest(seeded.email, raw)
  await page.setViewportSize({ width: 390, height: 800 })
  await page.goto(`/mail/inbox/${ids.conversation_id}`)
  await page.getByRole('button', { name: 'Reply', exact: true }).last().click()
  const reply = page.locator('[data-inline-reply]')
  await expect(reply).toBeVisible()
  const gap = await reply.evaluate((el) => {
    const box = el.querySelector('.box')!.getBoundingClientRect()
    return Math.round(box.left)
  })
  expect(gap).toBeLessThanOrEqual(16)
})

test('"Always display images from" is saved to the account, and an old browser list joins it', async ({ page, seeded }) => {
  expect((await page.request.patch('/api/v1/me/settings', { data: { images: 'ask', images_from: [] } })).ok()).toBeTruthy()
  await page.addInitScript(() => localStorage.setItem('mailr.imagesAllowed', JSON.stringify(['old@shop.example'])))
  await page.route(/^https?:\/\/(?!localhost|127\.0\.0\.1)/, (r) => r.abort())
  const b = `b${Date.now()}`
  const raw = ['From: Shop <news@shop.example>', `To: ${seeded.email}`, 'Subject: E2E Trust images', `Date: ${new Date().toUTCString()}`,
    `Message-ID: <trust-${Date.now()}@shop.example>`, 'MIME-Version: 1.0', `Content-Type: multipart/alternative; boundary="${b}"`, '',
    `--${b}`, 'Content-Type: text/plain; charset=utf-8', '', 'Sale.',
    `--${b}`, 'Content-Type: text/html; charset=utf-8', '',
    '<p>Sale END</p><img src="https://images.shop.example/banner.png" width="200" height="80" alt="">', `--${b}--`, ''].join('\r\n')
  const ids = await ingest(seeded.email, raw)
  await page.goto(`/mail/inbox/${ids.conversation_id}`)
  const settings = async () => ((await (await page.request.get('/api/v1/auth/session')).json()).settings.images_from as string[])
  await expect.poll(settings).toEqual(['old@shop.example'])
  await page.getByTestId('images-banner').getByRole('button', { name: /Always display images from/ }).click()
  await expect.poll(settings).toEqual(['old@shop.example', 'news@shop.example'])
})

test("Print in a message's menu prints that message only; Print all opens every message first", async ({ page, seeded }) => {
  const t0 = Date.now()
  const mk = (n: number, body: string) => [`From: Pat <pat@example.net>`, `To: ${seeded.email}`, 'Subject: E2E Print one',
    `Date: ${new Date(t0 - (3 - n) * 3600_000).toUTCString()}`, `Message-ID: <print-${n}-${t0}@example.net>`,
    ...(n > 1 ? [`In-Reply-To: <print-1-${t0}@example.net>`, `References: <print-1-${t0}@example.net>`] : []),
    'Content-Type: text/plain; charset=utf-8', '', body, ''].join('\r\n')
  await ingest(seeded.email, mk(1, 'First message.'))
  await ingest(seeded.email, mk(2, 'Second message.'))
  const ids = await ingest(seeded.email, mk(3, 'Third message.'))
  // Read: only the newest message opens.
  await page.request.post('/api/v1/conversations/actions', { data: { ids: [ids.conversation_id], action: 'read' } })
  // window.print records what would print.
  await page.addInitScript(() => {
    const w = window as unknown as { printed: { one: boolean; marked: number; open: number }[] }
    w.printed = []
    window.print = () => {
      w.printed.push({
        one: document.documentElement.classList.contains('printing-one'),
        marked: document.querySelectorAll('article.msg.print-this').length,
        open: document.querySelectorAll('article.msg .msg-body').length,
      })
      window.dispatchEvent(new Event('afterprint'))
    }
  })
  await page.goto(`/mail/inbox/${ids.conversation_id}`)
  const last = page.getByRole('article').last()
  await last.getByRole('button', { name: 'More', exact: true }).click()
  await page.getByRole('menuitem', { name: 'Print', exact: true }).click()
  const printed = () => page.evaluate(() => (window as unknown as { printed: unknown[] }).printed)
  await expect.poll(printed).toEqual([{ one: true, marked: 1, open: 1 }])
  await expect(page.locator('html.printing-one')).toHaveCount(0)
  await page.getByRole('button', { name: 'Print all' }).click()
  await expect.poll(async () => (await printed()).length).toBe(2)
  expect((await printed())[1]).toEqual({ one: false, marked: 0, open: 3 })
})
