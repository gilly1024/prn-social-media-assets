"""Encoded controls for the MP4 container identity in the playback lock."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from playback import check


class PlaybackContainerTests(unittest.TestCase):
    def test_actual_container_brand(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name, muxer, brand, accepted in (
                ('default', 'mp4', None, True),
                ('mp42', 'mp4', 'mp42', True),
                ('quicktime', 'mov', None, False),
                ('quicktime_brand', 'mp4', 'qt  ', False),
                ('missing_brand', 'mp4', None, False),
            ):
                with self.subTest(name=name):
                    path = Path(tmp) / f'{name}.mp4'
                    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-f', 'lavfi',
                                    '-i', 'color=blue:s=720x1280:r=30:d=2', '-f', 'lavfi',
                                    '-i', 'sine=frequency=440:duration=2:sample_rate=48000',
                                    '-c:v', 'libx264', '-threads', '2', '-preset', 'ultrafast',
                                    '-profile:v', 'baseline', '-level:v', '3.1', '-pix_fmt', 'yuv420p',
                                    '-bf', '0', '-c:a', 'aac', '-ac', '2', '-b:a', '144k',
                                    '-movflags', '+faststart', *(['-brand', brand] if brand else []),
                                    '-f', muxer, str(path)], check=True)
                    if name == 'missing_brand':
                        raw = path.read_bytes()
                        self.assertEqual(raw[4:8], b'ftyp')
                        path.write_bytes(raw[:4] + b'free' + raw[8:])
                    meta = json.loads(subprocess.check_output(['ffprobe', '-v', 'error',
                        '-show_entries', 'format_tags=major_brand', '-of', 'json', str(path)]))
                    major = meta['format'].get('tags', {}).get('major_brand')
                    self.assertEqual(major, {'default': 'isom', 'mp42': 'mp42',
                        'quicktime': 'qt  ', 'quicktime_brand': 'qt  ', 'missing_brand': None}[name])
                    before = hashlib.sha256(path.read_bytes()).hexdigest()
                    if accepted:
                        receipt = check(path, 2)
                        self.assertEqual(receipt['container_major_brand'], major)
                        self.assertFalse(receipt['ready_to_publish'])
                    else:
                        with self.assertRaisesRegex(ValueError, 'MP4 container brand'):
                            check(path, 2)
                    self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), before)


if __name__ == '__main__':
    unittest.main()
