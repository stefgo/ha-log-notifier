# Log Notifier for Home Assistant

[![Release](https://img.shields.io/github/v/release/stefgo/ha-log-notifier?style=flat-square)](https://github.com/stefgo/ha-log-notifier/releases)
[![HACS: custom](https://img.shields.io/badge/HACS-custom-41BDF5?style=flat-square)](https://hacs.xyz/)
[![Home Assistant 2025.2+](https://img.shields.io/badge/Home%20Assistant-2025.2%2B-41BDF5?style=flat-square)](https://www.home-assistant.io/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue?style=flat-square)](https://github.com/stefgo/ha-log-notifier/blob/main/LICENSE)

A central collection point for messages from your own services — as a
replacement for Discord webhooks. Every channel has its own ingest URL, every
message a log level, and Home Assistant shows channels, messages and unread
badges right on the dashboard.

Existing Discord callers move over by swapping nothing but the webhook URL.

## Parts

| Part | Location | Purpose |
| --- | --- | --- |
| Integration | `custom_components/lognotifier` | HTTP ingest, storage, entities, services |
| Lovelace card | `card/` → `custom_components/lognotifier/www` | Channel list, badges, message view |
| Blueprint | `blueprints/automation/lognotifier` | Push notification for selected levels |

The card is served by the integration itself and registered with the frontend —
no Lovelace resource has to be maintained by hand.

## Installation

Home Assistant 2025.2 or newer is required.

### Via HACS

The repository is not in the HACS default catalogue, so it is added as a custom
repository once:

**HACS → ⋮ → Custom repositories** → `stefgo/ha-log-notifier`, category
**Integration** → *Add*. Then find "Log Notifier" in HACS, install it and
restart Home Assistant.

HACS installs the release asset, in which the card is already built — nothing
else has to be set up for it, and no Lovelace resource is configured by hand.

The blueprint does not come along: HACS handles exactly one category per
repository, and this one is registered as an integration. It is imported
separately, see [Push notifications](#push-notifications).

### Manually

The card is not committed in built form. The build places it directly into the
integration's `www` directory, from where the integration serves it:

```bash
git clone https://github.com/stefgo/ha-log-notifier
cd ha-log-notifier
npm --prefix card ci && npm --prefix card run build
```

Then copy the integration including its `www` directory and the blueprint onto
the Home Assistant instance — `<ha>` stands for its configuration directory:

```bash
rsync -a --exclude __pycache__ custom_components/lognotifier <ha>/custom_components/
rsync -a blueprints/automation/lognotifier <ha>/blueprints/automation/
```

The build step is not optional: without
`custom_components/lognotifier/www/log-notifier-card.js` the integration reports
at startup that the card is missing and does not register it.

### Setup

After the restart:
**Settings → Devices & services → Add integration → Log Notifier**.
There is only one instance; everything beyond that is channels.

Channels are then created under **Configure**. **Show URLs** in the same menu
lists the ingest URL of every channel; the dialog for editing a channel shows
its URL too, and the token can be regenerated there. A channel can also be
given an MQTT topic there, see [Via MQTT](#via-mqtt).

Every channel is exposed as a device. Renaming works from both sides: via
**Configure → Edit channel** or directly on the device — the device name then
becomes the channel name and applies to entities and card alike. The channel ID
(and with it entity IDs, ingest URL and `channel_id` in services and
automations) stays unchanged.

### Removing

Delete the integration under **Settings → Devices & services → Log Notifier**
first and only then in HACS. This deletes all channels with their ingest URLs
and all messages, including the file `.storage/lognotifier.messages`. In the
other order the code that deletes the file is already gone after a restart.

Automations made from the blueprint stay, and so do the messages inside older
Home Assistant backups. Up to version 1.5.1 the file was left behind; if the
integration is no longer installed, it can be deleted by hand.

## Sending messages

```bash
# JSON with formatting
curl -X POST https://ha.example/api/lognotifier/ingest/$TOKEN \
  -H 'Content-Type: application/json' \
  -d '{
        "level": "ERROR",
        "title": "Backup failed",
        "content": "**proxmox-backup** reports:\n```\nexit code 2\n```",
        "source": "pbs-cron",
        "tags": ["backup", "pbs"]
      }'

# Plain text — level and source as query parameters
journalctl -u myservice -n 20 --no-pager |
  curl -X POST "https://ha.example/api/lognotifier/ingest/$TOKEN?level=WARNING&source=myservice" \
    --data-binary @-
```

Response: `202 {"id": 17, "channel": "backups", "level": "ERROR"}`.

| Field | Required | Meaning |
| --- | --- | --- |
| `content` | yes, unless `blocks` are given | Message body (`message`/`text` are accepted as well) |
| `level` | no | `ERROR`, `WARNING`, `INFO`, `TRACE` — default `INFO` |
| `title` | no | Headline, also preferred for the push message |
| `source` | no | Sending service |
| `tags` | no | List of keywords |
| `format` | no | `markdown` (default) or `plain` |
| `blocks` | no | Text, label/value grids and tables below the body, in any order, see [Blocks](#blocks) |
| `timestamp` | no | Unix time (seconds, or milliseconds like `Date.now()`) or ISO 8601 (`2026-09-28T14:03:00+02:00`, `…Z`; no offset means UTC), in case the message is submitted after the fact |

Foreign level names are translated: `crit`, `fatal`, `err` → `ERROR`,
`warn` → `WARNING`, `notice` → `INFO`, `debug`/`verbose` → `TRACE`. Numeric
values work too, both on the syslog (0–7) and the Python logging scale (10–50).

Without `Content-Type: application/json` the body counts as plain text and
lands in the channel as `plain`. The one exception is a JSON object with
`content`, `message`, `text` or `blocks`: it is read as JSON all the same, since
`curl -d` does not set the header. Better set the header for JSON anyway — only
then is broken JSON refused with `400` instead of arriving as text.

For plain text, level, source and title come from the query parameters
`?level=`, `?source=` and `?title=`; with JSON, `level` and
`source` serve as defaults that the payload may override.

Size and throughput are capped, see [Limits](#limits): a body over 16 KiB is
answered with `413`, a channel over its rate with `429`. Other error cases:
`401` unknown or disabled token, `400` unusable payload or unknown level, `503`
integration not ready.

### Via MQTT

A channel can listen on an MQTT topic in addition to its URL. Enter the topic
under **Configure → Edit channel → MQTT topic**. The suggested name is
`lognotifier/<channel ID>` — the ID stays the same when the channel is
renamed — and the dialog pre-fills it for a channel without a topic when the
MQTT integration is set up; empty the field to leave MQTT off. MQTT ingest
needs Home Assistant's
[MQTT integration](https://www.home-assistant.io/integrations/mqtt/) and goes
through its broker connection. Without a topic nothing changes, and the MQTT
integration is not required.

```bash
# JSON — the same fields as over HTTP
mosquitto_pub -h broker.example -t lognotifier/backups \
  -m '{"level": "ERROR", "title": "Backup failed", "content": "exit code 2"}'

# Plain text
journalctl -u myservice -n 20 --no-pager | mosquitto_pub -h broker.example -t lognotifier/myservice -s
```

A JSON object with `content`, `message`, `text` or `blocks` is read as a message,
anything else as plain text — broken JSON and the lines of a JSON log included.
There are no query parameters here, so plain text always arrives as `INFO`
without title or source — send JSON when the level matters.

- **Wildcards** are allowed: `lognotifier/backups/#` or `logs/+/backup`
  collect several topics in one channel. The same topic cannot be given to two channels.
- **Retained messages are ignored.** The broker would deliver them again on
  every restart and reload; publish without `-r`.
- **There is no token.** Who may publish to the topic is decided by the
  broker — restrict it with ACLs if the broker is shared.
- **There is no response.** The [limits](#limits) apply unchanged, but a message
  that is too large, over the rate limit or unusable is only reported in Home
  Assistant's log.
- If the MQTT integration is added after the topic was entered, reload Log
  Notifier once.

### Formatting

As in Discord: `**bold**`, `*italic*`, `__underline__`, `~~strikethrough~~`,
`` `code` ``, ```` ```code block``` ````, `> quote`, `||spoiler||`, lists,
`#` headings, `[text](url)` and bare URLs. The text is never interpreted as
HTML — the card builds its elements from the parsed tree itself.

`format: "plain"` switches interpretation off; text bodies without JSON
automatically land in the channel as `plain`.

### Blocks

`blocks` carries structure below the body: a list of text blocks,
label/value grids and tables, shown in exactly this order, so they can
alternate freely. A grid works like the fields of a Discord embed — every field
shows its `label` on top and its `value` underneath. Its `rows` are a list of
rows, each a list of fields; the row decides how many fields sit side by side,
and rows may differ in that. A grid is one block: every row spans the full
width, its fields share it evenly.

```json
{
  "level": "ERROR",
  "title": "Backup failed",
  "content": "Nightly job on **pve1**",
  "blocks": [
    {"type": "fields", "rows": [
      [{"label": "Job", "value": "vm-101"}, {"label": "Duration", "value": "12 min"}, {"label": "Exit", "value": "`2`"}],
      [{"label": "Target", "value": "pbs01:datastore"}]
    ]},
    {"type": "text", "text": "Cause: **datastore full**"},
    {"rows": [[{"label": "Free", "value": "0 B"}, {"label": "Used", "value": "2 TB"}]]},
    "Next attempt at 03:00."
  ]
}
```

| Block | Form | Shorthand |
| --- | --- | --- |
| Text | `{"type": "text", "text": "…"}` | a bare string, or an object with `text` and no `type` |
| Grid | `{"type": "fields", "rows": [[{"label": "…", "value": "…", "span": 1, "format": "…"}, …], …]}` | an object with `rows` and no `type`; a bare field object in place of a row is a row of one |
| Table | `{"type": "table", "columns": ["…", …], "rows": [["…", …], …]}` | an object with `columns` and no `type`; `{"table": [{…}, …]}` for a list of objects |

`content` stays and is shown first, like an implicit leading text block; with
`blocks` present it may be left out. Text blocks and values follow `format` —
markdown by default — while labels are always plain text. An unknown block
type is refused with `400`; empty blocks, rows and fields are dropped.

#### Wider fields

A field with `"span": n` takes `n` columns. A row has as many columns as the
spans of its fields add up to — a field without `span` counts as one — so rows
with the same sum line up under each other:

```json
{"type": "fields", "rows": [
  [{"label": "Client", "value": "fileserver"}, {"label": "Hostname", "value": "fileserver.example.net", "span": 2}],
  [{"label": "Start", "value": "02:00"}, {"label": "End", "value": "02:14"}, {"label": "Duration", "value": "877 s"}],
  [{"label": "Snapshot", "value": "host/fileserver/2026-09-28T02:00:00Z"}]
]}
```

```
┌──────────┬─────────────────────────────┐
│ Client   │ Hostname                    │
├──────────┼──────────┬──────────────────┤
│ Start    │ End      │ Duration         │
├──────────┴──────────┴──────────────────┤
│ Snapshot                               │
└────────────────────────────────────────┘
```

A field alone in its row fills it anyway. `span` is a whole number from 1;
anything else is refused with `400`. A row adds up to at most 6 columns: a
span that does not fit is shortened so that every field after it keeps one
column.

A table has one shared head over rows of equal width, where a grid gives every
field its own label. Use it for many similar items, a grid for a few facts:

```json
{
  "title": "Backups",
  "blocks": [
    {"type": "table",
     "columns": ["Host", "Status", {"label": "Duration", "align": "right"}],
     "rows": [["pve1", "ok", "12 min"], ["pbs01", "**failed**", "—"]]},
    {"table": [{"disk": "sda", "temp": 38}, {"disk": "sdb", "temp": 41}]}
  ]
}
```

- `columns` is a list of labels or `{"label": "…", "align": "left|center|right",
  "format": "…"}` objects; any other `align` is refused with `400`, `format`
  see [Value formats](#value-formats).
- A row is a list of cells, or an object whose keys name the columns. Without
  `columns` the head is taken from the keys, in the order they first appear;
  rows of lists without `columns` give a table without a head.
- Rows are padded or cut to the number of columns, empty rows are dropped.
- Cells are text, numbers, booleans or `null`; anything nested is refused with
  `400`. With markdown they allow inline formatting — bold, italic, code,
  links, spoilers — but no lists or code blocks. The head is plain text.
- A table spans the full width of the card, like a grid; one wider than the
  card scrolls sideways.

#### Value formats

A sender often has a raw number — bytes, seconds, a timestamp — and no way of
writing it the way the reader expects. `format` on a field, or on a table
column for all of its cells, hands that to the card, which writes the value in
the language Home Assistant is set to:

| `format` | Value | Shown as (English / German) |
| --- | --- | --- |
| `bytes` | bytes | `1.23 GiB` / `1,23 GiB` — binary units, like the Proxmox UI |
| `bytes_si` | bytes | `1.32 GB` / `1,32 GB` — SI units, steps of 1000 |
| `duration` | seconds | `14m 7s` / `14 Min. 7 Sek.` — the largest unit and the one below it |
| `datetime` | Unix seconds or ISO 8601 (no offset means UTC) | `10/1/26, 3:00 AM` / `01.10.26, 03:00` — like the card's own timestamps |
| `number` | a number | `1,321,205,760` / `1.321.205.760` |

```json
{"type": "fields", "rows": [
  [{"label": "Size", "value": 1321205760, "format": "bytes"}, {"label": "Duration", "value": 847, "format": "duration"}],
  [{"label": "Start", "value": "2026-10-01T01:00:00Z", "format": "datetime"}]
]}
```

```json
{"type": "table",
 "columns": ["Archive", {"label": "Size", "align": "right", "format": "bytes"}],
 "rows": [["root.pxar", 1320550400], ["catalog.pcat1", 655360]]}
```

- The value is stored as sent; only the card formats it. The
  `lognotifier_message` event — and with it the push blueprint — carries the
  raw value.
- A value that does not fit its format — `–`, `12 GB`, a date in another
  notation — is shown as it is, following `format` like any other value. A
  formatted value is plain text.
- Any other `format` is refused with `400`.

## Entities per channel

| Entity | Purpose |
| --- | --- |
| `sensor.lognotifier_<channel_id>_unread` | The number for the badge, with a per-level breakdown as an attribute |
| `sensor.lognotifier_<channel_id>_highest_unread_level` | `ERROR`/`WARNING`/… — colors badges, works as a condition |
| `binary_sensor.lognotifier_<channel_id>_has_unread` | Yes/no for automations |

Entities created by version 1.0.1 or earlier, and any you renamed yourself, keep
their entity ID. **Settings → Devices & services → Entities** shows the one that
applies.

Which levels count towards the badge is configured per channel in the options
("Levels counted by the badge") — a selection, not a threshold: `WARNING` does
not pull `ERROR` in with it, and a channel may count `TRACE` exclusively. The
defaults are `ERROR`, `WARNING` and `INFO`; `TRACE` stays out so tracing does
not nudge anyone.

Attributes of the unread sensor — useful for automations and templates:

| Attribute | Content |
| --- | --- |
| `channel_id`, `channel_name` | Channel identifier and display name |
| `badge_levels` | Levels that feed into the counter |
| `unread_by_level` | Unread per level, **all four**, independent of `badge_levels` |
| `highest_unread_level` | Highest unread level of the selection |
| `total_messages` | Messages in the channel's buffer |
| `last_level`, `last_title`, `last_source` | Key facts about the most recent message |

Disabled channels report `unavailable` — they do not accept anything either.

## Entities across all channels

Besides the channel devices, the integration creates a device "Log Notifier"
with the totals. They sum up what the channels badge themselves — a channel
that does not count `TRACE` therefore does not contribute its `TRACE` messages
here either. **Disabled channels stay out**; their stored messages count again
once re-enabled.

| Entity | Purpose |
| --- | --- |
| `sensor.lognotifier_totals_unread` | Sum of all channel badges |
| `sensor.lognotifier_totals_highest_unread_level` | Highest unread level overall |
| `binary_sensor.lognotifier_totals_has_unread` | Yes/no overall |

Attributes of the total counter:

| Attribute | Content |
| --- | --- |
| `unread_by_level` | Unread per level across all active channels |
| `unread_per_channel` | `{channel_id: number}`, only channels with a backlog, largest first |
| `unread_by_channel` | The same keyed by display name — for the eye and for cards |
| `channels_total`, `channels_with_unread` | Active channels, of those with a backlog |
| `total_messages` | Messages in all active buffers |
| `highest_unread_level` | Highest unread level overall |

This makes the backlog available in one place — as a badge in the sidebar (see
below) or as a single push automation instead of one per channel:

```yaml
triggers:
  - trigger: state
    entity_id: sensor.lognotifier_totals_highest_unread_level
    to: "ERROR"
    # Not when the sensor merely comes back after a restart or a reload.
    not_from: "unavailable"
actions:
  - action: notify.mobile_app_phone
    data:
      message: >-
        {{ states('sensor.lognotifier_totals_unread') }} unread messages
        in {{ state_attr('sensor.lognotifier_totals_unread', 'channels_with_unread') }} channels
```

It fires once as soon as an unread `ERROR` is pending, and again only after that
one was read and another arrives. For a push per message take the blueprint, see
[Push notifications](#push-notifications). Do not trigger on the counter with
the level as a condition: the counter is updated first, so the condition still
sees the previous level.

## Badge in the sidebar

Home Assistant has no badge for custom sidebar entries — the counter on the bell
is fed exclusively by `persistent_notification`. If you still want to see the
backlog in the sidebar without opening the dashboard, the HACS frontend module
[custom-sidebar](https://github.com/elchininet/custom-sidebar) gets you there:
it attaches a badge to arbitrary sidebar entries whose content comes from a
template — and that is exactly what `sensor.lognotifier_totals_unread` is for.

The integration itself needs nothing for this; the module is installed through
HACS and registered as a Lovelace resource following its own instructions. In
the module's configuration file (`/config/www/sidebar-config.yaml`) a single
entry is then enough. `item` names the sidebar entry that holds the card — for a
dashboard that means its URL path or its displayed name:

```yaml
order:
  - item: lognotifier          # URL path or title of the dashboard
    notification: |
      [[[
        const unread = Number(states('sensor.lognotifier_totals_unread'));
        return unread > 0 ? unread : '';
      ]]]
```

The empty string suppresses the badge while nothing is pending — otherwise a
permanent `0` would stick to the entry. `states(…)` is deliberately the function
form: it returns `undefined` while the entity is not available yet, whereas
`states['…'].state` would throw an error at that moment.

### Color by highest level

`notification_color` and `notification_text_color` can be set per entry and,
like `notification`, take a template. The badge then carries the same color as
in the card — both reach for the theme variables and therefore hold up in the
light and the dark theme alike:

```yaml
order:
  - item: lognotifier
    notification: |
      [[[
        const unread = Number(states('sensor.lognotifier_totals_unread'));
        return unread > 0 ? unread : '';
      ]]]
    notification_color: |
      [[[
        switch (states('sensor.lognotifier_totals_highest_unread_level')) {
          case 'ERROR':   return 'var(--error-color, #db4437)';
          case 'WARNING': return 'var(--warning-color, #ffa600)';
          case 'INFO':    return 'var(--info-color, #039be5)';
          default:        return 'var(--secondary-text-color, #727272)';
        }
      ]]]
    notification_text_color: 'var(--text-primary-color, #fff)'
```

The color values come from [`card/src/levels.ts`](card/src/levels.ts) — if you
change them there, follow up here. For the hover and selected states there are
additionally `notification_color_hover` and `notification_color_selected`
(likewise for the text); without a value `notification_color` simply applies.

If the total is empty, the level sensor's state stays `unknown` and falls into
the `default` branch — the color only becomes visible together with a badge
anyway.

### Counting real errors only

If the sidebar should ignore messages of lower levels, count the level
attribute instead of the total:

```yaml
order:
  - item: lognotifier
    notification: |
      [[[
        const errors = state_attr(
          'sensor.lognotifier_totals_unread', 'unread_by_level'
        )?.ERROR ?? 0;
        return errors > 0 ? errors : '';
      ]]]
```

### Without an extra module

Without an extra module the way through `persistent_notification` remains: in
the automation that reacts to `lognotifier_message`, additionally create a
persistent notification and dismiss it again on acknowledgement. Then the
built-in bell counts along — at the cost of a second read position running
alongside the integration's own.

## Card

Via "Add card → Log Notifier" with a visual editor, or in YAML:

```yaml
type: custom:log-notifier-card
title: Messages      # omit = no header
channels: all        # or [backups, services]
show_unlisted: false # true = the list only arranges, the other channels follow
sort: config         # config | name | unread | latest
levels: [ERROR, WARNING, INFO, TRACE]   # levels enabled initially
layout: auto         # auto | split | stacked
height: 70vh         # 500px, a number (= pixels) or calc(…)
page_size: 50
mark_read: manual    # manual | visible | open
```

| Parameter | Default | Meaning |
| --- | --- | --- |
| `type` | — | Required: `custom:log-notifier-card` |
| `title` | — | Heading of the card. Without it the header is omitted entirely: stacked, the card starts with the channel list, in two columns with both columns |
| `channels` | `all` | `all` or a list of channel IDs. The order of the list determines the display order; unknown IDs are skipped. In the visual editor the selected channels are dragged into place |
| `show_unlisted` | `false` | With a `channels` list: also show the channels the list leaves out, below the listed ones. The list then only arranges instead of selecting, and a channel created later appears on its own |
| `sort` | `config` | Order of the channel list — `config`, `name`, `unread` or `latest`, see below |
| `levels` | all | Levels enabled initially as a list, e.g. `[ERROR, WARNING]`. Every level stands on its own — there is no threshold and no inheritance. In the channel view each one can be toggled individually |
| `layout` | `auto` | `auto`, `split` or `stacked` — see below |
| `height` | `70vh` | Height of the message area: a CSS length (`vh`, `svh`, `dvh`, `lvh`, `vmin`, `vmax`, `px`, `rem`, `em`, `%`), a bare number for pixels, or a `calc(…)` expression. In two columns it is the height of the whole card, stacked the height of the scrolling message stream — there the card itself grows with title and channel list |
| `page_size` | `50` | Messages per load step (10–200). "Load older" fetches one more page each time |
| `mark_read` | `manual` | When messages count as read — `manual`, `visible` or `open`, see below |

An unknown level in `levels` or an invalid value for `sort`, `layout`,
`mark_read` or `height` makes the card stop with an error message instead of silently showing
something else.

The card's own texts follow the language of the Home Assistant user profile:
English and German are included, every other language gets English. The level
names stay `ERROR`, `WARNING`, `INFO` and `TRACE` in any language.

### `sort`

| Value | Behavior |
| --- | --- |
| `config` | The order of the `channels` list, followed by the remaining channels if `show_unlisted` is on; with `all` the order the channels were created in |
| `name` | Alphabetically by display name, in the language of the user profile |
| `unread` | The channel with the highest badge number first |
| `latest` | The channel with the most recent message first, empty channels last |

`unread` and `latest` rearrange the list as messages arrive and are read; the
open channel stays open and moves with it. Channels that tie keep the order of
`config`.

### `layout`

| Value | Behavior |
| --- | --- |
| `auto` | Two columns as soon as the card is at least 700 px wide, below that drill-down (tap a channel → messages → back) |
| `split` | Always two columns |
| `stacked` | Always drill-down, even on a large screen |

With `auto` it is the width of the card itself that counts, not that of the
window: in a narrow dashboard column it therefore stays single-column even on a
desktop.

In the two-column layout the title — if set — spans both columns, below which
they scroll separately. The open channel is highlighted on the left, toolbar and
level filters stay put while paging, and on opening, the first channel is
preselected.

The channel list shows only icon, name and badge there — preview text and
timestamp of the last message are dropped because the message stream sits right
next to it. Stacked, both are kept; there the list is the only overview.

### Full screen without scrolling

The HA header and the view margins come off the viewport. For a card that sits
alone in its view:

```yaml
layout: split
height: calc(100dvh - var(--header-height) - 24px)
```

`dvh` instead of `vh`, because on mobile devices the browser bar sliding in and
out would otherwise not be accounted for and the card would be cut off at the
bottom. The 24 px cover the view margins; with denser themes or several cards
below each other, subtract accordingly more.

Stacked, `height` applies to the message stream only — title and channel list
come on top of it, so subtract roughly another 120 px there.

### `mark_read`

| Value | Behavior |
| --- | --- |
| `manual` | Only the "Mark all read" button moves the read position |
| `visible` | The read position advances to the newest message once every unread one was visible for at least 400 ms |
| `open` | The channel counts as read when opened, as does every arriving message while it stays open |

`visible` observes the message elements and acknowledges only once every unread
message really appeared on screen — scrolling past quickly does not count
because of the dwell time. It is deliberately all or nothing: the read position
is a watermark, and marking the newest message as read inevitably marks every
older one too. Partial progress could not be represented that way.

A message counts as visible when half of it is on screen. One that is taller
than the message stream can never show half of itself; it counts as soon as it
fills half of the stream.

Two cases therefore suspend `visible`, because "everything seen" cannot be
proven there: when a level filter is active (unread messages could be hiding
behind it) and while unread messages remain below the loaded page — then use
"Load older" first. A line below the level chips says so while it lasts.

After a connection drop the card loads the open channel again, so what arrived
in the meantime shows up unread instead of being skipped. The stream is back on
its newest page then.

### In the message stream

Above the messages there is one chip per level that can be toggled
individually: `WARNING` does not pull `ERROR` in with it, and whoever only wants
to see `TRACE` switches the other three off. Chips that are off are pale, active
ones carry the level color as a fill. If all are off, the list deliberately
stays empty.

Next to them "Mark all read" (moves the read position to the newest message)
and — for administrators only — "Clear", which empties the channel for good.
Spoilers only reveal their content on click.

A message is shown either in detail or compact, as its head line alone: level,
title, source and time. A compact message without a title shows the first line
of its text instead. When a channel is opened, the messages already read are
compact and the unread ones in detail; "Show detail" / "Show compact" in the
toolbar puts all read ones into one form, including those loaded afterwards. A
click on a head line switches that single message. An unread message is always
shown in detail, whatever the switch says. Marking messages read does not
collapse them on its own — the default applies again the next time the channel
is opened.

### Examples

```yaml
# Only the critical channels, compact in a side column
type: custom:log-notifier-card
title: Failures
channels: [alarm, backups]
levels: [ERROR, WARNING]
layout: stacked
```

```yaml
# Full-width view as its own dashboard, read on actual sight
type: custom:log-notifier-card
layout: split
height: 85vh
page_size: 100
mark_read: visible
```

## Push notifications

The blueprint listens for the `lognotifier_message` event. After a HACS install
it has to be imported once — **Settings → Automations & scenes → Blueprints →
Import blueprint** takes this URL:

```
https://github.com/stefgo/ha-log-notifier/blob/main/blueprints/automation/lognotifier/push_notification.yaml
```

A manual install already carries it along. Either way it then sits under:

**Settings → Automations → Blueprint → Log Notifier — Push notification**

Configurable are channels, levels, notify services, quiet hours and the target
when tapped. As everywhere in this project the levels are a selection and not a
threshold: `WARNING` does not pull `ERROR` in with it, both are enabled by
default. The exception from quiet hours is a selection of its own too (default
`ERROR`) — left empty, quiet hours apply without exception. The same time for
start and end means no quiet hours.

The blueprint does not update along with the integration: after an update that
changes it, choose **Re-import blueprint** in its menu on the blueprints page.

Push messages carry `tag: lognotifier_<channel>`, so they replace each other per
channel instead of stacking up. If you want to build your own automations, use
the event directly:

```yaml
triggers:
  - trigger: event
    event_type: lognotifier_message
conditions:
  - "{{ trigger.event.data.level == 'ERROR' }}"
```

Event data: `channel_id`, `channel_name`, `message_id`, `level`, `content`,
`title`, `source`, `tags`, `blocks`, `ts`.

## Services

| Service | Fields | Purpose |
| --- | --- | --- |
| `lognotifier.send` | `channel_id`, `content`, `level`, `title`, `source`, `tags`, `format`, `blocks` | File a message from an HA automation — the same path as the ingest, only without HTTP |
| `lognotifier.mark_read` | `channel_id` (optional), `up_to_id` (optional) | Set the read position; without a channel the call applies to all |
| `lognotifier.clear` | `channel_id` | Empty a channel (administrators only; automations may) |

An unknown channel results in an error on the call, not in silently doing
nothing.

## Who may do what

| | Every logged-in user | Administrators only |
| --- | --- | --- |
| Messages | read those of **all** channels, send new ones | empty a channel |
| Read position | change it — it is shared, not kept per user | |
| Channels | | create, change and delete them |

There are no permissions per channel. If other people have an account on your
Home Assistant, keep passwords and the like out of the messages. An automation
runs without a user and may do everything; a script started by hand has the
rights of the person starting it.

## The card's interface

The card does not read entity states but talks to the integration over
WebSocket commands — only that way can message bodies and paging be
represented. If you want to build your own frontend, you will find the same data
there:

| Command | Purpose |
| --- | --- |
| `lognotifier/channels` | Channels with counters and last message |
| `lognotifier/messages` | Load a page: `channel_id`, `before`, `limit` (max. 200), `levels` |
| `lognotifier/mark_read` | `channel_id`, optionally `up_to_id` |
| `lognotifier/clear` | Empty a channel (administrators only) |
| `lognotifier/subscribe` | Stream of new messages and changed channel states |

## Storage

Messages live in memory as a ring buffer and are written to
`.storage/lognotifier.messages` ten seconds after the last change, and after a
minute at the latest when changes keep coming. A crash or a power cut costs
what is not written yet; a regular restart costs nothing. Per channel there is a
maximum count (default 500, max. 5000) and a maximum age (default 30 days, max. 365,
`0` = unlimited); anything older is removed at startup and every six hours,
whether it was read or not. When a channel is deleted, its messages go with it.

The read position is a watermark per channel (`last_read_id`) and never moves
backwards — two clients acknowledging in different orders cannot inflate the
badge again.

The config entry's diagnostics (Settings → Devices & services → Log Notifier →
Download) contain channel states, counters and the state of the throttle. Ingest
tokens and the text of messages are deliberately left out: of the last message
only its number, time, level and structure appear. Channel names and MQTT topics
are included, so have a look before attaching the file to a public issue.

## Limits

The limits keep a single sender stuck in an error loop from flooding a channel
or keeping Home Assistant busy. Only the retention is set per channel; every
other limit is fixed.

### Per message

They apply to HTTP, MQTT and `lognotifier.send` alike, except where noted.

| Limit | Value | When exceeded |
| --- | --- | --- |
| Body | 16 KiB (HTTP and MQTT) | HTTP: `413`; MQTT: logged. The message is discarded |
| `content` | 8000 characters | truncated |
| `title` | 200 characters | truncated |
| `source` | 100 characters | truncated |
| `tags` | 10 tags of up to 40 characters each | further tags are dropped, longer ones truncated |
| `blocks` | 20 blocks | further blocks are dropped |

### Within blocks

| Limit | Value | When exceeded |
| --- | --- | --- |
| Text blocks | share the 8000 characters with `content` | truncated; once the budget is used up, further text blocks are dropped |
| Grid rows | 10 per grid | further rows are dropped |
| Fields per row | 5 | further fields are dropped |
| Columns per row | 6, as the sum of all `span`s | spans are shortened, every field keeps at least one column |
| Fields in total | 25 across all grids of a message | further fields are dropped |
| Label | 100 characters (fields and table heads) | truncated |
| Field value | 1000 characters | truncated |
| Table columns | 10 per table | further columns are dropped |
| Table rows | 50 per table | further rows are dropped |
| Table cells | 250 across all tables of a message | the first row that no longer fits ends its table |
| Cell | 200 characters | truncated |

None of these refuses a message: what fits is kept, the rest is dropped.

The card nests quotes and inline formatting up to 10 levels deep; anything
deeper stays plain text, including its markers.

### Throughput

60 messages per minute per channel, with bursts of up to 20 at once — a token
bucket that holds 20 and refills one per second. HTTP and MQTT draw from the
same bucket; `lognotifier.send` from an automation is not throttled. A message
over the rate is discarded: HTTP answers `429`, MQTT only logs a warning. The
bucket starts full again after a restart or a reload of the integration.

### Retention and reading

| Limit | Default | Range | Set under |
| --- | --- | --- | --- |
| Messages kept per channel | 500 | 1–5000 | Configure → Edit channel |
| Maximum age | 30 days | 0–365, `0` = unlimited | Configure → Edit channel |
| MQTT topic filter | — | up to 250 characters | Configure → Edit channel |
| Messages per load step in the card | 50 | 10–200 | card option `page_size` |
| Messages per `lognotifier/messages` call | 50 | 1–200 | `limit` parameter |

## Tests

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements_test.txt
.venv/bin/python -m pytest       # store, levels, ingest, consistency

python3 -m venv .venv-ha && .venv-ha/bin/pip install -r requirements_test_ha.txt
.venv-ha/bin/python -m pytest -c pytest_ha.ini   # with a real Home Assistant

npm --prefix card test           # markdown parser
```

The suite in `tests/` gets by without a running Home Assistant: `store.py`,
`models.py` and `ingest.py` are free of HA imports and are loaded flat (see
`tests/conftest.py`). Covered are the ring buffer, the read position, purging,
level translation, payload parsing and the throttle — plus the consistency of
manifest, translations and services.

The suite in `tests/ha/` needs the real framework and therefore its own
environment: entry setup and unload, the config and options flow (adding,
editing, rotating a token, deleting a channel), the ingest HTTP view including
wrong tokens, disabled channels, oversized bodies and the rate limit, the MQTT
ingest against a mocked broker, the three
services, the five WebSocket commands including the live subscription, and the
diagnostics — which are checked to contain no channel token and no message text.

The card tests cover the markdown parser, that is, the place where foreign text
meets our own interpretation.
