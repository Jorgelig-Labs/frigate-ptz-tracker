"""tracker.json loading: profiles + per-camera overrides + v2 compatibility (stdlib only, no I/O but files).

    {
      "profiles_dir": "/profiles",           # optional; default: $PTZ_PROFILES_DIR, ../profiles, /app/profiles
      "topic_prefix": "petcam",              # MQTT prefix of THIS service (v2: petcam; new installs: ptz)
      "frigate_topic_prefix": "frigate",
      "defaults": {...},                      # optional: applied to every camera (after the profile)
      "cameras": [
        {"name": "cam1", "profile": "pets", "step_pan": 4.0, "geofence": {...}},
        {"name": "street", "profile": "vehicles", "targets": [{"label": "car", "priority": 2}]}
      ]
    }

Precedence per camera:  built-in defaults < profile < "defaults" < camera keys.
Lists (targets, waypoints, labels) are replaced, never merged.

Protocols: `"profile"` may also be a LIST, e.g. `["pets", "people"]`. The FIRST profile is the base (all its keys
apply); every further profile only ADDS its targets (each keeps that profile's min_score/min_area) and, if it follows
people, its person policy (`person_policy: follow`, its labels leave `privacy_labels`). The camera still needs its own
`allow_person_tracking: true`. Tune or drop an inherited target with `target_overrides`
(`{"person": {"priority": 5}, "cat": null}`). `"defaults"` is the site-wide layer shared by every camera. A v2 config (no profile, `labels`,
`min_score`, `privacy_labels`) loads unchanged and behaves exactly as v2.
"""
from __future__ import annotations

import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PROFILE_META = ("_comment", "comment", "why", "description", "name")
TOP_KEYS = {"profiles_dir", "topic_prefix", "tracker_topic_prefix", "frigate_topic_prefix", "map_dir", "defaults",
            "cameras", "_comment", "comment", "watchdog", "site", "zone_alerts", "config_service"}


def profile_dirs(cfg: dict, env: dict) -> list[str]:
    out = []
    for d in (cfg.get("profiles_dir"), env.get("PTZ_PROFILES_DIR"), os.path.join(os.path.dirname(HERE), "profiles"),
              os.path.join(HERE, "profiles"), "/app/profiles"):
        if d and d not in out:
            out.append(d)
    return out


def load_profile(name: str, dirs: list[str]) -> dict:
    for d in dirs:
        path = os.path.join(d, f"{name}.json")
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                raw = json.load(f)
            cam = raw.get("camera", raw)
            return {k: v for k, v in cam.items() if k not in PROFILE_META}
    raise FileNotFoundError(f"profile {name!r} not found in {dirs}")


def compose_profiles(names: list[str], dirs: list[str]) -> dict:
    """First profile = base; the others only add targets (with their own filters) and their person policy."""
    base = dict(load_profile(names[0], dirs))
    targets = list(base.get("targets") or [])
    seen = {(x if isinstance(x, str) else x["label"]) for x in targets}
    for name in names[1:]:
        extra = load_profile(name, dirs)
        for tg in extra.get("targets") or []:
            tg = {"label": tg} if isinstance(tg, str) else dict(tg)
            if tg["label"] in seen:
                raise ValueError(f"profiles {names}: target {tg['label']!r} comes from two profiles")
            for k in ("min_score", "min_area"):   # keep the protocol's own filters for its targets
                if tg.get(k) is None and extra.get(k) is not None:
                    tg[k] = extra[k]
            targets.append(tg)
            seen.add(tg["label"])
        if extra.get("person_policy") == "follow":
            base["person_policy"] = "follow"
        base["privacy_labels"] = [lbl for lbl in base.get("privacy_labels", []) if lbl not in seen]
    base["targets"] = targets
    return base


def resolve_camera(raw: dict, defaults: dict, dirs: list[str], origins: dict | None = None) -> dict:
    """Merge built-in < profile(s) < defaults < camera. `origins` (optional) receives key -> where it came from."""
    merged: dict = {}
    prof = raw.get("profile") or defaults.get("profile")
    names = [prof] if isinstance(prof, str) else list(prof or [])
    if names:
        layer = compose_profiles(names, dirs) if len(names) > 1 else load_profile(names[0], dirs)
        merged.update(layer)
        if origins is not None:
            origins.update({k: "profile:" + "+".join(names) for k in layer})
    d = {k: v for k, v in defaults.items() if k != "profile"}
    merged.update(d)
    if origins is not None:
        origins.update({k: "defaults" for k in d})
    merged.update(raw)
    if origins is not None:
        origins.update({k: "camera" for k in raw})
    if names:
        merged["profile"] = prof
    # a v2 camera that only sets `labels` must not inherit the profile's `targets`
    if "labels" in raw and "targets" not in raw:
        merged.pop("targets", None)
    return merged


def resolve(cfg: dict, env: dict | None = None) -> dict:
    """Return a copy of `cfg` whose cameras are fully resolved raw dicts (ready for CameraConfig.from_dict)."""
    env = env if env is not None else dict(os.environ)
    extra = set(cfg) - TOP_KEYS
    if extra:
        raise ValueError(f"tracker config: unknown top-level keys {sorted(extra)}")
    dirs = profile_dirs(cfg, env)
    defaults = cfg.get("defaults") or {}
    out = dict(cfg)
    out["cameras"] = [resolve_camera(c, defaults, dirs) for c in cfg.get("cameras", [])]
    out["topic_prefix"] = cfg.get("topic_prefix") or cfg.get("tracker_topic_prefix") or "petcam"
    return out


def load(path: str, env: dict | None = None) -> dict:
    with open(path, encoding="utf-8") as f:
        return resolve(json.load(f), env)
