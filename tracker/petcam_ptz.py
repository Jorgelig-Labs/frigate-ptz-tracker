#!/usr/bin/env python3
"""v2 entry point kept for compatibility: `python petcam_ptz.py run|replay|...` == ptz_tracker.py.

Existing deployments (container ENTRYPOINT, systemd units, docs) keep working; new installs should
call ptz_tracker.py. See docs/migration.md.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ptz_tracker import *  # noqa: E402,F401,F403
from ptz_tracker import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
