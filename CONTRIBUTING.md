# Contributing

Thanks for helping! This is a community **beta**: bug reports from real hardware are the most valuable contribution.

## Ground rules

* **No real site data, ever.** No names of people, pets or rooms, real poses/zones, IPs, hostnames, phone numbers,
  tokens, device ids, screenshots or clips from your home. Use generic examples (`cam1`, `zona-1`, `192.0.2.10`).
* **No LLM / cloud in the tracking loop.** The tracker is a deterministic state machine; keep it that way.
* **Safety first.** New camera-moving behaviour must respect the geofence, `dry_run`/`off`/privacy modes, the PAUSE
  kill switch and always end a motor step with `stop`.
* Keep `README.md` and `README.es.md` equivalent; user-facing docs come in English and Spanish where a pair exists.

## Development

```bash
python3 -m unittest discover -s tracker/tests      # tracker
python3 -m unittest discover -s notifier/tests     # notifier
python3 -m unittest discover -s tools/tests        # tools
python3 -m unittest discover -s tests/ha           # Home Assistant integration (+ Node panel render tests if node is installed)
python3 tools/gen_config_ref.py                    # after adding/changing a config key (CI checks it is up to date)
python3 scripts/secret_scan.py                     # must report 0 findings
```

Only the Python standard library is needed (plus Node.js for the panel render tests). Home Assistant is stubbed in
the tests, so you do not need it installed.

### Private-term scan

`scripts/secret_scan.py` runs generic rules everywhere (CI included). Locally, also create a gitignored
`private-terms.txt` in the repo root with one term per line (your own names, rooms, hostnames, phone numbers) so the
scan catches them too. **Never commit that file.** Optional pre-commit hook: `sh scripts/install-hooks.sh`.

## Pull requests

1. Open an issue first for larger changes.
2. One topic per PR, with tests. Describe how you verified it (hardware model, Frigate/HA version, `dry_run` first).
3. CI must be green: tests, secret scan, hassfest, HACS validation and the image build.
4. Add a line under `Unreleased` in [CHANGELOG.md](CHANGELOG.md).

## Reporting hardware results

Use the bug report template and include camera model, backend (`xiaomi_miss`/`onvif`), firmware if known, Frigate
and Home Assistant versions, and the relevant `decisions.jsonl` rows **after removing anything private**.

Security problems: see [SECURITY.md](SECURITY.md), not public issues.
