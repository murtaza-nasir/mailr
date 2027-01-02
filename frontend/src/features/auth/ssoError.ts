import { t } from '../../i18n'

/** The text for a failed single sign-on. The OIDC callback (backend api/auth_routes.py) sends
 *  `/login?error=sso_failed&code=<error code>`; a code it does not know gets the general text.
 *  Any other `error` shows nothing: text from the address is never shown, so a link cannot make
 *  the sign-in page say what it likes. */
export function ssoErrorText(error: string | null, code: string | null): string | null {
  if (error !== 'sso_failed') return null
  switch (code) {
    case 'auth.provider_refused':
      return t('auth.loginPage.ssoErrors.refused')
    case 'auth.provider_not_accepted':
      return t('auth.loginPage.ssoErrors.notAccepted')
    case 'auth.signin_expired':
    case 'auth.state_mismatch':
    case 'auth.nonce_mismatch':
      return t('auth.loginPage.ssoErrors.expired')
    case 'auth.token_unverifiable':
    case 'auth.token_wrong_app':
      return t('auth.loginPage.ssoErrors.notVerified')
    case 'auth.no_account':
      return t('auth.loginPage.ssoErrors.noAccount')
    case 'auth.email_unverified':
    case 'auth.email_unverified_link':
      return t('auth.loginPage.ssoErrors.emailUnverified')
    case 'auth.signup_unverified':
      return t('auth.loginPage.ssoErrors.signupUnverified')
    case 'auth.linked_to_other_signin':
      return t('auth.loginPage.ssoErrors.linkedElsewhere')
    case 'auth.account_disabled':
      return t('auth.loginPage.ssoErrors.accountDisabled')
    case 'auth.group_not_allowed':
      return t('auth.loginPage.ssoErrors.groupNotAllowed')
    case 'auth.groups_overage':
      return t('auth.loginPage.ssoErrors.groupsOverage')
    case 'auth.groups_unavailable':
      return t('auth.loginPage.ssoErrors.groupsUnavailable')
    case 'auth.domain_not_allowed':
      return t('auth.loginPage.ssoErrors.domainNotAllowed')
    case 'auth.oidc_not_configured':
      return t('auth.loginPage.ssoErrors.notConfigured')
    default:
      return t('auth.loginPage.ssoErrors.failed')
  }
}
