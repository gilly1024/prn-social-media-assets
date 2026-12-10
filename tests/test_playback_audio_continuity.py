"""Actual encoded controls for decoded audio timestamp continuity."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from playback import check


class AudioContinuityTests(unittest.TestCase):
    def test_decoded_audio_gaps_and_continuous_silence(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name, source, filters in (
                ('tone48', 'sine=frequency=440:duration=2:sample_rate=48000', []),
                ('tone44', 'sine=frequency=440:duration=2:sample_rate=44100', []),
                ('silence', 'anullsrc=r=48000:cl=stereo:d=2', []),
                ('gap', 'sine=frequency=440:duration=2:sample_rate=48000',
                 ['-af', "aselect='not(between(t,0.6,1.1))'"]),
            ):
                with self.subTest(name=name):
                    path = Path(tmp) / f'{name}.mp4'
                    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-f', 'lavfi',
                                    '-i', 'color=blue:s=720x1280:r=30:d=2', '-f', 'lavfi',
                                    '-i', source, *filters, '-c:v', 'libx264', '-threads', '2',
                                    '-preset', 'ultrafast', '-profile:v', 'baseline', '-level:v', '3.1',
                                    '-pix_fmt', 'yuv420p', '-bf', '0', '-c:a', 'aac', '-ac', '2',
                                    '-b:a', '144k', '-movflags', '+faststart', str(path)], check=True)
                    meta = json.loads(subprocess.check_output(['ffprobe', '-v', 'error',
                        '-select_streams', 'a:0', '-show_entries', 'stream=start_time,duration',
                        '-of', 'json', str(path)]))['streams'][0]
                    self.assertAlmostEqual(float(meta['start_time']), 0, places=2)
                    self.assertAlmostEqual(float(meta['duration']), 2, places=2)
                    before = hashlib.sha256(path.read_bytes()).hexdigest()
                    if name == 'gap':
                        with self.assertRaisesRegex(ValueError, 'decoded audio continuity'):
                            check(path, 2)
                    else:
                        receipt = check(path, 2)
                        self.assertGreater(receipt['decoded_audio_frame_count'], 1)
                        self.assertFalse(receipt['ready_to_publish'])
                    self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), before)


if __name__ == '__main__':
    unittest.main()
