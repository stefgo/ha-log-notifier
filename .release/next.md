<!--
The hand-written part of the next release: what is new, why it matters, and
what an upgrade needs. It is placed above the list of commits in the GitHub
release and in CHANGELOG.md.

Write below this comment. Use "###" for headings -- "##" is the level of the
version itself. A release with nothing written here is refused. A beta from
dev keeps the text; the stable release from main empties this file again.

Nothing inside an HTML comment is published.
-->

### Unusable input gets a proper answer

- **An odd level or an overlong number is answered with `400` and the reason**, no longer
  with `500` and a traceback in the log. This concerns levels such as `NaN` or `²` and
  numbers of more than 4300 digits in a body declared as JSON. Over MQTT an odd level
  costs one warning.
- **A token with an umlaut is answered with `401`** like any other unknown token. So far
  anybody who could reach the URL could fill the log with tracebacks that way.

### Removing the integration removes the messages

- **Deleting Log Notifier under Devices & services now deletes the stored messages, too.**
  So far `.storage/lognotifier.messages` stayed behind with everything in it. Updating,
  reloading, disabling and restarting still delete nothing. Remove the integration there
  first and in HACS afterwards.

### Text may start with a brace

- **JSON logs arrive as text.** Without `Content-Type: application/json`, and always over
  MQTT, everything starting with `{` had to be a valid message and was refused otherwise.
  Now only an object with `content`, `message`, `text` or `blocks` is read as a message;
  anything else is plain text.
- **This includes broken JSON:** without the header it now shows up in the channel as it
  is, with the level from the URL or `INFO`, instead of being refused with `400`. Set the
  header to have it refused.

### One message can no longer hide the others

- **The card limits nesting to 10 levels.** A line of some thousand `>`, `*` or `_` kept
  the card from showing the other messages of the channel, even after a reload. What is
  nested deeper now stays plain text.

### A restart keeps all messages

- **Channels that keep more than 500 messages no longer lose the rest on a restart.** Every
  restart of Home Assistant cut them down to the newest 500, whatever the channel was set
  to. Messages already lost that way do not come back.
- **A message to a channel deleted or disabled while it is being sent is refused** with
  `401` instead of being confirmed.
