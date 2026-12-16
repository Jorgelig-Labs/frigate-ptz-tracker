import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from census import Stats  # noqa: E402

CAMS = ["cam1", "cam2", "cam3"]


class T(unittest.TestCase):
    def test_same_camera_four(self):
        s = Stats(CAMS)
        for t, n in ((0, 1), (5, 2), (10, 4)):
            s.update("cam2", n, t)
        self.assertEqual(s.found(4, 10), ("misma_camara", "cam2"))
        self.assertEqual(s.max_cam["cam2"], 4)

    def test_combined_window(self):
        s = Stats(CAMS)
        s.update("cam1", 2, 0)
        s.update("cam1", 0, 10)
        s.update("cam2", 2, 30)
        self.assertEqual(s.found(4, 30), ("suma_camaras", "cam1"))   # 2 (cam1, <60 s ago) + 2 now

    def test_window_expires(self):
        s = Stats(CAMS)
        s.update("cam1", 2, 0)
        s.update("cam1", 0, 10)
        s.update("cam2", 2, 200)
        self.assertIsNone(s.found(4, 200))
        self.assertEqual(s.max_cam["cam1"], 2)

    def test_three_is_not_four(self):
        s = Stats(CAMS)
        s.update("cam1", 3, 0)
        self.assertIsNone(s.found(4, 1))

    def test_unknown_camera_ignored(self):
        s = Stats(CAMS)
        s.update("garage", 9, 0)
        self.assertIsNone(s.found(4, 0))


if __name__ == "__main__":
    unittest.main()
