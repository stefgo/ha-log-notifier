# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the
project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

An entry is put together by the release workflow: the text written by hand in
`.release/next.md`, followed by the list of commits. Installation instructions
are added to the release page and do not belong in an entry. The entries up to
1.4.2 were written by hand as a whole.

## [1.5.1](https://github.com/stefgo/ha-log-notifier/compare/v1.5.0...v1.5.1) (2026-12-26)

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

### Bug Fixes

* Keep half an emoji from blocking every save ([7aa42b1](https://github.com/stefgo/ha-log-notifier/commit/7aa42b1c3022df0292871ab1c43b3509beb4017d))
* Keep message text out of the diagnostics ([156d5e6](https://github.com/stefgo/ha-log-notifier/commit/156d5e600aa929300a50e0bc0efeb6b73000ef17))
* Keep the read position within the messages there are ([8e35d2c](https://github.com/stefgo/ha-log-notifier/commit/8e35d2c773e1d3151c0d501e4456e0fcd5f75380))
* Keep unsaved messages when the channels change ([cd6c968](https://github.com/stefgo/ha-log-notifier/commit/cd6c968e474b7398264d00186ef9dc1821f6404d))
* Let only administrators empty a channel ([9803c81](https://github.com/stefgo/ha-log-notifier/commit/9803c811e22261e417c4b37a466fa1b433e88d06))
* Push the text of a message that is only a code block ([7fe9339](https://github.com/stefgo/ha-log-notifier/commit/7fe93395fa6a31d76223e833763387119d709da9))
* Push to every device even when one service is broken ([8684ccb](https://github.com/stefgo/ha-log-notifier/commit/8684ccbea6b077eea0eeee2993eaca3ffdcdcb17))
* Read ingest bodies that arrive in several pieces ([d2cf461](https://github.com/stefgo/ha-log-notifier/commit/d2cf461ce8418b926a9ece4abf0e851caa376db4))
* Remove aged messages reliably and report it ([3bb2c3e](https://github.com/stefgo/ha-log-notifier/commit/3bb2c3e7bb6d4c94539747dbacad44b24d32cadb))
* Save within a minute even when messages keep coming ([7707fbf](https://github.com/stefgo/ha-log-notifier/commit/7707fbf87b26a1a3c784f7e8fc3cefb8e1763b02))
* Treat quiet hours with equal start and end as off ([eb811fb](https://github.com/stefgo/ha-log-notifier/commit/eb811fbf3711a71b89d865084a3065e1bd064a52))
* Understand message timestamps in milliseconds ([d1a3094](https://github.com/stefgo/ha-log-notifier/commit/d1a30940fa3eea861af164d2b81c35cecf7ec8e1))

## [1.5.0](https://github.com/stefgo/ha-log-notifier/compare/v1.4.2...v1.5.0) (2026-10-10)

### Channel order on the card

The card can now show its channels in an order of your choosing. In the visual editor the
selected channels are dragged into place, and the new `sort` option orders the list on its
own: by name, with the most unread messages first, or with the most recent message first.
That also works for a card showing all channels, which so far always listed them in the
order they were created in.

Arranging channels by hand no longer means listing every one of them: with the new
`show_unlisted` option the card puts the channels you name first and shows all others
below. A channel created later then appears on its own.

Nothing changes for existing cards: without the two options a list of channels still
selects, and the order stays as it was.

### Releases

Releases are now produced by the release workflow all stefgo projects share. A version can
be tried as a beta before it is released, and every release is described here by hand, above
the list of commits.

### Features

* **card:** Make the order of the channels selectable ([85327cb](https://github.com/stefgo/ha-log-notifier/commit/85327cbbdadbc6ee0d5f302c68b3a5bcb20430ec))
* **card:** Show the channels a manual order leaves out ([1fd9c6f](https://github.com/stefgo/ha-log-notifier/commit/1fd9c6fe6e05ad558b528b41ea6edf99e293ca31))

## [1.4.2] — 2026-10-10

### Changed

- **The selected channel is never muted in the list** — its name keeps the
  full text color even when it is read through. It is the one being read, and
  opening a channel would otherwise mute its name right away.

## [1.4.1] — 2026-10-10

### Added

- **Jump buttons in the message stream** — an arrow at the top right appears
  as soon as the stream is scrolled down and brings it back to the top; one at
  the bottom right appears while the red **New** line exists and scrolls to it.

### Changed

- **Channels with unread messages stand out in the list** — their name keeps
  the full text color while anything lies above the read position, in any
  level and so also when the badge, which counts the channel's badge levels
  only, is empty. The names of channels that are read through are muted.
- **`mark_read: visible` says when it is suspended** — a line below the level
  chips appears while a level filter is active or unread messages remain below
  the loaded page, the two cases in which nothing is marked read on its own.
- The card re-attaches its visibility observer only when the messages changed,
  no longer on every state change in Home Assistant.

### Fixed

- **`mark_read: visible` no longer gets stuck on a long message** — a message
  taller than twice the message stream could never count as seen and kept the
  whole channel unread. It now counts once it fills half of the stream.
- **`mark_read: visible` resumes after "Load older" and after the level filter
  is switched back on** — until now it took another message coming into view.
- **`mark_read: visible` no longer marks messages read that were never shown**
  — the read position moves to the newest message seen instead of the newest
  one in the channel, and after a connection drop the card loads the open
  channel again instead of silently missing what arrived in between.
- A failed "mark read" shows an error in the card instead of vanishing.

## [1.4.0] — 2026-10-09

### Added

- **Messages over MQTT** — a channel can be given an MQTT topic under
  **Configure → Edit channel** and then takes messages published there, in the
  same JSON or plain-text format as over its URL. Wildcards (`+`, `#`) collect
  several topics in one channel. It uses the connection of Home Assistant's
  MQTT integration, which stays optional: without a topic nothing changes.
  Retained messages are ignored, and who may publish is up to the broker —
  a topic has no token. The dialog suggests `lognotifier/<channel ID>` as the
  topic, and **Show URLs** lists the topics next to the URLs.

## [1.3.0] — 2026-10-07

### Added

- **Compact and detailed messages in the card** — a message can be shown as
  its head line alone. When a channel is opened, the messages already read are
  compact and the unread ones in detail. "Show detail" / "Show compact" in the
  toolbar switches all read ones, a click on a head line a single one; an
  unread message always stays in detail. A compact message without a title
  shows the first line of its text.
- **"Show URLs" in the integration's menu** — **Configure → Show URLs** lists
  the ingest URL of every channel, so it no longer takes opening each channel
  for editing. The URLs are now shown complete, with the address Home
  Assistant is reached under, instead of the path alone.
- **The card speaks German** — the card and its visual editor now show their
  texts in the language of the Home Assistant user profile. English and German
  are included; every other language gets English as before.

### Changed

- **Unread marker in the card** — a red "New" line now marks the read position
  in a channel's message stream: everything above it is unread. The line stays
  where it is while the channel is open, also after the messages were marked
  read, and is gone the next time the channel is opened. It replaces the thin
  frame around unread messages, which was barely visible in most
  themes.
- **New messages slide in** — a message that arrives while its channel is open
  now slides in from the top and pushes the older ones down instead of
  appearing abruptly. Respects the system's "reduce motion" setting.

## [1.2.0] — 2026-10-06

### Added

- **Value formats** — `"format"` on a grid field, or on a table column for all
  of its cells, has the card write a raw value in the viewer's language:
  `bytes` (binary units, `1.23 GiB`), `bytes_si` (SI units, `1.32 GB`),
  `duration` (seconds, `14m 7s`), `datetime` (Unix seconds or ISO 8601) and
  `number` (grouped digits). The value is stored and sent on in the event as
  it came; one that does not fit its format is shown unchanged. An unknown
  format is refused with `400`.

## [1.1.0] — 2026-09-30

### Added

- **Table blocks** — `{"type": "table", "columns": […], "rows": [[…], …]}`
  shows rows of equal width under one shared head, next to the existing text
  blocks and label/value grids. Columns are labels or
  `{"label", "align"}` objects (`left`, `center`, `right`). Rows are lists of
  cells or objects keyed by column; `{"table": [{…}, …]}` turns a plain list
  of objects into a table whose head comes from the keys. Cells take text,
  numbers, booleans or null and inline markdown; tables span the full width
  of the card, and wider ones scroll sideways. Limits: 10 columns and 50 rows
  per table, 250 cells across all tables, 200 characters per cell.
- **Wider grid fields** — a field with `"span": n` takes `n` columns of its
  row. A row has as many columns as its spans add up to, so rows with the same
  sum line up. At most 6 columns per row; a span that does not fit is
  shortened. Grids without `span` look as before.

### Changed

- The push blueprint falls back to the first table cell, under its column
  label, when a message has neither title, content, text block nor field.

## [1.0.7] — 2026-09-29

### Added

- **`blocks`** — text blocks and label/value grids below the message body, in
  any order. A grid is modeled on the fields of a Discord embed: its `rows` are
  a list of rows, each a list of `{"label", "value"}` objects; every row sets
  its own number of columns, and the card lays all rows of a grid out as one
  block of equal width. Shorthands: a bare string is a text block, an object
  with `rows` is a grid. Accepted by the ingest endpoint and by
  `lognotifier.send`, carried in the `lognotifier_message` event. Limits: 20
  blocks, text shares the 8000 characters of `content`, 25 fields in total.

### Changed

- `content` is optional when `blocks` are given. The push blueprint falls back
  to the first text block, then the first field, when a message has neither
  title nor content.

## [1.0.6] — 2026-09-28

A small feature release. Storage, entities, services and the card behave exactly
as in 1.0.5; the ingest endpoint accepts one more timestamp format.

### Added

- **`timestamp` accepts ISO 8601** at the JSON ingest endpoint, next to Unix
  time: `2026-09-28T14:03:00+02:00`, `2026-09-28T12:03:00Z` or a date without
  offset, which is read as UTC. Numeric strings still count as Unix seconds.

### Changed

- The card's build and test tooling was updated (vitest 5, rollup, eslint,
  typescript-eslint). The shipped bundle is unaffected.

## [1.0.5] — 2026-08-29

A maintenance release. Ingest, storage, entities, services and the card behave
exactly as in 1.0.4 — with one visible exception, the version the card reports.

### Fixed

- **The card reported version 1.0.0**, four releases after 1.0.0: `CARD_VERSION`
  was a constant in the source that nobody remembered to bump. The version now
  comes from `manifest.json` at build time, so it cannot go stale again. The
  console line of a deployed card is therefore trustworthy from here on.

### Added

- **A Home Assistant test suite** (`tests/ha`, 40 tests): entry setup and
  unload, the config and options flow, the ingest HTTP view — including unknown
  tokens, disabled channels, oversized bodies and the rate limit —, the three
  services, the five WebSocket commands and the diagnostics, which are checked
  to contain no channel token anywhere. The framework-free suite in `tests/`
  stays exactly as it was: runnable with nothing but pytest.
- ruff and mypy in CI, ESLint for the card, and pre-commit hooks. mypy covers
  the four Home-Assistant-free modules under the same strict settings
  ha-crowdsec-integration uses.
- A local build counter: `builddeploy.sh` builds with
  `LOGNOTIFIER_BUILD_COUNTER=1`, so the deployed card reports
  `<version>+build.<n>` and a cached bundle is recognisable by its number.
- dependabot for actions and npm, plus the weekly probe that watches whether the
  TypeScript 7 hold can come off.

### Changed

- `builddeploy.sh` is part of the repository now. It used to carry the target
  host in the script itself and was therefore git-ignored; it reads `.env` with
  the shared `HA_HOST` / `HA_SSH_PORT` / `HA_CONFIG` / `HA_TARGET` names instead
  (see `.env.example`).
- The Python code was brought under the shared ruff configuration — formatting
  only, no behaviour change.
- The release refuses a tag whose `card/package.json` disagrees with it; until
  now only `manifest.json` was checked, which is how the card version drifted.
- CHANGELOG headings follow Keep a Changelog (`## [x.y.z] — date`) with compare
  links, and the release notes come from the script shared by all four projects.

## [1.0.4] — 2026-08-23

A packaging release. The integration itself is unchanged — same ingest, storage,
entities, services and card behaviour as 1.0.3.

- **The card ships minified.** The bundle in the release asset is run through
  terser now, which takes it from roughly 65 kB down to 43 kB — that is what
  every dashboard loads on the first visit after an update. Its source map
  travels with it, so the card stays debuggable in the browser. Builds from a
  checkout stay unminified; only the release workflow minifies.

## [1.0.3] — 2026-08-15

A bug fix release. Nothing about ingest, storage, services or the card changes.

- **Deleting a channel now deletes its device.** Removing a channel in the
  options took it out of the configuration and threw its messages away, but the
  device Home Assistant had built from it stayed behind in the registry — with
  its entities on it, unavailable and impossible to get rid of by hand. The
  integration now removes the devices of channels that no longer exist; the
  reload following the deletion cleans up right away, and leftovers from
  earlier deletions disappear on the next start.

## [1.0.2] — 2026-08-15

New entities now carry the integration in their entity ID. Nothing changes for
an existing installation — no entity is renamed, no automation breaks.

- **Entity IDs are prefixed with `lognotifier`.** A channel called "Kitchen"
  used to produce `sensor.kitchen_unread`, because Home Assistant builds the
  entity ID from the device name and nothing in it pointed back here. The
  integration now proposes the ID itself: `sensor.lognotifier_kitchen_unread`,
  `binary_sensor.lognotifier_kitchen_has_unread`, and
  `sensor.lognotifier_totals_unread` for the totals across all channels.

  This is a suggestion made at registration time. **Entities that already
  exist keep their entity ID** — Home Assistant's registry remembers it, and
  renaming in the UI keeps precedence. Only channels you add from now on get
  the new scheme; to move an older one over, rename it under
  *Settings → Devices & services → Entities*. Displayed names are untouched.

## [1.0.1] — 2026-08-15

A maintenance release. Nothing about ingest, storage, entities, services or the
card changes — upgrading is optional unless the missing icon bothers you.

- **The integration brings its own icon.** Home Assistant 2026.3 lets custom
  integrations ship brand images, so `brand/icon.png` and `brand/icon@2x.png`
  now travel inside the integration and Home Assistant serves them from
  `/api/brands/integration/lognotifier/`, ahead of the brands CDN. On older
  Home Assistant versions the folder simply sits unused.
- **The badge level selector carries its labels inline.** The `selector` block
  in `strings.json` mapped every level onto itself (`"ERROR": "ERROR"`) and
  tripped hassfest, which requires lower-case translation keys — the level
  names deliberately are not. Nothing changes visually.

Known limitation: the icon in the **HACS list** stays a grey placeholder for
now. HACS' frontend still resolves integration icons against the old CDN path
instead of the local proxy — see
[hacs/integration#5223](https://github.com/hacs/integration/issues/5223).
Inside Home Assistant itself the icon shows up.

## [1.0.0] — 2026-08-15

First release. A central collection point in Home Assistant for messages from
your own services — as a replacement for Discord webhooks. Every channel has its
own ingest URL, every message a log level, and Home Assistant shows channels,
messages and unread badges right on the dashboard.

Existing Discord callers move over by swapping nothing but the webhook URL.

- **Token-authenticated ingest** — `POST /api/lognotifier/ingest/<token>`, JSON
  or plain text. One token per channel, Discord-webhook style; a leaked token
  costs that channel only.
- **Lovelace card** with a visual editor, channel list, unread badges, paging
  and per-level filter chips. It ships built inside the integration and is
  registered with the frontend automatically — no Lovelace resource to maintain
  by hand.
- **Entities per channel and across all channels** — unread count with a
  per-level breakdown, highest unread level, and a binary sensor for
  automations.
- **Services** `lognotifier.send`, `mark_read` and `clear`, plus the
  `lognotifier_message` event for your own automations.
- **Blueprint** for push notifications with channel and level selection, quiet
  hours and a tap target.

Four levels — `ERROR`, `WARNING`, `INFO`, `TRACE` — and everywhere they are a
selection, never a threshold: `WARNING` does not pull `ERROR` in with it, and a
channel may badge `TRACE` exclusively. Foreign spellings (`crit`, `warn`,
`notice`) and both numeric scales (syslog 0–7, Python logging 10–50) are mapped
onto the four canonical names.

Message text is never turned into HTML. The card parses a Discord-flavored
markdown subset into a typed tree and builds its elements from it, so foreign
text structurally cannot inject markup.

[1.4.2]: https://github.com/stefgo/ha-log-notifier/compare/v1.4.1...v1.4.2
[1.4.1]: https://github.com/stefgo/ha-log-notifier/compare/v1.4.0...v1.4.1
[1.4.0]: https://github.com/stefgo/ha-log-notifier/compare/v1.3.0...v1.4.0
[1.3.0]: https://github.com/stefgo/ha-log-notifier/compare/v1.2.0...v1.3.0
[1.2.0]: https://github.com/stefgo/ha-log-notifier/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/stefgo/ha-log-notifier/compare/v1.0.7...v1.1.0
[1.0.7]: https://github.com/stefgo/ha-log-notifier/compare/v1.0.6...v1.0.7
[1.0.6]: https://github.com/stefgo/ha-log-notifier/compare/v1.0.5...v1.0.6
[1.0.5]: https://github.com/stefgo/ha-log-notifier/compare/v1.0.4...v1.0.5
[1.0.4]: https://github.com/stefgo/ha-log-notifier/compare/v1.0.3...v1.0.4
[1.0.3]: https://github.com/stefgo/ha-log-notifier/compare/v1.0.2...v1.0.3
[1.0.2]: https://github.com/stefgo/ha-log-notifier/compare/v1.0.1...v1.0.2
[1.0.1]: https://github.com/stefgo/ha-log-notifier/compare/v1.0.0...v1.0.1
[1.0.0]: https://github.com/stefgo/ha-log-notifier/releases/tag/v1.0.0
