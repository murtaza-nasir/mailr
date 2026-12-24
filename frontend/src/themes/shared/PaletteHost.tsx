// The command palette's key and host, in every shell (CommandPalette.tsx holds the palette itself).
//
// The palette's code (with its item providers: notes, tables, settings, quick create) is its own
// chunk, fetched while the browser is idle right after the first page, so the first page does not
// wait for it. An early Ctrl+K before it has arrived opens the palette as soon as it does, and
// the keys typed meanwhile fill its input: fast typing right after Ctrl+K, as people and the
// browser tests do, loses nothing (the loss that made the 14 Oct split go back).

import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import type { MailAccount } from '../../api/types'
import { CreateLabelDialogWithParent } from '../../features/layout/Sidebar'
type Dialog = typeof import('./CommandPalette').PaletteDialog
import { usePalette } from './paletteStore'

let loaded: Dialog | null = null
let loading: Promise<Dialog> | null = null
function loadPalette(): Promise<Dialog> {
  loading ??= import('./CommandPalette').then((m) => (loaded = m.PaletteDialog))
  return loading
}

/** Open state of the palette, so any button can open it (paletteStore.ts). */
export { usePalette }

/**
 * Ctrl/⌘K: jump to any view or label, run a mail command on the selection or the open
 * conversation, open the side apps, switch colour or layout, or search. Keyboard only if you like:
 * type to filter, ↑/↓ to move, Enter to run, Esc to close.
 */
export function CommandPalette() {
  const open = usePalette((s) => s.open)
  const setOpen = usePalette((s) => s.setOpen)

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (!(e.ctrlKey || e.metaKey) || e.key.toLowerCase() !== 'k' || e.altKey || e.shiftKey) return
      // The editor keeps Ctrl+K for links.
      if ((e.target as HTMLElement | null)?.closest?.('.ProseMirror')) return
      e.preventDefault()
      setOpen(!usePalette.getState().open)
    }
    document.addEventListener('keydown', onKey, true)
    return () => document.removeEventListener('keydown', onKey, true)
  }, [setOpen])

  const [PaletteDialog, setDialog] = useState<Dialog | null>(() => loaded)
  useEffect(() => {
    if (PaletteDialog) return
    let live = true
    const get = () => void loadPalette().then((d) => live && setDialog(() => d))
    if (open) get()
    else if ('requestIdleCallback' in window) {
      const id = window.requestIdleCallback(get, { timeout: 2000 })
      return () => { live = false; window.cancelIdleCallback(id) }
    } else {
      const id = setTimeout(get, 300)
      return () => { live = false; clearTimeout(id) }
    }
    return () => { live = false }
  }, [open, PaletteDialog])

  // Opened before the code arrived: what is typed meanwhile goes into the palette's input.
  useEffect(() => {
    if (!open || PaletteDialog) return
    const onKey = (e: KeyboardEvent) => {
      if (e.ctrlKey || e.metaKey || e.altKey) return
      if (e.key === 'Escape') setOpen(false)
      else if (e.key === 'Backspace') usePalette.setState((s) => ({ initial: s.initial.slice(0, -1) }))
      else if (e.key.length === 1) usePalette.setState((s) => ({ initial: s.initial + e.key }))
      else return
      e.preventDefault()
      e.stopPropagation()
    }
    document.addEventListener('keydown', onKey, true)
    return () => document.removeEventListener('keydown', onKey, true)
  }, [open, PaletteDialog, setOpen])

  // New folder in an account (Focus has no navigation pane): the dialog outlives the palette.
  const [newFolderIn, setNewFolderIn] = useState<MailAccount | undefined>()
  return (
    <>
      {open && PaletteDialog && createPortal(<PaletteDialog onClose={() => setOpen(false)} setNewFolderIn={setNewFolderIn} />, document.body)}
      <CreateLabelDialogWithParent parent={newFolderIn ? '' : null} account={newFolderIn} onClose={() => setNewFolderIn(undefined)} />
    </>
  )
}
