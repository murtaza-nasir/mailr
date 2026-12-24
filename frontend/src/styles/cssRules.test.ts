/// <reference types="node" />
// Rules every stylesheet of the web app keeps: focus is visible, danger buttons come in two forms,
// heights follow the visible viewport, and the top search box shows where the focus is.
import { readdirSync, readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

const src = new URL('../', import.meta.url)
const sheets = Object.fromEntries(
  (readdirSync(src, { recursive: true }) as string[]).filter((f) => f.endsWith('.css')).map((f) => [f, readFileSync(new URL(f, src), 'utf8')]))
const read = (rel: string) => readFileSync(new URL(rel, import.meta.url), 'utf8')
const where = (re: RegExp) =>
  Object.entries(sheets).flatMap(([p, css]) =>
    css.split('\n').flatMap((line, i) => (re.test(line) ? [`${p}:${i + 1}: ${line.trim()}`] : [])))

describe('stylesheets', () => {
  it('are all read', () => expect(Object.keys(sheets).length).toBeGreaterThan(20))
  it('never use the focus colour as a whole box-shadow (it draws nothing)', () => {
    // --focus-ring is a colour, so `box-shadow: var(--focus-ring)` is invalid and computes to none.
    expect(where(/box-shadow:\s*var\(--focus-ring\)\s*[;}]/)).toEqual([])
  })

  it('size dialogs and sheets to the visible viewport, not 100vh', () => {
    // On phones 100vh is the tallest viewport, so a footer could sit under the browser's toolbar.
    expect(where(/(?<!d)100vh/)).toEqual([])
  })

  it('draw text danger buttons as red text, not filled', () => {
    const css = read('./components.css')
    expect(css).toMatch(/\.btn\.text\.danger\s*\{[^}]*background:\s*(none|transparent)[^}]*color:\s*var\(--danger\)/)
  })

  it('give extra-small buttons their own size', () => {
    expect(read('./components.css')).toMatch(/\.btn\.xs\s*\{[^}]*height:\s*\d+px/)
  })

  it('show a focus ring on the top search box in every theme', () => {
    // One rule in layout.css draws it; no theme may turn the box's outline off.
    expect(read('./layout.css')).toMatch(/\.search-box:focus-within[^{]*\{[^}]*outline:[^;}]*var\(--focus-ring\)/)
    expect(where(/search-box[^{,]*\{[^}]*outline:\s*(none|0)/)).toEqual([])
  })
})

describe('the page', () => {
  it('resizes its content above the on-screen keyboard', () => {
    expect(read('../../index.html')).toMatch(/name="viewport"[^>]*interactive-widget=resizes-content/)
  })
})
