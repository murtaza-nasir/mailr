/** ACT settings.forwarding_addresses @web.settings: the addresses a filter's "Forward it to" may use.
 *  Add one (a code is mailed to it), enter the code to verify it, remove it. When the admin lets
 *  filters forward to any address (Admin → Data policies), verifying is optional. */
import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../../api/client'
import { Skeleton, LoadFailed, failedEmpty } from '../../components/bits'
import { toast, toastError } from '../../stores/ui'
import { Section } from './common'
import { t } from '../../i18n'

export interface ForwardAddress {
  email: string
  verified: boolean
  verified_at: string | null
}

export const forwardingKey = ['forwarding'] as const
export const forwardingPolicyKey = ['forwarding', 'policy'] as const

export function useForwarding() {
  return useQuery({ queryKey: forwardingKey, queryFn: () => api.get<ForwardAddress[]>('/forwarding') })
}

export function useForwardingPolicy() {
  return useQuery({ queryKey: forwardingPolicyKey, queryFn: () => api.get<{ verification_required: boolean }>('/forwarding/policy') })
}

export function ForwardingSection() {
  const qc = useQueryClient()
  const list = useForwarding()
  const policy = useForwardingPolicy()
  const [email, setEmail] = useState('')
  const [codes, setCodes] = useState<Record<string, string>>({})
  const [busy, setBusy] = useState(false)
  const refresh = () => void qc.invalidateQueries({ queryKey: forwardingKey })
  const required = policy.data?.verification_required ?? true

  const add = async () => {
    const addr = email.trim()
    if (!addr) return
    setBusy(true)
    try {
      await api.post('/forwarding', { email: addr })
      setEmail('')
      toast({ message: t('settings.forwarding.codeSent', { email: addr.toLowerCase() }) })
      refresh()
    } catch (e) {
      toastError(e)
    } finally {
      setBusy(false)
    }
  }
  const verify = async (addr: string) => {
    try {
      await api.post('/forwarding/verify', { email: addr, code: (codes[addr] ?? '').trim() })
      setCodes((c) => ({ ...c, [addr]: '' }))
      toast({ message: t('settings.forwarding.verified', { email: addr }) })
      refresh()
    } catch (e) {
      toastError(e)
    }
  }
  const remove = async (addr: string) => {
    try {
      await api.del(`/forwarding/${encodeURIComponent(addr)}`)
      refresh()
    } catch (e) {
      toastError(e)
    }
  }

  const rows = list.data ?? []
  return (
    <Section
      id="forwarding-addresses"
      title={t('settings.forwarding.title')}
      desc={required ? t('settings.forwarding.desc') : t('settings.forwarding.descAnyAddress')}
    >
      <div data-testid="forwarding-addresses">
        {failedEmpty(list) ? (
          <LoadFailed what={t('settings.forwarding.title')} q={list} />
        ) : list.isLoading ? (
          <Skeleton height={40} />
        ) : rows.length === 0 ? (
          <p className="muted">{t('settings.forwarding.none')}</p>
        ) : (
          <div className="table-wrap"><table className="table">
            <tbody>
              {rows.map((f) => (
                <tr key={f.email} data-testid="forwarding-row">
                  <td>{f.email}</td>
                  <td style={{ width: 320 }}>
                    {f.verified ? (
                      <span className="pill">{t('settings.forwarding.verifiedPill')}</span>
                    ) : (
                      <form className="row" style={{ gap: 6 }} onSubmit={(e) => { e.preventDefault(); void verify(f.email) }}>
                        <input
                          className="input"
                          style={{ width: 110 }}
                          inputMode="numeric"
                          autoComplete="one-time-code"
                          maxLength={6}
                          value={codes[f.email] ?? ''}
                          onChange={(e) => setCodes((c) => ({ ...c, [f.email]: e.target.value }))}
                          aria-label={t('settings.forwarding.codeFor', { email: f.email })}
                          placeholder={t('settings.forwarding.code')}
                        />
                        <button type="submit" className="btn tonal sm" disabled={!(codes[f.email] ?? '').trim()}>
                          {t('settings.forwarding.verify')}
                        </button>
                      </form>
                    )}
                  </td>
                  <td style={{ width: 100 }}>
                    <button type="button" className="btn text sm" onClick={() => void remove(f.email)}>
                      {t('common.remove')}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table></div>
        )}
        <form className="row" style={{ gap: 8, marginTop: 12 }} onSubmit={(e) => { e.preventDefault(); void add() }}>
          <input
            className="input"
            style={{ width: 280 }}
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            aria-label={t('settings.forwarding.newAddress')}
            placeholder={t('settings.forwarding.newAddress')}
          />
          <button type="submit" className="btn outlined" disabled={busy || !email.trim()}>
            {t('settings.forwarding.add')}
          </button>
        </form>
      </div>
    </Section>
  )
}
