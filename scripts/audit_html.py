"""Inventory recognizable inline assets in a packaged HTML without running it."""

import argparse
import base64
from bisect import bisect_right
import binascii
from collections import Counter
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
from urllib.parse import unquote_to_bytes


DATA_URL = re.compile(
    rb"data:[A-Za-z0-9.+/;=_%-]*;base64,([A-Za-z0-9+/_=%-]+)(?=$|[\s\"'\x60<>),;}\]])",
    re.IGNORECASE,
)
QUOTED_PAYLOAD = re.compile(rb"""(["'\x60])([A-Za-z0-9+/_-]{128,}={0,2})\1""")
ASSET_KEY = re.compile(rb"""(?:["']([A-Za-z0-9_.-]{1,80})["']|([A-Za-z_$][A-Za-z0-9_$]{0,79}))\s*:\s*["'\x60]$""")
HDR_RESOLUTION = re.compile(rb"(?m)^[+-]Y[ \t]+(\d+)[ \t]+[+-]X[ \t]+(\d+)\r?$")
SOF = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}


class Markup(HTMLParser):
    def __init__(self, line_starts):
        super().__init__(convert_charrefs=False)
        self.line_starts = line_starts
        self.inline_scripts = []
        self.script_start = None
        self.external_refs = 0

    def byte_offset(self):
        line, column = self.getpos()
        return self.line_starts[line - 1] + column

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag == "script":
            if not attrs.get("src"):
                self.script_start = self.byte_offset() + len(self.get_starttag_text())
        resource_attrs = {
            "script": ("src",), "link": ("href",), "img": ("src", "srcset"),
            "source": ("src", "srcset"), "video": ("src", "poster"),
            "audio": ("src",), "iframe": ("src",), "embed": ("src",), "object": ("data",),
        }
        for key in resource_attrs.get(tag, ()):
            value = (attrs.get(key) or "").strip().lower()
            if value and not value.startswith(("data:", "blob:", "#")):
                self.external_refs += 1

    def handle_endtag(self, tag):
        if tag == "script" and self.script_start is not None:
            self.inline_scripts.append((self.script_start, self.byte_offset()))
            self.script_start = None


def jpeg_size(data):
    cursor = 2
    while cursor < len(data) and data[cursor] == 0xFF:
        while cursor < len(data) and data[cursor] == 0xFF:
            cursor += 1
        if cursor + 3 > len(data):
            break
        tag = data[cursor]
        if tag in {0xD9, 0xDA}:
            break
        size = int.from_bytes(data[cursor + 1:cursor + 3], "big")
        if size < 2 or cursor + 1 + size > len(data):
            break
        if tag in SOF and size >= 7:
            height = int.from_bytes(data[cursor + 4:cursor + 6], "big")
            width = int.from_bytes(data[cursor + 6:cursor + 8], "big")
            return [width, height]
        cursor += 1 + size
    return None


def fingerprint(data):
    if data.startswith(b"\xff\xd8\xff"):
        return "JPEG", jpeg_size(data)
    if data.startswith(b"\x89PNG\r\n\x1a\n") and data[12:16] == b"IHDR" and len(data) >= 24:
        return "PNG", [int.from_bytes(data[p:p + 4], "big") for p in (16, 20)]
    if data.startswith((b"GIF87a", b"GIF89a")) and len(data) >= 10:
        return "GIF", [int.from_bytes(data[p:p + 2], "little") for p in (6, 8)]
    if data.startswith((b"#?RADIANCE", b"#?RGBE")):
        match = HDR_RESOLUTION.search(data[:8192])
        return "Radiance HDR", [int(match[2]), int(match[1])] if match else None
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        dims = [1 + int.from_bytes(data[p:p + 3], "little") for p in (24, 27)] if data[12:16] == b"VP8X" and len(data) >= 30 else None
        return "WebP", dims
    if data[4:12] == b"ftypavif":
        return "AVIF", None
    for magic, label in (
        (b"\xabKTX 20\xbb\r\n\x1a\n", "KTX2"), (b"glTF", "GLB"),
        (b"OggS", "Ogg"), (b"wOFF", "WOFF"), (b"wOF2", "WOFF2"),
        (b"PK\x03\x04", "ZIP"), (b"\x1f\x8b", "gzip"),
    ):
        if data.startswith(magic):
            return label, None
    return "unknown", None


def decode_payload(encoded, is_url):
    if is_url and b"%" in encoded:
        encoded = unquote_to_bytes(encoded)
    return base64.b64decode(encoded + b"=" * (-len(encoded) % 4), altchars=b"-_", validate=True)


def read_payloads(raw, starts):
    explicit_ranges = set()
    assets = []
    for pattern, group, is_url in ((DATA_URL, 1, True), (QUOTED_PAYLOAD, 2, False)):
        for match in pattern.finditer(raw):
            span = match.span(group)
            if span in explicit_ranges:
                continue
            try:
                decoded = decode_payload(match[group], is_url)
            except (ValueError, binascii.Error):
                continue
            asset_type, size = fingerprint(decoded)
            if not is_url and asset_type == "unknown":
                continue
            if is_url:
                explicit_ranges.add(span)
            prefix_end = match.start() if is_url else span[0]
            key = ASSET_KEY.search(raw[max(0, prefix_end - 180):prefix_end])
            assets.append({
                "line": bisect_right(starts, span[0]),
                "byte_offset": span[0],
                "name": (key[1] or key[2]).decode("ascii") if key else None,
                "kind": asset_type,
                "encoded_bytes": span[1] - span[0],
                "binary_bytes": len(decoded),
                "image_size": size,
                "sha256": hashlib.sha256(decoded).hexdigest(),
            })
    return assets


def inspect(path):
    raw = path.read_bytes()
    starts = [0] + [match.end() for match in re.finditer(rb"\n", raw)]
    markup = Markup(starts)
    markup.feed(raw.decode("latin-1"))
    markup.close()
    assets = read_payloads(raw, starts)
    script_bytes = sum(end - start for start, end in markup.inline_scripts)
    script_starts = [start for start, _ in markup.inline_scripts]
    script_asset_bytes = 0
    for asset in assets:
        position = asset["byte_offset"]
        index = bisect_right(script_starts, position) - 1
        if index >= 0 and position < markup.inline_scripts[index][1]:
            script_asset_bytes += asset["encoded_bytes"]
    assets.sort(key=lambda row: -row["encoded_bytes"])
    seen = Counter(asset["sha256"] for asset in assets)
    return {
        "path": str(path), "html_bytes": len(raw),
        "inline_script_bytes": script_bytes,
        "inline_script_bytes_excluding_detected_assets": script_bytes - script_asset_bytes,
        "detected_asset_bytes": sum(asset["encoded_bytes"] for asset in assets),
        "detected_binary_bytes": sum(asset["binary_bytes"] for asset in assets),
        "resource_attributes_outside_data": markup.external_refs,
        "duplicate_payloads": {digest: count for digest, count in seen.items() if count > 1},
        "assets": assets,
    }


def format_report(report):
    ratio = report["detected_asset_bytes"] / max(1, report["html_bytes"])
    print(f'{report["path"]}: {report["html_bytes"]:,} B')
    print(f'  Detected asset payloads: {report["detected_asset_bytes"]:,} B ({ratio:.1%})')
    print(f'  Decoded asset files: {report["detected_binary_bytes"]:,} B')
    print(f'  Inline script, excluding detected assets: {report["inline_script_bytes_excluding_detected_assets"]:,} B')
    print(f'  Static resource attributes outside data/blob: {report["resource_attributes_outside_data"]}')
    for asset in report["assets"]:
        size = "x".join(map(str, asset["image_size"] or ()))
        label = " ".join(part for part in (asset["name"], asset["kind"], size) if part)
        print(f'  L{asset["line"]} {label}: {asset["encoded_bytes"]:,} B encoded -> {asset["binary_bytes"]:,} B decoded')
    if report["duplicate_payloads"]:
        print(f'  Identical binary payload groups: {len(report["duplicate_payloads"])}')


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("html", type=Path)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--max-bytes", type=int, help="Reject a candidate larger than this agreed byte budget")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if args.max_bytes is not None and args.max_bytes < 1:
        parser.error("--max-bytes must be greater than zero")
    try:
        current = inspect(args.html)
        baseline = inspect(args.baseline) if args.baseline else None
    except (OSError, ValueError) as error:
        parser.exit(1, f"Cannot audit HTML: {error}\n")
    over = args.max_bytes is not None and current["html_bytes"] > args.max_bytes
    delta = current["html_bytes"] - baseline["html_bytes"] if baseline else None
    if args.json:
        print(json.dumps({"current": current, "baseline": baseline, "delta_bytes": delta,
                          "max_bytes": args.max_bytes, "over_budget": over}, ensure_ascii=True, indent=2))
    else:
        format_report(current)
        if baseline:
            format_report(baseline)
            print(f"Candidate change: {delta:+,} B")
        if over:
            print(f"Budget exceeded: {current['html_bytes']:,} > {args.max_bytes:,} B", file=sys.stderr)
    return 2 if over else 0


if __name__ == "__main__":
    sys.exit(main())
