"""Documentation coverage: the generated configuration reference is up to date, and every mode / state / key in
the code is documented. A new key or mode cannot ship undocumented."""
import os
import re
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.dirname(HERE))

import controller  # noqa: E402
import zones  # noqa: E402


def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


@unittest.skipUnless(os.path.exists(os.path.join(ROOT, "tools", "gen_config_ref.py")),
                     "repository checkout only (the container image ships tracker/ alone)")
class ConfigReferenceTest(unittest.TestCase):
    def test_generated_reference_is_current(self):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "gen_config_ref.py"), "--check"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_every_key_is_in_the_reference(self):
        ref = read("docs", "configuration.md")
        keys = set(controller.CameraConfig.__dataclass_fields__) | set(controller.TargetSpec.__dataclass_fields__)
        keys |= {k for k in zones.ZONE_KEYS if not k.startswith("_") and k != "comment"}
        missing = sorted(k for k in keys if f"`{k}`" not in ref)
        self.assertEqual(missing, [])

    def test_modes_and_states_are_documented_in_both_languages(self):
        src = read("tracker", "controller.py")
        states = set(re.findall(r'state="([A-Z]{4,})"', src)) | set(re.findall(r'self\.state = "([A-Z]{4,})"', src))
        self.assertTrue({"SEGUIR", "BUSCAR", "PATRULLA", "HOME"} <= states, states)
        for doc in (("docs", "modes.md"), ("docs", "modes.es.md")):
            text = read(*doc)
            self.assertEqual([m for m in controller.MODES if f"`{m}`" not in text], [], doc)
            self.assertEqual(sorted(s for s in states if f"`{s}`" not in text), [], doc)

    def test_readmes_list_every_mode(self):
        for name in ("README.md", "README.es.md"):
            text = read(name)
            self.assertEqual([m for m in controller.MODES if m not in text], [], name)


if __name__ == "__main__":
    unittest.main()
