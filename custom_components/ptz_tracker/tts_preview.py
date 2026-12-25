"""Voice preview for the panel: synthesise a short text with the SAME TTS server the alert player uses (the `tts` block
of alerts.json: Wyoming `host:port` or an HTTP endpoint) and hand it back as a small WAV, so the owner can hear it.

Home Assistant free (stdlib; aiohttp only for the HTTP backend, imported lazily), so it is unit-tested without HA.
Nothing here talks to the tracker or MQTT: the TTS server is called directly from Home Assistant (host network).

Bounds (a preview must never become a way to hammer the voice server or flood the websocket):
  * text <= MAX_TEXT characters; placeholders are replaced by a sample name, never evaluated;
  * audio <= MAX_AUDIO_S seconds (longer is cut with a short fade-out and flagged `truncated`);
  * one synthesis at a time and at most MAX_PER_MIN per minute / MIN_INTERVAL_S apart (`PreviewLimiter`);
  * every network call has a timeout; the HTTP reply is read at most MAX_HTTP_BYTES.
Every failure is a normal answer `{"ok": false, "error": <code>, "errors": [...]}` (informational in the panel).
"""
from __future__ import annotations

import array
import asyncio
import base64
import io
import json
import re
import time
import wave
from typing import Any, Awaitable, Callable
from urllib.parse import urlsplit

MAX_TEXT = 300
MAX_AUDIO_S = 12.0
MAX_HTTP_BYTES = 4_000_000
MAX_FRAME = 1_000_000
TIMEOUT_S = 20.0
MIN_INTERVAL_S = 2.0
MAX_PER_MIN = 8
SAMPLE_NAME = "Maria"
VOICE_RX = re.compile(r"^[A-Za-z0-9_.\- ]{1,64}$")
LANG_RX = re.compile(r"^[a-z]{2,3}([_-][A-Za-z]{2,4})?$")
PLACEHOLDER_RX = re.compile(r"\{(\w*)\}")
DEFAULT_WYOMING = "127.0.0.1:10200"   # what the alert player uses when `tts` has no backend


class TtsError(Exception):
    def __init__(self, code: str, message: str, **extra: Any):
        super().__init__(message)
        self.code, self.message, self.extra = code, message, extra

    def answer(self) -> dict:
        return {"ok": False, "error": self.code, "errors": [self.message], **self.extra}


# ------------------------------------------------------------------------------------------------ inputs
def clean_text(text: Any) -> str:
    """Validated, placeholder-free text. `{name}` -> sample name; any other `{x}` -> empty (alert_player semantics)."""
    if not isinstance(text, str):
        raise TtsError("invalid_text", "text must be a string")
    if len(text) > MAX_TEXT:
        raise TtsError("text_too_long", f"text is {len(text)} characters; the preview takes at most {MAX_TEXT}",
                       max=MAX_TEXT)
    t = "".join(" " if ord(c) < 32 else c for c in text)
    t = PLACEHOLDER_RX.sub(lambda m: SAMPLE_NAME if m.group(1) == "name" else "", t)
    t = re.sub(r"\s+", " ", t).strip()
    if not t:
        raise TtsError("empty_text", "there is no text to say")
    return t


def clean_voice(voice: Any, fallback: Any = None) -> str | None:
    v = voice if voice not in (None, "") else fallback
    if v in (None, ""):
        return None
    if not isinstance(v, str) or not VOICE_RX.match(v):
        raise TtsError("invalid_voice", "voice name has characters that are not allowed")
    return v


def clean_lang(lang: Any) -> str | None:
    if lang in (None, ""):
        return None
    if not isinstance(lang, str) or not LANG_RX.match(lang):
        raise TtsError("invalid_lang", "language must look like es or es_MX")
    return lang


def pick_backend(tts_cfg: Any) -> tuple[str, Any]:
    """Same choice as alert_player.synth: `http` wins, else `wyoming` (default 127.0.0.1:10200)."""
    cfg = tts_cfg if isinstance(tts_cfg, dict) else {}
    if cfg.get("http"):
        url = cfg["http"]
        parts = urlsplit(url) if isinstance(url, str) else None
        if not parts or parts.scheme not in ("http", "https") or not parts.hostname:
            raise TtsError("bad_tts_config", "tts.http must be an http(s) URL")
        return "http", url
    addr = cfg.get("wyoming") or DEFAULT_WYOMING
    host, _, port = str(addr).rpartition(":")
    if not host or not port.isdigit() or not 0 < int(port) < 65536:
        raise TtsError("bad_tts_config", "tts.wyoming must be host:port")
    return "wyoming", (host, int(port))


# ------------------------------------------------------------------------------------------------ backends
async def wyoming_fetch(host: str, port: int, text: str, voice: str | None, lang: str | None,
                        timeout: float = TIMEOUT_S, max_pcm: int = 0) -> tuple[bytes, int, int, bool]:
    """Wyoming `synthesize` -> (pcm, rate, width, truncated). Stops reading once `max_pcm` bytes are in."""
    async def run() -> tuple[bytes, int, int, bool]:
        reader, writer = await asyncio.open_connection(host, port)
        try:
            data: dict = {"text": text}
            if voice or lang:
                data["voice"] = {**({"name": voice} if voice else {}), **({"language": lang} if lang else {})}
            body = json.dumps(data).encode()
            writer.write(json.dumps({"type": "synthesize", "data_length": len(body)}).encode() + b"\n" + body)
            await writer.drain()
            pcm, rate, width, cut = bytearray(), 22050, 2, False
            while True:
                line = await reader.readline()
                if not line:
                    break
                hdr = json.loads(line)
                dl, pl = int(hdr.get("data_length") or 0), int(hdr.get("payload_length") or 0)
                if not 0 <= dl <= MAX_FRAME or not 0 <= pl <= MAX_FRAME:
                    raise TtsError("bad_audio", "the voice server sent an oversized frame")
                d = json.loads(await reader.readexactly(dl)) if dl else (hdr.get("data") or {})
                pay = await reader.readexactly(pl) if pl else b""
                if hdr.get("type") in ("audio-start", "audio-chunk"):
                    rate, width = int(d.get("rate", rate)), int(d.get("width", width))
                if hdr.get("type") == "audio-chunk":
                    pcm += pay
                    if max_pcm and len(pcm) >= max_pcm:
                        cut = True
                        break
                if hdr.get("type") == "audio-stop":
                    break
            return bytes(pcm), rate, width, cut
        finally:
            writer.close()
    return await asyncio.wait_for(run(), timeout)


async def http_post(url: str, body: dict, timeout: float = TIMEOUT_S) -> bytes:
    """POST JSON, return the body (at most MAX_HTTP_BYTES). Default HTTP transport (aiohttp ships with HA)."""
    import aiohttp
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=timeout)) as s:
        async with s.post(url, json=body) as r:
            if r.status != 200:
                raise TtsError("tts_http_error", f"the voice server answered HTTP {r.status}")
            buf = bytearray()
            async for chunk in r.content.iter_chunked(65536):
                buf += chunk
                if len(buf) > MAX_HTTP_BYTES:
                    raise TtsError("bad_audio", "the voice server reply is too large")
            return bytes(buf)


def _wav_pcm(raw: bytes) -> tuple[bytes, int, int]:
    try:
        with wave.open(io.BytesIO(raw), "rb") as w:
            if w.getsampwidth() != 2:
                raise TtsError("bad_audio", f"TTS width {w.getsampwidth()} is not supported (16-bit only)")
            ch, sr, frames = w.getnchannels(), w.getframerate(), w.readframes(w.getnframes())
    except (wave.Error, EOFError) as e:
        raise TtsError("bad_audio", f"the voice server did not return a WAV ({e})") from e
    a = array.array("h")
    a.frombytes(frames[: len(frames) - len(frames) % (2 * ch)])
    return (a[::ch] if ch > 1 else a).tobytes(), sr, 2


def to_wav(pcm: bytes, rate: int) -> tuple[bytes, float, bool]:
    """Mono s16 PCM -> (WAV, seconds, truncated): cut at MAX_AUDIO_S with a 0.15 s fade-out."""
    a = array.array("h")
    a.frombytes(pcm[: len(pcm) - len(pcm) % 2])
    if not len(a) or not 4000 <= rate <= 96000:
        raise TtsError("bad_audio", "the voice server returned no usable audio")
    cut = False
    n = int(MAX_AUDIO_S * rate)
    if len(a) > n:
        a, cut = a[:n], True
        f = min(int(0.15 * rate), len(a))
        for i in range(1, f + 1):
            a[-i] = int(a[-i] * (i - 1) / f)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(a.tobytes())
    return buf.getvalue(), len(a) / rate, cut


# ------------------------------------------------------------------------------------------------ rate limit
class PreviewLimiter:
    """One synthesis at a time, MIN_INTERVAL_S apart, MAX_PER_MIN per minute (global: admins are few)."""

    def __init__(self, min_interval: float = MIN_INTERVAL_S, per_min: int = MAX_PER_MIN, clock=time.monotonic):
        self.min_interval, self.per_min, self.clock = min_interval, per_min, clock
        self.stamps: list[float] = []
        self.busy = False

    def acquire(self) -> None:
        now = self.clock()
        self.stamps = [t for t in self.stamps if now - t < 60]
        if self.busy:
            raise TtsError("busy", "another voice preview is still being generated")
        wait = 0.0
        if self.stamps and now - self.stamps[-1] < self.min_interval:
            wait = self.min_interval - (now - self.stamps[-1])
        if len(self.stamps) >= self.per_min:
            wait = max(wait, 60 - (now - self.stamps[0]))
        if wait > 0:
            raise TtsError("rate_limited", f"too many previews: wait {wait:.0f} s", retry_after=round(wait + 0.5))
        self.stamps.append(now)
        self.busy = True

    def release(self) -> None:
        self.busy = False


# ------------------------------------------------------------------------------------------------ entry point
async def preview(tts_cfg: Any, text: Any, voice: Any = None, lang: Any = None, *,
                  limiter: PreviewLimiter | None = None,
                  wyoming: Callable[..., Awaitable[tuple[bytes, int, int, bool]]] = wyoming_fetch,
                  http: Callable[..., Awaitable[bytes]] = http_post) -> dict:
    """Synthesise `text` with the configured backend. Never raises for expected failures: returns `{"ok": false,...}`."""
    try:
        t = clean_text(text)
        cfg = tts_cfg if isinstance(tts_cfg, dict) else {}
        v = clean_voice(voice, cfg.get("voice"))
        lg = clean_lang(lang)
        kind, target = pick_backend(cfg)
        if limiter:
            limiter.acquire()
        try:
            pcm, rate, cut = await _synth(kind, target, t, v, lg, cfg, wyoming, http)
        finally:
            if limiter:
                limiter.release()
        wav, secs, cut2 = to_wav(pcm, rate)
        return {"ok": True, "source": kind, "wav_b64": base64.b64encode(wav).decode(), "seconds": round(secs, 2),
                "rate": rate, "bytes": len(wav), "truncated": cut or cut2, "text_chars": len(t), "max_seconds": MAX_AUDIO_S}
    except TtsError as e:
        return e.answer()
    except asyncio.TimeoutError:
        return {"ok": False, "error": "tts_timeout", "unreachable": True,
                "errors": [f"the voice server did not answer in {TIMEOUT_S:.0f} s"]}
    except (OSError, ValueError, KeyError, EOFError, asyncio.IncompleteReadError) as e:
        name = e.__class__.__name__
        unreachable = isinstance(e, OSError)
        return {"ok": False, "error": "tts_unreachable" if unreachable else "bad_audio", "unreachable": unreachable,
                "errors": [f"{'cannot reach the voice server' if unreachable else 'unexpected reply from the voice server'} ({name})"]}
    except Exception as e:  # noqa: BLE001 - aiohttp.ClientError and friends: still informational, never a crash
        if e.__class__.__module__.startswith("aiohttp"):
            return {"ok": False, "error": "tts_unreachable", "unreachable": True,
                    "errors": [f"cannot reach the voice server ({e.__class__.__name__})"]}
        raise


async def _synth(kind, target, text, voice, lang, cfg, wyoming, http) -> tuple[bytes, int, bool]:
    if kind == "wyoming":
        host, port = target
        max_pcm = int((MAX_AUDIO_S + 1) * 48000 * 2)
        pcm, rate, width, cut = await wyoming(host, port, text, voice, lang, TIMEOUT_S, max_pcm)
        if width != 2:
            raise TtsError("bad_audio", f"TTS width {width} is not supported (16-bit only)")
        return pcm, rate, cut
    body: dict = {"texto": text, "formato": "bytes"}
    if voice:
        body["voz"] = voice
    if cfg.get("rate"):
        body["rate"] = cfg["rate"]
    pcm, rate, _ = _wav_pcm(await http(target, body, TIMEOUT_S))
    return pcm, rate, False
