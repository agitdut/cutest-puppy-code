#!/usr/bin/env python3
"""Draw the Cutest Puppy — make.fun bounty
u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8

A program that draws ONE cute puppy image entirely with code and writes
it to /output/entry.png. Pure Python standard library only: a tiny
scanline rasterizer (circles, ellipses, polygons, gradients) plus a
hand-rolled PNG encoder (zlib). No network, no randomness, no clock
reads — two runs produce byte-identical output.

The puppy: a golden cartoon pup with oversized sparkling eyes, floppy
ears, a pink tongue out, blush cheeks and a little red bow, on a warm
cream background with floating hearts.
"""

import math
import os
import struct
import zlib

W = 1024
H = 1024
OUT = "/output/entry.png"

# ---------------------------------------------------------------- palette
CREAM_TOP = (255, 247, 234)
CREAM_BOT = (255, 223, 184)
HALO = (255, 233, 201)
FUR = (243, 194, 107)          # golden fur
FUR_DARK = (201, 138, 61)      # floppy ears
FUR_LIGHT = (255, 243, 220)    # muzzle / chest
OUTLINE = (154, 106, 47)       # soft brown outline
EYE = (58, 42, 26)
NOSE = (74, 46, 34)
TONGUE = (242, 125, 141)
TONGUE_DARK = (226, 96, 116)
BLUSH = (245, 163, 163)
BOW = (232, 93, 107)
BOW_DARK = (201, 74, 88)
HEART = (242, 125, 141)
HEART_LIGHT = (247, 168, 184)
WHITE = (255, 255, 255)
SHADOW = (120, 70, 30)

# ---------------------------------------------------------------- canvas
# Framebuffer: list of bytearray rows, 3 bytes per pixel (RGB).
fb = [bytearray(W * 3) for _ in range(H)]


def _clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def fill_rect(x0, y0, x1, y1, color):
    """Fill an axis-aligned rectangle (clipped)."""
    x0 = _clamp(x0, 0, W)
    x1 = _clamp(x1, 0, W)
    y0 = _clamp(y0, 0, H)
    y1 = _clamp(y1, 0, H)
    if x0 >= x1 or y0 >= y1:
        return
    row = bytes(color) * (x1 - x0)
    for y in range(y0, y1):
        fb[y][x0 * 3:x1 * 3] = row


def blend_px(x, y, color, alpha):
    """Alpha-blend one pixel (alpha 0..1)."""
    if 0 <= x < W and 0 <= y < H:
        i = x * 3
        row = fb[y]
        inv = 1.0 - alpha
        row[i] = int(color[0] * alpha + row[i] * inv + 0.5)
        row[i + 1] = int(color[1] * alpha + row[i + 1] * inv + 0.5)
        row[i + 2] = int(color[2] * alpha + row[i + 2] * inv + 0.5)


def fill_circle(cx, cy, r, color, alpha=1.0):
    """Filled circle, scanline spans (fast path when opaque)."""
    r = int(r)
    if alpha >= 1.0:
        rowbytes = bytes(color)
        for y in range(max(0, cy - r), min(H, cy + r + 1)):
            dy = y - cy
            dx = int(math.sqrt(max(0, r * r - dy * dy)))
            x0 = max(0, cx - dx)
            x1 = min(W, cx + dx + 1)
            if x0 < x1:
                fb[y][x0 * 3:x1 * 3] = rowbytes * (x1 - x0)
    else:
        for y in range(max(0, cy - r), min(H, cy + r + 1)):
            dy = y - cy
            dx = int(math.sqrt(max(0, r * r - dy * dy)))
            for x in range(max(0, cx - dx), min(W, cx + dx + 1)):
                blend_px(x, y, color, alpha)


def fill_ellipse(cx, cy, rx, ry, color, alpha=1.0):
    """Filled axis-aligned ellipse."""
    if alpha >= 1.0:
        rowbytes = bytes(color)
        for y in range(max(0, cy - ry), min(H, cy + ry + 1)):
            dy = (y - cy) / ry
            dx = int(rx * math.sqrt(max(0.0, 1.0 - dy * dy)))
            x0 = max(0, cx - dx)
            x1 = min(W, cx + dx + 1)
            if x0 < x1:
                fb[y][x0 * 3:x1 * 3] = rowbytes * (x1 - x0)
    else:
        for y in range(max(0, cy - ry), min(H, cy + ry + 1)):
            dy = (y - cy) / ry
            dx = int(rx * math.sqrt(max(0.0, 1.0 - dy * dy)))
            for x in range(max(0, cx - dx), min(W, cx + dx + 1)):
                blend_px(x, y, color, alpha)


def fill_poly(points, color, alpha=1.0):
    """Filled polygon (even-odd scanline). Points: list of (x, y)."""
    if not points:
        return
    ys = [p[1] for p in points]
    y0 = max(0, int(math.floor(min(ys))))
    y1 = min(H - 1, int(math.ceil(max(ys))))
    n = len(points)
    for y in range(y0, y1 + 1):
        xs = []
        for i in range(n):
            x1, y1p = points[i]
            x2, y2p = points[(i + 1) % n]
            if (y1p <= y < y2p) or (y2p <= y < y1p):
                t = (y + 0.5 - y1p) / (y2p - y1p)
                xs.append(x1 + t * (x2 - x1))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            xa = max(0, int(math.ceil(xs[k])))
            xb = min(W, int(math.floor(xs[k + 1])) + 1)
            if xa < xb:
                if alpha >= 1.0:
                    fb[y][xa * 3:xb * 3] = bytes(color) * (xb - xa)
                else:
                    for x in range(xa, xb):
                        blend_px(x, y, color, alpha)


def stroke_line(x0, y0, x1, y1, color, width=6):
    """Thick line drawn as a chain of filled circles."""
    steps = int(math.hypot(x1 - x0, y1 - y0)) + 1
    r = width / 2.0
    for i in range(steps + 1):
        t = i / steps
        fill_circle(int(x0 + (x1 - x0) * t), int(y0 + (y1 - y0) * t),
                    int(math.ceil(r)), color)


def arc_points(cx, cy, rx, ry, a0, a1, n=48):
    """Sample points along an ellipse arc (angles in radians)."""
    pts = []
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n
        pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    return pts


def heart_points(cx, cy, s, n=72):
    """Parametric heart curve, scaled by s, centred at (cx, cy)."""
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        x = 16 * math.sin(t) ** 3
        y = (13 * math.cos(t) - 5 * math.cos(2 * t)
             - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((cx + x * s / 16.0, cy - y * s / 16.0))
    return pts


def outlined_circle(cx, cy, r, fill, outline, ow=6):
    fill_circle(cx, cy, r + ow, outline)
    fill_circle(cx, cy, r, fill)


def outlined_ellipse(cx, cy, rx, ry, fill, outline, ow=6):
    fill_ellipse(cx, cy, rx + ow, ry + ow, outline)
    fill_ellipse(cx, cy, rx, ry, fill)


def outlined_poly(points, fill, outline, shrink=0.96):
    """Draw a polygon with a soft outline: full-size outline colour,
    then the same polygon shrunk toward its centroid in fill colour."""
    fill_poly(points, outline)
    cx = sum(p[0] for p in points) / len(points)
    cy = sum(p[1] for p in points) / len(points)
    inner = [(cx + (x - cx) * shrink, cy + (y - cy) * shrink)
             for (x, y) in points]
    fill_poly(inner, fill)


def rot_ellipse_points(cx, cy, rx, ry, angle_deg, n=64):
    """Points of a rotated ellipse (for floppy ears)."""
    a = math.radians(angle_deg)
    ca, sa = math.cos(a), math.sin(a)
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        x = rx * math.cos(t)
        y = ry * math.sin(t)
        pts.append((cx + x * ca - y * sa, cy + x * sa + y * ca))
    return pts


# ---------------------------------------------------------------- background
def draw_background():
    # Vertical gradient, row by row.
    for y in range(H):
        t = y / (H - 1)
        c = tuple(int(CREAM_TOP[i] + (CREAM_BOT[i] - CREAM_TOP[i]) * t)
                  for i in range(3))
        fb[y][:] = bytes(c) * W
    # Soft sun glow, top-left.
    fill_circle(150, 130, 150, (255, 240, 200), alpha=0.55)
    fill_circle(150, 130, 95, (255, 244, 214), alpha=0.6)
    # Big soft halo behind the puppy.
    fill_circle(512, 500, 430, HALO, alpha=0.55)
    fill_circle(512, 500, 400, (255, 238, 214), alpha=0.5)
    # Faint polka dots.
    for (x, y, r) in [(90, 430, 14), (930, 420, 16), (880, 880, 13),
                      (120, 700, 12), (60, 250, 10), (950, 250, 11),
                      (820, 90, 10), (300, 90, 9)]:
        fill_circle(x, y, r, (255, 214, 170), alpha=0.35)


# ---------------------------------------------------------------- the puppy
HEAD_C = (512, 470)
HEAD_R = 295


def draw_ears():
    # The puppy's signature quirk: ONE ear flops up playfully while the
    # other hangs down — a lopsided, personality-driven pup, not a
    # perfectly symmetrical stock cartoon.
    # Left ear: perky, sticking up-left.
    big = rot_ellipse_points(300, 300, 108, 175, 38)
    fill_poly(big, OUTLINE)
    fill_poly(rot_ellipse_points(300, 300, 100, 167, 38), FUR_DARK)
    fill_poly(rot_ellipse_points(292, 288, 58, 115, 38), (232, 170, 105))
    # Right ear: long and floppy, hanging down beside the head.
    cx = 512 + 268
    big = rot_ellipse_points(cx, 520, 116, 243, -24)
    fill_poly(big, OUTLINE)
    fill_poly(rot_ellipse_points(cx, 520, 108, 235, -24), FUR_DARK)
    small = rot_ellipse_points(cx + 8, 540, 62, 165, -24)
    fill_poly(small, (232, 170, 105))


def draw_head():
    outlined_circle(HEAD_C[0], HEAD_C[1], HEAD_R, FUR, OUTLINE, ow=7)
    # Forehead tuft: three little puffs on top.
    for (x, y, r) in [(470, 190, 34), (512, 172, 38), (554, 190, 34)]:
        fill_circle(x, y, r + 5, OUTLINE)
        fill_circle(x, y, r, FUR)
    # Soft cheek fur shading at the sides.
    fill_ellipse(245, 560, 60, 90, (238, 178, 92), alpha=0.5)
    fill_ellipse(779, 560, 60, 90, (238, 178, 92), alpha=0.5)


def draw_bow():
    # Little red bow on the upper-right of the head.
    bx, by = 690, 225
    left = [(bx - 8, by), (bx - 78, by - 42), (bx - 78, by + 42)]
    right = [(bx + 8, by), (bx + 78, by - 42), (bx + 78, by + 42)]
    outlined_poly(left, BOW, BOW_DARK, shrink=0.94)
    outlined_poly(right, BOW, BOW_DARK, shrink=0.94)
    fill_circle(bx, by, 22, BOW_DARK)
    fill_circle(bx, by, 15, BOW)
    fill_circle(bx - 4, by - 5, 5, (255, 180, 190))


def draw_muzzle():
    outlined_ellipse(512, 648, 192, 128, FUR_LIGHT, OUTLINE, ow=6)
    # Nose: rounded top (ellipse) flowing into a soft point below,
    # like a classic cartoon puppy nose.
    fill_ellipse(512, 588, 56, 36, NOSE)
    fill_poly([(468, 596), (556, 596), (512, 640)], NOSE)
    fill_ellipse(490, 578, 15, 8, (255, 255, 255), alpha=0.75)
    # Philtrum + smile.
    stroke_line(512, 628, 512, 668, OUTLINE, width=6)
    # Smile curves: two arcs from the mouth centre out to the cheeks.
    left = arc_points(448, 640, 66, 44, math.radians(10), math.radians(115))
    right = arc_points(576, 640, 66, 44, math.radians(65), math.radians(170))
    for pts in (left, right):
        for i in range(len(pts) - 1):
            stroke_line(int(pts[i][0]), int(pts[i][1]),
                        int(pts[i + 1][0]), int(pts[i + 1][1]),
                        OUTLINE, width=6)
    # Tongue, hanging out below the smile.
    outlined_ellipse(512, 716, 56, 52, TONGUE, OUTLINE, ow=5)
    stroke_line(512, 680, 512, 748, TONGUE_DARK, width=5)
    fill_ellipse(512, 700, 12, 8, (255, 170, 185), alpha=0.8)


def draw_eyes():
    for cx in (395, 629):
        # Eye white rim (cartoon sparkle frame).
        fill_circle(cx, 468, 58, WHITE)
        fill_circle(cx, 468, 54, EYE)
        # Big glossy highlight + tiny sparkle.
        fill_circle(cx - 18, 448, 17, WHITE)
        fill_circle(cx + 16, 488, 7, WHITE)
        # Eye shine arc at the bottom.
        fill_ellipse(cx, 500, 30, 10, (120, 90, 70), alpha=0.55)
    # Eyebrows: two gentle raised arcs above the eyes.
    for cx in (395, 629):
        pts = arc_points(cx, 392, 46, 20, math.radians(195), math.radians(345))
        for i in range(len(pts) - 1):
            stroke_line(int(pts[i][0]), int(pts[i][1]),
                        int(pts[i + 1][0]), int(pts[i + 1][1]),
                        (214, 156, 80), width=9)


def draw_blush():
    fill_circle(318, 600, 42, BLUSH, alpha=0.55)
    fill_circle(706, 600, 42, BLUSH, alpha=0.55)


def draw_chest_and_paws():
    # Cream chest patch peeking below the head.
    outlined_ellipse(512, 905, 215, 135, FUR_LIGHT, OUTLINE, ow=6)
    # Two front paws resting at the bottom edge.
    for cx in (392, 632):
        outlined_ellipse(cx, 952, 98, 58, FUR_LIGHT, OUTLINE, ow=6)
        # Toe lines.
        for dx in (-32, 0, 32):
            stroke_line(cx + dx, 930, cx + dx, 968, OUTLINE, width=5)
        # Paw pad dot.
        fill_ellipse(cx, 962, 20, 10, (245, 190, 190), alpha=0.7)


def draw_extras():
    # Floating hearts.
    for (x, y, s, col) in [(150, 205, 34, HEART),
                           (878, 165, 28, HEART_LIGHT),
                           (905, 745, 24, HEART)]:
        fill_poly(heart_points(x, y, s), col)
    # Small paw print, bottom-left.
    px, py = 138, 838
    fill_ellipse(px, py, 26, 20, FUR_DARK, alpha=0.5)
    for (dx, dy) in [(-24, -22), (0, -28), (24, -22)]:
        fill_circle(px + dx, py + dy, 10, FUR_DARK, alpha=0.5)
    # A tiny butterfly the puppy is watching — the story hook: the pup
    # just noticed it, hence the lopsided ear and the tongue out.
    bx, by = 845, 305
    fill_poly(rot_ellipse_points(bx - 26, by - 12, 26, 16, -30),
              (255, 183, 77))
    fill_poly(rot_ellipse_points(bx + 26, by - 12, 26, 16, 30),
              (255, 183, 77))
    fill_poly(rot_ellipse_points(bx - 20, by + 14, 18, 11, 25),
              (247, 168, 184))
    fill_poly(rot_ellipse_points(bx + 20, by + 14, 18, 11, -25),
              (247, 168, 184))
    fill_ellipse(bx, by, 5, 16, (90, 60, 40))
    stroke_line(bx - 3, by - 14, bx - 12, by - 30, (90, 60, 40), width=3)
    stroke_line(bx + 3, by - 14, bx + 12, by - 30, (90, 60, 40), width=3)
    # Ground shadow under the puppy.
    fill_ellipse(512, 985, 330, 30, SHADOW, alpha=0.16)


# ---------------------------------------------------------------- PNG encode
def png_chunk(kind, data):
    chunk = struct.pack(">I", len(data)) + kind + data
    chunk += struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    return chunk


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)  # filter: None
        raw += fb[y]
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)  # 8-bit RGB
    png = (b"\x89PNG\r\n\x1a\n"
           + png_chunk(b"IHDR", ihdr)
           + png_chunk(b"IDAT", zlib.compress(bytes(raw), 6))
           + png_chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    draw_background()
    draw_ears()
    draw_head()
    draw_bow()
    draw_muzzle()
    draw_eyes()
    draw_blush()
    draw_chest_and_paws()
    draw_extras()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    size = write_png(OUT)
    print(f"wrote {OUT} ({W}x{H}, {size} bytes)")


if __name__ == "__main__":
    main()
