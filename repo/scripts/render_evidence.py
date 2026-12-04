"""Render a text log into a PNG so the evidence can be read as a picture.

Usage: python scripts/render_evidence.py <text> <png> <title> [lines]

A positive line count takes the head of the file, a negative count takes the
tail (for logs whose interesting part is the summary at the end).
"""

from __future__ import annotations

import pathlib
import sys

from PIL import Image, ImageDraw, ImageFont

FONT_CANDIDATES = (
    "C:/Windows/Fonts/consola.ttf",
    "C:/Windows/Fonts/DejaVuSansMono.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/System/Library/Fonts/Menlo.ttc",
)
FONT_SIZE = 15
TITLE_SIZE = 19
LINE_HEIGHT = 21
MARGIN = 18
WRAP = 112
BACKGROUND = (252, 252, 250)
FOREGROUND = (24, 26, 32)
TITLE_COLOR = (12, 60, 120)
BAR_COLOR = (232, 236, 242)
SKIP_PATTERNS = ("generated xml file", "rootdir:")


def pick_font(size: int):
    for candidate in FONT_CANDIDATES:
        if pathlib.Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default()


def load_lines(text_path: pathlib.Path, max_lines: int):
    raw = text_path.read_text(encoding="utf-8", errors="replace").splitlines()
    raw = [
        line
        for line in raw
        if not any(pattern in line for pattern in SKIP_PATTERNS)
    ]
    if max_lines < 0:
        raw = raw[-abs(max_lines):]
    wrapped = []
    for line in raw:
        while len(line) > WRAP:
            wrapped.append(line[:WRAP])
            line = line[WRAP:]
        wrapped.append(line)
    return wrapped[:max_lines] if max_lines > 0 else wrapped


def main() -> int:
    if len(sys.argv) < 4:
        print(__doc__)
        return 2
    text_path = pathlib.Path(sys.argv[1])
    out_path = pathlib.Path(sys.argv[2])
    title = sys.argv[3]
    max_lines = int(sys.argv[4]) if len(sys.argv) > 4 else 40

    lines = load_lines(text_path, max_lines)
    body_font = pick_font(FONT_SIZE)
    title_font = pick_font(TITLE_SIZE)
    height = 46 + MARGIN + LINE_HEIGHT * max(len(lines), 12) + MARGIN + 8
    width = MARGIN * 2 + int(WRAP * FONT_SIZE * 0.62)
    image = Image.new("RGB", (width, height), BACKGROUND)
    draw = ImageDraw.Draw(image)
    draw.rectangle([0, 0, width, 46], fill=BAR_COLOR)
    draw.text((MARGIN, 12), title, font=title_font, fill=TITLE_COLOR)
    y = 46 + MARGIN
    for line in lines:
        draw.text((MARGIN, y), line, font=body_font, fill=FOREGROUND)
        y += LINE_HEIGHT
    out_path.parent.mkdir(parents=True, exist_ok=True)
    image.save(out_path, format="PNG", optimize=True)
    print(
        "wrote " + str(out_path) + " lines=" + str(len(lines)) + " size="
        + str(image.size[0]) + "x" + str(image.size[1])
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
