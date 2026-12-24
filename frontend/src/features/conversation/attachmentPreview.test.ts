import { describe, expect, it } from 'vitest'
import { attachmentPreviewSrc } from './attachmentPreview'

describe('attachmentPreviewSrc', () => {
  it('asks for the small copy of an image', () => {
    expect(attachmentPreviewSrc('/api/v1/messages/1/attachments/2', { type: 'image/jpeg', size: 5_000_000 })).toBe('/api/v1/messages/1/attachments/2?thumb=1')
  })
  it('gives no preview for other files', () => {
    expect(attachmentPreviewSrc('/x', { type: 'application/pdf', size: 10 })).toBeNull()
  })
})
