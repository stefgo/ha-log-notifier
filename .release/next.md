<!--
The hand-written part of the next release: what is new, why it matters, and
what an upgrade needs. It is placed above the list of commits in the GitHub
release and in CHANGELOG.md.

Write below this comment. Use "###" for headings -- "##" is the level of the
version itself. A release with nothing written here is refused. A beta from
dev keeps the text; the stable release from main empties this file again.

Nothing inside an HTML comment is published.
-->

### Messages are no longer lost

- **Half an emoji no longer blocks saving.** A message with a character cut in half — a
  script that shortens its text can produce one — used to keep *all* channels from being
  saved, so everything since then was gone after a restart. The broken half is now shown
  as `�`.
- **Changing a channel keeps its messages.** Editing the options or renaming a device
  used to drop all messages and read positions of the last seconds, on every channel,
  and to assign message numbers twice.
- **Messages sent in several pieces arrive complete.** Over HTTP only the first piece was
  read: plain text was cut off without an error, JSON was refused with `400`.
- **Busy channels are saved as well.** Saving waited for ten seconds without a new
  message, so with a steady stream it never happened, and a crash or power cut cost
  everything since the last pause. Messages are now written after a minute at the latest.

### Old messages are removed reliably

Messages past the age limit of their channel are now removed at every start as well as
every six hours, and the counters and cards follow at once. Until now a single message
dated in the future kept everything after it from being removed, and a counter could go on
showing messages that no longer existed.

A `timestamp` in milliseconds, such as `Date.now()` in JavaScript, is now understood —
also in messages that are already stored. So far it was read as seconds and gave a date
thousands of years ahead. A `timestamp` that is not a usable number is refused with `400`.

**Before you upgrade:** the first start removes everything that is older than the limit of
its channel, unread messages included. The default is 30 days; raise the limit in the
channel's settings first if you want to keep more. A device without a working clock that
sends a `timestamp` from 1970 loses its messages the same way — leave the field out and
the time of arrival counts.

### Push notifications

- **A broken notify service no longer silences the others.** After a replaced phone or a
  typo in a service name, every device listed after it got nothing.
- **Quiet hours with the same start and end are off.** Setting both to 00:00 used to mean
  quiet around the clock, so messages without an exempted level were never pushed.
- **A message that is only a code block is no longer pushed empty.**

**The blueprint has to be imported again** to get these fixes — an update through HACS does not
include it. Open **Settings → Automations & scenes → Blueprints** and choose
**Re-import blueprint** in the menu of "Log Notifier — Push notification". Existing
automations keep their settings.

### Diagnostics without message text

The diagnostics file contained the last message of every channel in full. Now it only says
how that message was built. If you have attached such a file from an earlier version to a
public issue, check it for passwords and addresses.

### Permissions

- **Emptying a channel takes an administrator**, also through the `lognotifier.clear`
  action. So far only the card checked that. Automations keep working, but a dashboard
  button that runs a script with this action now refuses users without administrator
  rights.
- **Marking as read no longer reaches into the future.** A number that is too high in
  `lognotifier.mark_read` kept the counter at 0 for good, across restarts. It now stops at
  the newest message, and a read position that is already wrong is corrected at the start.

### If you copied the automation from the README

The example that pushes as soon as an `ERROR` is unread never fired, and the README named
entities that new installations do not have. Both are corrected; take the example again
from the section "Entities across all channels". The push blueprint is not affected.
