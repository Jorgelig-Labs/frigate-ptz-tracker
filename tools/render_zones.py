#!/usr/bin/env python3
"""Dibuja el mapa pan/tilt de una camara con su geocerca: zonas `track` (verde), `forbidden` (rojo),
waypoints, HOME y, si existen, las fotos del barrido (`map_camera.py`) como fondo.

  python3 tools/render_zones.py --config tracker.json --camera cam1 --map-dir ptz_map --out cam1_zones.png

Eje X = pan (angulo) y eje Y = tilt (elevacion). Con `left_increases_angle` el angulo crece hacia la izquierda,
asi que se invierte el eje X para que la imagen coincida con lo que ve la camara. Requiere Pillow.
La salida contiene tus poses reales: no la subas a un repo publico.
"""
import argparse
import glob
import json
import os
import re
import sys

from PIL import Image, ImageDraw, ImageFont

W, H, M = 1400, 900, 70  # lienzo y margen
LIM = (0.0, 101.0)


def load_cam(path, name):
    cfg = json.load(open(path))
    for c in cfg["cameras"]:
        if c["name"] == name:
            return c
    sys.exit(f"camara {name!r} no esta en {path}")


def rects(zs):
    for z in zs or []:
        a, e = z.get("angle"), z.get("elevation")
        if a and e:
            yield a[0], a[1], e[0], e[1], z.get("note", "")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("--camera", required=True)
    ap.add_argument("--map-dir", help="carpeta del barrido con <cam>/pose_<a>_<e>.jpg")
    ap.add_argument("--out", required=True)
    ap.add_argument("--pose", help="pose actual a marcar, 'angulo,elevacion'")
    a = ap.parse_args()

    cam = load_cam(a.config, a.camera)
    gf = cam.get("geofence", {})
    flip = bool(cam.get("left_increases_angle", True))
    lo, hi = LIM

    def X(ang):
        t = (ang - lo) / (hi - lo)
        return M + (1 - t if flip else t) * (W - 2 * M)

    def Y(el):
        return H - M - (el - lo) / (hi - lo) * (H - 2 * M)

    img = Image.new("RGB", (W, H), (24, 26, 30))
    # fotos del barrido como mosaico de fondo
    if a.map_dir:
        cw = (W - 2 * M) / 12.0
        ch = (H - 2 * M) / 6.0
        for f in glob.glob(os.path.join(a.map_dir, a.camera, "pose_*.jpg")):
            m = re.search(r"pose_([\d.]+)_([\d.]+)\.jpg$", f)
            if not m:
                continue
            ang, el = float(m.group(1)), float(m.group(2))
            try:
                th = Image.open(f).convert("RGB").resize((int(cw), int(ch)))
            except OSError:
                continue
            img.paste(th, (int(X(ang) - cw / 2), int(Y(el) - ch / 2)))
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    font = ImageFont.load_default(size=16)

    def box(a0, a1, e0, e1, fill, outline, label):
        x0, x1 = sorted((X(a0), X(a1)))
        y0, y1 = sorted((Y(e0), Y(e1)))
        d.rectangle([x0, y0, x1, y1], fill=fill, outline=outline, width=3)
        if label:
            d.text((x0 + 6, y0 + 4), label[:34], fill=(255, 255, 255, 255), font=font)

    for a0, a1, e0, e1, n in rects(gf.get("track")):
        box(a0, a1, e0, e1, (40, 200, 90, 70), (60, 230, 110, 255), "OK " + n)
    for a0, a1, e0, e1, n in rects(gf.get("transit")):
        box(a0, a1, e0, e1, (240, 200, 40, 50), (255, 220, 60, 255), "transito " + n)
    for a0, a1, e0, e1, n in rects(gf.get("forbidden")):
        box(a0, a1, e0, e1, (230, 50, 50, 110), (255, 80, 80, 255), "PROHIBIDO " + n)
    for w in cam.get("waypoints", []):
        px, py = X(w["pose"][0]), Y(w["pose"][1])
        d.ellipse([px - 9, py - 9, px + 9, py + 9], fill=(70, 150, 255, 255), outline=(255, 255, 255, 255), width=2)
        d.text((px + 12, py - 8), w["name"], fill=(170, 210, 255, 255), font=font)
    home = gf.get("home")
    if home:
        px, py = X(home[0]), Y(home[1])
        d.polygon([(px, py - 14), (px + 14, py + 10), (px - 14, py + 10)], fill=(255, 255, 255, 255), outline=(0, 0, 0, 255))
        d.text((px + 16, py - 6), "HOME", fill=(255, 255, 255, 255), font=font)
    if a.pose:
        pa, pe = (float(v) for v in a.pose.split(","))
        px, py = X(pa), Y(pe)
        d.ellipse([px - 11, py - 11, px + 11, py + 11], outline=(255, 160, 0, 255), width=4)
        d.text((px + 14, py + 4), "ahora", fill=(255, 190, 60, 255), font=font)
    img = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")
    d = ImageDraw.Draw(img)
    for v in range(0, 101, 10):  # ejes
        d.text((X(v) - 8, H - M + 8), str(v), fill=(200, 200, 200), font=font)
        d.text((M - 38, Y(v) - 8), str(v), fill=(200, 200, 200), font=font)
    side = "izquierda" if flip else "derecha"
    d.text((M, 14), f"{a.camera} · pan (angulo) crece hacia la {side} · eje Y = tilt (elevacion)",
           fill=(255, 255, 255), font=ImageFont.load_default(size=20))
    img.save(a.out)
    print(a.out)


if __name__ == "__main__":
    main()
