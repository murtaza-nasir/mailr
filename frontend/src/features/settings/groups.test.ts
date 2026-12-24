// ACT-SURFACES: web.settings
// The one map of Settings (groups.ts): every section has a component, ids are unique, old
// addresses redirect, and a search finds every user setting of tools/registry/settings.
import { readdirSync, readFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { describe, expect, it } from 'vitest'
import { allSections, findSection, FORMER_NAMES, legacyTarget, OUTSIDE_SETTINGS, SETTINGS_GROUPS } from './groups'
import { settingsEntries } from './palette'
import { SECTION_COMPONENTS } from './sections'
import { settingsVisibility } from './visibility'

const REGISTRY = join(dirname(fileURLToPath(import.meta.url)), '../../../../tools/registry/settings')

/** `key: …` lines of the registry, without the internal ones. */
function registryKeys(): string[] {
  const out: string[] = []
  for (const f of readdirSync(REGISTRY).filter((x) => x.endsWith('.yaml'))) {
    for (const line of readFileSync(join(REGISTRY, f), 'utf8').split('\n')) {
      const m = /^([a-z_][a-z0-9_.]*):\s*(.*)$/.exec(line)
      if (m && !m[2].startsWith('{internal:')) out.push(m[1])
    }
  }
  return out
}

describe('the settings map (web.settings)', () => {
  it('gives every section a unique id and a component', () => {
    const ids = allSections().map((s) => s.section.id)
    expect(new Set(ids).size).toBe(ids.length)
    for (const id of ids) expect(SECTION_COMPONENTS[id], id).toBeTruthy()
    expect(Object.keys(SECTION_COMPONENTS).sort()).toEqual([...ids].sort())
  })

  it('has the eight groups in order', () => {
    expect(SETTINGS_GROUPS.map((g) => g.title)).toEqual([
      'You', 'Look', 'Mail', 'Calendar & tasks', 'Notifications', 'Ambrose', 'Agents & API', 'Admin',
    ])
  })

  it('places every registry key in exactly one section', () => {
    const where = new Map<string, string[]>()
    for (const { section } of allSections()) for (const k of section.keys ?? []) where.set(k, [...(where.get(k) ?? []), section.id])
    const twice = [...where].filter(([, ids]) => ids.length > 1)
    expect(twice).toEqual([])
    const registry = new Set(registryKeys())
    const unknown = [...where.keys()].filter((k) => !registry.has(k))
    expect(unknown).toEqual([])
  })

  it('maps every user setting of the registry to a section', () => {
    const mapped = new Set(allSections().flatMap((s) => s.section.keys ?? []))
    const missing = registryKeys().filter((k) => !mapped.has(k) && !(k in OUTSIDE_SETTINGS))
    expect(missing).toEqual([])
  })

  it('finds every user setting from a search', () => {
    const admin = settingsEntries(settingsVisibility({ user: { role: 'admin' } }))
    const find = (q: string) => admin.filter((e) => q.toLowerCase().split(/\s+/).every((w) => `${e.label} ${e.hint} ${e.words}`.toLowerCase().includes(w))).map((e) => e.id)
    expect(find('time zone')).toContain('settings:region')
    expect(find('currency')).toContain('settings:region')
    expect(find('signature')).toContain('settings:writing')
    expect(find('dark')).toContain('settings:light-dark')
    expect(find('reading pane')).toContain('settings:this-layout')
    expect(find('spam')).toContain('settings:spam')
    expect(find('vacation')).toContain('settings:away')
  })

  it('finds renamed sections by their former names', () => {
    const ids = new Set(allSections().map((s) => s.section.id))
    for (const id of Object.keys(FORMER_NAMES)) expect(ids.has(id), id).toBe(true)
    const admin = settingsEntries(settingsVisibility({ user: { role: 'admin' } }), 'Jarvis')
    const find = (q: string) => admin.filter((e) => q.toLowerCase().split(/\s+/).every((w) => `${e.label} ${e.hint} ${e.words}`.toLowerCase().includes(w))).map((e) => e.id)
    expect(find('which model does what')).toContain('settings:admin-model-defaults')
    expect(find('speak for you')).toContain('settings:trusted-addresses')
    expect(find('addresses that speak for you')).toContain('settings:trusted-addresses')
    expect(find('what ambrose knows')).toContain('settings:memory')
    expect(find('get to know you')).toContain('settings:about')
    expect(find('filters and blocked')).toContain('settings:filters')
    expect(find('what notifies you')).toContain('settings:notifications')
    // The new names find them too.
    expect(find('models per task')).toContain('settings:admin-model-defaults')
    expect(find('trusted addresses')).toContain('settings:trusted-addresses')
  })

  it('leaves Admin out of a member’s search', () => {
    const member = settingsEntries(settingsVisibility({ user: { role: 'user' } }))
    expect(member.some((e) => e.id === 'settings:users')).toBe(false)
    expect(member.some((e) => e.id === 'settings:region')).toBe(true)
  })
})

describe('old settings addresses', () => {
  const to = (path: string) => {
    const u = new URL(path, 'http://x')
    const [, , tab, page] = u.pathname.split('/')
    return legacyTarget(tab, page, u.search, u.hash)
  }

  it('redirects each old tab to its new place', () => {
    expect(to('/settings/general')).toBe('/settings/mail/reading')
    expect(to('/settings/inbox')).toBe('/settings/mail/inbox')
    expect(to('/settings/labels')).toBe('/settings/mail/labels')
    expect(to('/settings/accounts')).toBe('/settings/mail/accounts')
    expect(to('/settings/templates')).toBe('/settings/mail/writing#templates')
    expect(to('/settings/spam')).toBe('/settings/mail/spam')
    expect(to('/settings/screener')).toBe('/settings/mail/spam#screener')
    expect(to('/settings/access')).toBe('/settings/admin/access')
    expect(to('/settings/assistant')).toBe('/settings/ambrose/about')
    expect(to('/settings/activity')).toBe('/settings/you/data#activity')
    expect(to('/settings/agents/activity')).toBe('/settings/you/data#activity')
    expect(to('/settings/notes')).toBe('/settings/you/data#notes-export')
    expect(to('/settings/you/security')).toBe('/settings/you/sign-in')
    expect(to('/settings/calendar/calendar')).toBe('/settings/calendar/accounts')
    expect(to('/settings/ambrose/orders')).toBe('/settings/ambrose/routines#orders')
    expect(to('/settings/ambrose/forwards')).toBe('/settings/ambrose/mail-help#trusted-addresses')
  })

  it('keeps queries and anchors', () => {
    expect(to('/settings/filters?new=from%3Aa%40example.com')).toBe('/settings/mail/filters?new=from%3Aa%40example.com')
    expect(to('/settings/people?person=ross%40example.com')).toBe('/settings/mail/people?person=ross%40example.com')
    expect(to('/settings/accounts?add=1')).toBe('/settings/mail/accounts?add=1')
    expect(to('/settings/accounts#speakr')).toBe('/settings/mail/accounts#speakr')
    expect(to('/settings/you/devices#imap')).toBe('/settings/you/devices#app-passwords')
    expect(to('/settings/notifications#push-mail')).toBe('/settings/notifications/notifications#this-device')
    expect(to('/settings/mail/inbox#set-account-folders')).toBe('/settings/mail/labels#account-folders')
    expect(to('/settings/assistant?section=models')).toBe('/settings/ambrose/models')
    expect(to('/settings/assistant?section=orders&run=5')).toBe('/settings/ambrose/routines?run=5#orders')
    expect(to('/settings/assistant?part=lab')).toBe('/settings/ambrose/lab')
  })

  it('leaves the new addresses and the groups that kept their name alone', () => {
    expect(to('/settings/agents')).toBeNull()
    expect(to('/settings/calendar')).toBeNull()
    expect(to('/settings/you/devices#app-passwords')).toBeNull()
    expect(to('/settings/notifications')).toBeNull()
    expect(to('/settings/admin')).toBeNull()
    expect(to('/settings/mail/inbox')).toBeNull()
    expect(to('/settings')).toBeNull()
  })

  it('sends a section id used as a page to its page', () => {
    expect(to('/settings/mail/vip')).toBe('/settings/mail/importance#vip')
    expect(to('/settings/mail/blocked')).toBe('/settings/mail/spam#blocked')
    expect(to('/settings/mail/inbox#vip')).toBe('/settings/mail/importance#vip')
    expect(to('/settings/nonsense')).toBe('/settings')
  })

  it('sends approvals and failed messages out of Settings', () => {
    expect(to('/settings/agents#approvals')).toBe('/approvals')
    expect(to('/settings/agents/agents#approvals')).toBe('/approvals')
    expect(to('/settings/agents/approvals')).toBe('/approvals')
    expect(to('/settings/agents#failed')).toBe('/mail/outbox')
  })

  it('knows where each section is', () => {
    expect(findSection('region')?.page.id).toBe('region')
    expect(findSection('vip')?.group.id).toBe('mail')
  })
})
