## What and why

<!-- One topic per PR. Link the issue if there is one. -->

## How it was verified

- [ ] `python3 -m unittest discover -s tracker/tests` / `notifier/tests` / `tools/tests` / `tests/ha` pass
- [ ] `python3 scripts/secret_scan.py` → 0 findings (locally with your `private-terms.txt`)
- [ ] `python3 tools/gen_config_ref.py` run if a config key changed
- [ ] README.md / README.es.md (and EN/ES doc pairs) kept equivalent
- [ ] CHANGELOG.md `Unreleased` entry
- [ ] Hardware tested (model, backend, `dry_run` first) or "not hardware-related"

## Privacy check

- [ ] No real names, rooms, poses, IPs, hostnames, phone numbers, tokens, screenshots or clips
