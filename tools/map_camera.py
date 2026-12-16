#!/usr/bin/env python3
"""Map the PTZ field of view of a Xiaomi camera via the patched go2rtc API.

Usage:
  python3 map_camera.py CAM [--pan-step 18] [--tilt-levels 3] [--phase all|limits|grid|home]
                            [--home A,E]   (pose to return to; default = pose read at start)

Writes into $PTZ_MAP_DIR/CAM/ (default ./ptz_map/CAM/, git-ignored):
  progress.log           human-readable progress
  state.json             start pose, limits, deg/step, grid results (updated incrementally)
  pose_<angle>_<elev>.jpg snapshots
  contact_sheet.jpg      grid of all poses (rows = elevation high->low, cols = angle high->low)

Position read-back: the 0x113 motor state ({"ret":0,"angle":X,"elevation":Y}) may arrive in
the ptz response fields `reply`/`hex`/`stop` (hex, prefixed 00000113) or not at all. To be
robust, every move runs a parallel listener on /api/xiaomi/motor and the LAST position seen
(response or listener) wins.
Direction convention (measured): left => angle increases, up => elevation increases.
Only ONE camera must be moved at a time. The motor is always stopped after each move.
"""
import argparse, json, os, re, threading, time, urllib.parse, urllib.request

BASE = os.environ.get("GO2RTC_API", "http://127.0.0.1:1984").rstrip("/")
POS_RE = re.compile(r'"angle"\s*:\s*(-?[\d.]+)\s*,\s*"elevation"\s*:\s*(-?[\d.]+)')
HERE = os.environ.get("PTZ_MAP_DIR", os.path.join(os.getcwd(), "ptz_map"))


def _http(url, method="GET", timeout=30):
    req = urllib.request.Request(url, method=method, data=b"" if method == "POST" else None)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def parse_pos(blob):
    """Find the last angle/elevation in a text or hex blob (hex may start with 00000113)."""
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
            if raw[:4] == b"\x00\x00\x01\x13":
                raw = raw[4:]
            return parse_pos(raw.decode("utf-8", "ignore"))
        except ValueError:
            return None
    return None


class Cam:
    def __init__(self, name, outdir, log):
        self.name, self.outdir, self.log = name, outdir, log
        self.pos = None

    def _listen(self, seconds, box):
        try:
            data = json.loads(_http(f"{BASE}/api/xiaomi/motor?src={self.name}&seconds={seconds}",
                                    timeout=seconds + 15))
            for m in data.get("messages", []):
                p = parse_pos(m.get("text", "")) or parse_pos(m.get("hex", ""))
                if p:
                    box.append(p)
        except Exception as e:
            box.append(("err", str(e)))

    OPS = {"left": 1, "right": 2, "up": 3, "down": 4, "stop": 0}

    def _raw(self, op):
        q = urllib.parse.urlencode({"src": self.name, "cmd": "0x112",
                                    "data": json.dumps({"operation": op})})
        return json.loads(_http(f"{BASE}/api/xiaomi/command?{q}", "POST", timeout=15) or b"{}")

    def steps(self, direction, n=1, gap=0.2):
        """Send n discrete motor steps (raw 0x112) back-to-back, ALWAYS stop, return pose.

        Each 0x112 op produces ONE fixed step (~3-4 deg pan) regardless of how long the
        motor is left 'running', so distance is controlled by the number of commands.
        """
        box = []
        listen_s = int(n * 0.6 + 4)
        t = threading.Thread(target=self._listen, args=(listen_s, box))
        t.start()
        time.sleep(0.4)
        resp_pos = None
        try:
            for _ in range(n):
                r = self._raw(self.OPS[direction])
                p = parse_pos(r.get("reply", "")) or parse_pos(r.get("hex", "")) or parse_pos(r.get("stop", ""))
                resp_pos = p or resp_pos
                time.sleep(gap)
        except Exception as e:
            self.log(f"  raw {direction} error: {e}")
        finally:
            self.stop()
        t.join()
        lst = [p for p in box if p and p[0] != "err"]
        pos = lst[-1] if lst else resp_pos
        if pos:
            self.pos = pos
        return pos

    def move(self, direction, ms=400):
        """Compat: one step."""
        return self.steps(direction, 1)

    def stop(self):
        try:
            self._raw(0)
        except Exception:
            pass

    def read_pos(self):
        """Read pose without net displacement: tiny left then tiny right."""
        a = self.steps("left", 1)
        b = self.steps("right", 1)
        return b or a

    def snapshot(self, path, settle=2.0):
        time.sleep(settle)
        for _ in range(3):
            try:
                data = _http(f"{BASE}/api/frame.jpeg?src={self.name}", timeout=30)
                if len(data) > 5000:
                    with open(path, "wb") as f:
                        f.write(data)
                    return True
            except Exception as e:
                self.log(f"  snapshot error: {e}")
            time.sleep(1.5)
        return False


class Mapper:
    def __init__(self, cam, args):
        self.args = args
        self.outdir = os.path.join(HERE, cam)
        os.makedirs(self.outdir, exist_ok=True)
        self.state_path = os.path.join(self.outdir, "state.json")
        self.state = json.load(open(self.state_path)) if os.path.exists(self.state_path) else {"camera": cam}
        self.logf = open(os.path.join(self.outdir, "progress.log"), "a")
        self.cam = Cam(cam, self.outdir, self.log)

    def log(self, msg):
        line = time.strftime("%H:%M:%S ") + msg
        print(line, flush=True)
        self.logf.write(line + "\n"); self.logf.flush()

    def save(self):
        tmp = self.state_path + ".tmp"
        json.dump(self.state, open(tmp, "w"), indent=2)
        os.replace(tmp, self.state_path)

    # ---------------- limits ----------------
    def run_to_limit(self, direction, burst=8, max_moves=40):
        last, same = None, 0
        hist = []
        for _ in range(max_moves):
            p = self.cam.steps(direction, burst)
            hist.append(p)
            self.log(f"  {direction} x{burst} -> {p}")
            if p is None:
                same += 0
                continue
            if last is not None and p == last:
                same += 1
                if same >= 1:
                    break
            else:
                same = 0
            last = p
        return last, hist

    def phase_limits(self):
        if "start_pose" not in self.state:
            p = self.cam.read_pos()
            self.state["start_pose"] = p
            self.log(f"start pose {p}")
            self.save()
        lim = {}
        p, _ = self.run_to_limit("left");  lim["angle_max"] = p[0] if p else None
        p, _ = self.run_to_limit("right"); lim["angle_min"] = p[0] if p else None
        p, _ = self.run_to_limit("up");    lim["elev_max"] = p[1] if p else None
        p, _ = self.run_to_limit("down");  lim["elev_min"] = p[1] if p else None
        self.state["limits"] = lim
        self.log(f"limits {lim}")
        self.save()
        # deg/step calibration with default ms=400 near the middle of the range
        self.goto(((lim["angle_min"] + lim["angle_max"]) / 2), ((lim["elev_min"] + lim["elev_max"]) / 2))
        cal = {}
        for d_pos, d_neg, idx, key in (("left", "right", 0, "pan"), ("up", "down", 1, "tilt")):
            deltas = []
            prev = self.cam.pos
            for d in [d_pos, d_pos, d_neg, d_neg]:
                k = 4 if key == "pan" else 2
                p = self.cam.steps(d, k)
                if p and prev:
                    deltas.append(abs(p[idx] - prev[idx]) / k)
                prev = p or prev
            deltas = [x for x in deltas if x > 0]
            cal[key + "_deg_per_step"] = round(sum(deltas) / len(deltas), 2) if deltas else None
            cal[key + "_samples"] = deltas
        self.state["calibration"] = cal
        self.log(f"calibration {cal}")
        self.save()

    # ---------------- navigation ----------------
    def goto(self, ta, te, tol_a=3, tol_e=4, max_iter=25):
        if self.cam.pos is None:
            self.cam.read_pos()
        cal = self.state.get("calibration", {})
        lim = self.state.get("limits", {})
        for _ in range(max_iter):
            a, e = self.cam.pos
            da, de = ta - a, te - e
            # clamp targets that sit on a limit
            ok_a = abs(da) <= tol_a or (lim.get("angle_max") is not None and ((da > 0 and a >= lim["angle_max"]) or (da < 0 and a <= lim["angle_min"])))
            ok_e = abs(de) <= tol_e or (lim.get("elev_max") is not None and ((de > 0 and e >= lim["elev_max"]) or (de < 0 and e <= lim["elev_min"])))
            if ok_a and ok_e:
                return self.cam.pos
            dps_a = cal.get("pan_deg_per_step") or 3.5
            dps_e = cal.get("tilt_deg_per_step") or 9
            if not ok_a:
                n = int(min(12, max(1, round(abs(da) / dps_a))))
                p = self.cam.steps("left" if da > 0 else "right", n)
            else:
                n = int(min(6, max(1, round(abs(de) / dps_e))))
                p = self.cam.steps("up" if de > 0 else "down", n)
            if p is None:
                self.cam.read_pos()
        self.log(f"  goto({ta},{te}) not converged, at {self.cam.pos}")
        return self.cam.pos

    # ---------------- grid ----------------
    def phase_grid(self):
        lim = self.state["limits"]
        amin, amax = lim["angle_min"], lim["angle_max"]
        emin, emax = lim["elev_min"], lim["elev_max"]
        n_a = max(2, int(round((amax - amin) / self.args.pan_step)) + 1)
        angles = [round(amax - i * (amax - amin) / (n_a - 1)) for i in range(n_a)]
        n_e = self.args.tilt_levels
        elevs = [round(emax - i * (emax - emin) / (n_e - 1)) for i in range(n_e)]
        # avoid extreme up/down limit (usually ceiling / camera base): pull 10% inside
        span = emax - emin
        elevs = [round(min(emax - 0.08 * span, max(emin + 0.08 * span, e))) for e in elevs]
        self.state["grid_targets"] = {"angles": angles, "elevs": elevs}
        done = {(g["target"][0], g["target"][1]) for g in self.state.get("grid", [])}
        self.state.setdefault("grid", [])
        for ei, te in enumerate(elevs):
            row = angles if ei % 2 == 0 else list(reversed(angles))  # serpentine
            for ta in row:
                if (ta, te) in done:
                    continue
                p = self.goto(ta, te)
                fn = f"pose_{int(p[0])}_{int(p[1])}.jpg"
                ok = self.cam.snapshot(os.path.join(self.outdir, fn))
                self.state["grid"].append({"target": [ta, te], "angle": p[0], "elevation": p[1],
                                           "file": fn if ok else None})
                self.log(f"grid target=({ta},{te}) at {p} -> {fn if ok else 'SNAPSHOT FAIL'}")
                self.save()

    def phase_home(self):
        home = self.args.home or self.state.get("start_pose")
        if home:
            p = self.goto(float(home[0]), float(home[1]), tol_a=2, tol_e=3)
            self.state["returned_to"] = p
            self.log(f"returned to {p} (wanted {home})")
            self.save()
        self.cam.stop()

    def contact_sheet(self):
        try:
            from PIL import Image, ImageDraw
        except ImportError:
            self.log("PIL not available; skip contact sheet"); return
        grid = [g for g in self.state.get("grid", []) if g.get("file")]
        if not grid:
            return
        tg = self.state["grid_targets"]
        W, H = 384, 216
        sheet = Image.new("RGB", (W * len(tg["angles"]), (H + 18) * len(tg["elevs"])), "black")
        d = ImageDraw.Draw(sheet)
        for g in grid:
            try:
                ci = tg["angles"].index(g["target"][0]); ri = tg["elevs"].index(g["target"][1])
            except ValueError:
                continue
            im = Image.open(os.path.join(self.outdir, g["file"])).convert("RGB").resize((W, H))
            sheet.paste(im, (ci * W, ri * (H + 18) + 18))
            d.text((ci * W + 4, ri * (H + 18) + 3), f"a={g['angle']:.0f} e={g['elevation']:.0f}", fill="yellow")
        sheet.save(os.path.join(self.outdir, "contact_sheet.jpg"), quality=85)
        self.log("contact sheet written")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cam")
    ap.add_argument("--pan-step", type=float, default=18)
    ap.add_argument("--tilt-levels", type=int, default=3)
    ap.add_argument("--phase", default="all", choices=["all", "limits", "grid", "home", "sheet"])
    ap.add_argument("--home", type=lambda s: [float(x) for x in s.split(",")])
    ap.add_argument("--start", type=lambda s: [float(x) for x in s.split(",")],
                    help="known start pose (skips read-back)")
    args = ap.parse_args()
    m = Mapper(args.cam, args)
    if args.start and "start_pose" not in m.state:
        m.state["start_pose"] = args.start; m.save()
    try:
        if args.phase in ("all", "limits"):
            m.phase_limits()
        if args.phase in ("all", "grid"):
            m.phase_grid()
        if args.phase in ("all", "sheet", "grid"):
            m.contact_sheet()
        if args.phase in ("all", "home"):
            m.phase_home()
    finally:
        m.cam.stop()
        m.log("done")


if __name__ == "__main__":
    main()
