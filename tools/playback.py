"""Optional offline check of the existing PRN in-chat playback lock.
Run only on an approved, stable, local review export; never on raw evidence.
"""
import argparse
import hashlib
import json
import math
from fractions import Fraction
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


def decoded_cadence(inp, stream):
    """Check actual decoded PTS, not just average/nominal frame-rate metadata."""
    try:
        tick = Fraction(stream['time_base'])
        period = Fraction(1, 30) / tick
        length = Fraction(stream['duration'])
        frames = json.loads(run(['ffprobe', '-v', 'error', *inp, '-select_streams', 'v:0',
                                 '-show_frames', '-show_entries', 'frame=pts', '-of', 'json']))['frames']
        points = [frame['pts'] for frame in frames]
        if (period < 1 or not 2 <= len(points) <= 1810
                or any(type(point) is not int for point in points)
                or abs(Fraction(len(points), 30) - length) > Fraction(1, 30) + Fraction(1, 1000000)):
            raise ValueError('invalid decoded frame count or timestamps')
        for i, point in enumerate(points):
            if abs(point - points[0] - i * period) >= 1:
                raise ValueError('off-grid decoded timestamp')
            if i and not math.floor(period) <= point - points[i - 1] <= math.ceil(period):
                raise ValueError('irregular decoded frame interval')
    except (KeyError, TypeError, ValueError, ZeroDivisionError, OverflowError) as exc:
        raise ValueError('decoded frame cadence does not match 30 fps playback lock') from exc
    return len(points)


def decoded_audio_continuity(inp, stream):
    """Reject missing or overlapping decoded audio intervals, not encoded silence."""
    try:
        tick = Fraction(stream['time_base'])
        rate = int(stream['sample_rate'])
        if tick <= 0 or rate <= 0:
            raise ValueError('invalid audio time base or sample rate')
        frames = json.loads(run(['ffprobe', '-v', 'error', *inp, '-select_streams', 'a:0',
                                 '-show_frames', '-show_entries', 'frame=pts,nb_samples',
                                 '-of', 'json']))['frames']
        if not 2 <= len(frames) <= 10000:
            raise ValueError('invalid decoded audio frame count')
        start = Fraction(stream['start_time'])
        duration = Fraction(stream['duration'])
        # AAC-LC may decode one padded frame at the edit boundary.
        tolerance = Fraction(1024, rate) + tick + Fraction(1, 1000000)
        previous_end = None
        for frame in frames:
            point, samples = frame['pts'], frame['nb_samples']
            if type(point) is not int or type(samples) is not int or samples <= 0:
                raise ValueError('invalid decoded audio frame')
            if previous_end is None and abs(point * tick - start) > tolerance:
                raise ValueError('decoded audio start does not match track coverage')
            if previous_end is not None and abs(point - previous_end) > 1:
                raise ValueError('gap or overlap in decoded audio timestamps')
            previous_end = point + Fraction(samples, rate) / tick
        if duration <= 0 or abs(previous_end * tick - (start + duration)) > tolerance:
            raise ValueError('decoded audio end does not match track coverage')
    except (KeyError, TypeError, ValueError, ZeroDivisionError, OverflowError) as exc:
        raise ValueError('decoded audio continuity does not match playback lock') from exc
    return len(frames)


def audio_bitrate_advisory(stream):
    """Report FFprobe's stream bitrate, not the requested encoder setting."""
    raw = stream.get('bit_rate')
    if not isinstance(raw, str) or not 1 <= len(raw) <= 12 or not raw.isascii() or not raw.isdecimal():
        return None, 'unavailable'
    value = int(raw)
    if value <= 0:
        return None, 'unavailable'
    return value, 'within_nominal_range' if 128000 <= value <= 160000 else 'outside_nominal_range'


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
    major_brand = p['format'].get('tags', {}).get('major_brand')
    if major_brand not in {'isom', 'iso2', 'iso3', 'iso4', 'iso5', 'iso6', 'iso7',
                           'iso8', 'iso9', 'mp41', 'mp42', 'avc1'}:
        raise ValueError('unsupported or missing MP4 container brand')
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
    audio_bitrate, bitrate_status = audio_bitrate_advisory(a)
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
    decoded_frame_count = decoded_cadence(inp, v)
    decoded_audio_frame_count = decoded_audio_continuity(inp, a)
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
            'duration_seconds': duration, 'container_major_brand': major_brand, 'samples': samples, 'reported_track_coverage': coverage,
            'decoded_frame_count': decoded_frame_count,
            'decoded_audio_frame_count': decoded_audio_frame_count,
            'reported_audio_bitrate_bps': audio_bitrate,
            'audio_bitrate_target_status': bitrate_status,
            'human_playback_verified': False, 'authentic_capture_verified': False,
            'privacy_reviewed': False, 'ready_to_publish': False}


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('mp4')
    p.add_argument('--seconds', type=float, required=True)
    args = p.parse_args()
    print(json.dumps(check(args.mp4, args.seconds), indent=2))
