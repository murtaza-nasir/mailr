// Which connectors are mail accounts: not a calendar (caldav) and not the Speakr account behind
// Recordings. One rule for the account list, the send-as dialog and the token dialog.
import type { Connector } from '../../api/types'

export function isMailConnector(c: Pick<Connector, 'kind'>): boolean {
  return c.kind !== 'caldav' && c.kind !== 'speakr'
}
