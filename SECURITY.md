# Security policy

## Supported versions

| Version | Supported |
| --- | --- |
| 0.4.x (beta) | yes |
| older | no |

## Reporting a vulnerability

Please **do not open a public issue**. Use GitHub's private vulnerability reporting:
[https://github.com/Jorgelig-Labs/frigate-ptz-tracker/security/advisories/new](https://github.com/Jorgelig-Labs/frigate-ptz-tracker/security/advisories/new)
(repository → **Security** → **Report a vulnerability**).

Include the affected component (tracker, Home Assistant integration/panel, go2rtc patch, notifier), version, steps
to reproduce and impact. Remove any private data (addresses, credentials, camera tokens) from logs and captures.

We aim to acknowledge reports within 7 days and to agree on a disclosure date once a fix is available.

## Scope notes

* go2rtc's API (1984) and Frigate's internal API (5000) have no authentication by design: bind them to
  `127.0.0.1`. Exposing them is a deployment issue, not a vulnerability in this project.
* The Home Assistant panel and media view are admin-only; anything that bypasses that is in scope.
* The tracker moves physical motors: geofence or privacy-mode bypasses are in scope.
