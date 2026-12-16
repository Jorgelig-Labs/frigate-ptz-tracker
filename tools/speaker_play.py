#!/usr/bin/env python3
"""Play an audio file on a Xiaomi MISS camera speaker through go2rtc (two-way audio / backchannel).

Some MISS models (e.g. chuangmi.camera.046a01) play the backchannel at 16 kHz although go2rtc announces
PCMA/8000. This tool prepares the clip as 16 kHz relabelled to 8 kHz and sends it with a named go2rtc ffmpeg
input template that reads at 2x (see docs/speaker.md):

    ffmpeg:
      bocina16k: "-readrate 2 -i {input}"

Usage:
    speaker_play.py --camera cam1 --file alert.wav [--rate 16k|8k] [--max-seconds 8] [--gain 1.0]
                    [--container go2rtc] [--api http://127.0.0.1:1984] [--template bocina16k] [--dry-run]

Stdlib + ffmpeg/ffprobe on PATH + docker CLI (to copy the clip into the go2rtc container).
"""
import argparse
import os
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"error: {' '.join(cmd)}\n{r.stderr.strip()}")
    return r.stdout.strip()


def duration(path):
    return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path]))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--camera", required=True, help="go2rtc stream name of the camera")
    ap.add_argument("--file", required=True, help="input audio (any format ffmpeg reads)")
    ap.add_argument("--rate", choices=["16k", "8k"], default="16k", help="speaker sample rate (default 16k)")
    ap.add_argument("--max-seconds", type=float, default=8.0, help="hard cap on real playback length")
    ap.add_argument("--gain", type=float, default=1.0, help="linear gain after loudness normalisation")
    ap.add_argument("--container", default="go2rtc", help="docker container running go2rtc")
    ap.add_argument("--api", default="http://127.0.0.1:1984")
    ap.add_argument("--template", default="bocina16k", help="go2rtc ffmpeg input template name (16k mode)")
    ap.add_argument("--dry-run", action="store_true", help="prepare and print, do not play")
    a = ap.parse_args()

    tail = 0.6
    body = max(0.5, a.max_seconds - tail)
    chain = f"aresample=16000,loudnorm=I=-14:TP=-1.5,volume={a.gain},aresample=16000,atrim=0:{body},apad=pad_dur={tail}"
    if a.rate == "16k":
        chain += ",asetrate=8000"          # relabel: the file lasts 2x, the template reads it at 2x
    else:
        chain += ",aresample=8000"
    out = os.path.join(tempfile.gettempdir(), f"speaker_{a.camera}_{int(time.time())}.wav")
    run(["ffmpeg", "-v", "error", "-y", "-i", a.file, "-af", chain, "-ac", "1", out])
    real = duration(out) / (2 if a.rate == "16k" else 1)
    if real > a.max_seconds + 0.05:
        sys.exit(f"error: clip {real:.2f}s > --max-seconds {a.max_seconds}")

    dst = f"/tmp/{os.path.basename(out)}"
    tmpl = a.template if a.rate == "16k" else "file"
    src = f"ffmpeg:{dst}#audio=pcma#input={tmpl}"
    url = f"{a.api}/api/streams?dst={urllib.parse.quote(a.camera)}&src={urllib.parse.quote(src, safe='')}"
    print(f"clip {real:.2f}s real, rate {a.rate}, src {src}")
    if a.dry_run:
        print(f"dry-run: {out}")
        return
    run(["docker", "cp", out, f"{a.container}:{dst}"])
    t = time.time()
    with urllib.request.urlopen(urllib.request.Request(url, method="POST"), timeout=a.max_seconds + 5) as r:
        code = r.status
    print(f"go2rtc HTTP {code} after {time.time() - t:.2f}s; waiting for playback to finish")
    time.sleep(max(0.0, real - (time.time() - t)) + 0.5)
    subprocess.run(["docker", "exec", a.container, "rm", "-f", dst], capture_output=True)
    os.remove(out)


if __name__ == "__main__":
    main()
