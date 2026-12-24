import { describe, expect, it } from 'vitest'
import { overTotal } from './useAttachments'

describe('overTotal', () => {
  it('gives the total only when the files add up to more than the limit', () => {
    const mb = 1024 * 1024
    expect(overTotal([{ size: 20 * mb }, { size: 10 * mb }], 35 * mb)).toBeNull()
    expect(overTotal([{ size: 20 * mb }, { size: 20 * mb }], 35 * mb)).toBe(40 * mb)
    expect(overTotal([{ size: null }], 1)).toBeNull()
  })
})
