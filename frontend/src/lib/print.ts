// Printing from the reader. One message: the page is marked `printing-one` and that message's
// card `print-this` (styles/conversation.css hides the other cards in print), until the print
// dialog closes. The whole conversation: printed once the message bodies are loaded.

/** Print only `card` (a message's article). */
export function printOne(card: Element | null): void {
  const root = document.documentElement
  if (!card) {
    window.print()
    return
  }
  root.classList.add('printing-one')
  card.classList.add('print-this')
  const done = () => {
    root.classList.remove('printing-one')
    card.classList.remove('print-this')
    window.removeEventListener('afterprint', done)
  }
  window.addEventListener('afterprint', done)
  window.print()
}

/** Print once the message bodies under `root` have loaded (expanded cards load theirs: no
 *  placeholder left, every frame complete), or after `maxMs`. */
export function printWhenLoaded(root: ParentNode, maxMs = 3000): void {
  const start = Date.now()
  const ready = () => !root.querySelector('article.msg .msg-body .skeleton')
    && [...root.querySelectorAll<HTMLIFrameElement>('article.msg iframe')].every((f) => f.contentDocument?.readyState === 'complete')
  const tick = () => {
    if (ready() || Date.now() - start > maxMs) window.print()
    else setTimeout(tick, 100)
  }
  setTimeout(tick, 100)
}
