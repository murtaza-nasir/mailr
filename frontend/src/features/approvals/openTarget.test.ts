import { describe, expect, it } from 'vitest'
import { convSlug } from '../../lib/pubid'
import { eventPath, notePath, taskPath } from '../../lib/routes'
import { mailPath } from '../../lib/views'
import { plainClick } from '../rail/assistant/AppLink'
import { openPath } from './openTarget'

const CONV = 2 ** 52 + 12345

describe('openPath', () => {
  it('builds the app’s own paths', () => {
    expect(openPath({ kind: 'conversation', id: CONV })).toBe(mailPath('all', CONV))
    expect(openPath({ kind: 'conversation', id: CONV })).toBe(`/mail/all/${convSlug(CONV)}`)
    expect(openPath({ kind: 'draft', id: 2 ** 52 + 7, conversation_id: CONV })).toBe(mailPath('drafts', CONV))
    expect(openPath({ kind: 'task', id: 'abc@x' })).toBe(taskPath('abc@x'))
    expect(openPath({ kind: 'event', id: 'ev/1' })).toBe(eventPath('ev/1', ''))
    expect(openPath({ kind: 'event', id: 'ev1', occurrence: '20270101T090000Z' })).toBe(eventPath('ev1', '20270101T090000Z'))
    expect(openPath({ kind: 'note', id: 'nAbc' })).toBe(notePath('nAbc'))
  })

  it('opens nothing without a target or for a kind it does not know', () => {
    expect(openPath(null)).toBeNull()
    expect(openPath(undefined)).toBeNull()
    expect(openPath({ kind: 'recording', id: 4 })).toBeNull()
    expect(openPath({ kind: 'task', id: '' })).toBeNull()
    expect(openPath({ kind: 'conversation', id: 'x' })).toBeNull()
  })

  it('a draft with no conversation opens Drafts', () => {
    expect(openPath({ kind: 'draft', id: 9, conversation_id: null })).toBe(mailPath('drafts'))
  })
})

describe('plainClick', () => {
  const base = { button: 0, metaKey: false, ctrlKey: false, shiftKey: false, altKey: false }
  it('leaves a modified or middle click to the browser', () => {
    expect(plainClick(base)).toBe(true)
    expect(plainClick({ ...base, button: 1 })).toBe(false)
    expect(plainClick({ ...base, ctrlKey: true })).toBe(false)
    expect(plainClick({ ...base, metaKey: true })).toBe(false)
    expect(plainClick({ ...base, shiftKey: true })).toBe(false)
  })
})
