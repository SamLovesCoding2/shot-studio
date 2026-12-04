import subprocess, tempfile, unittest
from pathlib import Path
from harness import craft, media


class PureTests(unittest.TestCase):
    def test_positive(self):
        self.assertIn("no on-screen writing", craft.positive("No text"))
        self.assertEqual(craft.positive("no glasses"), "a bare face and head with no glasses")
        self.assertEqual(craft.positive("no stadium"), "a frame in which stadium is absent")
        self.assertEqual(craft.positive("keep hands visible."), "keep hands visible")

    def test_reference_warnings(self):
        refs = [{"id": f"r{i}", "role": "hero" if i < 2 else f"x{i}"} for i in range(6)] + [{"id": "sheet", "role": "y", "multi_view": True, "has_caption": True}]
        w = " | ".join(craft.reference_warnings("seedance-2.5", refs))
        for s in ("works best with 4 to 5", "'hero' is used 2 times", "multi-view", "captions"):
            self.assertIn(s, w)
        self.assertEqual(craft.reference_warnings("kling", [{"id": "a", "role": "r", "multi_view": True}]), [])

    def test_palette(self):
        self.assertEqual(craft.palette_line(), "")
        self.assertIn("5600K", craft.palette_line(5600, ("warm red", "cream")))

    def test_cost(self):
        self.assertEqual(craft.estimate_cost("second", 5, price=0.1)[0], 0.5)
        self.assertEqual(craft.estimate_cost("token", 5, tokens_per_second=100, tokens_price=0.001)[0], 0.5)
        self.assertIsNone(craft.estimate_cost("credit", 5)[0]); self.assertEqual(craft.estimate_cost("token", 5, price=0.2)[0], 1.0)

    def test_trim_args(self):
        self.assertEqual(craft.trim_args(24, 6, 1), (0.25, 1 / 24))

    def test_logo_filter_validates(self):
        self.assertIn("W-w-20:H-h-20", craft.logo_filter())
        self.assertIn("between(t,1.0,3.0)", craft.logo_filter(start=1, end=3))
        with self.assertRaises(ValueError): craft.logo_filter("middle")
        with self.assertRaises(ValueError): craft.logo_filter(width=5)


def _have_ffmpeg():
    try: media.ffmpeg(); return True
    except RuntimeError: return False


@unittest.skipUnless(_have_ffmpeg(), "ffmpeg with libx264 needed")
class FfmpegTests(unittest.TestCase):
    def test_overlay_trim_lastframe(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); v = d / "v.mp4"; lg = d / "l.png"
            subprocess.run([media.ffmpeg(), "-v", "error", "-f", "lavfi", "-i", "color=c=blue:s=320x180:d=2:r=24", "-pix_fmt", "yuv420p", str(v)], check=True)
            subprocess.run([media.ffmpeg(), "-v", "error", "-f", "lavfi", "-i", "color=c=red:s=64x64", "-frames:v", "1", str(lg)], check=True)
            out = craft.overlay_logo(v, lg, d / "o.mp4", width=40)
            self.assertGreater(out.stat().st_size, 0)
            t = craft.trim(v, d / "t.mp4", end_cut=0.5)
            self.assertGreater(t.stat().st_size, 0)
            self.assertGreater(media.last_frame(out, d / "f.png").stat().st_size, 0)
            with self.assertRaises(ValueError): craft.trim(v, d / "x.mp4", start=5)


if __name__ == "__main__":
    unittest.main()
