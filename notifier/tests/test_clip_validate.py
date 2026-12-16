import subprocess, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import clip_validate as cv  # noqa: E402


def ff(*args):
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", *args], capture_output=True)
    assert r.returncode == 0, r.stderr.decode()[:300]


class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.td = tempfile.TemporaryDirectory()
        d = Path(cls.td.name)
        vid = ["-f", "lavfi", "-i", "testsrc=size=640x360:rate=15:duration=10"]
        aud = ["-f", "lavfi", "-i", "sine=frequency=440:duration=10"]
        enc = ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-g", "15"]
        cls.good = d / "good.mp4"
        ff(*vid, *aud, *enc, "-c:a", "aac", str(cls.good))
        cls.noaudio = d / "noaudio.mp4"
        ff(*vid, *enc, str(cls.noaudio))
        # audio roto: la pista de audio arranca 40000 s despues (como el bug de go2rtc)
        cls.badaudio = d / "badaudio.mp4"
        ff(*vid, "-itsoffset", "300", *aud, "-map", "0:v", "-map", "1:a", *enc, "-c:a", "aac",
           "-t", "10", str(cls.badaudio))
        # audio mas corto que el video (3 s de 10)
        cls.shortaudio = d / "shortaudio.mp4"
        ff(*vid, "-f", "lavfi", "-i", "sine=frequency=440:duration=3", *enc, "-c:a", "aac", str(cls.shortaudio))
        # video roto: truncado a mitad -> errores de decodificacion
        cls.badvideo = d / "badvideo.mp4"
        data = cls.good.read_bytes()
        cls.badvideo.write_bytes(data[:len(data) // 2] + b"\x00" * 2000)
        # video no h264 / pix_fmt incorrecto
        cls.hevc = d / "hevc.mp4"
        ff(*vid, *aud, "-c:v", "libx265", "-pix_fmt", "yuv420p", "-c:a", "aac", str(cls.hevc))
        cls.p444 = d / "p444.mp4"
        ff(*vid, "-c:v", "libx264", "-pix_fmt", "yuv444p", str(cls.p444))

    def test_good(self):
        v = cv.validate(self.good)
        self.assertTrue(v["video_ok"] and v["audio_ok"], v)
        self.assertAlmostEqual(v["dur"], 10, delta=0.5)
        self.assertGreaterEqual(v["frames"], 120)

    def test_no_audio_track(self):
        v = cv.validate(self.noaudio)
        self.assertTrue(v["video_ok"])
        self.assertFalse(v["audio_ok"])

    def test_broken_audio_clock(self):
        v = cv.validate(self.badaudio)
        self.assertFalse(v["audio_ok"], v)

    def test_short_audio(self):
        v = cv.validate(self.shortaudio)
        self.assertFalse(v["audio_ok"], v)
        self.assertTrue(v["video_ok"], v)

    def test_broken_video(self):
        self.assertFalse(cv.validate(self.badvideo)["video_ok"])

    def test_missing_file(self):
        v = cv.validate(Path(self.td.name) / "nope.mp4")
        self.assertFalse(v["video_ok"])

    def test_wrong_codec_and_pixfmt(self):
        self.assertFalse(cv.validate(self.hevc)["video_ok"])
        self.assertFalse(cv.validate(self.p444)["video_ok"])

    def test_too_long(self):
        v = cv.validate(self.good, max_clip_s=3)
        self.assertFalse(v["video_ok"])

    def test_make_clip_from_good_uses_audio(self):
        out, meta = cv.make_valid_clip(self.good, self.td.name, "g1")
        self.assertIsNotNone(out)
        self.assertTrue(meta["audio_ok"] and meta["video_ok"], meta)

    def test_make_clip_from_broken_audio_falls_back_without_audio(self):
        out, meta = cv.make_valid_clip(self.badaudio, self.td.name, "b1")
        self.assertIsNotNone(out)
        self.assertTrue(meta["video_ok"], meta)
        if not meta["audio_ok"]:
            self.assertEqual(meta["metodo"], "sin_audio")
            self.assertFalse(cv.validate(out)["has_audio"])

    def test_make_clip_from_broken_video_returns_none(self):
        out, meta = cv.make_valid_clip(self.badvideo, self.td.name, "v1")
        self.assertIsNone(out)
        self.assertFalse(meta["video_ok"])


if __name__ == "__main__":
    unittest.main()
