"""Create a silent three-second internal motion proof from approved 9:16 artwork."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
from xml.etree import ElementTree

from playback import check
from prn_svg_preflight import read_bounded, single, validate


def make_review(workspace, svg, *, rights=False, isolated=False):
    if rights is not True or isolated is not True:
        raise PermissionError("declare illustration rights and isolated offline environment")
    root = workspace.resolve(strict=True)
    raw = read_bounded(svg, workspace)
    source = validate(raw, rights_cleared=rights)
    canvas = ElementTree.fromstring(raw.decode("utf-8-sig")).attrib
    if not {"width", "height"} <= canvas.keys() or (
            single(canvas["width"]) * 16 != single(canvas["height"]) * 9):
        raise ValueError("explicit 9:16 width and height required")
    output = root / "illustration-review.mp4"
    if os.path.lexists(output):
        raise FileExistsError("use a fresh workspace for another proof")
    with tempfile.TemporaryDirectory(dir=root) as folder:
        temp = Path(folder)
        movie = temp / "proof.mp4"
        env = {"HOME": folder, "PATH": os.environ["PATH"], "OMP_NUM_THREADS": "1"}
        # Render the same bytes we validated. Never reopen the source by path.
        png = subprocess.run([
            "inkscape", "--pipe", "--export-type=png", "--export-filename=-",
            "--export-width=720", "--export-height=1280", "--export-background=#000000",
            "--export-background-opacity=1"], input=raw, stdout=subprocess.PIPE,
            env=env, cwd=temp, timeout=20, check=True).stdout
        subprocess.run([
            "ffmpeg", "-nostdin", "-v", "error", "-n", "-filter_threads", "1",
            "-protocol_whitelist", "pipe", "-f", "image2pipe", "-c:v", "png", "-i", "pipe:0",
            "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo:d=3",
            "-vf", "scale=648:1152,pad=720:1280:36:64,"
                   "zoompan=z='1+0.08*on/89':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':"
                   "d=90:s=720x1280:fps=30,setsar=1",
            "-t", "3", "-c:v", "libx264", "-threads", "2", "-profile:v", "baseline",
            "-level:v", "3.1", "-bf", "0", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            "-c:a", "aac", "-b:a", "144k", str(movie)],
            input=png, cwd=temp, env=env, timeout=45, check=True)
        playback = check(movie, 3)
        if playback["decoded_frame_count"] != 90:
            raise ValueError("expected exactly 90 frames")
        movie.chmod(0o600)
        os.link(movie, output)  # Atomic, never replaces an existing file or symlink.
    return {"version": "1.0", "illustration": source, "png_sha256": hashlib.sha256(png).hexdigest(),
            "playback": playback, "file": output.name, "silent_review_only": True,
            "ready_to_publish": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True, type=Path)
    parser.add_argument("--svg", required=True, type=Path)
    parser.add_argument("--rights-cleared", action="store_true")
    parser.add_argument("--isolated-offline", action="store_true")
    args = parser.parse_args()
    try:
        result = make_review(args.workspace, args.svg, rights=args.rights_cleared,
                             isolated=args.isolated_offline)
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print(json.dumps({"decision": "REJECT", "reason": str(error), "ready_to_publish": False}))
        return 2
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
