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
  numbers of more than 4300 digits. Over MQTT it costs one warning.
- **A token with an umlaut is answered with `401`** like any other unknown token. So far
  anybody who could reach the URL could fill the log with tracebacks that way.

### Removing the integration removes the messages

- **Deleting Log Notifier under Devices & services now deletes the stored messages, too.**
  So far `.storage/lognotifier.messages` stayed behind with everything in it. Updating,
  reloading, disabling and restarting still delete nothing. Remove the integration there
  first and in HACS afterwards.
