/// <reference types="node" />
// The order of the stylesheets (layers.ts): every stylesheet has a place, specificity is read the
// way browsers read it, and the layers keep the cascade of one stylesheet whatever the load order.
import { existsSync, readdirSync } from 'node:fs'
import postcss from 'postcss'
import { describe, expect, it } from 'vitest'
import { CSS_ORDER, cssLayerOrder, cssRank, layerSheet, specificity } from './layers'

const src = new URL('../', import.meta.url)
const sheets = (readdirSync(src, { recursive: true }) as string[]).filter((f) => f.endsWith('.css')).map((f) => f.split('\\').join('/'))
const makeAtRule = (props: { name: string; params: string }) => new postcss.AtRule(props)
const layered = (css: string, rank: number) => {
  const root = postcss.parse(css)
  const names = layerSheet(root, rank, makeAtRule)
  return { css: root.toString().replace(/\s+/g, ' ').replace(/\s*([{}])\s*/g, ' $1 ').replace(/\s+/g, ' ').trim(), names: [...names] }
}

describe('the order of the stylesheets', () => {
  it('has every stylesheet once, and only ones that exist', () => {
    expect(sheets.filter((f) => cssRank(f) === undefined)).toEqual([])
    expect(CSS_ORDER.filter((f, i) => CSS_ORDER.indexOf(f) !== i)).toEqual([])
    expect(CSS_ORDER.filter((f) => !existsSync(new URL(f, src)))).toEqual([])
  })

  it('puts the start-up frame first, the features before the shared styles, and the themes after them', () => {
    expect(cssRank('index.html')).toBe(0)
    expect(cssRank('features/calendar/calendar.css')!).toBeLessThan(cssRank('styles/components.css')!)
    expect(cssRank('styles/phone.css')!).toBeLessThan(cssRank('themes/office/office.css')!)
  })
})

describe('specificity', () => {
  it.each([
    ['.a', [0, 1, 0]],
    ['.app-frame.tk-app', [0, 2, 0]],
    ['#x .a > b', [1, 1, 1]],
    ['.a:hover::before', [0, 2, 1]],
    ['.a:not(.b, #c)', [1, 1, 0]],
    [':where(.a, #b) .c', [0, 1, 0]],
    [':is(.a, b) i', [0, 1, 1]],
    ["[data-theme='desk'] .a:nth-child(2n + 1)", [0, 3, 0]],
    ['li:nth-child(2 of .done)', [0, 2, 1]],
    ['input::placeholder', [0, 0, 2]],
    ['.a:has(> .b:focus-visible)', [0, 3, 0]],
  ])('%s', (sel, want) => {
    expect(specificity(sel)).toEqual(want)
  })
})

describe('layerSheet', () => {
  it('puts each rule in the layer of its specificity and file, in the order of the file', () => {
    const out = layered('.a { color: red } .b .c { color: blue } .d { margin: 0 }', 3)
    expect(out.names).toEqual(['n0-1-0-f3', 'n0-2-0-f3'])
    expect(out.css).toBe('@layer n0-1-0-f3 { .a { color: red } .d { margin: 0 } } @layer n0-2-0-f3 { .b .c { color: blue } }')
  })

  it('splits a selector list by specificity and moves !important declarations to their own layer', () => {
    const out = layered('.a, .b:hover { color: red; margin: 0 !important }', 5)
    expect(out.names).toEqual(['n0-1-0-f5', 'i0-1-0-f5', 'n0-2-0-f5', 'i0-2-0-f5'])
    expect(out.css).toContain('@layer n0-1-0-f5 { .a { color: red } }')
    expect(out.css).toContain('@layer i0-2-0-f5 { .b:hover { margin: 0 !important } }')
  })

  it('keeps @media and @container around their rules and leaves @keyframes alone', () => {
    const out = layered('@keyframes spin { to { rotate: 1turn } } @media (max-width: 600px) { .a { color: red } .b { color: blue } } @container x (min-width: 1px) { .c .d { gap: 0 } }', 2)
    expect(out.css).toBe('@keyframes spin { to { rotate: 1turn } } @layer n0-1-0-f2 { @media (max-width: 600px) { .a { color: red } .b { color: blue } } } @layer n0-2-0-f2 { @container x (min-width: 1px) { .c .d { gap: 0 } } }')
  })
})

describe('cssLayerOrder', () => {
  it('orders by specificity, then by file; the !important layers the other way round', () => {
    expect(cssLayerOrder(['n0-2-0-f1', 'n0-1-0-f9', 'n0-1-0-f2', 'n1-0-0-f0', 'i0-1-0-f2', 'i0-2-0-f1', 'i0-1-0-f9'])).toBe(
      '@layer n0-1-0-f2, n0-1-0-f9, n0-2-0-f1, n1-0-0-f0, i0-2-0-f1, i0-1-0-f9, i0-1-0-f2;',
    )
  })

  it('makes a later-loaded feature rule lose a tie to a shared rule and win on weight, as in one stylesheet', () => {
    // calendar.css comes before components.css in the order: a tie goes to the shared rule, more
    // weight to the feature rule, whichever file the page loads first.
    const feature = layered('.cal-more { padding: 0 } .app-frame.tk-app { display: flex }', cssRank('features/calendar/calendar.css')!)
    const shared = layered('.icon-btn { padding: 8px } .app-frame { display: block }', cssRank('styles/components.css')!)
    const order = cssLayerOrder([...feature.names, ...shared.names]).replace(/^@layer |;$/g, '').split(', ')
    const at = (name: string) => order.indexOf(name)
    expect(at(feature.names[0])).toBeLessThan(at(shared.names[0]))
    expect(at(feature.names[1])).toBeGreaterThan(at(shared.names[0]))
  })
})
