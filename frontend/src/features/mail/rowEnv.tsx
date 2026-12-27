// Shared read-only environment for every row in a MailList, so a 100-row list mounts
// one set of TanStack Query / router / store observers at the list boundary instead of
// repeating five QueryObservers and a useLocation() subscription inside every row.

import { createContext, useContext, useMemo, type ReactNode } from 'react'
import { useLocation } from 'react-router'
import type { MailAccount } from '../../api/types'
import { useArchiveContext, type ArchiveContext } from '../../lib/rowArchive'
import { useMailAccounts } from '../layout/accounts'
import { useLinkedConversations, useSpeakrStatus } from '../speakr/api'

export interface ListRowEnv {
  linkedRecordings: ReadonlySet<number> | undefined
  archiveCtx: ArchiveContext
  accountsById: ReadonlyMap<number, MailAccount>
  multiAccount: boolean
  inAccount: boolean
}

const ListRowEnvContext = createContext<ListRowEnv | null>(null)

export function useListRowEnv(): ListRowEnv | null {
  return useContext(ListRowEnvContext)
}

export function ListRowEnvProvider({ children }: { children: ReactNode }) {
  const status = useSpeakrStatus()
  const linked = useLinkedConversations(!!status.data?.connected)
  const archiveCtx = useArchiveContext()
  const { byId: accountsById, multi: multiAccount } = useMailAccounts()
  const inAccount = useLocation().pathname.startsWith('/mail/acct')
  const value = useMemo<ListRowEnv>(
    () => ({
      linkedRecordings: linked.data,
      archiveCtx,
      accountsById,
      multiAccount,
      inAccount,
    }),
    [linked.data, archiveCtx, accountsById, multiAccount, inAccount],
  )
  return <ListRowEnvContext.Provider value={value}>{children}</ListRowEnvContext.Provider>
}
