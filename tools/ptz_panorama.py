"""Absolute-coordinate panorama + calibration of a PTZ camera from a ptz_map pose grid.

Input: a map dir written by tools/map_camera.py (state.json with `grid` [{angle, elevation, file}] + images).
Output: a stitched panorama with pan (P) / tilt (T) motor-unit rulers, so zones can be drawn once in absolute
coordinates (they stay valid whatever pose the tracker leaves the camera in, and views may overlap), plus the
calibration printed as JSON (px per motor unit -> `pan_units_per_frame` / `tilt_units_per_frame` for
zone_alerts in tracker.json; see docs/zone-alerts.md).

Needs opencv + numpy (e.g. run inside the Frigate image):
    docker run --rm -v $PWD:/w -v <map_dir>:/m:ro --entrypoint python3 <frigate-image> \
        /w/ptz_panorama.py /m /w/pano.jpg [recommendations.json] [--home A,E] [--points pts.json]
`pts.json`: optional [[pan, tilt], ...] absolute points to overlay (e.g. projected detections).
"""
import sys, json, glob, re, os
import numpy as np, cv2

args = [a for a in sys.argv[1:] if not a.startswith('--')]
opts = dict(zip(sys.argv[1:], sys.argv[2:]))
d, out = args[0], args[1]
rec = json.load(open(args[2])) if len(args) > 2 and not args[2].endswith('pts.json') else {}
HOME = tuple(map(float, opts['--home'].split(','))) if '--home' in opts else None
PTS = opts.get('--points')
st = json.load(open(os.path.join(d, 'state.json')))
tiles = []
for g in st['grid']:
    p = os.path.join(d, g['file'])
    if os.path.exists(p):
        tiles.append((g['angle'], g['elevation'], cv2.imread(p)))
H, W = tiles[0][2].shape[:2]

orb = cv2.ORB_create(1500)
bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
def shift(a, b):
    ka, da = orb.detectAndCompute(cv2.cvtColor(a, cv2.COLOR_BGR2GRAY), None)
    kb, db = orb.detectAndCompute(cv2.cvtColor(b, cv2.COLOR_BGR2GRAY), None)
    if da is not None and db is not None and len(ka) > 20 and len(kb) > 20:
        m = sorted(bf.match(da, db), key=lambda x: x.distance)[:120]
        if len(m) >= 12:
            v = np.array([np.subtract(kb[x.trainIdx].pt, ka[x.queryIdx].pt) for x in m])
            med = np.median(v, 0); inl = np.linalg.norm(v - med, axis=1) < 12
            if inl.sum() >= 10:
                return float(med[0]), float(med[1]), float(inl.sum()) / 100
    return 0.0, 0.0, 0.0
def _unused(a, b):
    ga = cv2.cvtColor(a, cv2.COLOR_BGR2GRAY).astype(np.float32)
    gb = cv2.cvtColor(b, cv2.COLOR_BGR2GRAY).astype(np.float32)
    win = cv2.createHanningWindow((W, H), cv2.CV_32F)
    (dx, dy), resp = cv2.phaseCorrelate(ga, gb, win)
    return dx, dy, resp

# estimate px per pan unit / per tilt unit from neighbours
px_pan, px_tilt = [], []
by_e = {}
for a, e, im in tiles:
    by_e.setdefault(round(e), []).append((a, im))
for e, row in by_e.items():
    row.sort()
    for (a1, i1), (a2, i2) in zip(row, row[1:]):
        dx, dy, r = shift(i1, i2)
        if r > 0 and abs(dy) < 60 and 2 < abs(dx) < W * 0.8:
            px_pan.append(dx / (a2 - a1))
by_a = {}
for a, e, im in tiles:
    by_a.setdefault(round(a / 5) * 5, []).append((e, im))
for a, col in by_a.items():
    col.sort()
    for (e1, i1), (e2, i2) in zip(col, col[1:]):
        dx, dy, r = shift(i1, i2)
        if r > 0 and abs(dx) < 60 and 2 < abs(dy) < H * 0.9:
            px_tilt.append(dy / (e2 - e1))
kx = float(np.median(px_pan)) if px_pan else W / 30.0
ky = float(np.median(px_tilt)) if px_tilt else H / 30.0
print('samples pan',[round(v,1) for v in px_pan],'tilt',[round(v,1) for v in px_tilt]); print(json.dumps({'px_per_pan_unit': kx, 'n_pan': len(px_pan), 'px_per_tilt_unit': ky, 'n_tilt': len(px_tilt),
                  'fov_pan_units': W / abs(kx), 'fov_tilt_units': H / abs(ky)}))

# canvas: x grows with -kx*angle sign so the picture is spatially continuous
amin = min(t[0] for t in tiles); amax = max(t[0] for t in tiles)
emin = min(t[1] for t in tiles); emax = max(t[1] for t in tiles)
def place(a, e):
    # content shift +dx when angle grows => that view lies to the LEFT: place it at smaller x
    x = (amax - a) * kx if kx > 0 else (a - amin) * -kx
    y = (emax - e) * ky if ky > 0 else (e - emin) * -ky
    return int(x), int(y)
xs = [place(a, e)[0] for a, e, _ in tiles]; ys = [place(a, e)[1] for a, e, _ in tiles]
CW, CH = max(xs) + W, max(ys) + H
acc = np.zeros((CH, CW, 3), np.float32); wt = np.zeros((CH, CW, 1), np.float32)
feather = np.minimum.outer(np.minimum(np.arange(H), np.arange(H)[::-1]), np.minimum(np.arange(W), np.arange(W)[::-1])).astype(np.float32)
feather = (np.clip(feather / 60.0, 0.02, 1.0))[..., None]
for a, e, im in tiles:
    x, y = place(a, e)
    acc[y:y + H, x:x + W] += im.astype(np.float32) * feather
    wt[y:y + H, x:x + W] += feather
pan = (acc / np.maximum(wt, 1e-6)).astype(np.uint8)
pan[wt[..., 0] == 0] = (40, 40, 40)
S = 2400 / CW
pan = cv2.resize(pan, (int(CW * S), int(CH * S)))
ph, pw = pan.shape[:2]
# map absolute (angle, elev) at image centre to canvas pixel
def to_px(a, e):
    x, y = place(a, e)
    return int((x + W / 2) * S), int((y + H / 2) * S)
ov = pan.copy()
def box(a0, a1, e0, e1, col, label, alpha=0.28):
    (x0, y0), (x1, y1) = to_px(a0, e0), to_px(a1, e1)
    x0, x1 = sorted((x0, x1)); y0, y1 = sorted((y0, y1))
    cv2.rectangle(ov, (x0, y0), (x1, y1), col, -1)
    cv2.rectangle(pan, (x0, y0), (x1, y1), col, 2)
    cv2.putText(pan, label, (x0 + 6, y0 + 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 4)
    cv2.putText(pan, label, (x0 + 6, y0 + 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, col, 2)
for z in rec.get('prohibidas', []):
    a = z['angle'] if isinstance(z['angle'], list) else [0.5, 100.5]
    e = [60, 101] if str(z['elevation']).startswith('>=') else [1, 101]
    box(a[0], a[1], e[0], e[1], (0, 0, 255), 'PROHIBIDA ' + z['motivo'][:22])
r = rec.get('rango_seguimiento_global')
if r:
    box(r['angle'][0], r['angle'][1], r['elevation'][0], r['elevation'][1], (0, 255, 0), 'SEGUIMIENTO')
pan = cv2.addWeighted(ov, 0.25, pan, 0.75, 0)
# axis ticks (absolute pan units / tilt units)
for a in range(-10, 116, 5):
    x, _ = to_px(a, emin)
    if 0 <= x < pw:
        cv2.line(pan, (x, 0), (x, ph), (255, 255, 255), 1)
        cv2.putText(pan, f'P{a}', (x + 3, 18 + (a % 10 != 0) * 18), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 4)
        cv2.putText(pan, f'P{a}', (x + 3, 18 + (a % 10 != 0) * 18), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 255), 2)
for e in range(-60, 161, 20):
    _, y = to_px(amin, e)
    if 0 <= y < ph:
        cv2.line(pan, (0, y), (pw, y), (255, 255, 255), 1)
        cv2.putText(pan, f'T{e}', (4, y - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 4)
        cv2.putText(pan, f'T{e}', (4, y - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 255), 2)
for name, (a, e), col in ((('HOME', HOME, (255, 0, 255)),) if HOME else ()):
    x, y = to_px(a, e)
    cv2.drawMarker(pan, (x, y), col, cv2.MARKER_CROSS, 30, 3)
    cv2.putText(pan, name, (x + 8, y - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.7, col, 2)
pts = json.load(open(PTS)) if PTS and os.path.exists(PTS) else []
for a, e in pts:
    x, y = to_px(a, e)
    cv2.circle(pan, (x, y), 5, (0, 0, 255), -1); cv2.circle(pan, (x, y), 5, (255, 255, 255), 1)
cv2.putText(pan, f'red = projected points ({len(pts)}), absolute coords; P = pan, T = tilt (motor units)', (10, ph - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 4)
cv2.putText(pan, f'red = projected points ({len(pts)}), absolute coords; P = pan, T = tilt (motor units)', (10, ph - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
cv2.imwrite(out, pan, [cv2.IMWRITE_JPEG_QUALITY, 88])
print(json.dumps({'canvas': [pw, ph], 'tiles': len(tiles)}))
