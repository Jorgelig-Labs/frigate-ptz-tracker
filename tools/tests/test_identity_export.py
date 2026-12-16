import json, os, subprocess, sys, tempfile, unittest

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestExportDataset(unittest.TestCase):
    def test_export_layout_and_none(self):
        with tempfile.TemporaryDirectory() as d:
            crops, dest = os.path.join(d, "crops"), os.path.join(d, "dataset")
            os.makedirs(crops)
            clusters = []
            for i, c in enumerate([1, 1, 2, 3]):
                fn = f"dog_e{i}.jpg"
                open(os.path.join(crops, fn), "wb").write(b"x")
                clusters.append({"file": fn, "label": "dog", "cluster": c})
            json.dump(clusters, open(os.path.join(d, "c.json"), "w"))
            json.dump({"dog": {"1": "class_a", "2": "none", "3": ""}}, open(os.path.join(d, "m.json"), "w"))
            r = subprocess.run([sys.executable, "-I", os.path.join(TOOLS, "identity", "export_dataset.py"),
                                "--clusters", os.path.join(d, "c.json"), "--crops", crops,
                                "--mapping", os.path.join(d, "m.json"), "--dest", dest, "--keep-none"],
                               capture_output=True, text=True, check=True)
            self.assertEqual(json.loads(r.stdout)["per_class"], {"class_a": 2, "none": 1})
            self.assertEqual(sorted(os.listdir(os.path.join(dest, "class_a"))), ["dog_e0.jpg", "dog_e1.jpg"])

    def test_rejects_unsafe_class_names(self):
        with tempfile.TemporaryDirectory() as d:
            open(os.path.join(d, "a.jpg"), "wb").write(b"x")
            json.dump([{"file": "a.jpg", "label": "dog", "cluster": 1}], open(os.path.join(d, "c.json"), "w"))
            json.dump({"dog": {"1": "../etc"}}, open(os.path.join(d, "m.json"), "w"))
            r = subprocess.run([sys.executable, "-I", os.path.join(TOOLS, "identity", "export_dataset.py"),
                                "--clusters", os.path.join(d, "c.json"), "--crops", d,
                                "--mapping", os.path.join(d, "m.json"), "--dest", os.path.join(d, "out")],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
