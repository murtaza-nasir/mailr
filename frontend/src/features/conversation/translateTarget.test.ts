import { describe, expect, it } from 'vitest'
import { translationTarget } from './Translate'

describe('translationTarget', () => {
  it('translates into the app language, named in English for the model and in the app language for the button', () => {
    expect(translationTarget('de', 'de-DE')).toEqual({ to: 'German', name: 'Deutsch' })
    expect(translationTarget('pt-BR', 'pt-BR').to).toBe('Brazilian Portuguese')
    expect(translationTarget('en', 'en-US')).toEqual({ to: 'English', name: 'English' })
  })
})
