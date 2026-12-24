// ACT-SURFACES: web.settings
// settings.forwarding_addresses: Settings → Mail → Filters → Forwarding addresses. Add an address
// (a code is mailed to it), enter the code, and a filter's "Forward it to" takes it; Remove takes
// it off. When the admin lets filters forward anywhere (settings.forwarding_verification, an
// instance setting shared by parallel specs, so its answer is stood in for here;
// tests/test_forwarding_addresses.py covers the real switch), the list says verifying is optional.
import { accessTest, backend, expect, signIn, test } from './fixtures'

/** The code in the confirmation mail queued for `addr` (api/org_routes.py FORWARD_SUBJECT). */
function codeFor(email: string, addr: string): string {
  const script = [
    'import asyncio, re, sys',
    'from sqlalchemy import select',
    'from mailr.db import sessionmaker',
    'from mailr.models import Outbox, User',
    'async def main(email, addr):',
    '    async with sessionmaker()() as db:',
    '        uid = (await db.execute(select(User.id).where(User.email == email))).scalar_one()',
    '        ob = (await db.execute(select(Outbox).where(Outbox.user_id == uid, Outbox.recipients.contains([addr])).order_by(Outbox.id.desc()))).scalars().first()',
    "        print(re.search(r'(\\d{6})', ob.payload['subject']).group(1))",
    'asyncio.run(main(*sys.argv[1:]))',
  ].join('\n')
  return backend(['-c', script, email, addr], { python: true }).trim().split('\n').pop()!
}

test('add a forwarding address, verify it with the code, use it in a filter, remove it', async ({ page, seeded }) => {
  const addr = 'books@accountant.example'
  await page.goto('/settings/mail/filters')
  const box = page.getByTestId('forwarding-addresses')
  await expect(page.getByRole('heading', { name: 'Forwarding addresses' })).toBeVisible()
  await expect(box.getByText('No forwarding addresses yet.')).toBeVisible()
  await box.getByLabel('Address to forward to').fill(addr)
  await box.getByRole('button', { name: 'Add', exact: true }).click()
  await expect(page.locator('.toast', { hasText: `A code was sent to ${addr}` })).toBeVisible()
  const code = codeFor(seeded.email, addr)
  await box.getByLabel(`Code for ${addr}`).fill(code)
  await box.getByRole('button', { name: 'Verify' }).click()
  await expect(box.getByTestId('forwarding-row').filter({ hasText: addr }).getByText('Verified')).toBeVisible()

  // A filter forwards to it now.
  const rule = await page.request.post('/api/v1/rules', { data: { query: 'from:billing@vendor.example', actions: { forward_to: addr } } })
  expect(rule.ok()).toBe(true)

  await box.getByTestId('forwarding-row').filter({ hasText: addr }).getByRole('button', { name: 'Remove' }).click()
  await expect(box.getByText('No forwarding addresses yet.')).toBeVisible()
})

test('when the admin lets filters forward anywhere, the list says verifying is optional', async ({ page }) => {
  await page.route('**/api/v1/forwarding/policy', (r) => r.fulfill({ json: { verification_required: false } }))
  await page.goto('/settings/mail/filters')
  await expect(page.getByText('On this server, filters can forward to any address.')).toBeVisible()
})

accessTest('an admin lets filters forward to any address, with Undo (settings.forwarding_verification)', async ({ page, access }) => {
  await signIn(page, access.admin)
  // Instance-wide: stood in for, so parallel specs keep the default.
  let verify = true
  const puts: Record<string, unknown>[] = []
  await page.route('**/api/v1/admin/policies', async (r) => {
    if (r.request().method() === 'PUT') {
      const body = r.request().postDataJSON() as Record<string, unknown>
      puts.push(body)
      if (typeof body.forwarding_verification === 'boolean') verify = body.forwarding_verification
    }
    await r.fulfill({ json: { local_only_domains: [], image_proxy: false, image_proxy_egress: '', image_proxy_egress_env: false, forwarding_verification: verify } })
  })
  await page.goto('/settings/admin/data')
  const box = page.getByRole('checkbox', { name: 'Filters forward only to verified addresses' })
  await expect(box).toBeChecked()
  // The box follows the saved value (it changes once the server answers).
  await box.click()
  await expect.poll(() => puts.at(-1)).toEqual({ forwarding_verification: false })
  await expect(box).not.toBeChecked()
  const toast = page.locator('.toast', { hasText: 'Filters can forward to any address.' })
  await toast.getByRole('button', { name: 'Undo' }).click()
  await expect.poll(() => puts.at(-1)).toEqual({ forwarding_verification: true })
  await expect(box).toBeChecked()
})
