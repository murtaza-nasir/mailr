// The order of the web app's stylesheets, kept in cascade layers so that it no longer depends on
// when a stylesheet loads: a feature's styles can load with the feature's code and still win and
// lose exactly where they did when one stylesheet held them all.
//
// Two rules on one element decide by importance, then by specificity, then by order. Load a
// stylesheet later and only the last step changes, but it changes for every tie: a feature's
// `.cal-more` that lost to the shared `.icon-btn` would win once it loaded after it. A plain layer
// per file fixes the order but puts it above specificity, which breaks the other way round: the
// shared `.app-frame` would win over the Tasks app's `.app-frame.tk-app`.
//
// So vite.config.ts (cssLayers) puts every rule in a layer named for its specificity and its file:
// `n0-2-0-f12` holds file 12's rules with specificity (0,2,0). The order of the layers (written at
// the top of index.html, before any stylesheet arrives) is by specificity first and by the file's
// place in CSS_ORDER second, which is the cascade the app was built and tested with. Within a layer
// the rules keep the order of their file. A selector list whose selectors differ in specificity is
// split into one rule per specificity. With !important the order of layers is reversed, so those
// declarations go to their own layers (`i…`), listed in the reverse order. A stylesheet missing
// from CSS_ORDER stops the build.
//
// Outside the layers, and so above all of them as before: the colour sheet (lib/colour/boot.ts),
// which sets the colour variables on :root with more weight than any app rule; the editor's base
// styles, which Tiptap adds to the page (no app rule sets the same properties on its elements);
// style attributes; @keyframes and @font-face.
import type { AtRule as AtRuleNode, ChildNode, Container, Root, Rule } from 'postcss'

/** The stylesheets (paths under src/) in the order they had in the page when the features'
 *  styles came first in the one stylesheet. The start-up frame in index.html comes before them. */
export const CSS_ORDER: readonly string[] = [
  'features/auth/login.css', 'features/speakr/speakr.css', 'features/reminders/whenSheet.css',
  'features/tasks/tasks.css', 'features/tasks/whenPicker.css', 'features/ask/ask.css',
  'features/reminders/reminders.css', 'features/waiting/waiting.css',
  'features/rail/assistant/assistant.css', 'features/rail/assistant/markdown.css',
  'features/rail/assistant/citations.css', 'features/rail/assistant/skillPicker.css',
  'features/rail/assistant/assistantCards.css', 'features/onboarding/onboarding.css',
  'features/onboarding/setupCard.css', 'features/notes/notes.css', 'features/notes/links.css',
  'features/rail/panels.css', 'components/ScrollTabs.css', 'features/calendar/fields.css',
  'features/calendar/calendar.css', 'features/calendar/calendarHint.css',
  'features/calendar/household.css', 'features/conversation/calendar-bits.css',
  'features/imports/imports.css', 'features/live/live.css', 'features/mail/screener.css',
  'features/people/people.css', 'features/speakr/speaker-people.css',
  // The shared styles, in main.tsx's order.
  'styles/tokens.css', 'styles/base.css', 'styles/components.css', 'styles/layout.css',
  'styles/list.css', 'styles/conversation.css', 'styles/compose.css', 'styles/settings.css',
  'styles/rail.css', 'styles/apps.css', 'themes/shared/palette.css', 'styles/phone.css',
  // The UI themes, then the styles that always loaded with their page.
  'themes/office/office.css', 'themes/focus/focus.css', 'themes/desk/desk.css', 'themes/cards/cards.css',
  'features/calendar/today.css', 'features/compose/inlineImages.css', 'features/activity/activity.css',
  'styles/assistant-settings.css', 'themes/picker.css', 'features/recordings/recordings.css',
  'features/tables/tables.css',
]

/** The place of a stylesheet in the order: 0 is index.html's start-up frame, then CSS_ORDER from 1.
 *  Undefined for a stylesheet that is not listed. */
export function cssRank(file: string): number | undefined {
  if (file === 'index.html') return 0
  const i = CSS_ORDER.indexOf(file)
  return i < 0 ? undefined : i + 1
}

type Spec = readonly [number, number, number]

function splitTop(s: string, seps: string): string[] {
  const out: string[] = []
  let depth = 0
  let cur = ''
  for (const ch of s) {
    if (ch === '(' || ch === '[') depth++
    if (ch === ')' || ch === ']') depth--
    if (depth === 0 && seps.includes(ch)) {
      out.push(cur)
      cur = ''
      continue
    }
    cur += ch
  }
  out.push(cur)
  return out.map((p) => p.trim()).filter(Boolean)
}

const cmpSpec = (x: Spec, y: Spec) => x[0] - y[0] || x[1] - y[1] || x[2] - y[2]
const maxSpec = (list: string): Spec => splitTop(list, ',').map(specificity).sort((x, y) => cmpSpec(y, x))[0] ?? [0, 0, 0]
const PSEUDO_ELEMENTS = new Set(['before', 'after', 'first-line', 'first-letter', 'placeholder', 'selection', 'marker', 'backdrop'])

/** The specificity of one selector, as (ids, classes/attributes/pseudo-classes, types/pseudo-elements). */
export function specificity(selector: string): Spec {
  let a = 0
  let b = 0
  let c = 0
  const s = selector
  let i = 0
  const word = () => {
    let w = ''
    while (i < s.length && /[\w-]/.test(s[i])) w += s[i++]
    return w
  }
  const group = (open: string, close: string) => {
    let depth = 0
    const start = i
    while (i < s.length) {
      if (s[i] === open) depth++
      if (s[i] === close && --depth === 0) {
        i++
        break
      }
      i++
    }
    return s.slice(start + 1, i - 1)
  }
  while (i < s.length) {
    const ch = s[i]
    if (ch === '\\') i += 2
    else if (ch === '#') {
      i++
      word()
      a++
    } else if (ch === '.') {
      i++
      word()
      b++
    } else if (ch === '[') {
      group('[', ']')
      b++
    } else if (ch === ':') {
      const element = s[i + 1] === ':'
      i += element ? 2 : 1
      const name = word().toLowerCase()
      const arg = s[i] === '(' ? group('(', ')') : null
      let add: Spec = [0, 1, 0]
      if (element || PSEUDO_ELEMENTS.has(name)) add = [0, 0, 1]
      else if (name === 'where') add = [0, 0, 0]
      else if ((name === 'is' || name === 'not' || name === 'has' || name === 'matches') && arg !== null) add = maxSpec(arg)
      else if ((name === 'nth-child' || name === 'nth-last-child') && arg !== null && /\sof\s/.test(arg)) {
        const of = maxSpec(arg.slice(arg.search(/\sof\s/) + 4))
        add = [of[0], of[1] + 1, of[2]]
      }
      a += add[0]
      b += add[1]
      c += add[2]
    } else if (/[a-zA-Z]/.test(ch)) {
      word()
      c++
    } else i++
  }
  return [a, b, c]
}

const layerName = (important: boolean, [a, b, c]: Spec, rank: number) => `${important ? 'i' : 'n'}${a}-${b}-${c}-f${rank}`

const CONTAINERS = new Set(['media', 'supports', 'container'])

/** Puts every rule of one stylesheet in the layer of its specificity and the stylesheet's rank
 *  (see the top of this file), and returns the layers it used. @keyframes, @font-face and the like
 *  stay where they are. */
export function layerSheet(root: Root, rank: number, makeAtRule: (props: { name: string; params: string }) => AtRuleNode): Set<string> {
  const blocks = new Map<string, AtRuleNode>()
  const moved: Rule[] = []
  root.walkRules((rule) => {
    const chain: AtRuleNode[] = []
    for (let p = rule.parent as Container | undefined; p && p.type !== 'root'; p = p.parent as Container | undefined) {
      if (p.type !== 'atrule') throw rule.error('nested style rules are not supported by the cascade layers (src/styles/layers.ts)')
      const at = p as AtRuleNode
      if (/keyframes$/i.test(at.name)) return
      if (!CONTAINERS.has(at.name.toLowerCase())) throw rule.error(`@${at.name} around a rule is not supported by the cascade layers (src/styles/layers.ts)`)
      chain.unshift(at)
    }
    moved.push(rule)
    const groups = new Map<string, { spec: Spec; selectors: string[] }>()
    for (const sel of rule.selectors) {
      const spec = specificity(sel)
      const key = spec.join()
      if (!groups.has(key)) groups.set(key, { spec, selectors: [] })
      groups.get(key)!.selectors.push(sel)
    }
    const decls = rule.nodes.filter((n) => n.type === 'decl')
    for (const { spec, selectors } of groups.values()) {
      for (const important of [false, true]) {
        const mine = decls.filter((d) => Boolean(d.important) === important)
        if (!mine.length) continue
        const name = layerName(important, spec, rank)
        let block = blocks.get(name)
        if (!block) {
          block = makeAtRule({ name: 'layer', params: name })
          blocks.set(name, block)
        }
        // The same @media/@supports/@container around the rule, reusing the block's last one when
        // the previous rule there had the same: rules keep the order of the file.
        let into: Container = block
        for (const at of chain) {
          const last = into.last
          if (last && last.type === 'atrule' && last.name === at.name && last.params === at.params) into = last
          else {
            const fresh = makeAtRule({ name: at.name, params: at.params })
            into.append(fresh)
            into = fresh
          }
        }
        const copy = rule.clone({ selectors })
        copy.removeAll()
        copy.append(mine.map((d) => d.clone()))
        into.append(copy)
      }
    }
  })
  for (const rule of moved) {
    let p = rule.parent as Container | undefined
    rule.remove()
    while (p && p.type === 'atrule' && !(p.nodes ?? []).some((n: ChildNode) => n.type !== 'comment')) {
      const up = p.parent as Container | undefined
      p.remove()
      p = up
    }
  }
  root.append([...blocks.values()])
  return new Set(blocks.keys())
}

const parseName = (name: string) => {
  const m = /^([ni])(\d+)-(\d+)-(\d+)-f(\d+)$/.exec(name)
  if (!m) throw new Error(`not a cascade layer of the app: ${name}`) // i18n-ignore (a build error)
  return { important: m[1] === 'i', key: [+m[2], +m[3], +m[4], +m[5]] }
}

/** The statement that fixes the order of the given layers, for the top of index.html: by
 *  specificity, then by stylesheet; the !important layers in the reverse order. */
export function cssLayerOrder(names: Iterable<string>): string {
  const all = [...new Set(names)].map((n) => ({ n, ...parseName(n) }))
  const up = (x: { key: number[] }, y: { key: number[] }) => x.key[0] - y.key[0] || x.key[1] - y.key[1] || x.key[2] - y.key[2] || x.key[3] - y.key[3]
  const normal = all.filter((l) => !l.important).sort(up)
  const important = all.filter((l) => l.important).sort((x, y) => up(y, x))
  return `@layer ${[...normal, ...important].map((l) => l.n).join(', ')};`
}
