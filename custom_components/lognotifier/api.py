"""HTTP ingest: one URL per channel, protected by the channel token."""

from __future__ import annotations

import hmac
import logging

from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.core import HomeAssistant

from .const import DOMAIN, MAX_BODY_BYTES
from .ingest import PayloadError, parse_body
from .models import Channel
from .runtime import LogNotifierRuntime

_LOGGER = logging.getLogger(__name__)

INGEST_URL = f"/api/{DOMAIN}/ingest/{{token}}"


def ingest_url(token: str) -> str:
    """The ingest URL of a token (for the config flow and README examples)."""
    return f"/api/{DOMAIN}/ingest/{token}"


async def _read_body(request: web.Request) -> bytes:
    """The whole body, but at most one byte more than allowed.

    A single ``read(n)`` returns what has arrived so far, not ``n`` bytes: a
    body sent in several pieces would be cut off after the first one.
    """
    body = bytearray()
    while len(body) <= MAX_BODY_BYTES:
        chunk = await request.content.read(MAX_BODY_BYTES + 1 - len(body))
        if not chunk:
            break
        body += chunk
    return bytes(body)


class LogNotifierIngestView(HomeAssistantView):
    """Accepts messages from foreign services.

    Deliberately without HA authentication: the token in the path identifies
    and authorizes exactly one channel — just like a Discord webhook. A token
    that leaks therefore only costs that channel, not Home Assistant as a
    whole.
    """

    url = INGEST_URL
    name = f"api:{DOMAIN}:ingest"
    requires_auth = False

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    def _runtime(self) -> LogNotifierRuntime | None:
        entries = self.hass.config_entries.async_entries(DOMAIN)
        for entry in entries:
            runtime = getattr(entry, "runtime_data", None)
            if isinstance(runtime, LogNotifierRuntime):
                return runtime
        return None

    def _reject_token(self, request: web.Request) -> web.Response:
        """The answer to a token that opens no channel.

        No hint about whether the token exists and only the channel is
        disabled — and the token itself does not belong in the log.
        """
        _LOGGER.warning(
            "Rejected ingest with unknown or disabled token from %s",
            request.remote,
        )
        return self.json_message("Unknown token", 401)

    @staticmethod
    def _match_channel(runtime: LogNotifierRuntime, token: str) -> Channel | None:
        """Token → channel, in constant time per candidate.

        As bytes: ``compare_digest`` refuses text that is not plain ASCII, and
        anybody can put an umlaut into the URL.
        """
        sent = token.encode("utf-8", "surrogatepass")
        for channel in runtime.channels:
            if channel.token and hmac.compare_digest(
                channel.token.encode("utf-8"), sent
            ):
                return channel
        return None

    async def post(self, request: web.Request, token: str) -> web.Response:
        """Accept a message."""
        runtime = self._runtime()
        if runtime is None:
            return self.json_message("Integration not ready", 503)

        channel = self._match_channel(runtime, token)
        if channel is None or not channel.enabled:
            return self._reject_token(request)

        if not runtime.rate_limiter.allow(channel.id):
            _LOGGER.warning("Channel %s is over the rate limit", channel.id)
            return self.json_message("Too many messages", 429)

        if (
            request.content_length is not None
            and request.content_length > MAX_BODY_BYTES
        ):
            return self.json_message("Message too large", 413)
        raw = await _read_body(request)
        if len(raw) > MAX_BODY_BYTES:
            return self.json_message("Message too large", 413)

        # The body may take its time. A channel deleted meanwhile would come
        # back to life in the storage with this message.
        channel = runtime.store.channel(channel.id)
        if channel is None or not channel.enabled:
            return self._reject_token(request)

        query = request.query
        try:
            parsed = parse_body(
                raw,
                is_json=(request.content_type or "").lower() == "application/json",
                default_level=query.get("level"),
                default_source=query.get("source"),
                default_title=query.get("title"),
            )
        except PayloadError as err:
            return self.json_message(str(err), 400)

        message = runtime.publish(channel, parsed)
        return self.json(
            {"id": message.id, "channel": channel.id, "level": message.level},
            status_code=202,
        )
