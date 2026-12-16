#!/usr/bin/env python3
"""Validacion de clips (ffprobe/ffmpeg) y generacion segura para WhatsApp.

Sin dependencias fuera de la stdlib; no toca red ni secretos.
Regla: un clip NUNCA se envia si no pasa la validacion de video; el audio es
opcional pero, si va, debe estar sano (PTS monotonicos, duracion ~ video).
"""
import json
import subprocess
from pathlib import Path

MAX_CLIP_S = 60
AUDIO_TOL_S = 1.5       # |dur_audio - dur_video|
AUDIO_MAX_GAP_S = 2.0   # salto maximo entre paquetes de audio
FRAME_RATIO = 0.8


def _run(cmd, timeout=120):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def _fps(s: str) -> float:
    try:
        a, _, b = s.partition("/")
        v = float(a) / float(b or 1)
        return v if 1 <= v <= 120 else 0.0
    except Exception:
        return 0.0


def probe(path) -> dict:
    """Mide un archivo; nunca lanza (devuelve ok=False y 'error')."""
    path = str(path)
    info = {"dur": 0.0, "vframes": 0, "fps": 0.0, "vcodec": None, "pix_fmt": None,
            "acodec": None, "adur": None, "apkts": 0, "a_monotonic": None,
            "a_maxgap": None, "decode_errors": None, "error": None}
    try:
        r = _run(["ffprobe", "-v", "error", "-count_packets", "-show_entries",
                  "format=duration:stream=codec_type,codec_name,pix_fmt,r_frame_rate,"
                  "avg_frame_rate,nb_read_packets,duration", "-of", "json", path], 60)
        j = json.loads(r.stdout or "{}")
        info["dur"] = float((j.get("format") or {}).get("duration") or 0)
        for s in j.get("streams", []):
            if s.get("codec_type") == "video" and info["vcodec"] is None:
                info.update(vcodec=s.get("codec_name"), pix_fmt=s.get("pix_fmt"),
                            vframes=int(s.get("nb_read_packets") or 0),
                            fps=_fps(s.get("avg_frame_rate", "")) or _fps(s.get("r_frame_rate", "")))
            elif s.get("codec_type") == "audio" and info["acodec"] is None:
                info.update(acodec=s.get("codec_name"), apkts=int(s.get("nb_read_packets") or 0))
        if info["acodec"]:
            r = _run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
                      "packet=pts_time,duration_time", "-of", "csv=p=0", path], 60)
            pts, last_end = [], 0.0
            for line in r.stdout.splitlines():
                p = line.split(",")
                try:
                    t = float(p[0])
                except ValueError:
                    continue
                pts.append(t)
                try:
                    last_end = t + float(p[1])
                except (ValueError, IndexError):
                    last_end = t
            if pts:
                info["a_monotonic"] = all(b >= a for a, b in zip(pts, pts[1:]))
                info["a_maxgap"] = max([b - a for a, b in zip(pts, pts[1:])] or [0.0])
                info["adur"] = max(last_end, pts[-1]) - min(0.0, pts[0])
            else:
                info["a_monotonic"], info["a_maxgap"], info["adur"] = False, 0.0, 0.0
        d = _run(["ffmpeg", "-v", "error", "-i", path, "-f", "null", "-"], 300)
        info["decode_errors"] = len([l for l in d.stderr.splitlines() if l.strip()]) if d.returncode == 0 else 999
    except Exception as e:  # archivo inexistente, ffprobe roto...
        info["error"] = type(e).__name__
    return info


def validate(path, max_clip_s=MAX_CLIP_S, expected=None) -> dict:
    """-> {video_ok, audio_ok, has_audio, reasons[], dur, frames, fps, adur, ...}"""
    i = probe(path)
    v_reasons, a_reasons = [], []
    dur = i["dur"]
    if i["error"]:
        v_reasons.append("probe:" + i["error"])
    if not (1.0 <= dur <= max_clip_s + 5):
        v_reasons.append(f"dur={dur:.1f}")
    if i["vcodec"] != "h264":
        v_reasons.append(f"vcodec={i['vcodec']}")
    if i["pix_fmt"] != "yuv420p":
        v_reasons.append(f"pix_fmt={i['pix_fmt']}")
    if not i["fps"] or i["vframes"] < dur * i["fps"] * FRAME_RATIO:
        v_reasons.append(f"frames={i['vframes']}")
    if expected and dur < min(expected, max_clip_s) * 0.5:
        v_reasons.append(f"dur<{expected}")
    if i["decode_errors"]:
        v_reasons.append(f"decode_errors={i['decode_errors']}")
    has_audio = bool(i["acodec"])
    if not has_audio:
        a_reasons.append("sin_pista_audio")
    else:
        if i["acodec"] != "aac":
            a_reasons.append(f"acodec={i['acodec']}")
        if not i["a_monotonic"]:
            a_reasons.append("pts_no_monotonicos")
        if (i["a_maxgap"] or 0) > AUDIO_MAX_GAP_S:
            a_reasons.append(f"salto={i['a_maxgap']:.1f}")
        if i["adur"] is None or abs(i["adur"] - dur) > AUDIO_TOL_S:
            a_reasons.append(f"adur={i['adur']}")
    return {"video_ok": not v_reasons, "audio_ok": has_audio and not a_reasons,
            "has_audio": has_audio, "reasons": v_reasons + a_reasons,
            "dur": round(dur, 2), "frames": i["vframes"], "fps": round(i["fps"], 2),
            "adur": None if i["adur"] is None else round(i["adur"], 2), "apkts": i["apkts"]}


def raw_audio_sane(src, expected_dur=None) -> tuple[bool, int]:
    """Chequeo barato del audio de origen: devuelve (sano, n_paquetes)."""
    try:
        r = _run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
                  "packet=pts_time", "-of", "csv=p=0", str(src)], 60)
        pts = []
        for line in r.stdout.splitlines():
            try:
                pts.append(float(line.split(",")[0]))
            except ValueError:
                continue
    except Exception:
        return False, 0
    if len(pts) < 20:
        return False, len(pts)
    span = max(pts) - min(pts)
    return (span < 120 and min(pts) > -5), len(pts)


def src_fps(src) -> float:
    """fps REAL del video (paquetes / duracion). Algunas camaras anuncian 30 fps (r_frame_rate) pero entregan
    ~20: retimear con el valor anunciado acorta el video y lo desfasa del audio (clip 'sin audio')."""
    try:
        r = _run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                  "stream=r_frame_rate,nb_read_packets:format=duration", "-of", "json", str(src)], 60)
        import json as _j
        d = _j.loads(r.stdout or "{}")
        st = (d.get("streams") or [{}])[0]
        n = int(st.get("nb_read_packets") or 0)
        dur = float((d.get("format") or {}).get("duration") or 0)
        if n >= 10 and dur >= 1.0:
            return max(5.0, min(30.0, n / dur))
        return max(5.0, min(30.0, _fps(st.get("r_frame_rate", "")) or 15.0))
    except Exception:
        return 15.0


def encode(src, dst, audio_mode, max_clip_s=MAX_CLIP_S, fps=None) -> bool:
    """audio_mode: 'async' (aresample async) | 'resync' (PTS de audio regenerados) | 'none'."""
    fps = fps or src_fps(src)
    cmd = ["nice", "-n", "15", "ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-map", "0:v:0"]
    if audio_mode == "async":
        cmd += ["-map", "0:a:0", "-af", "aresample=async=1:first_pts=0", "-c:a", "aac", "-b:a", "64k"]
    elif audio_mode == "resync":
        cmd += ["-map", "0:a:0", "-af", "asetpts=N/SR/TB,aresample=async=1:first_pts=0",
                "-c:a", "aac", "-b:a", "64k"]
    else:
        cmd += ["-an"]
    cmd += ["-vf", f"setpts=N/({fps}*TB),scale=-2:720:out_range=tv,format=yuv420p", "-fps_mode", "passthrough",
            "-t", str(max_clip_s), "-c:v", "libx264", "-preset", "veryfast", "-crf", "28",
            "-pix_fmt", "yuv420p", "-threads", "1", "-movflags", "+faststart", str(dst)]
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=300)
    except Exception:
        return False
    p = Path(dst)
    return r.returncode == 0 and p.exists() and p.stat().st_size >= 5_000


def capture_live(cam, dst, seconds=20, host="127.0.0.1:8554") -> bool:
    """Clip directo de go2rtc (con audio) re-codificado a H.264/AAC 720p."""
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-rtsp_transport", "tcp", "-i", f"rtsp://{host}/{cam}",
           "-t", str(seconds), "-map", "0:v:0", "-map", "0:a:0?", "-vf", "scale=-2:720:out_range=tv,format=yuv420p",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "28", "-pix_fmt", "yuv420p",
           "-af", "aresample=async=1:first_pts=0", "-c:a", "aac", "-b:a", "64k",
           "-movflags", "+faststart", str(dst)]
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=seconds + 60)
    except Exception:
        return False
    return r.returncode == 0 and Path(dst).exists() and Path(dst).stat().st_size > 5_000


def make_valid_clip(raw, out_dir, name, max_clip_s=MAX_CLIP_S, expected=None):
    """Prueba metodos en orden y devuelve (path, meta) o (None, meta).

    meta: {metodo, audio_ok, video_ok, dur, frames, reasons}. Si el audio no se
    puede arreglar se entrega el video sin audio (meta.audio_ok=False, metodo='sin_audio').
    """
    out_dir = Path(out_dir)
    sane, n = raw_audio_sane(raw)
    plan = []
    if sane:
        plan.append("async")
    elif n >= 100:           # hay audio suficiente pero con reloj raro: PTS regenerados
        plan.append("resync")
    tried = []
    for mode in plan:
        dst = out_dir / f"{name}.{mode}.mp4"
        if encode(raw, dst, mode, max_clip_s):
            v = validate(dst, max_clip_s, expected)
            tried.append((mode, v["reasons"]))
            if v["video_ok"] and v["audio_ok"]:
                return dst, {**v, "metodo": mode}
    dst = out_dir / f"{name}.noaudio.mp4"
    if encode(raw, dst, "none", max_clip_s):
        v = validate(dst, max_clip_s, expected)
        v["reasons"] = [r for r in v["reasons"] if r != "sin_pista_audio"]
        v["audio_ok"] = False
        if v["video_ok"]:
            return dst, {**v, "metodo": "sin_audio", "intentos": tried}
        return None, {**v, "metodo": "video_invalido", "intentos": tried}
    return None, {"video_ok": False, "audio_ok": False, "metodo": "encode_fallo",
                  "reasons": ["encode_fallo"], "dur": 0, "frames": 0, "intentos": tried}
