"""Real encoded controls for reported track coverage, not listening tests."""
import hashlib
from pathlib import Path
import subprocess
import tempfile
import unittest

from playback import check


class PlaybackCoverageTests(unittest.TestCase):
    def test_actual_track_coverage(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name, delay, length, valid in (
                ('full', 0, 1.2, True), ('short', 0, 0.4, False),
                ('late', 0.5, 0.7, False), ('small_padding', 0, 1.14, True),
            ):
                with self.subTest(name=name):
                    file = Path(tmp) / (name + '.mp4')
                    subprocess.run([
                        'ffmpeg', '-nostdin', '-v', 'error', '-f', 'lavfi',
                        '-i', 'color=blue:s=720x1280:r=30:d=1.2',
                        '-itsoffset', str(delay), '-f', 'lavfi',
                        '-i', f'sine=frequency=440:duration={length}',
                        '-c:v', 'libx264', '-threads', '2', '-preset', 'ultrafast',
                        '-profile:v', 'baseline', '-level:v', '3.1', '-pix_fmt', 'yuv420p',
                        '-bf', '0', '-c:a', 'aac', '-ac', '2', '-b:a', '144k',
                        '-movflags', '+faststart', str(file),
                    ], check=True)
                    before = hashlib.sha256(file.read_bytes()).hexdigest()
                    if valid:
                        receipt = check(file, 1.2)
                        self.assertFalse(receipt['ready_to_publish'])
                    else:
                        with self.assertRaisesRegex(ValueError, 'audio track coverage'):
                            check(file, 1.2)
                    self.assertEqual(hashlib.sha256(file.read_bytes()).hexdigest(), before)


if __name__ == '__main__':
    unittest.main()
