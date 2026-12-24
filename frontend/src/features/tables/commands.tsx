// Table commands as data (the useNoteCommands pattern): Office's ribbon draws these in Notes → Tables
// and on one table, in place of the Notes verbs (Pin, Archive, Labels), which act on note
// cards. New table and Import CSV open their dialogs here, as the set's menus, so they work on a
// table's page too, where the Notes grid is not mounted.

import { CheckSquare, FileUp, Table2, Undo2 } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { useOnline } from '../../hooks/useOnline'
import { shortcutHandler, type NoteShortcut } from '../../lib/shortcuts'
import { commandSet, type AppCommand, type AppCommands } from '../layout/appCommands'
import { ImportDialog, NewTableDialog } from './dialogs'
import { t } from '../../i18n'

/** `grid`: the Tables view of Notes (its Select and Undo keys act on the cards); else one table. */
export function useTableCommands({ grid }: { grid: boolean }): AppCommands {
  const online = useOnline()
  const [dialog, setDialog] = useState<'new' | 'import' | null>(null)
  const viaKey = (action: NoteShortcut) => () => void shortcutHandler('notes', action)?.()
  const cmd = (id: string, label: string, icon: ReactNode, group: string, run: () => void, shortcut?: string): AppCommand => ({
    id, label, icon, group, shortcut, enabled: true, run,
  })
  const commands: AppCommand[] = [
    { ...cmd('create', t('tables.commands.newTable'), <Table2 />, 'new', () => setDialog('new')), enabled: online },
    { ...cmd('import-csv', t('tables.commands.importCsv'), <FileUp />, 'new', () => setDialog('import')), enabled: online },
    ...(grid ? [
      cmd('select', t('common.select'), <CheckSquare />, 'tools', viaKey('notes.select'), 'x'),
      cmd('undo', t('common.undo'), <Undo2 />, 'tools', viaKey('notes.undo'), 'z'),
    ] : []),
  ]
  const menus = dialog === 'new' ? <NewTableDialog onClose={() => setDialog(null)} />
    : dialog === 'import' ? <ImportDialog onClose={() => setDialog(null)} /> : null
  return commandSet(commands, menus)
}
