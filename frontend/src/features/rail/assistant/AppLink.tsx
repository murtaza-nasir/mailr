// A link to an item in the app, from a card in Ambrose's chat or the "Waiting for you" bell: a real
// <a href>, so a middle or Ctrl click opens it in a new tab; a plain click opens it in place (on a
// phone, Ambrose steps aside: ambroseNav.ts). `onActivate` opens the item another way on a plain
// click (a draft in a compose window); `onOpen` runs after a plain click (the bell closes).

import type { MouseEvent, ReactNode } from 'react'
import { useAmbroseNav } from './ambroseNav'

/** Whether a click is a plain one: the left button, no modifier key. */
export function plainClick(e: Pick<MouseEvent, 'button' | 'metaKey' | 'ctrlKey' | 'shiftKey' | 'altKey'>): boolean {
  return e.button === 0 && !e.metaKey && !e.ctrlKey && !e.shiftKey && !e.altKey
}

export function AppLink({ to, className, onActivate, onOpen, children, testId }: {
  to: string
  className?: string
  onActivate?: () => void
  onOpen?: () => void
  children: ReactNode
  testId?: string
}) {
  const go = useAmbroseNav()
  const click = (e: MouseEvent<HTMLAnchorElement>) => {
    if (!plainClick(e)) return
    e.preventDefault()
    if (onActivate) onActivate()
    else go(to)
    onOpen?.()
  }
  return <a className={className} href={to} onClick={click} dir="auto" data-testid={testId}>{children}</a>
}
