// Whether a command palette item matches what is typed: each typed part anywhere in the item's
// name, hint and section, or at the start of a word in its extra search words (a settings
// section's settings). Inside a word those matched too much: "arch" found every section about web
// search.

const startsAWord = (text: string, part: string) =>
  new RegExp(`(^|[^\\p{L}\\p{N}])${part.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}`, 'u').test(text)

/** `wordStarts`: the name and hint match only from word starts too (the settings entries, whose
 *  names hold "search" and "page readers"). */
export function paletteMatch(label: string, context: string, parts: string[], words = '', wordStarts = false): boolean {
  const hay = `${label} ${context}`.toLowerCase()
  const extra = words.toLowerCase()
  return parts.every((p) => (wordStarts ? startsAWord(hay, p) : hay.includes(p)) || startsAWord(extra, p))
}
