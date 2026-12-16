#!/usr/bin/env python3
"""Pre-commit secret / private-data scan. Exit 1 if anything suspicious is tracked or about to be.

    python3 scripts/secret_scan.py                 # files tracked + untracked-not-ignored
    python3 scripts/secret_scan.py --staged        # only what is staged (pre-commit hook)
    python3 scripts/secret_scan.py --diff main     # only lines added in `git diff main...HEAD`
    PRIVATE_TERMS_FILE=~/private/terms.txt python3 scripts/secret_scan.py

Generic rules (no private data needed): Xiaomi tokens (V1:...), device ids (did=123...), LAN IPs (192.168.x.x),
WhatsApp JIDs (@s.whatsapp.net / @g.us), personal home paths, e-mail addresses, private keys, literal
passwords / API keys in config files, committed media (jpg/png/mp4...) and .env files.
Private rules: one term per line (names of people and pets, phone numbers, real room/camera names, DIDs,
hostnames, IPs...) from `private-terms.txt` in the repo root (gitignored, NEVER commit it), PRIVATE_TERMS_FILE and any
`sites/*/private-terms.txt`; matched case-INSENSITIVELY as whole words (a term ending in "." is a prefix, e.g.
`10.20.30.`). File paths are scanned too. If `private-terms.txt` is missing the scan warns (generic rules still run). The terms themselves are never printed, only file:line and the rule id.
A line can be allowed with the marker `secret-scan: allow` (use sparingly, review in PR).
"""
from __future__ import annotations

import argparse
import glob
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SELF = os.path.relpath(os.path.abspath(__file__), ROOT)

RULES = [
    ("xiaomi-token", re.compile(r"V1:[A-Za-z0-9+/=_-]{8,}")),
    ("device-id", re.compile(r"did=\d{4,}|\"did\"\s*:\s*\"?\d{4,}")),
    ("lan-ip", re.compile(r"\b(192\.168|10\.\d{1,3}|172\.(1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b")),
    ("cgnat-ip", re.compile(r"\b100\.(6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d{1,3}\.\d{1,3}\b")),
    ("vpn-hostname", re.compile(r"\.ts\.net\b|\btail[0-9a-f]{5,}\b")),
    ("phone", re.compile(r"(?<![\w.])(\+\d{1,3}[\d ()-]{8,14}\d|(?!1234567890|\d?(\d)\2{7,}|10+(?!\d))\d{10,13})(?![\w.])")),
    ("whatsapp-jid", re.compile(r"\b\d{6,}@(s\.whatsapp\.net|g\.us)\b")),
    ("home-path", re.compile(r"/home/[a-z_][a-z0-9_-]*/|/Users/[A-Za-z0-9_-]+/")),
    ("email", re.compile(r"\b[A-Za-z0-9._%+-]+@(?!example\.(com|org)\b)[A-Za-z0-9.-]+\.(com|mx|net|org|io|dev)\b")),
    ("private-key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("phone-env", re.compile(r"(NOTIFY_PHONE|NOTIFY_TO)\s*[=:]\s*\+?\d{8,}")),
]
CONFIG_SECRET = re.compile(r"(?i)\b(password|passwd|api[_-]?key|apikey|secret|token)\b\s*[:=]\s*[\"']?"
                           r"(?!REPLACE|CHANGE|\$\{|\{|<|\$|None|null|\"\"|''|os\.|env|self\.)[^\s\"',}]{6,}")
CONFIG_EXT = (".json", ".yml", ".yaml", ".env", ".example", ".toml", ".ini", ".conf", ".service", ".md", ".txt")
MEDIA_EXT = (".jpg", ".jpeg", ".png", ".webp", ".mp4", ".mkv", ".hevc", ".ts", ".db", ".onnx", ".bin")
ALLOW = "secret-scan: allow"


def files(staged: bool) -> list[str]:
    if staged:
        out = subprocess.run(["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"], cwd=ROOT,
                             capture_output=True, text=True, check=True).stdout
    else:
        out = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT,
                             capture_output=True, text=True, check=True).stdout
    return [f for f in out.splitlines() if f and os.path.isfile(os.path.join(ROOT, f))]


def added_lines(base: str) -> dict[str, list[tuple[int, str]]]:
    """{path: [(lineno, text)]} of lines added by `git diff base...HEAD`."""
    out = subprocess.run(["git", "diff", "-U0", "--no-color", f"{base}...HEAD"], cwd=ROOT, capture_output=True,
                         text=True, check=True).stdout
    res: dict[str, list[tuple[int, str]]] = {}
    cur, n = None, 0
    for line in out.splitlines():
        if line.startswith("+++ "):
            cur = line[6:] if line.startswith("+++ b/") else None
        elif line.startswith("@@"):
            m = re.search(r"\+(\d+)", line)
            n = int(m.group(1)) if m else 0
        elif line.startswith("+") and cur:
            res.setdefault(cur, []).append((n, line[1:]))
            n += 1
    return res


def private_terms() -> list[str]:
    paths = glob.glob(os.path.join(ROOT, "sites", "*", "private-terms.txt"))
    if os.path.isfile(os.path.join(ROOT, "private-terms.txt")):
        paths.append(os.path.join(ROOT, "private-terms.txt"))
    if os.environ.get("PRIVATE_TERMS_FILE"):
        paths.append(os.path.expanduser(os.environ["PRIVATE_TERMS_FILE"]))
    terms = []
    for p in paths:
        with open(p, encoding="utf-8") as f:
            terms += [t.strip() for t in f if t.strip() and not t.startswith("#")]
    return terms


def compile_terms(terms: list[str]):
    return [(f"private-term#{i + 1}",
             re.compile(r"(?<![A-Za-z0-9])" + re.escape(t) + ("" if t.endswith(".") else r"(?![A-Za-z0-9])"), re.I))
            for i, t in enumerate(terms)]


def scan_lines(rel: str, rows, terms: list[str]) -> list[tuple[str, int, str]]:
    """rows: iterable of (lineno, text)."""
    hits = []
    term_res = compile_terms(terms)
    low = rel.lower()
    cfg = low.endswith(CONFIG_EXT) or "/systemd/" in low
    for n, line in rows:
        if ALLOW in line:
            continue
        for rid, rx in RULES + term_res:
            if rx.search(line):
                hits.append((rel, n, rid))
        if cfg and CONFIG_SECRET.search(line):
            hits.append((rel, n, "literal-secret"))
    return hits


def scan(paths: list[str], terms: list[str]) -> list[tuple[str, int, str]]:
    hits = []
    term_res = compile_terms(terms)
    hits.extend((rel, 0, rid) for rel in paths for rid, rx in term_res if rx.search(rel))
    for rel in paths:
        low = rel.lower()
        base = os.path.basename(low)
        if low.endswith(MEDIA_EXT):
            hits.append((rel, 0, "media-file"))
            continue
        if base == ".env" or (base.startswith(".env") and not base.endswith(".example")):
            hits.append((rel, 0, "env-file"))
            continue
        if rel == SELF:
            continue
        path = os.path.join(ROOT, rel)
        try:
            if low.endswith(".gz"):
                import gzip
                with gzip.open(path, "rt", encoding="utf-8", errors="replace") as f:
                    lines = f.read().splitlines()
            else:
                with open(path, encoding="utf-8", errors="strict") as f:
                    lines = f.read().splitlines()
        except UnicodeDecodeError:
            continue
        hits.extend(scan_lines(rel, enumerate(lines, 1), terms))
    return hits


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--staged", action="store_true")
    ap.add_argument("--diff", metavar="BASE", help="scan only lines added by `git diff BASE...HEAD`")
    a = ap.parse_args(argv)
    terms = private_terms()
    if not terms:
        print("secret_scan: AVISO: sin terminos privados (crea private-terms.txt, gitignored)", file=sys.stderr)
    if a.diff:
        hits = []
        for rel, rows in added_lines(a.diff).items():
            if rel == SELF:
                continue
            tmp = scan_lines(rel, rows, terms)
            hits.extend(tmp)
    else:
        hits = scan(files(a.staged), terms)
    for rel, n, rid in hits:
        print(f"{rel}:{n}: {rid}")
    print(f"secret_scan: {len(hits)} hallazgos ({len(terms)} terminos privados cargados)", file=sys.stderr)
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
