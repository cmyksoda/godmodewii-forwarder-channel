"""The channel's pictures, drawn in libogc's 8x16 console font: the banner logo and the icon's parts."""
from pathlib import Path

import numpy as np
from PIL import Image


FONT = (Path(__file__).resolve().parent / "console_font_8x16.bin").read_bytes()

# GodModeWii's own splash (source/ui.c, ui_splash).
LOGO = [
    "  ____           _ __  __           _      __        ___ _ ",
    " / ___| ___   __| |  \\/  | ___   __| | ___ \\ \\      / (_|_)",
    "| |  _ / _ \\ / _` | |\\/| |/ _ \\ / _` |/ _ \\ \\ \\ /\\ / /| | |",
    "| |_| | (_) | (_| | |  | | (_) | (_| |  __/  \\ V  V / | | |",
    " \\____|\\___/ \\__,_|_|  |_|\\___/ \\__,_|\\___|   \\_/\\_/  |_|_|",
]
CYAN = (25, 248, 248)
NAVY = (2, 0, 112)
TEAL = (12, 124, 123)
GRAY = (204, 204, 204)
WHITE = (255, 255, 255)
# No "[SEEP] seeprom:/": at 16 characters it fills all 128 px a 4:3 Menu shows of the icon.
DRIVES = ["[SD  ] sd:/", "[USB1] usb1:/", "[NAND] nand:/", "[DISC] disc:/", "[MCA ] mca:/", "[KEYS] keys:/"]

OUTLINE = 7
FILL_GAP = 12
# The icon's logo is half the splash's size, where shrunk console-font glyphs blur, so it is redrawn in cells.
ICON_LOGO_CELL = (4, 8)
ICON_OUTLINE = 4
ICON_FILL_GAP = 8


def glyph_rows(ch):
    """One console-font character as 16 rows of 8 bits, the left pixel in bit 7."""
    return list(FONT[ord(ch) * 16:ord(ch) * 16 + 16])


def text_mask(lines):
    """True where the console font lights a pixel."""
    cols = max(len(line) for line in lines)
    mask = np.zeros((len(lines) * 16, cols * 8), bool)
    for row, line in enumerate(lines):
        for col, ch in enumerate(line):
            glyph = FONT[ord(ch) * 16:ord(ch) * 16 + 16]
            for y, bits in enumerate(glyph):
                for x in range(8):
                    mask[row * 16 + y, col * 8 + x] = bits >> (7 - x) & 1
    return mask


def _shift_or(mask, offsets):
    h, w = mask.shape
    out = np.zeros_like(mask)
    for dy, dx in offsets:
        out[max(0, dy):h + min(0, dy), max(0, dx):w + min(0, dx)] |= \
            mask[max(0, -dy):h - max(0, dy), max(0, -dx):w - max(0, dx)]
    return out


def _square(r):
    return [(dy, dx) for dy in range(-r, r + 1) for dx in range(-r, r + 1)]


def _cut(r):
    return [(dy, dx) for dy, dx in _square(r) if abs(dx) + abs(dy) <= r * 1.4]


def _line(x0, y0, x1, y1):
    n = max(abs(x1 - x0), abs(y1 - y0), 1)
    return [(x0 + (x1 - x0) * t // n, y0 + (y1 - y0) * t // n) for t in range(n + 1)]


def _glyph(ch, w, h):
    """One logo character as 1 px strokes in a w x h cell, and the ends that should meet a neighbor's."""
    b, mid = h - 1, (w - 1) // 2
    if ch == "_":
        return {(x, b) for x in range(w)}, [(0, b), (w - 1, b)]
    if ch == "|":
        return {(mid, y) for y in range(h)}, [(mid, 0), (mid, b)]
    if ch == "/":
        return {(w - 1 - y * w // h, y) for y in range(h)}, [(w - 1, 0), (0, b)]
    if ch == "\\":
        return {(y * w // h, y) for y in range(h)}, [(0, 0), (w - 1, b)]
    if ch == "(":
        q = max(1, h // 4)
        arc = {*_line(w - 1, 0, 0, q), *((0, y) for y in range(q, h - q)), *_line(0, b - q, w - 1, b)}
        return arc, [(w - 1, 0), (w - 1, b)]
    if ch == ")":
        arc, ends = _glyph("(", w, h)
        return {(w - 1 - x, y) for x, y in arc}, [(w - 1 - x, y) for x, y in ends]
    # In this logo ` and , only turn the corners of a d's bowl into its stem.
    if ch == "`":
        return {(x, b) for x in range(mid + 1)}, [(0, b), (mid, b)]
    if ch == ",":
        return {(x, b) for x in range(w)} | {(mid, y) for y in range(h)}, [(0, b), (w - 1, b), (mid, 0)]
    if ch == "V":
        left = {(min(mid, y * (mid + 1) // h), y) for y in range(h)}
        return left | {(w - 1 - x, y) for x, y in left}, [(0, 0), (w - 1, 0)]
    return set(), []


def cell_mask(lines, w, h):
    """ASCII art redrawn as strokes in w x h cells, each loose end joined to the nearest other stroke so the
    letter outlines close, and every stroke 2 px tall, since an interlaced TV flickers 1 px lines."""
    cols = max(len(line) for line in lines)
    cell = np.zeros((len(lines) * h, cols * w), int)
    run = np.zeros_like(cell)
    ends = []
    for r, line in enumerate(lines):
        for c, ch in enumerate(line):
            oy, ox, here = r * h, c * w, r * cols + c + 1
            # A run of _ across or | down is one stroke, so the ends where it continues are not loose.
            if ch == "_" and c and line[c - 1] == "_":
                stroke = run[oy + h - 1, ox - 1]
            elif ch == "|" and r and lines[r - 1][c:c + 1] == "|":
                stroke = run[oy - 1, ox + (w - 1) // 2]
            else:
                stroke = here
            pixels, loose = _glyph(ch, w, h)
            for x, y in pixels:
                cell[oy + y, ox + x], run[oy + y, ox + x] = here, stroke
            ends += [(here, stroke, ox + x, oy + y) for x, y in loose]
    mask = cell > 0
    for here, stroke, x, y in ends:
        near = cell[max(0, y - 1):y + 2, max(0, x - 1):x + 2]
        if ((near > 0) & (near != here)).any():
            continue
        ys, xs = np.nonzero((run > 0) & (run != stroke))
        reach = np.maximum(abs(xs - x), abs(ys - y))
        i = np.argmin(reach * 1024 + abs(xs - x) + abs(ys - y))
        if reach[i] <= w:
            for px, py in _line(x, y, xs[i], ys[i]):
                mask[py, px] = True
    mask[:-1] = mask[:-1] | mask[1:]
    return mask


def _backed(strokes, gap, outline):
    """Cyan strokes on black, the gaps between them filled and a cut-corner outline around, as an RGBA image
    and the strokes' offset in it."""
    strokes = np.pad(strokes, gap + outline)
    filled = ~_shift_or(~_shift_or(strokes, _square(gap)), _square(gap))
    backing = _shift_or(filled, _cut(outline))
    ys, xs = np.nonzero(backing)
    top, left = ys.min(), xs.min()
    backing = backing[top:ys.max() + 1, left:xs.max() + 1]
    strokes = strokes[top:ys.max() + 1, left:xs.max() + 1]
    rgba = np.zeros(backing.shape + (4,), np.uint8)
    rgba[backing] = (0, 0, 0, 255)
    rgba[strokes] = CYAN + (255,)
    return Image.fromarray(rgba), (gap + outline - left, gap + outline - top)


def banner_logo():
    """The splash lettering filled black, with a 7 px cut-corner outline, as an RGBA image."""
    return _backed(text_mask(LOGO), FILL_GAP, OUTLINE)


def icon_logo():
    """The splash lettering at half size, redrawn in cells, on a backing like the banner logo's."""
    return _backed(cell_mask(LOGO, *ICON_LOGO_CELL), ICON_FILL_GAP, ICON_OUTLINE)[0]


def text_image(lines, color):
    """Console text in one color on transparent."""
    mask = text_mask(lines)
    rgba = np.zeros(mask.shape + (4,), np.uint8)
    rgba[mask] = tuple(color) + (255,)
    return Image.fromarray(rgba)
