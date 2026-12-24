// event.import_ics: which calendar parts are invitations and which are plain files.
import { describe, expect, it } from 'vitest'
import { isInvitationMethod } from './icsImport'

describe('isInvitationMethod', () => {
  it('treats REQUEST, CANCEL, REPLY and COUNTER as invitations, PUBLISH and none as files', () => {
    expect(['REQUEST', 'CANCEL', 'REPLY', 'COUNTER'].every(isInvitationMethod)).toBe(true)
    expect(isInvitationMethod('PUBLISH')).toBe(false)
    expect(isInvitationMethod('')).toBe(false)
  })
})
