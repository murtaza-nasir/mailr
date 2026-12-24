// "Add to calendar" for an .ics file that is not an invitation (event.import_ics): the server reads
// the file (POST /calendar/import). Here only the test for which calendar parts are invitations.

/** Is this calendar part an invitation (it has a METHOD other than PUBLISH)? */
export function isInvitationMethod(method: string | null | undefined): boolean {
  const m = (method ?? '').toUpperCase()
  return !!m && m !== 'PUBLISH'
}
