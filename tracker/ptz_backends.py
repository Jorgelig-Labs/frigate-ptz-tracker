"""Pluggable PTZ motor backends (stdlib only). Selected per camera with `"ptz_backend"`.

Common interface (what the service needs):

  step(cam, direction) -> MoveResult   one fixed step + explicit stop; `after` = pose read back (or None)
  stop(cam)                            stop the motor (always safe to call)
  listen(cam, seconds, box)            optional passive pose listener (external-move detection);
                                       backends without push messages append nothing
  overlaps(cam, t0, t1)                True if one of OUR commands overlapped [t0, t1]
  reads_pose                           True if the backend can read the absolute pose

Backends:
  xiaomi_miss  Xiaomi cameras (c301/046a01 tested) through the patched go2rtc (/api/xiaomi/ptz + /motor).
               Pose in firmware motor units 0..~101.
  onvif        Generic ONVIF PTZ (V380/V360 Pro family and most cheap Chinese PTZ cams *if* their
               firmware exposes ONVIF PTZ - por verificar en hardware). ContinuousMove(+Stop) or
               RelativeMove; pose from GetStatus when the camera reports it, mapped from [-1, 1] to 0..100
               so the same geofence units apply. Without GetStatus position the controller dead-reckons
               (pose_source=estimated, uncertainty grows) exactly like a Xiaomi step without reply.
  sim          In-memory simulated motor (tests, dry runs of a config without hardware).
"""
from __future__ import annotations

import base64
import datetime as _dt
import hashlib
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

POS_RE = re.compile(r'"angle"\s*:\s*(-?[\d.]+)\s*,\s*"elevation"\s*:\s*(-?[\d.]+)')
MOTOR_STATE_PREFIX = b"\x00\x00\x01\x13"
DIRECTIONS = ("left", "right", "up", "down")


# --------------------------------------------------------------------------- shared
def parse_pos(blob: str | None) -> tuple[float, float] | None:
    """Last {"angle":X,"elevation":Y} in a text or hex blob (hex may start with 00000113)."""
    if not blob:
        return None
    found = None
    for m in POS_RE.finditer(blob):
        found = (float(m.group(1)), float(m.group(2)))
    if found:
        return found
    h = blob.strip()
    if re.fullmatch(r"[0-9a-fA-F]+", h) and len(h) % 2 == 0:
        try:
            raw = bytes.fromhex(h)
        except ValueError:
            return None
        if raw.startswith(MOTOR_STATE_PREFIX):
            raw = raw[4:]
        if b"{" in raw:
            return parse_pos(raw.decode("utf-8", "ignore"))
    return None


def pose_from_reply(reply: dict | None) -> tuple[float, float] | None:
    if not reply:
        return None
    if "angle" in reply and "elevation" in reply:
        try:
            return float(reply["angle"]), float(reply["elevation"])
        except (TypeError, ValueError):
            pass
    for key in ("reply", "hex", "stop"):
        pos = parse_pos(str(reply.get(key) or ""))
        if pos:
            return pos
    return None


def poses_from_box(box: list) -> list:
    """Poses in the messages of /api/xiaomi/motor. The camera labels its state pushes 0x1001 (hex payload
    starts 00000113), replies 0x113/0x114; so accept ANY message that carries {"angle","elevation"}."""
    return [p for c, p in box if c != "err" and p]


class MoveResult:
    def __init__(self, direction: str, before=None, after=None, limit=False, error=None, seen=0, dur=0.0):
        self.direction, self.before, self.after = direction, before, after
        self.limit, self.error, self.seen, self.duration = limit, error, seen, dur

    def as_dict(self) -> dict:
        return {"dir": self.direction, "before": self.before, "after": self.after, "limit": self.limit,
                "error": self.error, "msgs": self.seen, "dur": round(self.duration, 2)}


class PTZBackend:
    name = "base"
    reads_pose = False

    def __init__(self):
        self.cmd_window: dict[str, tuple[float, float]] = {}   # cam -> (start, end) of our last command

    def overlaps(self, cam: str, t0: float, t1: float) -> bool:
        w = self.cmd_window.get(cam)
        return bool(w) and w[0] <= t1 and w[1] >= t0

    def step(self, cam: str, direction: str, scale: float = 1.0) -> MoveResult:  # pragma: no cover - interface
        """One step; scale < 1 shortens the command (v4 tilt_edge_scale)."""
        raise NotImplementedError

    def stop(self, cam: str) -> None:  # pragma: no cover - interface
        raise NotImplementedError

    def listen(self, cam: str, seconds: int, box: list) -> None:
        """Default: no push channel. Sleep so a monitor loop does not spin."""
        time.sleep(seconds)

    # v2 name used by the passive monitor
    def _listen(self, cam: str, seconds: int, box: list) -> None:
        self.listen(cam, seconds, box)


# --------------------------------------------------------------------------- Xiaomi (go2rtc patched)
class XiaomiMissBackend(PTZBackend):
    """One command = one fixed step. Reads the pose from a parallel motor listener + the reply."""
    name = "xiaomi_miss"
    reads_pose = True

    def __init__(self, base: str, step_ms: int = 300):
        super().__init__()
        self.base = base.rstrip("/")
        self.step_ms = step_ms

    def _http(self, url: str, method: str = "GET", timeout: float = 20.0) -> bytes:
        req = urllib.request.Request(url, method=method, data=b"" if method == "POST" else None)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()

    def listen(self, cam: str, seconds: int, box: list) -> None:
        try:
            q = urllib.parse.urlencode({"src": cam, "seconds": seconds})
            data = json.loads(self._http(f"{self.base}/api/xiaomi/motor?{q}", timeout=seconds + 15))
            for m in data.get("messages", []):
                box.append((m.get("cmd", ""), parse_pos(m.get("text", "")) or parse_pos(m.get("hex", ""))))
        except Exception as e:  # noqa: BLE001
            box.append(("err", str(e)))

    def stop(self, cam: str) -> None:
        self.cmd_window[cam] = (time.time(), time.time() + 2)
        try:
            q = urllib.parse.urlencode({"src": cam, "dir": "stop"})
            self._http(f"{self.base}/api/xiaomi/ptz?{q}", "POST", 15)
        except Exception:  # noqa: BLE001
            pass

    def step(self, cam: str, direction: str, scale: float = 1.0) -> MoveResult:
        t0 = time.time()
        self.cmd_window[cam] = (t0, t0 + 30)
        try:
            return self._step(cam, direction, t0, scale)
        finally:
            self.cmd_window[cam] = (t0, time.time() + 2)   # +2 s: late pushes of our own move are ours

    def _step(self, cam: str, direction: str, t0: float, scale: float = 1.0) -> MoveResult:
        box: list = []
        th = threading.Thread(target=self.listen, args=(cam, 5, box), daemon=True)
        th.start()
        time.sleep(0.3)
        reply, err = None, None
        try:
            q = urllib.parse.urlencode({"src": cam, "dir": direction, "ms": max(80, int(self.step_ms * scale))})
            reply = json.loads(self._http(f"{self.base}/api/xiaomi/ptz?{q}", "POST", 20) or b"{}")
        except Exception as e:  # noqa: BLE001
            err = str(e)
        # explicit stop after EVERY step, success or error: a step is a timed move, and a motor that keeps
        # drifting past the centred position leaves the subject half out of frame
        self.stop(cam)
        th.join(timeout=25)
        poses = poses_from_box(box)
        saw_ack = any(c == "0x114" for c, _ in box)
        after = poses[-1] if poses else pose_from_reply(reply)
        before = poses[0] if len(poses) >= 2 else None
        limit = after is None and saw_ack
        return MoveResult(direction, before, after, limit, err, len(box), time.time() - t0)


Motor = XiaomiMissBackend   # v2 name


# --------------------------------------------------------------------------- ONVIF
SOAP_ENV = ('<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope" '
            'xmlns:tptz="http://www.onvif.org/ver20/ptz/wsdl" xmlns:trt="http://www.onvif.org/ver10/media/wsdl" '
            'xmlns:tt="http://www.onvif.org/ver10/schema">{header}<s:Body>{body}</s:Body></s:Envelope>')
WSSE = ('<s:Header><Security s:mustUnderstand="1" xmlns="http://docs.oasis-open.org/wss/2004/01/'
        'oasis-200401-wss-wssecurity-secext-1.0.xsd"><UsernameToken><Username>{user}</Username>'
        '<Password Type="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0'
        '#PasswordDigest">{digest}</Password><Nonce EncodingType="http://docs.oasis-open.org/wss/2004/01/'
        'oasis-200401-wss-soap-message-security-1.0#Base64Binary">{nonce}</Nonce><Created xmlns="http://'
        'docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd">{created}</Created>'
        '</UsernameToken></Security></s:Header>')


def wsse_digest(password: str, nonce: bytes, created: str) -> str:
    """ONVIF/WS-Security PasswordDigest = Base64(SHA1(nonce + created + password))."""
    return base64.b64encode(hashlib.sha1(nonce + created.encode() + password.encode()).digest()).decode()


def _xml_attr(xml: str, tag: str, attr: str) -> str | None:
    m = re.search(rf"<(?:\w+:)?{tag}\b[^>]*\b{attr}=\"([^\"]+)\"", xml)
    return m.group(1) if m else None


def parse_onvif_position(xml: str) -> tuple[float, float] | None:
    """PanTilt x/y from a GetStatusResponse (None if the camera does not report a position)."""
    m = re.search(r"<(?:\w+:)?Position\b.*?</(?:\w+:)?Position>", xml, re.S)
    if not m:
        return None
    x = _xml_attr(m.group(0), "PanTilt", "x")
    y = _xml_attr(m.group(0), "PanTilt", "y")
    if x is None or y is None:
        return None
    return float(x), float(y)


class OnvifBackend(PTZBackend):
    """Minimal ONVIF PTZ client. Options (camera `"ptz": {...}`):

      url            PTZ service URL, e.g. http://CAMERA_HOST:8899/onvif/ptz_service (V380: 8899 frequent, por verificar)
      media_url      media service URL for GetProfiles (default: url with ptz->media)
      profile_token  skip GetProfiles
      user_env / password_env   names of the env vars holding the credentials (never in tracker.json)
      move           continuous (default) | relative
      speed          ContinuousMove velocity 0..1 (default 0.5); step_ms pulse length (default 300)
      rel_pan / rel_tilt   RelativeMove translation per step in ONVIF units (default 0.05 / 0.1)
      invert_pan / invert_tilt   flip direction if 'left' turns the view right on that model
    Pose: ONVIF [-1, 1] -> (x+1)*50, (y+1)*50 = 0..100 so geofence/step units look like the Xiaomi ones.
    """
    name = "onvif"

    def __init__(self, opts: dict, env: dict | None = None, post=None, clock=time.sleep):
        super().__init__()
        env = env if env is not None else os.environ
        self.url = opts["url"]
        self.media_url = opts.get("media_url") or self.url.replace("ptz", "media")
        self.user = env.get(opts.get("user_env", ""), "") if opts.get("user_env") else ""
        self.password = env.get(opts.get("password_env", ""), "") if opts.get("password_env") else ""
        self.profile = opts.get("profile_token")
        self.move = opts.get("move", "continuous")
        if self.move not in ("continuous", "relative"):
            raise ValueError("ptz.move must be continuous|relative")
        self.speed = float(opts.get("speed", 0.5))
        self.step_ms = int(opts.get("step_ms", 300))
        self.rel_pan, self.rel_tilt = float(opts.get("rel_pan", 0.05)), float(opts.get("rel_tilt", 0.1))
        self.invert_pan, self.invert_tilt = bool(opts.get("invert_pan")), bool(opts.get("invert_tilt"))
        self._post = post or self._http_post
        self._sleep = clock
        self.reads_pose = True      # optimistic; flipped off at the first GetStatus without position

    # ---- transport
    def _http_post(self, url: str, body: str) -> str:
        req = urllib.request.Request(url, data=body.encode(), method="POST",
                                     headers={"Content-Type": "application/soap+xml; charset=utf-8"})
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.read().decode("utf-8", "replace")

    def _envelope(self, body: str) -> str:
        header = ""
        if self.user:
            nonce = os.urandom(16)
            created = _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            header = WSSE.format(user=self.user, digest=wsse_digest(self.password, nonce, created),
                                 nonce=base64.b64encode(nonce).decode(), created=created)
        return SOAP_ENV.format(header=header, body=body)

    def call(self, url: str, body: str) -> str:
        return self._post(url, self._envelope(body))

    # ---- ONVIF ops
    def profile_token(self) -> str:
        if not self.profile:
            xml = self.call(self.media_url, "<trt:GetProfiles/>")
            tok = _xml_attr(xml, "Profiles", "token")
            if not tok:
                raise RuntimeError("ONVIF GetProfiles returned no profile token")
            self.profile = tok
        return self.profile

    def get_pose(self) -> tuple[float, float] | None:
        xml = self.call(self.url, f"<tptz:GetStatus><tptz:ProfileToken>{self.profile_token()}</tptz:ProfileToken></tptz:GetStatus>")
        pos = parse_onvif_position(xml)
        if pos is None:
            self.reads_pose = False
            return None
        return round((pos[0] + 1) * 50, 2), round((pos[1] + 1) * 50, 2)

    def _vector(self, direction: str, mag_pan: float, mag_tilt: float) -> tuple[float, float]:
        x = y = 0.0
        if direction in ("left", "right"):
            x = -mag_pan if direction == "left" else mag_pan
            if self.invert_pan:
                x = -x
        else:
            y = mag_tilt if direction == "up" else -mag_tilt
            if self.invert_tilt:
                y = -y
        return x, y

    def stop(self, cam: str) -> None:
        self.cmd_window[cam] = (time.time(), time.time() + 2)
        try:
            self.call(self.url, f"<tptz:Stop><tptz:ProfileToken>{self.profile_token()}</tptz:ProfileToken>"
                                "<tptz:PanTilt>true</tptz:PanTilt><tptz:Zoom>true</tptz:Zoom></tptz:Stop>")
        except Exception:  # noqa: BLE001
            pass

    def step(self, cam: str, direction: str, scale: float = 1.0) -> MoveResult:
        if direction not in DIRECTIONS:
            raise ValueError(direction)
        t0 = time.time()
        self.cmd_window[cam] = (t0, t0 + 30)
        before = after = None
        err = None
        try:
            tok = self.profile_token()
            if self.reads_pose:
                before = self.get_pose()
            if self.move == "relative":
                x, y = self._vector(direction, self.rel_pan, self.rel_tilt * (scale if direction in ("up", "down") else 1.0))
                self.call(self.url, f"<tptz:RelativeMove><tptz:ProfileToken>{tok}</tptz:ProfileToken><tptz:Translation>"
                                    f'<tt:PanTilt x="{x:.4f}" y="{y:.4f}"/></tptz:Translation></tptz:RelativeMove>')
                self._sleep(self.step_ms / 1000.0)
            else:
                x, y = self._vector(direction, self.speed, self.speed)
                self.call(self.url, f"<tptz:ContinuousMove><tptz:ProfileToken>{tok}</tptz:ProfileToken><tptz:Velocity>"
                                    f'<tt:PanTilt x="{x:.3f}" y="{y:.3f}"/></tptz:Velocity></tptz:ContinuousMove>')
                self._sleep(self.step_ms / 1000.0)
                self.stop(cam)
            if self.reads_pose:
                self._sleep(0.5)
                after = self.get_pose()
        except Exception as e:  # noqa: BLE001
            err = str(e)
            self.stop(cam)
        finally:
            self.cmd_window[cam] = (t0, time.time() + 2)
        # a read pose that did not change at all after a step = mechanical limit
        limit = bool(before and after and abs(before[0] - after[0]) < 0.01 and abs(before[1] - after[1]) < 0.01)
        if limit:
            after = None   # same contract as Xiaomi: limit -> no 'after', controller marks the direction
        return MoveResult(direction, before if not limit else None, after, limit, err, 0, time.time() - t0)


# --------------------------------------------------------------------------- simulated
class SimBackend(PTZBackend):
    """Exact-step motor inside mechanical limits. `pose` is the truth; `log` records commands (each step is
    followed by its explicit "stop", like the hardware backends)."""
    name = "sim"
    reads_pose = True

    def __init__(self, pose=(50.0, 50.0), step_pan=4.0, step_tilt=13.0, limits=(0.0, 101.0, 1.0, 101.0),
                 left_increases_angle=True, up_increases_elevation=True, report_pose=True):
        super().__init__()
        self.pose = tuple(pose)
        self.step_pan, self.step_tilt, self.limits = step_pan, step_tilt, limits
        self.left_inc, self.up_inc = left_increases_angle, up_increases_elevation
        self.report_pose = report_pose
        self.reads_pose = report_pose
        self.log: list[str] = []

    def stop(self, cam: str) -> None:
        self.log.append("stop")

    def step(self, cam: str, direction: str, scale: float = 1.0) -> MoveResult:
        try:
            return self._step(cam, direction, scale)
        finally:
            self.stop(cam)          # same contract as the real backends: every step ends with an explicit stop

    def _step(self, cam: str, direction: str, scale: float = 1.0) -> MoveResult:
        a, e = self.pose
        a0, a1, e0, e1 = self.limits
        if direction in ("left", "right"):
            a += self.step_pan if (direction == "left") == self.left_inc else -self.step_pan
        else:
            k = self.step_tilt * scale
            e += k if (direction == "up") == self.up_inc else -k
        na, ne = min(max(a, a0), a1), min(max(e, e0), e1)
        hit = (na, ne) == self.pose
        before = self.pose
        self.pose = (round(na, 2), round(ne, 2))
        self.log.append(direction)
        if not self.report_pose:
            return MoveResult(direction, None, None, False, None, 0, 0.0)
        if hit:
            return MoveResult(direction, None, None, True, None, 1, 0.0)
        return MoveResult(direction, before, self.pose, False, None, 2, 0.0)


BACKENDS = ("xiaomi_miss", "onvif", "sim")


def make_backend(kind: str, opts: dict | None, env: dict) -> PTZBackend:
    opts = opts or {}
    if kind == "xiaomi_miss":
        return XiaomiMissBackend(opts.get("go2rtc_api") or env.get("GO2RTC_API", "http://127.0.0.1:1984"),
                                 int(opts.get("step_ms", 300)))
    if kind == "onvif":
        return OnvifBackend(opts, env)
    if kind == "sim":
        return SimBackend(**{k: v for k, v in opts.items() if k in ("pose", "step_pan", "step_tilt", "limits")})
    raise ValueError(f"unknown ptz_backend {kind!r} (expected one of {BACKENDS})")
