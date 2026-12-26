"""Diagnostics — what a user attaches to a bug report.

The channel tokens are credentials: they are ingest URLs in disguise, and
anyone who has one can post into that channel. They must not appear here, not
even truncated. Nor must any text from a message, which may hold credentials of the
service that sent it.
"""

from __future__ import annotations

import json

from homeassistant.core import HomeAssistant

from custom_components.lognotifier.const import (
    ATTR_BLOCKS,
    ATTR_CHANNEL_ID,
    ATTR_CONTENT,
    ATTR_LEVEL,
    ATTR_SOURCE,
    ATTR_TAGS,
    ATTR_TITLE,
    DOMAIN,
    LEVEL_ERROR,
)
from custom_components.lognotifier.diagnostics import (
    async_get_config_entry_diagnostics,
)
from custom_components.lognotifier.services import SERVICE_SEND

from .conftest import BACKUP_TOKEN, SERVICE_TOKEN


async def test_diagnostics_describe_the_channels(
    hass: HomeAssistant, setup_entry
) -> None:
    """Enough to understand a report: channels, counters, rate limit."""
    await hass.services.async_call(
        DOMAIN,
        SERVICE_SEND,
        {ATTR_CHANNEL_ID: "backups", ATTR_CONTENT: "hello"},
        blocking=True,
    )

    data = await async_get_config_entry_diagnostics(hass, setup_entry)

    assert data["domain"] == DOMAIN
    assert data["version"]
    assert {channel["id"] for channel in data["channels"]} == {"backups", "services"}
    backups = next(c for c in data["channels"] if c["id"] == "backups")
    assert backups["unread"] == 1
    assert "rate_limit" in data


async def test_diagnostics_contain_no_token(hass: HomeAssistant, setup_entry) -> None:
    """Not under a key, not in a URL, not as a substring anywhere."""
    data = await async_get_config_entry_diagnostics(hass, setup_entry)

    dumped = json.dumps(data)
    assert BACKUP_TOKEN not in dumped
    assert SERVICE_TOKEN not in dumped
    assert "token" not in dumped.lower()


async def test_diagnostics_contain_no_message_text(
    hass: HomeAssistant, setup_entry
) -> None:
    """Every text field carries a marker, and none of them may come out."""
    await hass.services.async_call(
        DOMAIN,
        SERVICE_SEND,
        {
            ATTR_CHANNEL_ID: "backups",
            ATTR_LEVEL: LEVEL_ERROR,
            ATTR_CONTENT: "s3cret",
            ATTR_TITLE: "s3cret title",
            ATTR_SOURCE: "s3cret source",
            ATTR_TAGS: ["s3cret tag"],
            ATTR_BLOCKS: [
                "s3cret text",
                {"rows": [[{"label": "s3cret label", "value": "s3cret value"}]]},
                {"table": [{"s3cret column": "s3cret cell"}]},
            ],
        },
        blocking=True,
    )

    data = await async_get_config_entry_diagnostics(hass, setup_entry)

    assert "s3cret" not in json.dumps(data)
    channels = {channel["id"]: channel for channel in data["channels"]}
    assert channels["services"]["last_message"] is None
    last = channels["backups"]["last_message"]
    # What is left still tells how the message was built.
    assert last.pop("ts") > 0
    assert last == {
        "id": 1,
        "level": LEVEL_ERROR,
        "format": "markdown",
        "content_length": 6,
        "has_title": True,
        "has_source": True,
        "tag_count": 1,
        "block_types": ["text", "fields", "table"],
    }
