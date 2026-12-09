"""Optional offline check of the existing PRN in-chat playback lock.
Run only on an approved, stable, local review export; never on raw evidence.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import subprocess


def run(args):
    return subprocess.run(args, check=True, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, timeout=90).stdout


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def faststart(path):
    end = path.stat().st_size
    moov = mdat = False
    with path.open('rb') as f:
        while f.tell() < end:
            start = f.tell()
            header = f.read(8)
            if len(header) != 8:
                return False
            size, kind = int.from_bytes(header[:4], 'big'), header[4:]
            minimum = 8
            if size == 1:
                size = int.from_bytes(f.read(8), 'big')
                minimum = 16
            elif size == 0:
                size = end - start
            if size < minimum or start + size > end:
                return False
            if kind == b'moov':
                if moov or mdat:
                    return False
                moov = True
            if kind == b'mdat':
                mdat = True
            f.seek(start + size)
    return moov and mdat


def check(path, expected_seconds):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.suffix.lower() != '.mp4':
        raise ValueError('approved local MP4 required')
    path = path.resolve()
    if not 0 < path.stat().st_size <= 200_000_000:
        raise ValueError('review export size out of range')
    if not math.isfinite(expected_seconds) or not 1 <= expected_seconds <= 60:
        raise ValueError('review duration must be 1–60 seconds')
    before = digest(path)
    inp = ['-protocol_whitelist', 'file,pipe', '-f', 'mov', '-i', str(path)]
    p = json.loads(run(['ffprobe', '-v', 'error', *inp, '-show_streams',
                        '-show_format', '-of', 'json']))
    streams = p['streams']
    videos = [s for s in streams if s.get('codec_type') == 'video']
    audios = [s for s in streams if s.get('codec_type') == 'audio']
    if len(streams) != 2 or len(videos) != 1 or len(audios) != 1:
        raise ValueError('exactly one video and one audio stream required')
    v, a = videos[0], audios[0]
    required = {'codec_name': 'h264', 'profile': 'Constrained Baseline', 'level': 31,
                'pix_fmt': 'yuv420p', 'width': 720, 'height': 1280,
                'avg_frame_rate': '30/1', 'r_frame_rate': '30/1', 'has_b_frames': 0,
                'sample_aspect_ratio': '1:1'}
    if any(v.get(k) != val for k, val in required.items()):
        raise ValueError('video does not match PRN playback lock')
    if any(s.get('side_data_type') == 'Display Matrix' for s in v.get('side_data_list', [])):
        raise ValueError('rotation/display transform not permitted')
    if a.get('codec_name') != 'aac' or a.get('profile') != 'LC' or a.get('channels') != 2:
        raise ValueError('AAC-LC stereo required')
    duration = float(p['format']['duration'])
    if not math.isfinite(duration) or abs(duration - expected_seconds) > 0.15:
        raise ValueError('unexpected review duration')
    coverage = {}
    for label, stream in (('video', v), ('audio', a)):
        try:
            start = float(stream['start_time'])
            length = float(stream['duration'])
        except (KeyError, TypeError, ValueError, OverflowError) as exc:
            raise ValueError(f'{label} track coverage unavailable') from exc
        if (not math.isfinite(start) or not math.isfinite(length) or length <= 0
                or abs(start) > 0.15 or abs(start + length - duration) > 0.15):
            raise ValueError(f'{label} track coverage does not match review duration')
        coverage[label] = {'start_seconds': start, 'duration_seconds': length}
    if not faststart(path):
        raise ValueError('valid moov before mdat required')
    common = ['ffmpeg', '-nostdin', '-v', 'error', '-xerror']
    run([*common, *inp, '-map', '0:v:0', '-map', '0:a:0', '-f', 'null', '-'])
    samples = []
    for fraction in (0.1, 0.5, 0.9):
        frame = run([*common, *inp, '-ss', str(duration*fraction), '-map', '0:v:0',
                     '-frames:v', '1', '-vf', 'scale=64:64,format=gray',
                     '-f', 'rawvideo', '-'])
        if len(frame) != 4096 or max(frame) <= 16:
            raise ValueError('missing or black sampled frame')
        samples.append({'fraction': fraction, 'max_gray': max(frame)})
    if digest(path) != before:
        raise ValueError('source changed during check')
    return {'decision': 'TECHNICAL_SAMPLE_PASS_ONLY', 'sha256': before,
            'duration_seconds': duration, 'samples': samples, 'reported_track_coverage': coverage,
            'human_playback_verified': False, 'authentic_capture_verified': False,
            'privacy_reviewed': False, 'ready_to_publish': False}


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('mp4')
    p.add_argument('--seconds', type=float, required=True)
    args = p.parse_args()
    print(json.dumps(check(args.mp4, args.seconds), indent=2))
