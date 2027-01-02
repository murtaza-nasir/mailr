// The sign-in page's single sign-on error: a known code gets its own text, another code
// the general text, and text from the address is never shown.
import { describe, expect, it } from 'vitest'
import en from '../../locales/en.json'
import { ssoErrorText } from './ssoError'

const texts = en.auth.loginPage.ssoErrors

describe('ssoErrorText', () => {
  it('shows the text of a known code', () => {
    expect(ssoErrorText('sso_failed', 'auth.provider_refused')).toBe(texts.refused)
    expect(ssoErrorText('sso_failed', 'auth.state_mismatch')).toBe(texts.expired)
    expect(ssoErrorText('sso_failed', 'auth.no_account')).toBe(texts.noAccount)
  })

  it('shows the general text for an unknown or missing code', () => {
    expect(ssoErrorText('sso_failed', 'auth.something_new')).toBe(texts.failed)
    expect(ssoErrorText('sso_failed', 'Your account is locked. Call 555-0100.')).toBe(texts.failed)
    expect(ssoErrorText('sso_failed', null)).toBe(texts.failed)
  })

  it('never shows text from the address', () => {
    expect(ssoErrorText('Your account is locked. Call 555-0100.', null)).toBeNull()
    expect(ssoErrorText('Single sign-on failed: whatever', 'auth.provider_refused')).toBeNull()
    expect(ssoErrorText(null, null)).toBeNull()
  })

  it('has a text for every code the callback can send', () => {
    for (const code of ['provider_refused', 'provider_not_accepted', 'signin_expired', 'state_mismatch', 'nonce_mismatch',
      'token_unverifiable', 'token_wrong_app', 'no_account', 'email_unverified', 'email_unverified_link',
      'signup_unverified', 'linked_to_other_signin', 'account_disabled', 'oidc_not_configured', 'group_not_allowed',
      'groups_overage', 'groups_unavailable', 'domain_not_allowed']) {
      const text = ssoErrorText('sso_failed', `auth.${code}`)
      expect(text, code).toBeTruthy()
      expect(text, code).not.toBe(texts.failed)
    }
  })
})
