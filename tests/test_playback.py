import hashlib
from pathlib import Path
import subprocess
import tempfile
import unittest
from playback import check


class PlaybackTests(unittest.TestCase):
    def test_real_controls(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, color, fast, profile in [('good', 'blue', True, 'baseline'),
                                                ('black', 'black', True, 'baseline'),
                                                ('late', 'blue', False, 'baseline'),
                                                ('high', 'blue', True, 'high')]:
                file = root / (name + '.mp4')
                subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-f', 'lavfi',
                                '-i', f'color={color}:s=720x1280:r=30:d=1.2',
                                '-f', 'lavfi', '-i', 'sine=frequency=440:duration=1.2',
                                '-c:v', 'libx264', '-threads', '2', '-preset', 'ultrafast',
                                '-profile:v', profile, '-level:v', '3.1', '-pix_fmt', 'yuv420p',
                                '-x264-params', 'cabac=1' if profile == 'high' else 'cabac=0',
                                '-bf', '0', '-c:a', 'aac', '-ac', '2', '-b:a', '144k',
                                *(['-movflags', '+faststart'] if fast else []), str(file)], check=True)
                before = hashlib.sha256(file.read_bytes()).hexdigest()
                with self.subTest(name=name):
                    if name == 'good':
                        receipt = check(file, 1.2)
                        self.assertEqual(receipt['sha256'], before)
                        self.assertEqual(len(receipt['samples']), 3)
                        self.assertFalse(receipt['ready_to_publish'])
                        with self.assertRaisesRegex(ValueError, 'duration'):
                            check(file, 2.0)
                    else:
                        with self.assertRaisesRegex(ValueError, {'black': 'black sampled', 'late': 'moov before mdat', 'high': 'playback lock'}[name]):
                            check(file, 1.2)
                    self.assertEqual(hashlib.sha256(file.read_bytes()).hexdigest(), before)


if __name__ == '__main__':
    unittest.main()
