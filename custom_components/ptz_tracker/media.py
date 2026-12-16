"""Alert media for the panel's "History" tab: Frigate thumbnail / snapshot / event clip / export streamed through ONE
admin-only Home Assistant view. Frigate's address and credentials come from the installed Frigate integration and
never reach the browser; the browser uses short-lived signed paths (`authSig`) because <img>/<video> cannot send an
Authorization header. Never log request URLs here: a signed path is a bearer credential while it lives."""
from __future__ import annotations

import logging
import time
from typing import Any

from aiohttp import ClientError, ClientTimeout, web

from . import protocol as P

_LOGGER = logging.getLogger(__name__)
FRIGATE_DOMAIN = "frigate"
KEY_HASS = "hass"                 # aiohttp app key of the HA instance (homeassistant.components.http.const.KEY_HASS)
KEY_HASS_USER = "hass_user"       # set by HA's auth middleware (header token or valid authSig)
CHUNK = 64 * 1024
EXPORTS_TTL_S = 8.0
PASS_HEADERS = ("Content-Length", "Content-Range", "Accept-Ranges", "Last-Modified", "ETag")

try:  # inside Home Assistant
    from homeassistant.components.http import KEY_HASS as _KH, KEY_HASS_USER as _KU, HomeAssistantView
    KEY_HASS, KEY_HASS_USER = _KH, _KU
except ImportError:  # unit tests without Home Assistant
    class HomeAssistantView:  # type: ignore[no-redef]
        requires_auth = True


class FrigateSource:
    """Where Frigate is and how to authenticate, read from the Frigate (HACS) integration's config entry + client.
    Optional: without it the view answers 503 and the panel shows "photos need the Frigate integration"."""

    def __init__(self, url: str, client: Any, verify_ssl: bool, session: Any):
        self.url, self.client, self.verify_ssl, self.session = url.rstrip("/"), client, verify_ssl, session

    async def headers(self) -> dict:
        get = getattr(self.client, "get_auth_headers", None)
        if get is None:
            return {}
        try:
            h = await get()
        except Exception as e:  # noqa: BLE001 - a login hiccup must not crash the view
            _LOGGER.debug("frigate auth headers failed: %s", type(e).__name__)
            return {}
        return dict(h or {})

    async def get(self, path: str, extra: dict | None = None, timeout: float = 30.0):
        return await self.session.get(f"{self.url}/{path}", headers={**(extra or {}), **await self.headers()},
                                      ssl=None if self.verify_ssl else False, allow_redirects=False,
                                      timeout=ClientTimeout(total=None, sock_connect=10, sock_read=timeout))

    async def get_json(self, path: str) -> tuple[int, Any]:
        try:
            r = await self.get(path, timeout=10.0)
        except (ClientError, TimeoutError) as e:
            _LOGGER.debug("frigate %s failed: %s", path.split("/")[1] if "/" in path else path, type(e).__name__)
            return 0, None
        async with r:
            if r.status != 200:
                return r.status, None
            try:
                return 200, await r.json(content_type=None)
            except ValueError:
                return 0, None


def frigate_source(hass: Any) -> FrigateSource | None:
    """First loaded Frigate integration entry (URL from its config entry, auth from its client)."""
    data = hass.data.get(FRIGATE_DOMAIN) if isinstance(getattr(hass, "data", None), dict) else None
    if not isinstance(data, dict):
        return None
    try:
        entries = hass.config_entries.async_entries(FRIGATE_DOMAIN)
    except Exception:  # noqa: BLE001
        return None
    for e in entries:
        d = data.get(e.entry_id)
        url = (e.data or {}).get("url")
        if isinstance(d, dict) and d.get("client") is not None and isinstance(url, str) and url:
            from homeassistant.helpers.aiohttp_client import async_get_clientsession
            verify = bool((e.data or {}).get("validate_ssl", True))
            return FrigateSource(url, d["client"], verify, async_get_clientsession(hass, verify_ssl=verify))
    return None


class ExportCache:
    """`GET /api/exports` once every few seconds for all the states the panel asks about."""

    def __init__(self):
        self.at, self.records = 0.0, None

    async def states(self, src: FrigateSource, ids: list) -> dict:
        if not ids:
            return {}
        if self.records is None or time.monotonic() - self.at > EXPORTS_TTL_S:
            code, recs = await src.get_json("api/exports")
            self.records = recs if code == 200 and isinstance(recs, list) else None
            self.at = time.monotonic()
        return P.export_states(self.records, ids)


async def serve_media(request: Any, src: FrigateSource | None, kind: str, ident: str) -> web.StreamResponse:
    """Admin check, closed path map, Range pass-through, chunked streaming (the clip never sits in HA's memory)."""
    user = request.get(KEY_HASS_USER) if hasattr(request, "get") else None
    if user is None or not getattr(user, "is_admin", False):
        return web.Response(status=403, text="admin only")
    if kind not in P.MEDIA_KINDS:
        return web.Response(status=404)
    try:
        ident = P.check_media_id(ident)
        dl = request.query.get("dl") or None
        headers = P.media_headers(kind, dl)
    except ValueError:
        return web.Response(status=400, text="bad request")
    if src is None:
        return web.Response(status=503, text="the Frigate integration is not loaded", headers=headers)
    if kind == "export":
        code, rec = await src.get_json(f"api/exports/{ident}")
        state = P.export_state(code, rec)
        if state != "ready":
            return web.json_response({"state": state}, headers=headers,
                                     status={"processing": 409, "expired": 410}.get(state, 502))
        path = P.export_file_path(rec)
    else:
        path = P.frigate_event_path(kind, ident)
    extra = {"Range": request.headers["Range"]} if request.headers.get("Range") else {}
    try:
        up = await src.get(path, extra)
    except (ClientError, TimeoutError) as e:
        _LOGGER.debug("frigate media %s failed: %s", kind, type(e).__name__)
        return web.Response(status=502, headers=headers)
    async with up:
        if up.status in (404, 410):
            return web.Response(status=404, headers=headers)
        if up.status == 416:
            return web.Response(status=416, headers=headers)
        if up.status not in (200, 206):
            return web.Response(status=502, headers=headers)
        ctype = (up.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if ctype not in P.MEDIA_CONTENT_TYPES:
            ctype = "application/octet-stream"
        resp = web.StreamResponse(status=up.status, headers={**headers, "Content-Type": ctype})
        for h in PASS_HEADERS:
            if up.headers.get(h):
                resp.headers[h] = up.headers[h]
        if kind != "thumb":
            resp.headers.setdefault("Accept-Ranges", "bytes")
        await resp.prepare(request)
        try:
            async for chunk in up.content.iter_chunked(CHUNK):
                await resp.write(chunk)
        except (ClientError, ConnectionResetError, TimeoutError):
            pass   # the viewer closed the player / seeked: normal for video
        await resp.write_eof()
        return resp


class MediaView(HomeAssistantView):
    url = P.MEDIA_URL + "/{kind}/{ident}"
    name = "api:ptz_tracker:media"
    requires_auth = True           # header token OR a valid signed path; 401 otherwise (HA middleware)

    async def get(self, request, kind: str, ident: str):
        hass = request.app[KEY_HASS]
        return await serve_media(request, frigate_source(hass), kind, ident)
