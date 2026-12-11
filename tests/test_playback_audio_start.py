"""Exercise the start guard with real decoded AAC and controlled metadata."""
import hashlib
import json
from fractions import Fraction
from pathlib import Path
import subprocess
import tempfile
import unittest

from playback import check, decoded_audio_continuity


class PlaybackAudioStartTests(unittest.TestCase):
    def test_real_frames_with_counterfactual_start_metadata(self):
        # Only the supplied stream metadata is changed; the media is never patched.
        # Keep the declared end fixed so the end guard cannot mask a start-guard bug.
        with tempfile.TemporaryDirectory() as tmp:
            for rate in (44100, 48000):
                with self.subTest(rate=rate):
                    path = Path(tmp) / f'{rate}.mp4'
                    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-f', 'lavfi',
                                    '-i', 'color=blue:s=720x1280:r=30:d=2', '-f', 'lavfi',
                                    '-i', f'sine=frequency=600:sample_rate={rate}:duration=2',
                                    '-c:v', 'libx264', '-threads', '2', '-preset', 'ultrafast',
                                    '-profile:v', 'baseline', '-level:v', '3.1', '-pix_fmt', 'yuv420p',
                                    '-bf', '0', '-c:a', 'aac', '-ac', '2', '-b:a', '144k',
                                    '-movflags', '+faststart', str(path)], check=True, timeout=30)
                    before = hashlib.sha256(path.read_bytes()).hexdigest()
                    self.assertEqual(check(path, 2)['sha256'], before)
                    inp = ['-protocol_whitelist', 'file,pipe', '-f', 'mov', '-i', str(path)]
                    stream = json.loads(subprocess.check_output(
                        ['ffprobe', '-v', 'error', *inp, '-select_streams', 'a:0',
                         '-show_streams', '-of', 'json'], timeout=30))['streams'][0]
                    self.assertGreater(decoded_audio_continuity(inp, stream), 1)
                    start, duration = Fraction(stream['start_time']), Fraction(stream['duration'])
                    for delta in (Fraction(1, 10), -Fraction(1, 10)):
                        altered = dict(stream, start_time=str(start + delta), duration=str(duration - delta))
                        self.assertEqual(Fraction(altered['start_time']) + Fraction(altered['duration']), start + duration)
                        with self.assertRaisesRegex(ValueError, 'decoded audio continuity') as caught:
                            decoded_audio_continuity(inp, altered)
                        self.assertIn('decoded audio start', str(caught.exception.__cause__))
                    self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), before)


if __name__ == '__main__':
    unittest.main()
