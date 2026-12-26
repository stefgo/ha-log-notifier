"""The push blueprint, run as a real automation.

It is not part of the integration package, but it is what turns a message into
a push — and nothing in it fails loudly when it stops doing that.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import pytest
import voluptuous as vol
from homeassistant.components.notify.const import NOTIFY_SERVICE_SCHEMA
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.setup import async_setup_component

from custom_components.lognotifier.const import DOMAIN
from custom_components.lognotifier.services import SERVICE_SEND

BLUEPRINT = (
    Path(__file__).parents[2]
    / "blueprints/automation/lognotifier/push_notification.yaml"
)
#: Quiet hours that never apply, whatever time the test runs at.
AWAKE = {"quiet_levels": ["ERROR", "WARNING", "INFO", "TRACE"]}


@pytest.fixture
def pushes() -> list[tuple[str, str]]:
    """Every push that was delivered, as (service, message)."""
    return []


@pytest.fixture
def add_service(hass: HomeAssistant, pushes):
    """Register a notify service, working or raising ``error``."""

    def add(name: str, error: Exception | None = None) -> None:
        async def handle(call: ServiceCall) -> None:
            if error is not None:
                raise error
            pushes.append((call.service, call.data["message"]))

        hass.services.async_register(
            "notify", name, handle, schema=NOTIFY_SERVICE_SCHEMA
        )

    return add


@pytest.fixture
def automation(hass: HomeAssistant, runtime, tmp_path):
    """Set up an automation from the blueprint."""

    async def setup(services: list[str], **inputs: Any) -> None:
        hass.config.config_dir = str(tmp_path)
        target = tmp_path / "blueprints/automation/lognotifier"
        target.mkdir(parents=True)
        shutil.copy(BLUEPRINT, target)
        config = {
            "alias": "push",
            "use_blueprint": {
                "path": "lognotifier/push_notification.yaml",
                "input": {"notify_services": services, **inputs},
            },
        }
        assert await async_setup_component(hass, "automation", {"automation": config})
        await hass.async_block_till_done()
        assert hass.states.get("automation.push").state == "on"

    return setup


async def _send(hass: HomeAssistant, content: str = "hello", **data: Any) -> None:
    await hass.services.async_call(
        DOMAIN,
        SERVICE_SEND,
        {"channel_id": "backups", "content": content, "level": "ERROR", **data},
        blocking=True,
    )
    await hass.async_block_till_done()


async def test_levels_and_channels_are_selections(
    hass: HomeAssistant, automation, add_service, pushes
) -> None:
    """Only the selected levels of the selected channels are pushed."""
    add_service("phone")
    await automation(["phone"], channels=["backups"], levels=["WARNING"], **AWAKE)

    await _send(hass, "level", level="ERROR")
    await _send(hass, "channel", level="WARNING", channel_id="services")
    await _send(hass, "both", level="WARNING")

    assert pushes == [("phone", "both")]


@pytest.mark.parametrize(
    "error",
    [HomeAssistantError("offline"), vol.Invalid("refused"), None],
    ids=["fails", "refuses", "missing"],
)
async def test_a_broken_service_does_not_stop_the_others(
    hass: HomeAssistant, automation, add_service, pushes, error: Exception | None
) -> None:
    """Neither one that fails nor one that no longer exists."""
    add_service("first")
    add_service("last")
    if error is not None:
        add_service("broken", error)
    await automation(["first", "broken", "last"], **AWAKE)

    await _send(hass)

    assert sorted(pushes) == [("first", "hello"), ("last", "hello")]


async def test_more_services_than_branches(
    hass: HomeAssistant, automation, add_service, pushes
) -> None:
    """The number of branches is no limit to the number of services."""
    services = [f"phone_{index}" for index in range(23)]
    for service in services:
        add_service(service)
    await automation(services, **AWAKE)

    await _send(hass)

    assert sorted(service for service, _ in pushes) == sorted(services)


@pytest.mark.parametrize(
    ("start", "end", "now", "delivered"),
    [
        ("22:00:00", "07:00:00", "23:30:00", False),
        ("22:00:00", "07:00:00", "06:59:59", False),
        ("22:00:00", "07:00:00", "12:00:00", True),
        ("12:00:00", "14:00:00", "13:00:00", False),
        ("12:00:00", "14:00:00", "14:00:00", True),
        # The same time twice: no quiet hours, not quiet around the clock.
        ("00:00:00", "00:00:00", "00:00:00", True),
        ("00:00:00", "00:00:00", "13:00:00", True),
    ],
)
async def test_quiet_hours(
    hass: HomeAssistant,
    automation,
    add_service,
    pushes,
    freezer,
    start: str,
    end: str,
    now: str,
    delivered: bool,
) -> None:
    """Without an exempted level nothing gets through during quiet hours."""
    await hass.config.async_set_time_zone("UTC")
    add_service("phone")
    await automation(["phone"], quiet_levels=[], quiet_start=start, quiet_end=end)
    freezer.move_to(f"2026-12-26 {now}+00:00")

    await _send(hass)

    assert bool(pushes) is delivered


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ("```\ndisk full\n```", "disk full"),
        ("```json\n[1, 2]\n```", "[1, 2]"),
        # Without a line break the first word is not a language.
        ("```rm failed```", "rm failed"),
        ("before ```code``` after", "before   after"),
        ("**bold**", "bold"),
    ],
)
async def test_message_text(
    hass: HomeAssistant, automation, add_service, pushes, content: str, message: str
) -> None:
    """Code is left out — unless there is nothing else to say."""
    add_service("phone")
    await automation(["phone"], **AWAKE)

    await _send(hass, content)

    assert pushes == [("phone", message)]
