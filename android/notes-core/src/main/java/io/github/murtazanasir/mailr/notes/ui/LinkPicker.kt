package io.github.murtazanasir.mailr.notes.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import io.github.murtazanasir.mailr.look.OutlinedTextField
import io.github.murtazanasir.mailr.look.TextButton
import io.github.murtazanasir.mailr.notes.R
import io.github.murtazanasir.mailr.util.catching

/**
 * The link picker of a note, as the web's: one search over mail, events and tasks, grouped by
 * kind. A tap links the note to that conversation, event or task. It opens under the note's links,
 * in the page, with Cancel to close it.
 */
@Composable
internal fun LinkPicker(vm: NotesViewModel, noteId: String, onDismiss: () -> Unit) {
    val q by vm.linkQuery.collectAsState()
    val hits by vm.linkHits.collectAsState()
    androidx.compose.runtime.DisposableEffect(Unit) { onDispose { vm.searchLinks("") } }
    Column(Modifier.testTag("link-picker")) {
        OutlinedTextField(q, vm::searchLinks, Modifier.fillMaxWidth().testTag("link-search"), singleLine = true,
            placeholder = { Text(stringResource(R.string.notes_link_search)) })
        Column(Modifier.heightIn(max = 360.dp).verticalScroll(rememberScrollState())) {
            val list = hits
            if (list != null && list.isEmpty()) Text(stringResource(R.string.notes_link_none), Modifier.padding(vertical = 12.dp),
                style = MaterialTheme.typography.bodySmall)
            list.orEmpty().groupBy { it.kind }.forEach { (kind, group) ->
                Text(stringResource(when (kind) {
                    "conversation" -> R.string.notes_link_group_mail
                    "event" -> R.string.notes_link_group_events
                    else -> R.string.notes_link_group_tasks
                }), style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.primary,
                    modifier = Modifier.padding(top = 12.dp, bottom = 4.dp))
                group.forEach { t ->
                    Column(Modifier.fillMaxWidth().heightIn(min = 48.dp).testTag("link-hit").clickable {
                        onDismiss()
                        vm.act { vm.repo.link(noteId, t); null }
                    }.padding(vertical = 6.dp)) {
                        Text(t.title.ifBlank { stringResource(R.string.notes_untitled) }, maxLines = 1, overflow = TextOverflow.Ellipsis)
                        t.detail?.let(::whenLabel)?.let { d -> Text(d, style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant) }
                    }
                }
            }
        }
        TextButton(onClick = onDismiss, modifier = Modifier.align(androidx.compose.ui.Alignment.End)) { Text(stringResource(R.string.notes_cancel)) }
    }
}

/** A hit's date or time on this phone ("Tue 6 Oct, 10:00"), or a day as given. */
private fun whenLabel(raw: String): String = catching {
    java.time.OffsetDateTime.parse(raw).atZoneSameInstant(java.time.ZoneId.systemDefault())
        .format(io.github.murtazanasir.mailr.i18n.LocaleFormats.date("EEEdMMMjmm", "EEE d MMM, HH:mm"))
}.getOrDefault(raw.take(10))
