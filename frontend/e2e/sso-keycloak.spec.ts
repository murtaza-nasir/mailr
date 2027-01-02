// Single sign-on through a real Keycloak with its users and groups from lldap (tools/dev-idp): the
// groups decide who may sign in and who is an administrator (backend core/idp.py, site/docs/admin/
// sign-in.md). Runs only with the dev provider up and the servers started with its settings:
//
//   tools/dev-idp/setup up
//   set -a; . ~/.cache/mailr-dev-idp/mailr.env; set +a
//   E2E_DEV_IDP=1 MAILR_OIDC_AUTO_CREATE=true MAILR_OIDC_ADMIN_GROUPS=mailr-admins \
//     MAILR_OIDC_ALLOWED_GROUPS=staff,family,mailr-admins tools/agent-env e2e e2e/sso-keycloak.spec.ts
//
// Run it once with `tools/dev-idp/setup groups-claim userinfo` as well: the groups then come from
// the userinfo endpoint, with the same results. Skipped otherwise.
import { readFileSync } from 'node:fs'
import { homedir } from 'node:os'
import type { Page } from '@playwright/test'
import { expect, test } from './fixtures'

const ON = process.env.E2E_DEV_IDP === '1'
const users = (): Record<string, string> => {
  try {
    return JSON.parse(readFileSync(`${homedir()}/.cache/mailr-dev-idp/users.json`, 'utf8'))
  } catch {
    return {}
  }
}

test.describe.configure({ mode: 'default' })
test.skip(!ON, 'the dev identity provider is not in use (E2E_DEV_IDP=1, tools/dev-idp)')

async function keycloakSignIn(page: Page, login: string) {
  const pw = users()[login]
  test.skip(!pw, 'no logins in ~/.cache/mailr-dev-idp/users.json')
  await page.context().clearCookies()
  await page.goto('/login')
  await page.getByRole('link', { name: /Continue with/ }).click()
  await page.locator('#username').fill(login)
  await page.locator('#password').fill(pw)
  await page.locator('#kc-login').click()
}

test('a member of an admin group signs in as an administrator, with the groups from the directory', async ({ page }) => {
  await keycloakSignIn(page, 'ada')
  await expect(page).toHaveURL(/\/mail\/inbox/, { timeout: 60_000 })
  const me = await page.request.get('/api/v1/me')
  expect(me.status()).toBe(200)
  const body = await me.json()
  expect(body.user.email).toBe('ada@example.com')
  expect(body.user.role).toBe('admin')
  expect(body.user.name).toBe('Ada Admin')
})

test('a staff member signs in as a user with the groups of the directory', async ({ page }) => {
  await keycloakSignIn(page, 'ben')
  await expect(page).toHaveURL(/\/mail\/inbox/, { timeout: 60_000 })
  const body = await (await page.request.get('/api/v1/me')).json()
  expect(body.user.role).toBe('user')
  expect([...body.access.groups].sort()).toEqual(['speakr-users', 'staff'])
})

test('a person in no allowed group is refused with the reason', async ({ page }) => {
  await keycloakSignIn(page, 'dev')
  await expect(page).toHaveURL(/\/login\?error=sso_failed&code=auth.group_not_allowed/, { timeout: 60_000 })
  await expect(page.locator('.login-card').getByRole('alert')).toHaveText(
    'Your sign-in provider does not list you in a group that may use Mailr. Ask an administrator.')
})
