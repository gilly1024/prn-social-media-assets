"""Real encoded controls for decoded presentation timestamps."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from playback import check


class PlaybackCadenceTests(unittest.TestCase):
    def test_same_reported_rate_but_irregular_decoded_timestamps(self):
        with tempfile.TemporaryDirectory() as tmp:
            for irregular in (False, True):
                with self.subTest(irregular=irregular):
                    path = Path(tmp) / f'{irregular}.mp4'
                    timing = ['-vf', r'settb=1/30000,setpts=PTS+if(eq(N\,210)\,500\,0)',
                              '-fps_mode', 'passthrough', '-enc_time_base', '1:30000',
                              '-bsf:v', 'setts=duration=1000'] if irregular else []
                    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-f', 'lavfi',
                                    '-i', 'color=blue:s=720x1280:r=30:d=8', '-f', 'lavfi',
                                    '-i', 'sine=frequency=440:duration=8', *timing,
                                    '-c:v', 'libx264', '-threads', '2', '-preset', 'ultrafast',
                                    '-profile:v', 'baseline', '-level:v', '3.1', '-pix_fmt', 'yuv420p',
                                    '-bf', '0', '-c:a', 'aac', '-ac', '2', '-b:a', '144k',
                                    '-movflags', '+faststart', str(path)], check=True)
                    meta = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v:0',
                                     '-show_entries', 'stream=r_frame_rate,avg_frame_rate,nb_frames', '-of', 'json', str(path)]))['streams'][0]
                    self.assertEqual(meta['r_frame_rate'], '30/1')
                    self.assertEqual(meta['avg_frame_rate'], '30/1')
                    self.assertEqual(meta['nb_frames'], '240')
                    before = hashlib.sha256(path.read_bytes()).hexdigest()
                    if irregular:
                        with self.assertRaisesRegex(ValueError, 'frame cadence'):
                            check(path, 8)
                    else:
                        receipt = check(path, 8)
                        self.assertEqual(receipt['decoded_frame_count'], 240)
                        self.assertFalse(receipt['ready_to_publish'])
                    self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), before)


if __name__ == '__main__':
    unittest.main()
