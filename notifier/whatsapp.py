"""Optional WhatsApp sender for the notifiers (stdlib only). Nothing is hard-coded: recipient and
credentials come from the environment / a secrets file outside the repo.

Backends (NOTIFY_BACKEND):
  evolution    Evolution API v2: POST {EVOLUTION_URL}/message/sendText|sendMedia/{EVOLUTION_INSTANCE}
               header `apikey: EVOLUTION_API_KEY`. Recipient NOTIFY_TO (digits with country code).
  skill        legacy path: an `evolution.py` helper module in WA_SKILL_DIR with api_key()/
               recipient_jid()/mexican_number()/call()/INSTANCE, secrets in WA_SECRETS_FILE.
  stdout       print what would be sent (default when nothing is configured; for tests/dry runs).
Every function returns the provider message id or None; it never logs the recipient or keys.
"""
from __future__ import annotations

import base64
import importlib.util
import json
import mimetypes
import os
import sys
import urllib.request
from pathlib import Path


def _backend(env) -> str:
    b = env.get("NOTIFY_BACKEND")
    if b:
        return b
    if env.get("EVOLUTION_URL") and env.get("EVOLUTION_API_KEY"):
        return "evolution"
    return "stdout"


def _digits(num: str) -> str:
    return "".join(ch for ch in str(num) if ch.isdigit())


def _evolution(env, path: str, payload: dict) -> dict:
    url = env["EVOLUTION_URL"].rstrip("/") + f"{path}/{env['EVOLUTION_INSTANCE']}"
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "apikey": env["EVOLUTION_API_KEY"]})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read() or b"{}")


def _skill(env):
    d = Path(os.path.expanduser(env.get("WA_SKILL_DIR", "")))
    spec = importlib.util.spec_from_file_location("wa_skill_evolution", d / "evolution.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    key = mod.api_key(Path(os.path.expanduser(env["WA_SECRETS_FILE"])))
    jid = mod.recipient_jid(key, mod.mexican_number(env["NOTIFY_TO"]))
    return mod, key, jid.split("@")[0]


def _msg_id(res: dict) -> str | None:
    k = (res or {}).get("key") or {}
    return k.get("id") if k.get("fromMe", True) else None


def send_text(text: str, env=None) -> str | None:
    env = env if env is not None else os.environ
    b = _backend(env)
    if b == "stdout":
        print(json.dumps({"whatsapp_text": text}, ensure_ascii=False), file=sys.stderr)
        return None
    if b == "skill":
        mod, key, num = _skill(env)
        return _msg_id(mod.call(key, f"/message/sendText/{mod.INSTANCE}", {"number": num, "text": text,
                                                                         "linkPreview": False}))
    return _msg_id(_evolution(env, "/message/sendText", {"number": _digits(env["NOTIFY_TO"]), "text": text,
                                                         "linkPreview": False}))


def send_media(path, caption: str = "", env=None) -> str | None:
    """Image or video (mp4/jpg/png) with caption."""
    env = env if env is not None else os.environ
    path = Path(path)
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    kind = "video" if mime.startswith("video/") else "image" if mime.startswith("image/") else "document"
    b = _backend(env)
    if b == "stdout":
        print(json.dumps({"whatsapp_media": path.name, "mediatype": kind, "caption": caption}, ensure_ascii=False),
              file=sys.stderr)
        return None
    payload = {"mediatype": kind, "mimetype": mime, "fileName": path.name, "caption": caption,
               "media": base64.b64encode(path.read_bytes()).decode()}
    if b == "skill":
        mod, key, num = _skill(env)
        return _msg_id(mod.call(key, f"/message/sendMedia/{mod.INSTANCE}", {"number": num, **payload}))
    return _msg_id(_evolution(env, "/message/sendMedia", {"number": _digits(env["NOTIFY_TO"]), **payload}))
