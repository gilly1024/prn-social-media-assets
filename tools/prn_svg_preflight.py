#!/usr/bin/env python3
"""Conservative offline preflight for generated, illustrative SVG graphics."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import stat
import xml.etree.ElementTree as ET
from pathlib import Path

VERSION = "1.6.1"
MAX_BYTES = 1_048_576
MAX_NODES = 2048
MAX_DEPTH = 32
MAX_ATTRIBUTE = 65_536
MAX_CANVAS = 4096
NS = "{http://www.w3.org/2000/svg}"
SHAPES = {
    "svg": {"width", "height", "viewBox"},
    "g": set(),
    "path": {"d"},
    "rect": {"x", "y", "width", "height", "rx", "ry"},
    "circle": {"cx", "cy", "r"},
    "ellipse": {"cx", "cy", "rx", "ry"},
    "line": {"x1", "x2", "y1", "y2"},
    "polyline": {"points"},
    "polygon": {"points"},
    "title": set(),
    "desc": set(),
}
PAINT = {"fill", "stroke", "stroke-width", "opacity", "fill-opacity",
         "stroke-opacity", "fill-rule", "stroke-linecap", "stroke-linejoin"}
NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")
COLOR = re.compile(r"(?:#[0-9a-fA-F]{3}|#[0-9a-fA-F]{6}|[A-Za-z]{1,24})")
PATH_CHARS = re.compile(r"[MmZzLlHhVvCcSsQqTtAaEe0-9.,+ \t\r\n-]+")
POINT_SEPARATOR = re.compile(r"[ \t\r\n]*,[ \t\r\n]*|[ \t\r\n]+")
DECL = re.compile(r'^<\?xml\s+version=["\x27]1\.0["\x27](?:\s+encoding=["\x27](?:UTF-8|utf-8)["\x27])?\s*\?>')


def reject(message: str):
    raise ValueError(message)


def numbers(value: str, *, limit: float = 100_000) -> list[float]:
    found = NUMBER.findall(value)
    if not found:
        reject("number required")
    result = []
    for token in found:
        if len(token) > 40:
            reject("numeric token too long")
        n = float(token)
        if not math.isfinite(n) or abs(n) > limit:
            reject("numeric bound exceeded")
        result.append(n)
    return result


def single(value: str, *, limit=100_000) -> float:
    if not NUMBER.fullmatch(value):
        reject("plain numeric attribute required")
    return numbers(value, limit=limit)[0]


def coordinate_list(value: str) -> list[float]:
    tokens = POINT_SEPARATOR.split(value.strip(" \t\r\n"))
    if not all(NUMBER.fullmatch(token) for token in tokens):
        reject("complete comma/space-separated coordinates required")
    return numbers(value)


def path_coordinates(value: str) -> list[float]:
    # Conservative subset: explicit numeric separators, command boundaries,
    # complete parameter groups and literal arc flags. Not a renderer.
    groups = re.split(r"([MmZzLlHhVvCcSsQqTtAa])", value.strip(" \t\r\n"))
    if groups[0] or len(groups) < 3 or groups[1] not in {"M", "m"}:
        reject("path must start with moveto")
    if (len(groups) - 1) // 2 > 8192:
        reject("too many path commands")
    arities = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6,
               "S": 4, "Q": 4, "T": 2, "A": 7}
    result = []
    for command, arguments in zip(groups[1::2], groups[2::2]):
        command = command.upper()
        arguments = arguments.strip(" \t\r\n")
        if command == "Z":
            if arguments:
                reject("closepath takes no parameters")
            continue
        values = coordinate_list(arguments)
        arity = arities[command]
        if len(values) % arity:
            reject("incomplete path command parameters")
        if command == "A":
            tokens = POINT_SEPARATOR.split(arguments)
            for i in range(0, len(values), arity):
                if (values[i] < 0 or values[i + 1] < 0 or
                        tokens[i + 3] not in {"0", "1"} or tokens[i + 4] not in {"0", "1"}):
                    reject("invalid arc radii or flags")
        result.extend(values)
        if len(result) > 8192:
            reject("geometry too complex")
    return result


def attribute(name: str, value: str):
    if not value or len(value) > MAX_ATTRIBUTE:
        reject("attribute size bound")
    if name in {"fill", "stroke"}:
        if not COLOR.fullmatch(value):
            reject("only simple inline colours, no references")
    elif name in {"fill-rule", "stroke-linecap", "stroke-linejoin"}:
        allowed = {"fill-rule": {"nonzero", "evenodd"},
                   "stroke-linecap": {"butt", "round", "square"},
                   "stroke-linejoin": {"miter", "round", "bevel"}}
        if value not in allowed[name]:
            reject("unsupported paint option")
    elif name in {"opacity", "fill-opacity", "stroke-opacity"}:
        if not 0 <= single(value, limit=1) <= 1:
            reject("opacity outside range")
    elif name in {"d", "points"}:
        if name == "d":
            if not PATH_CHARS.fullmatch(value):
                reject("unsupported geometry syntax")
            values = path_coordinates(value)
        else:
            values = coordinate_list(value)
        if len(values) > 8192:
            reject("geometry too complex")
        if name == "points" and len(values) % 2:
            reject("unpaired point coordinates")
    elif name == "viewBox":
        v = coordinate_list(value)
        if len(v) != 4 or not (0 < v[2] <= MAX_CANVAS and 0 < v[3] <= MAX_CANVAS):
            reject("viewBox outside bounded canvas")
    else:
        n = single(value)
        if name in {"width", "height", "rx", "ry", "r", "stroke-width"} and n < 0:
            reject("negative size")


def validate(raw: bytes, *, rights_cleared: bool) -> dict:
    """Validate a deliberately small geometry-only profile, not visual quality."""
    if rights_cleared is not True:
        raise PermissionError("explicit source/illustration rights required")
    if not 0 < len(raw) <= MAX_BYTES:
        reject("SVG size bound")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("UTF-8 SVG required") from exc
    # Reject NUL before XML parsing so encoding autodetection cannot bypass the UTF-8 gate.
    if "\x00" in text:
        reject("UTF-8 SVG required; NUL bytes forbidden")
    body = DECL.sub("", text, count=1)
    if "<!" in body or "<?" in body:
        reject("DTD, entity declarations and processing instructions forbidden")
    try:
        # Screen the declaration separately, but parse the original decoded text
        # so malformed XML declarations cannot be silently stripped and accepted.
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise ValueError("invalid XML") from exc
    if root.tag != NS + "svg":
        reject("SVG namespace/root required")
    if "viewBox" not in root.attrib and not {"width", "height"} <= root.attrib.keys():
        reject("explicit bounded canvas required")
    for dim in ("width", "height"):
        if dim in root.attrib and not 0 < single(root.attrib[dim], limit=MAX_CANVAS) <= MAX_CANVAS:
            reject("canvas size outside bound")
    count = 0
    stack = [(root, 1)]
    while stack:
        node, depth = stack.pop()
        count += 1
        if count > MAX_NODES or depth > MAX_DEPTH:
            reject("SVG complexity bound")
        if not node.tag.startswith(NS):
            reject("foreign namespace forbidden")
        tag = node.tag[len(NS):]
        if tag not in SHAPES or (tag == "svg" and node is not root):
            reject("unsupported SVG element")
        if tag not in {"svg", "g", "title", "desc"} and any(child.tag not in {NS + "title", NS + "desc"} for child in node):
            reject("shape children must be descriptive metadata only")
        allowed = SHAPES[tag] | (PAINT if tag not in {"title", "desc"} else set())
        for name, value in node.attrib.items():
            if name not in allowed:
                reject("unsupported attribute: " + name[:80])
            attribute(name, value)
        if tag in {"title", "desc"}:
            if len(node) or len(node.text or "") > 1024:
                reject("unsupported metadata content")
        elif (node.text or "").strip():
            reject("only geometry and metadata supported")
        if (node.tail or "").strip():
            reject("unexpected XML text")
        stack.extend((child, depth + 1) for child in node)
    return {"version": VERSION, "decision": "PASS_GEOMETRY_PREFLIGHT_ONLY",
            "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw),
            "nodes": count, "rights_self_declared": True, "render_tested": False,
            "visual_qa": False, "ready_to_publish": False}


def read_bounded(path: Path, workspace: Path) -> bytes:
    """Read beneath the chosen workspace; not a hostile-host sandbox."""
    chosen = workspace.expanduser().absolute()
    root = chosen.resolve(strict=True)
    path = path.expanduser().absolute()
    if path.is_relative_to(chosen):
        relative = path.relative_to(chosen)
    elif path.is_relative_to(root):
        relative = path.relative_to(root)
    else:
        reject("SVG must be inside authorised workspace, no linked source")
    if not relative.parts or ".." in relative.parts:
        reject("SVG must use a direct workspace-relative path")
    # Pin the chosen directory and open every descendant relative to its parent
    # descriptor. Resolving a child path and reopening it by name would follow
    # an intervening directory symlink (including a symlink swapped in later).
    directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    directory = os.open(root, directory_flags)
    try:
        try:
            for part in relative.parts[:-1]:
                child = os.open(part, directory_flags, dir_fd=directory)
                os.close(directory)
                directory = child
            fd = os.open(relative.parts[-1], os.O_RDONLY | os.O_NOFOLLOW |
                         os.O_NONBLOCK, dir_fd=directory)
        except OSError as exc:
            raise ValueError("SVG must be a direct, readable workspace file") from exc
        try:
            st = os.fstat(fd)
            if (not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or
                    not 0 < st.st_size <= MAX_BYTES):
                reject("regular bounded unlinked source required")
            with os.fdopen(fd, "rb", closefd=False) as stream:
                return stream.read(MAX_BYTES + 1)
        finally:
            os.close(fd)
    finally:
        os.close(directory)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--workspace", required=True, type=Path)
    p.add_argument("--svg", required=True, type=Path)
    p.add_argument("--rights-cleared", action="store_true")
    a = p.parse_args(argv)
    try:
        if not a.rights_cleared:
            raise PermissionError("explicit source/illustration rights required")
        result = validate(read_bounded(a.svg, a.workspace), rights_cleared=a.rights_cleared)
    except (OSError, ValueError, PermissionError) as exc:
        print(json.dumps({"decision": "REJECT", "reason": str(exc), "ready_to_publish": False}))
        return 2
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
