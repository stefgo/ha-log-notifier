"""What the README tells people to copy has to work.

Entity IDs in it were wrong for months and an example never fired: a template
or an automation naming an unknown entity does nothing, without an error.
"""

from __future__ import annotations

import re
from pathlib import Path

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from homeassistant.util.yaml import parse_yaml

from custom_components.lognotifier.const import DOMAIN
from custom_components.lognotifier.services import SERVICE_MARK_READ, SERVICE_SEND

README = (Path(__file__).parents[2] / "README.md").read_text(encoding="utf-8")


def test_the_entity_ids_exist(hass: HomeAssistant, setup_entry) -> None:
    """Every entity named in the README is one the integration creates."""
    named = {
        entity_id.replace("<channel_id>", "backups")
        for entity_id in re.findall(r"\b(?:binary_)?sensor\.[a-z0-9_<>]+", README)
    }
    created = {
        entity.entity_id
        for entity in er.async_entries_for_config_entry(
            er.async_get(hass), setup_entry.entry_id
        )
    }
    assert named - created == set()
    # Both tables are complete: three per channel and three for the totals.
    assert len(named) == 6


async def test_the_example_automation_reports_errors(
    hass: HomeAssistant, setup_entry
) -> None:
    """Run the automation as printed, through everything it promises."""
    examples = [
        block
        for block in re.findall(r"```yaml\n(.*?)```", README, re.DOTALL)
        if "notify.mobile_app_phone" in block
    ]
    assert len(examples) == 1

    pushes: list[str] = []

    async def notify(call: ServiceCall) -> None:
        pushes.append(call.data["message"])

    hass.services.async_register("notify", "mobile_app_phone", notify)
    config = {"alias": "example", **parse_yaml(examples[0])}
    assert await async_setup_component(hass, "automation", {"automation": config})

    async def pushed_after(*levels: str) -> list[str]:
        """Start with everything read, then send one message per level."""
        await hass.services.async_call(DOMAIN, SERVICE_MARK_READ, {}, blocking=True)
        await hass.async_block_till_done()
        pushes.clear()
        for level in levels:
            await hass.services.async_call(
                DOMAIN,
                SERVICE_SEND,
                {"channel_id": "backups", "content": "x", "level": level},
                blocking=True,
            )
            await hass.async_block_till_done()
        return list(pushes)

    assert await pushed_after("INFO") == []
    assert await pushed_after("ERROR") == ["1 unread messages in 1 channels"]
    assert await pushed_after("INFO", "ERROR") == ["2 unread messages in 1 channels"]
    assert len(await pushed_after("ERROR", "ERROR")) == 1

    # An error that is still unread is not reported again by a reload.
    pushes.clear()
    assert await hass.config_entries.async_reload(setup_entry.entry_id)
    await hass.async_block_till_done()
    assert pushes == []
