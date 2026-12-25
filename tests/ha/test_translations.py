"""Every select option and ENUM sensor state has a human label in English and Spanish (HA entity translations)."""
import json
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PKG = os.path.join(ROOT, "custom_components", "ptz_tracker")
TRACKER = os.path.join(ROOT, "tracker")
sys.path.append(PKG)  # append: the package has select.py, which must not shadow the stdlib module

import const as C  # noqa: E402

FILES = {"strings": "strings.json", "en": os.path.join("translations", "en.json"),
         "es": os.path.join("translations", "es.json")}
# translation_key -> values the entity can show
EXPECTED = {
    ("select", "mode"): C.SET_PAYLOADS,
    ("sensor", "state"): C.TRACKER_STATES,
    ("sensor", "override"): C.OVERRIDE_STATES,
    ("sensor", "configured_mode"): C.MODES,
}
KEY_RE = re.compile(r"^[a-z0-9_-]+$")  # what hassfest accepts as a state translation key


def load(name):
    with open(os.path.join(PKG, FILES[name]), encoding="utf-8") as f:
        return json.load(f)


class TranslationTest(unittest.TestCase):
    def test_every_option_and_state_is_translated(self):
        for name in FILES:
            ent = load(name)["entity"]
            for (platform, key), values in EXPECTED.items():
                with self.subTest(file=name, entity=f"{platform}.{key}"):
                    states = ent[platform][key]["state"]
                    self.assertEqual(set(states), set(values))
                    for v in values:
                        self.assertRegex(v, KEY_RE)
                        self.assertIsInstance(states[v], str)
                        self.assertTrue(states[v].strip())

    def test_labels_are_words_not_raw_keys(self):
        es, en = load("es")["entity"], load("en")["entity"]
        self.assertEqual(es["select"]["mode"]["state"]["privacy"], "Privacidad")
        self.assertEqual(en["select"]["mode"]["state"]["privacy"], "Privacy")
        for ent in (es, en):
            for (platform, key), values in EXPECTED.items():
                for v in values:
                    self.assertNotEqual(ent[platform][key]["state"][v], v, f"{platform}.{key}.{v} shows the raw key")

    def test_spanish_differs_from_english(self):
        es, en = load("es")["entity"], load("en")["entity"]
        same = [(p, k, v) for (p, k), vals in EXPECTED.items() for v in vals
                if es[p][k]["state"][v] == en[p][k]["state"][v] and v != "live"]  # "Normal" is the same word
        self.assertEqual(same, [])

    def test_strings_json_matches_english(self):
        self.assertEqual(load("strings")["entity"], load("en")["entity"])

    def test_spanish_has_every_english_key(self):
        def keys(d, p=""):
            out = set()
            for k, v in d.items():
                out |= keys(v, f"{p}/{k}") if isinstance(v, dict) else {f"{p}/{k}"}
            return out
        self.assertEqual(keys(load("es")["entity"]), keys(load("en")["entity"]))

    def test_enum_state(self):
        self.assertEqual(C.enum_state("SEGUIR"), "seguir")
        self.assertEqual(C.enum_state("PRIVACY"), "privacy")
        self.assertIsNone(C.enum_state(None))
        self.assertIsNone(C.enum_state(""))
        self.assertEqual(C.enum_options(C.TRACKER_STATES, "home"), list(C.TRACKER_STATES))
        self.assertEqual(C.enum_options(C.TRACKER_STATES, "nuevo")[-1], "nuevo")  # unknown value never errors
        self.assertEqual(C.enum_options(C.TRACKER_STATES, None), list(C.TRACKER_STATES))

    @unittest.skipUnless(os.path.isdir(TRACKER), "tracker sources not present")
    def test_tracker_states_and_modes_are_known(self):
        """A new tracker state or mode must get an ES+EN label: fail when the tracker grows one."""
        found = set()
        for fn in ("controller.py", "ptz_tracker.py"):
            with open(os.path.join(TRACKER, fn), encoding="utf-8") as f:
                src = f.read()
            found |= set(re.findall(r"\bstate\s*=\s*\"([A-Z_]+)\"", src))
            found |= set(re.findall(r"\.state\s*==\s*\"([A-Z_]+)\"", src))
            found |= set(re.findall(r"self\.parked, self\.state = True, \"([A-Z_]+)\"", src))
        self.assertTrue(found)
        self.assertEqual({s.lower() for s in found}, set(C.TRACKER_STATES))
        with open(os.path.join(TRACKER, "controller.py"), encoding="utf-8") as f:
            m = re.search(r"^MODES\s*=\s*(\([^)]*\))", f.read(), re.M)
        self.assertIsNotNone(m)
        self.assertEqual(set(eval(m.group(1))), set(C.MODES))  # noqa: S307 - literal tuple from our own source


if __name__ == "__main__":
    unittest.main()
