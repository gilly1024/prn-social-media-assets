"""Real synthetic MP4 controls for decoded audio endpoint coverage."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from playback import check


def boxes(data, start, end):
    while start < end:
        size = int.from_bytes(data[start:start+4], 'big')
        if size < 8 or start + size > end:
            raise ValueError('unexpected synthetic MP4 layout')
        yield data[start+4:start+8], start, start+size
        start += size


def child(data, parent, kind):
    _, start, end = parent
    return next(box for box in boxes(data, start+8, end) if box[0] == kind)


def extend_audio_metadata(path, output):
    data = bytearray(path.read_bytes())
    moov = next(box for box in boxes(data, 0, len(data)) if box[0] == b'moov')
    track = next(t for t in boxes(data, moov[1]+8, moov[2]) if t[0] == b'trak'
                 and data[child(data, child(data, t, b'mdia'), b'hdlr')[1]+16:
                          child(data, child(data, t, b'mdia'), b'hdlr')[1]+20] == b'soun')
    mdia = child(data, track, b'mdia')
    stts = child(data, child(data, child(data, mdia, b'minf'), b'stbl'), b'stts')
    # Fixture is FFmpeg's version-zero boxes, 48 kHz, 1 kHz movie clock.
    tkhd = child(data, track, b'tkhd')[1]
    elst = child(data, child(data, track, b'edts'), b'elst')[1]
    mdhd = child(data, mdia, b'mdhd')[1]
    if any(data[p+8] != 0 for p in (tkhd, elst, mdhd, stts[1])):
        raise ValueError('unexpected box version')
    if int.from_bytes(data[mdhd+20:mdhd+24], 'big') != 48000:
        raise ValueError('unexpected audio clock')
    for pos, delta in ((tkhd+28, 500), (elst+16, 500), (mdhd+24, 24000), (stts[2]-4, 24000)):
        old = int.from_bytes(data[pos:pos+4], 'big')
        data[pos:pos+4] = (old+delta).to_bytes(4, 'big')
    output.write_bytes(data)


class PlaybackAudioEndpointsTests(unittest.TestCase):
    def test_actual_decoded_endpoint_coverage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, rate, duration in (('short', 48000, 3.5), ('full48', 48000, 4), ('full44', 44100, 4)):
                path = root / (name + '.mp4')
                subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-f', 'lavfi',
                                '-i', 'color=blue:s=720x1280:r=30:d=4', '-f', 'lavfi',
                                '-i', f'sine=frequency=600:sample_rate={rate}:duration={duration}',
                                '-c:v', 'libx264', '-threads', '2', '-preset', 'ultrafast',
                                '-profile:v', 'baseline', '-level:v', '3.1', '-pix_fmt', 'yuv420p',
                                '-bf', '0', '-c:a', 'aac', '-ac', '2', '-b:a', '144k',
                                '-movflags', '+faststart', str(path)], check=True)
                if name != 'short':
                    before = hashlib.sha256(path.read_bytes()).hexdigest()
                    self.assertEqual(check(path, 4)['sha256'], before)
                    self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), before)
            padded = root / 'padded.mp4'
            extend_audio_metadata(root / 'short.mp4', padded)
            probe = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'a:0',
                         '-show_entries', 'stream=duration', '-of', 'json', str(padded)]))
            self.assertEqual(float(probe['streams'][0]['duration']), 4.0)
            before = hashlib.sha256(padded.read_bytes()).hexdigest()
            with self.assertRaisesRegex(ValueError, 'decoded audio continuity'):
                check(padded, 4)
            self.assertEqual(hashlib.sha256(padded.read_bytes()).hexdigest(), before)


if __name__ == '__main__':
    unittest.main()
