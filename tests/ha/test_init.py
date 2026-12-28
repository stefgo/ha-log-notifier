"""Setting up and unloading the config entry."""

from __future__ import annotations

import asyncio
import threading
import time
from unittest.mock import patch

import pytest
from homeassistant.config_entries import ConfigEntryDisabler, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.storage import WriteError
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
    flush_store,
)

from custom_components.lognotifier import PURGE_INTERVAL
from custom_components.lognotifier.const import CONF_CHANNELS, DOMAIN, STORAGE_KEY
from custom_components.lognotifier.ingest import ParsedMessage
from custom_components.lognotifier.services import (
    SERVICE_CLEAR,
    SERVICE_MARK_READ,
    SERVICE_SEND,
)

from .conftest import BACKUP_TOKEN, TWO_CHANNELS, channel_options

RENAMED = {**TWO_CHANNELS, **channel_options(name="Renamed")}


async def _send(hass: HomeAssistant, content: str, channel: str = "backups") -> None:
    await hass.services.async_call(
        DOMAIN,
        SERVICE_SEND,
        {"channel_id": channel, "content": content},
        blocking=True,
    )


async def _change_channels(hass: HomeAssistant, entry, channels) -> None:
    hass.config_entries.async_update_entry(entry, options={CONF_CHANNELS: channels})
    await hass.async_block_till_done()


def _publish_old(entry, content: str = "old", channel: str = "backups") -> None:
    """A message past the default age limit — only a sender's own time is."""
    runtime = entry.runtime_data
    runtime.publish(
        runtime.store.channel(channel),
        ParsedMessage(level="ERROR", content=content, ts=time.time() - 40 * 86400),
    )


async def _start_request(client, runtime):
    """A message the view has accepted, with its body still missing."""
    # By hand: the client sends its headers only together with the first data.
    reader, writer = await asyncio.open_connection(client.host, client.port)
    writer.write(
        f"POST /api/{DOMAIN}/ingest/{BACKUP_TOKEN} HTTP/1.1\r\n"
        "Host: test\r\nConnection: close\r\n"
        "Content-Type: text/plain\r\nContent-Length: 4\r\n\r\n".encode()
    )
    # The rate limiter has seen the request, so the view now waits for the body.
    async with asyncio.timeout(5):
        while not runtime.rate_limiter.state():
            await asyncio.sleep(0.01)
    return reader, writer


def _contents(entry, channel: str = "backups") -> list[str]:
    return [m.content for m in entry.runtime_data.store.messages(channel)]


async def test_setup_registers_everything(hass: HomeAssistant, setup_entry) -> None:
    """A set-up entry brings services, entities and the runtime with it."""
    assert setup_entry.state is ConfigEntryState.LOADED
    assert setup_entry.runtime_data is not None

    for service in (SERVICE_SEND, SERVICE_MARK_READ, SERVICE_CLEAR):
        assert hass.services.has_service(DOMAIN, service)

    # One device per channel, and the entities that belong to it.
    assert {channel.id for channel in setup_entry.runtime_data.channels} == {
        "backups",
        "services",
    }
    entities = hass.states.async_entity_ids()
    assert any(entity.startswith("sensor.") for entity in entities)
    assert any(entity.startswith("binary_sensor.") for entity in entities)


async def test_unload_keeps_the_instance_wide_registrations(
    hass: HomeAssistant, setup_entry
) -> None:
    """Unloading takes the platforms down, not the view or the services.

    They belong to the running instance and are reused on the next setup —
    registering them twice is what the DATA_SETUP_DONE flag prevents.
    """
    assert await hass.config_entries.async_unload(setup_entry.entry_id)
    await hass.async_block_till_done()

    assert setup_entry.state is ConfigEntryState.NOT_LOADED
    assert hass.services.has_service(DOMAIN, SERVICE_SEND)


async def test_setup_after_unload_works(hass: HomeAssistant, setup_entry) -> None:
    """A reload must not trip over the registrations of the first setup."""
    assert await hass.config_entries.async_unload(setup_entry.entry_id)
    await hass.async_block_till_done()

    assert await hass.config_entries.async_setup(setup_entry.entry_id)
    await hass.async_block_till_done()
    assert setup_entry.state is ConfigEntryState.LOADED


async def test_changed_channels_reload_the_entry(
    hass: HomeAssistant, setup_entry
) -> None:
    """The update listener reloads, so the entities follow the channels."""
    hass.config_entries.async_update_entry(
        setup_entry, options={CONF_CHANNELS: channel_options()}
    )
    await hass.async_block_till_done()

    assert [channel.id for channel in setup_entry.runtime_data.channels] == ["backups"]


async def test_changed_channels_keep_unsaved_messages(
    hass: HomeAssistant, setup_entry
) -> None:
    """Writes are delayed; a reload must not fall back to the last file."""
    for index in range(3):
        await _send(hass, str(index))
    old = setup_entry.runtime_data
    newest = old.store.last_message("backups").id
    old.mark_read("backups", newest - 1)

    await _change_channels(hass, setup_entry, RENAMED)

    assert setup_entry.runtime_data is not old
    assert _contents(setup_entry) == ["2", "1", "0"]
    store = setup_entry.runtime_data.store
    assert store.last_read_id("backups") == newest - 1
    await _send(hass, "next")
    assert store.last_message("backups").id == newest + 1


async def test_renamed_device_keeps_unsaved_messages(
    hass: HomeAssistant, setup_entry
) -> None:
    """Renaming a device renames the channel, which reloads as well."""
    await _send(hass, "hello")
    registry = dr.async_get(hass)
    device = next(
        device
        for device in dr.async_entries_for_config_entry(registry, setup_entry.entry_id)
        if (DOMAIN, "backups") in device.identifiers
    )
    registry.async_update_device(device.id, name_by_user="Renamed")
    await hass.async_block_till_done()

    assert setup_entry.runtime_data.store.channel("backups").name == "Renamed"
    assert _contents(setup_entry) == ["hello"]


async def test_failed_write_does_not_cost_messages_on_reload(
    hass: HomeAssistant, hass_storage, setup_entry
) -> None:
    """Home Assistant only logs a failed write, so nothing may rely on it."""
    await _send(hass, "hello")
    with patch(
        "homeassistant.helpers.storage.Store._async_write_data",
        side_effect=WriteError("disk full"),
    ):
        await flush_store(setup_entry.runtime_data.store._store)
        await _change_channels(hass, setup_entry, RENAMED)

    assert _contents(setup_entry) == ["hello"]
    await flush_store(setup_entry.runtime_data.store._store)
    saved = hass_storage[STORAGE_KEY]["data"]["channels"]["backups"]["messages"]
    assert [message["content"] for message in saved] == ["hello"]


async def test_message_in_flight_survives_the_reload(
    hass: HomeAssistant, setup_entry, hass_client_no_auth
) -> None:
    """A request accepted before the reload is confirmed after it."""
    client = await hass_client_no_auth()
    old = setup_entry.runtime_data
    reader, writer = await _start_request(client, old)
    await _change_channels(hass, setup_entry, RENAMED)
    assert setup_entry.runtime_data is not old

    writer.write(b"slow")
    status = await reader.readline()
    writer.close()
    assert b" 202 " in status
    assert _contents(setup_entry) == ["slow"]


@pytest.mark.parametrize(
    "channels",
    [
        channel_options("services", name="Services", token="token-services"),
        {**TWO_CHANNELS, **channel_options(enabled=False)},
    ],
    ids=["deleted", "disabled"],
)
async def test_message_in_flight_is_refused_once_the_channel_is_gone(
    hass: HomeAssistant, setup_entry, hass_client_no_auth, channels
) -> None:
    """The body arrives after the channel was deleted or disabled."""
    client = await hass_client_no_auth()
    reader, writer = await _start_request(client, setup_entry.runtime_data)
    await _change_channels(hass, setup_entry, channels)

    writer.write(b"slow")
    status = await reader.readline()
    writer.close()
    assert b" 401 " in status
    store = setup_entry.runtime_data.store
    saved = store._data()["channels"]
    assert ("backups" in saved) == ("backups" in channels)
    assert store.messages("backups") == []


async def test_deleted_channel_takes_its_messages_with_it(
    hass: HomeAssistant, setup_entry
) -> None:
    """Keeping the store across reloads must not keep deleted channels."""
    await _send(hass, "hello")
    await _send(hass, "gone", "services")

    await _change_channels(hass, setup_entry, channel_options())
    await _change_channels(hass, setup_entry, TWO_CHANNELS)

    assert _contents(setup_entry) == ["hello"]
    assert _contents(setup_entry, "services") == []


async def test_new_entry_does_not_inherit_messages(
    hass: HomeAssistant, setup_entry
) -> None:
    """Removing the integration and adding it again starts empty."""
    await _send(hass, "hello")
    await hass.config_entries.async_remove(setup_entry.entry_id)
    entry = MockConfigEntry(domain=DOMAIN, options={CONF_CHANNELS: {}})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    await _change_channels(hass, entry, TWO_CHANNELS)
    assert _contents(entry) == []


async def test_steady_stream_is_saved(
    hass: HomeAssistant, hass_storage, config_entry, monkeypatch
) -> None:
    """With Home Assistant's own timer: no pause between messages is needed."""
    store_module = "custom_components.lognotifier.store"
    monkeypatch.setattr(f"{store_module}.STORAGE_SAVE_DELAY", 0.3)
    monkeypatch.setattr(f"{store_module}.STORAGE_MAX_SAVE_DELAY", 0.6)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    def saved() -> int:
        data = hass_storage.get(STORAGE_KEY, {}).get("data", {"channels": {}})
        return len(data["channels"].get("backups", {}).get("messages", []))

    # Far more often than the delay, so it alone would never run out.
    for index in range(60):
        await _send(hass, str(index))
        await asyncio.sleep(0.03)
        if saved():
            break
    assert saved()


async def test_purge_updates_counters_and_cards(
    hass: HomeAssistant, setup_entry, monkeypatch
) -> None:
    """The timer has to run in the event loop and report what it removed."""
    runtime = setup_entry.runtime_data
    _publish_old(setup_entry)
    await _send(hass, "recent", "services")
    await hass.async_block_till_done()
    assert hass.states.get("sensor.lognotifier_backups_unread").state == "1"

    threads = []
    purge = runtime.store.purge_aged
    monkeypatch.setattr(
        runtime.store,
        "purge_aged",
        lambda: (threads.append(threading.current_thread()), purge())[1],
    )
    events = []
    runtime.subscribe(lambda event, payload: events.append((event, payload)))
    async_fire_time_changed(hass, dt_util.utcnow() + PURGE_INTERVAL)
    await hass.async_block_till_done(wait_background_tasks=True)

    assert threads == [threading.main_thread()]
    assert _contents(setup_entry) == []
    assert hass.states.get("sensor.lognotifier_backups_unread").state == "0"
    # Only the channel that changed is reported.
    assert [(event, data["channel"]["id"]) for event, data in events] == [
        ("channel", "backups")
    ]


async def test_reload_purges_as_well(hass: HomeAssistant, setup_entry) -> None:
    """The interval starts over with every setup and might never elapse."""
    _publish_old(setup_entry)
    await _change_channels(hass, setup_entry, RENAMED)

    assert _contents(setup_entry) == []
    assert hass.states.get("sensor.lognotifier_backups_unread").state == "0"


@pytest.fixture
def quick_save(monkeypatch):
    """Write almost at once; returns a wait that is long enough for it."""
    monkeypatch.setattr("custom_components.lognotifier.store.STORAGE_SAVE_DELAY", 0.05)
    return lambda: asyncio.sleep(0.25)


async def test_removing_deletes_the_messages(
    hass: HomeAssistant, hass_storage, quick_save, setup_entry
) -> None:
    """The file goes, and an unsaved message does not bring it back."""
    await _send(hass, "saved")
    await quick_save()
    assert STORAGE_KEY in hass_storage
    await _send(hass, "not saved yet")

    await hass.config_entries.async_remove(setup_entry.entry_id)
    assert STORAGE_KEY not in hass_storage
    await quick_save()
    assert STORAGE_KEY not in hass_storage


async def test_message_in_flight_does_not_restore_the_file(
    hass: HomeAssistant, hass_storage, quick_save, setup_entry, hass_client_no_auth
) -> None:
    """The view still holds the old store when the body arrives."""
    client = await hass_client_no_auth()
    reader, writer = await _start_request(client, setup_entry.runtime_data)
    await hass.config_entries.async_remove(setup_entry.entry_id)

    writer.write(b"slow")
    assert b"HTTP/1.1" in await reader.readline()
    writer.close()
    await quick_save()
    assert STORAGE_KEY not in hass_storage


async def test_removing_a_disabled_entry_deletes_the_messages(
    hass: HomeAssistant, hass_storage
) -> None:
    """Without a setup there is no store in memory, only the file."""
    hass_storage[STORAGE_KEY] = {"version": 1, "data": {"next_id": 1, "channels": {}}}
    entry = MockConfigEntry(domain=DOMAIN, disabled_by=ConfigEntryDisabler.USER)
    entry.add_to_hass(hass)

    await hass.config_entries.async_remove(entry.entry_id)
    assert STORAGE_KEY not in hass_storage


async def test_removing_waits_for_a_running_write(
    hass: HomeAssistant, hass_storage, setup_entry
) -> None:
    """Otherwise the write would put the file back after it was deleted."""
    store = setup_entry.runtime_data.store._store
    write, started, go_on = store._async_write_data, asyncio.Event(), asyncio.Event()

    async def slow_write(data) -> None:
        started.set()
        await go_on.wait()
        await write(data)

    with patch.object(store, "_async_write_data", slow_write):
        saving = hass.async_create_task(store.async_save({"channels": {}}))
        await started.wait()
        removing = hass.async_create_task(
            hass.config_entries.async_remove(setup_entry.entry_id)
        )
        await asyncio.sleep(0.05)
        go_on.set()
        await asyncio.gather(saving, removing)
    assert STORAGE_KEY not in hass_storage


async def test_new_entry_saves_again(
    hass: HomeAssistant, hass_storage, quick_save, setup_entry
) -> None:
    """The removed store stays silent, the one of a new entry must not."""
    await hass.config_entries.async_remove(setup_entry.entry_id)
    entry = MockConfigEntry(domain=DOMAIN, options={CONF_CHANNELS: TWO_CHANNELS})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)

    await _send(hass, "new")
    await quick_save()
    saved = hass_storage[STORAGE_KEY]["data"]["channels"]["backups"]["messages"]
    assert [message["content"] for message in saved] == ["new"]
