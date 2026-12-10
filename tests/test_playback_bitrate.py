"""Actual encoded controls for the advisory AAC bitrate receipt."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from playback import check


class PlaybackBitrateTests(unittest.TestCase):
    def test_actual_audio_bitrate_advisory(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name, rate, source, target in (
                ('low', '48k', 'anoisesrc=color=white:amplitude=0.1:duration=4:sample_rate=48000:seed=42', 'outside_nominal_range'),
                ('target', '144k', 'anoisesrc=color=white:amplitude=0.1:duration=4:sample_rate=48000:seed=42', 'within_nominal_range'),
                ('high', '224k', 'anoisesrc=color=white:amplitude=0.1:duration=4:sample_rate=48000:seed=42', 'outside_nominal_range'),
                ('silence', '144k', 'anullsrc=r=48000:cl=stereo:d=4', 'outside_nominal_range'),
            ):
                with self.subTest(name=name):
                    path = Path(tmp) / f'{name}.mp4'
                    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-f', 'lavfi',
                                    '-i', 'color=blue:s=720x1280:r=30:d=4', '-f', 'lavfi', '-i', source,
                                    '-c:v', 'libx264', '-threads', '2', '-preset', 'ultrafast',
                                    '-profile:v', 'baseline', '-level:v', '3.1', '-pix_fmt', 'yuv420p',
                                    '-bf', '0', '-c:a', 'aac', '-ac', '2', '-b:a', rate,
                                    '-movflags', '+faststart', str(path)], check=True)
                    probe = json.loads(subprocess.check_output(['ffprobe', '-v', 'error',
                        '-select_streams', 'a:0', '-show_entries', 'stream=bit_rate', '-of', 'json', str(path)]))
                    actual = int(probe['streams'][0]['bit_rate'])
                    before = hashlib.sha256(path.read_bytes()).hexdigest()
                    receipt = check(path, 4)
                    self.assertEqual(receipt['decision'], 'TECHNICAL_SAMPLE_PASS_ONLY')
                    self.assertEqual(receipt['reported_audio_bitrate_bps'], actual)
                    self.assertEqual(receipt['audio_bitrate_target_status'], target)
                    self.assertFalse(receipt['ready_to_publish'])
                    self.assertEqual(receipt['sha256'], before)
                    self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), before)

    def test_missing_and_boundary_metadata(self):
        from playback import audio_bitrate_advisory
        for raw in (None, 'N/A', '', '0', '-1', '1.5', '１２８０００', '9' * 13, True, 144000):
            with self.subTest(raw=raw):
                self.assertEqual(audio_bitrate_advisory({'bit_rate': raw}), (None, 'unavailable'))
        self.assertEqual(audio_bitrate_advisory({}), (None, 'unavailable'))
        for rate, status in ((127999, 'outside_nominal_range'), (128000, 'within_nominal_range'),
                             (160000, 'within_nominal_range'), (160001, 'outside_nominal_range')):
            with self.subTest(rate=rate):
                self.assertEqual(audio_bitrate_advisory({'bit_rate': str(rate)}), (rate, status))


if __name__ == '__main__':
    unittest.main()
