"""The coverage matrix classifies every documented key, and the docs/bundled schema are not stale."""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PKG = os.path.join(ROOT, "custom_components", "ptz_tracker")
sys.path.append(PKG)  # append: the package has select.py, which must not shadow the stdlib module

import coverage_matrix as C  # noqa: E402

CONF = os.path.join(ROOT, "docs", "configuration.md")
DOCS = [os.path.join(ROOT, "docs", f) for f in ("home-assistant-integration.md", "home-assistant-integration.es.md")]


@unittest.skipUnless(os.path.exists(CONF), "repo docs not present")
class CoverageTest(unittest.TestCase):
    def setUp(self):
        with open(CONF, encoding="utf-8") as f:
            self.md = f.read()

    def test_every_key_classified(self):
        keys = C.parse_configuration_md(self.md)
        rows = C.matrix(self.md)
        covered = {(r[0], r[1]) for r in rows}
        for title, ks in keys.items():
            kind = C._section_kind(title)
            for k in ks:
                self.assertIn((kind, k), covered, f"{title}: {k} not classified")
        self.assertTrue(all(r[2] in C.HOW and r[3] for r in rows))
        self.assertGreater(sum(len(v) for v in keys.values()), 150)

    def test_tracker_top_keys_known(self):
        cfg = os.path.join(ROOT, "tracker", "config.py")
        if not os.path.exists(cfg):
            self.skipTest("tracker sources not present")
        sys.path.insert(0, os.path.join(ROOT, "tracker"))
        import config as tracker_config
        missing = {k for k in tracker_config.TOP_KEYS if not k.startswith("_") and k != "comment"} - set(
            C.TRACKER_TOP_ROWS)
        self.assertEqual(missing, set(), "classify the new tracker.json top-level keys in coverage.py")

    def test_no_core_setting_is_impossible(self):
        """Only host/Frigate items (env, map sweeps, other services) may be 'no'; every config key is editable."""
        for sec, key, how, _ in C.matrix(self.md):
            if how == "no":
                self.assertIn(sec, ("environment", "host", "frigate"), key)

    def test_bundled_schema_covers_reference(self):
        """Subset check (not equality): the bundled fallback may already carry keys of a newer tracker."""
        with open(os.path.join(PKG, "schema_fallback.json"), encoding="utf-8") as f:
            bundled = json.load(f)
        for sec, keys in C.fallback_schema(self.md).items():
            missing = set(keys) - set(bundled.get(sec, {}))
            self.assertEqual(missing, set(), "regenerate: python3 custom_components/ptz_tracker/"
                                             "coverage_matrix.py docs/configuration.md --schema > .../schema_fallback.json")

    def test_docs_embed_every_row(self):
        """Every row the matrix produces for this reference is in the docs table (same section, key and how)."""
        for path in DOCS:
            if not os.path.exists(path):
                self.skipTest("integration docs not present")
            with open(path, encoding="utf-8") as f:
                text = f.read()
            start, end = text.find("<!-- COVERAGE:BEGIN -->"), text.find("<!-- COVERAGE:END -->")
            self.assertGreater(end, start, path)
            table = text[start:end]
            for sec, key, how, _ in C.matrix(self.md):
                k = key if " " in key else f"`{key}`"
                self.assertIn(f"| {sec} | {k} | {how} |", table, f"{path}: regenerate the coverage table")


if __name__ == "__main__":
    unittest.main()
