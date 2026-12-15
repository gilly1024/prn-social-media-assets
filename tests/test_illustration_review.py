"""Run only in an isolated offline test environment with Inkscape and FFmpeg."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CLI = Path(__file__).resolve().parents[1] / "tools" / "illustration_review.py"
ART = b'<svg xmlns="http://www.w3.org/2000/svg" width="360" height="640"><circle cx="180" cy="320" r="90" fill="#ff8833"/></svg>'
FLAGS = ("--rights-cleared", "--isolated-offline")


class Review(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.source = self.root / "shape.svg"
        self.movie = self.root / "illustration-review.mp4"

    def invoke(self, art=ART, flags=FLAGS, code=2):
        self.source.write_bytes(art)
        process = subprocess.run([sys.executable, "-B", str(CLI), "--workspace", str(self.root),
                                  "--svg", str(self.source), *flags], capture_output=True)
        self.assertEqual(process.returncode, code, process.stderr)
        self.assertEqual(self.source.read_bytes(), art)
        receipt = json.loads(process.stdout)
        self.assertFalse(receipt["ready_to_publish"])
        if code:
            self.assertEqual(receipt["decision"], "REJECT")
        return receipt

    def test_motion_and_binding(self):
        result = self.invoke(code=0)
        self.assertEqual(result["illustration"]["sha256"], hashlib.sha256(ART).hexdigest())
        self.assertEqual(result["playback"]["sha256"], hashlib.sha256(self.movie.read_bytes()).hexdigest())
        self.assertEqual(result["playback"]["decoded_frame_count"], 90)
        frames = subprocess.check_output([
            "ffmpeg", "-v", "error", "-i", str(self.movie), "-vf",
            "select='eq(n,0)+eq(n,89)',scale=90:160,format=gray", "-fps_mode", "passthrough",
            "-f", "rawvideo", "-"])
        self.assertEqual(len(frames), 28800)
        self.assertGreater(sum(x > 90 for x in frames[14400:]),
                           1.10 * sum(x > 90 for x in frames[:14400]))

    def test_rejections_leave_no_artifact(self):
        for flags in (FLAGS[:1], FLAGS[1:]):
            self.assertIn("declare", self.invoke(flags=flags)["reason"])
        self.assertIn("9:16", self.invoke(ART.replace(b"360", b"361"))["reason"])
        self.invoke(ART.replace(b"</svg>", b"<script/></svg>"))
        self.assertIn("black sampled", self.invoke(ART.replace(b"ff8833", b"000000"))["reason"])
        self.assertEqual(list(self.root.iterdir()), [self.source])

    def test_no_overwrite(self):
        self.movie.write_bytes(b"previous proof")
        self.assertIn("fresh workspace", self.invoke()["reason"])
        self.assertEqual(self.movie.read_bytes(), b"previous proof")
