#!/usr/bin/env python3
"""Deny Everything: The Cat on the Keyboard.

A stdlib-only procedural flat illustration. Draws one 1024x1024 frame:
a big orange cat caught sitting on a keyboard, one paw still on the keys,
wide innocent eyes on the viewer, gibberish glowing on the monitor behind.
Writes a PNG by hand (zlib + struct), no external imports.
"""

import math
import os
import struct
import zlib

W = H = 1024


def rgb(hexstr):
    h = hexstr.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


# Palette: warm room, glowing screen, high-contrast orange cat.
WALL_TOP = rgb("#232946")
WALL_BOT = rgb("#3d2c50")
DESK = rgb("#8a5a33")
DESK_DARK = rgb("#6e4525")
DESK_EDGE = rgb("#5b3820")
MON_FRAME = rgb("#151824")
SCREEN = rgb("#c9f2ff")
SCREEN_EDGE = rgb("#8fd8f2")
INK = rgb("#17324a")
CAT = rgb("#f59b3c")
CAT_DARK = rgb("#d97726")
CAT_STRIPE = rgb("#b95d14")
CREAM = rgb("#fff1d6")
PINK = rgb("#ff9db0")
NOSE = rgb("#e85d75")
EYE_WHITE = rgb("#ffffff")
PUPIL = rgb("#1c1410")
KB_BODY = rgb("#2b2f42")
KB_PLATE = rgb("#3a3f5c")
KEY = rgb("#e8e4d8")
KEY_ALT = rgb("#cfd6e4")
KEY_HOT = rgb("#ffb020")
SHADOW = rgb("#1a1430")


class Canvas:
    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.buf = bytearray(w * h * 3)

    def _span(self, y, x0, x1, color):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(x0))
        x1 = min(self.w - 1, int(x1))
        if x1 < x0:
            return
        i = (y * self.w + x0) * 3
        n = x1 - x0 + 1
        self.buf[i:i + n * 3] = bytes(color) * n

    def rect(self, x0, y0, x1, y1, color):
        for y in range(max(0, int(y0)), min(self.h - 1, int(y1)) + 1):
            self._span(y, x0, x1, color)

    def ellipse(self, cx, cy, rx, ry, color):
        for y in range(int(cy - ry), int(cy + ry) + 1):
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self._span(y, cx - dx, cx + dx, color)

    def ellipse_ring(self, cx, cy, rx, ry, thick, color):
        irx, iry = rx - thick, ry - thick
        for y in range(int(cy - ry), int(cy + ry) + 1):
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            ti = (y - cy) / iry if iry > 0 else 2
            if abs(ti) < 1:
                idx = irx * math.sqrt(1 - ti * ti)
                self._span(y, cx - dx, cx - idx, color)
                self._span(y, cx + idx, cx + dx, color)
            else:
                self._span(y, cx - dx, cx + dx, color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def polygon(self, pts, color):
        ys = [p[1] for p in pts]
        for y in range(max(0, int(min(ys))), min(self.h - 1, int(max(ys))) + 1):
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if y0 == y1:
                    continue
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(y, xs[i], xs[i + 1], color)

    def line(self, x0, y0, x1, y1, thick, color):
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy) or 1
        nx, ny = -dy / length * thick / 2, dx / length * thick / 2
        self.polygon([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
                      (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], color)
        self.circle(x0, y0, thick / 2, color)
        self.circle(x1, y1, thick / 2, color)

    def polyline(self, pts, thick, color):
        for i in range(len(pts) - 1):
            self.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                      thick, color)

    def arc(self, cx, cy, rx, ry, a0, a1, thick, color):
        steps = 28
        pts = []
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.polyline(pts, thick, color)

    def rounded_rect(self, x0, y0, x1, y1, r, color):
        self.rect(x0 + r, y0, x1 - r, y1, color)
        self.rect(x0, y0 + r, x1, y1 - r, color)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.circle(cx, cy, r, color)


# Tiny 5x7 bitmap font, only the glyphs the gibberish needs.
FONT = {
    "a": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "s": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "d": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    "f": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "g": ["01110", "10001", "10000", "10111", "10001", "10001", "01110"],
    "h": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "j": ["00111", "00010", "00010", "00010", "00010", "10010", "01100"],
    "k": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "l": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "q": ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
    "w": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "e": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "r": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "t": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "u": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "i": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "o": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "p": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    "x": ["10001", "01010", "00100", "00100", "00100", "01010", "10001"],
    "c": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "v": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "b": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "n": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "m": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    ";": ["00110", "00110", "00000", "00000", "00110", "00110", "00100"],
    ",": ["00000", "00000", "00000", "00000", "00110", "00110", "00100"],
    ".": ["00000", "00000", "00000", "00000", "00000", "00110", "00110"],
    "?": ["01110", "10001", "00001", "00110", "00100", "00000", "00100"],
    " ": ["00000"] * 7,
}


def draw_text(c, x, y, text, scale, color):
    cx = x
    for ch in text.lower():
        glyph = FONT.get(ch, FONT[" "])
        for row, bits in enumerate(glyph):
            for col, bit in enumerate(bits):
                if bit == "1":
                    c.rect(cx + col * scale, y + row * scale,
                           cx + (col + 1) * scale - 1,
                           y + (row + 1) * scale - 1, color)
        cx += 6 * scale
    return cx


def draw_room(c):
    # Wall gradient.
    for y in range(H):
        t = y / H
        col = tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t)
                    for i in range(3))
        c._span(y, 0, W - 1, col)
    # A few wall stars / dust dots for depth.
    for x, y, r in ((70, 90, 5), (150, 200, 4), (60, 330, 4), (960, 540, 4),
                    (90, 520, 5), (700, 40, 4)):
        c.circle(x, y, r, rgb("#6b5b8f"))
    # Desk.
    c.rect(0, 742, W - 1, H - 1, DESK)
    c.rect(0, 742, W - 1, 758, DESK_EDGE)
    for x in range(40, W, 170):
        c.line(x, 790, x - 30, 1010, 5, DESK_DARK)


def draw_monitor(c):
    # Glow halo, frame, stand.
    c.rounded_rect(548, 52, 986, 452, 26, rgb("#3f5a7a"))
    c.rounded_rect(560, 64, 974, 440, 20, MON_FRAME)
    c.rounded_rect(584, 88, 950, 404, 12, SCREEN)
    c.rect(584, 88, 950, 104, SCREEN_EDGE)
    c.polygon([(730, 440), (806, 440), (826, 500), (710, 500)], MON_FRAME)
    c.rounded_rect(664, 492, 872, 518, 10, MON_FRAME)
    # The evidence: fresh gibberish, still being "typed".
    # Kept right of the cat's head so every line reads in full.
    lines = ["asdfghjkl;;", "qwertyuiopp", "zxcvbnm,,,,",
             "asdfasdfasd", "hjkl;hjkl;;"]
    y = 128
    for i, text in enumerate(lines):
        draw_text(c, 706, y, text, 3, INK)
        y += 52
        if i == 1:
            c.rect(706, y - 16, 934, y - 11, rgb("#7fc4de"))
    # Blinking cursor block after the last line.
    c.rect(706 + 11 * 18 + 4, 128 + 4 * 52, 706 + 11 * 18 + 18,
           128 + 4 * 52 + 21, INK)
    # Little red "recording" dot: caught on camera.
    c.circle(930, 116, 11, rgb("#ff4757"))
    c.circle(930, 116, 5, rgb("#ffd6da"))


def draw_keyboard(c):
    # Soft shadow on the desk.
    c.ellipse(512, 972, 470, 42, DESK_DARK)
    # Trapezoid body, wider at the front.
    c.polygon([(120, 756), (904, 756), (982, 962), (42, 962)], KB_BODY)
    c.polygon([(140, 772), (884, 772), (952, 946), (72, 946)], KB_PLATE)
    # Key rows with slight perspective widening toward the viewer.
    rows = [(786, 118, 906), (832, 104, 920), (878, 90, 934), (922, 78, 946)]
    for ri, (y, x0, x1) in enumerate(rows):
        n = 13
        kw = (x1 - x0) / n
        for i in range(n):
            kx = x0 + i * kw
            color = KEY if (i + ri) % 3 else KEY_ALT
            # The guilty zone: keys under the paw glow hot and sit lower.
            hot = ri in (1, 2) and i in (9, 10, 11)
            if hot:
                color = KEY_HOT
            drop = 7 if hot else 0
            c.rounded_rect(kx + 4, y + drop, kx + kw - 5, y + 34 + drop, 7,
                           color)
            # Tiny legend dot on each cap.
            c.circle(kx + kw / 2, y + 17 + drop, 4, rgb("#8a8fa8"))
    # Spacebar.
    c.rounded_rect(330, 922, 640, 956, 8, KEY)


def draw_cat(c):
    # Tail curling up behind the body on the left, striped tip.
    tail = [(260, 820), (120, 800), (64, 680), (66, 540), (116, 440)]
    c.polyline(tail, 72, CAT_STRIPE)   # dark under-stroke separates it
    c.polyline(tail, 56, CAT)
    for x, y in ((76, 716), (66, 612), (82, 508)):
        c.line(x - 24, y + 12, x + 24, y - 12, 15, CAT_STRIPE)
    c.circle(116, 440, 30, CREAM)
    c.ellipse_ring(116, 440, 30, 30, 6, CAT_STRIPE)

    # Body: big round loaf planted squarely on the keyboard.
    c.ellipse(440, 672, 272, 238, CAT)
    c.ellipse(440, 724, 168, 176, CREAM)          # belly
    # Side stripes on the body.
    for x, y, dx in ((212, 640, 46), (222, 716, 52), (668, 640, -46),
                     (658, 716, -52)):
        c.line(x, y, x + dx, y + 16, 15, CAT_STRIPE)

    # Ears (behind the head circle).
    c.polygon([(196, 268), (238, 58), (392, 168)], CAT)
    c.polygon([(492, 168), (636, 52), (676, 272)], CAT)
    c.polygon([(240, 232), (264, 118), (346, 176)], PINK)
    c.polygon([(532, 174), (616, 114), (636, 234)], PINK)

    # Head: the whole gag lives here, so it is huge.
    c.ellipse(436, 382, 282, 248, CAT)
    # Forehead tabby stripes.
    for x in (356, 436, 516):
        c.line(x, 152, x + (0 if x == 436 else (14 if x < 436 else -14)),
               224, 17, CAT_STRIPE)
    # Cheek stripes.
    for sx, ex, y in ((176, 248, 420), (186, 252, 478),
                      (696, 624, 420), (686, 620, 478)):
        c.line(sx, y, ex, y + 10, 13, CAT_STRIPE)

    # Cream muzzle.
    c.ellipse(372, 512, 104, 74, CREAM)
    c.ellipse(500, 512, 104, 74, CREAM)
    # Blush.
    c.ellipse(238, 500, 44, 26, PINK)
    c.ellipse(634, 500, 44, 26, PINK)

    # Raised innocent brows.
    c.arc(330, 300, 72, 44, 195, 340, 13, CAT_STRIPE)
    c.arc(542, 300, 72, 44, 200, 345, 13, CAT_STRIPE)

    # Huge wide eyes locked on the viewer: "who, me?"
    for ex in (330, 542):
        c.ellipse(ex, 386, 70, 86, EYE_WHITE)
        c.ellipse_ring(ex, 386, 70, 86, 7, CAT_STRIPE)
        c.ellipse(ex, 396, 34, 48, PUPIL)
        c.circle(ex - 13, 372, 13, EYE_WHITE)
        c.circle(ex + 12, 420, 7, EYE_WHITE)

    # Nose and tiny open "o" mouth of pure denial.
    c.polygon([(408, 486), (464, 486), (436, 516)], NOSE)
    c.ellipse(436, 556, 25, 31, rgb("#7a2e35"))
    c.ellipse(436, 568, 15, 13, PINK)

    # Whiskers.
    for sx, sy, ex, ey in ((300, 500, 96, 462), (298, 532, 104, 544),
                           (306, 560, 140, 622), (572, 500, 776, 462),
                           (574, 532, 768, 544), (566, 560, 732, 622)):
        c.line(sx, sy, ex, ey, 7, CREAM)

    # Left paw tucked innocently on the desk edge of the keyboard.
    c.line(300, 700, 252, 838, 84, CAT)
    c.ellipse(248, 856, 66, 44, CREAM)
    for dx in (-32, 0, 32):
        c.line(248 + dx, 832, 248 + dx, 862, 7, CAT_STRIPE)

    # THE guilty paw: stretched out, still planted on the hot keys.
    c.line(596, 668, 756, 812, 88, CAT)
    c.line(648, 724, 700, 762, 15, CAT_STRIPE)
    c.ellipse(776, 840, 82, 52, CREAM)
    for dx in (-44, -15, 15, 44):
        c.line(776 + dx, 812, 776 + dx, 848, 8, CAT_STRIPE)
    # Pressed-key impact marks around the paw.
    for x0, y0, x1, y1 in ((872, 776, 916, 748), (884, 836, 934, 836),
                           (700, 756, 676, 714)):
        c.line(x0, y0, x1, y1, 11, rgb("#ffd166"))

    # Feet poking out at the front of the keyboard.
    c.ellipse(196, 934, 78, 42, CAT)
    c.ellipse(660, 940, 78, 42, CAT)
    for fx in (196, 660):
        for dx in (-36, 0, 36):
            c.line(fx + dx, 916, fx + dx, 946, 8, CAT_STRIPE)


def draw_extras(c):
    # One keycap popped clean off, flying from the guilty paw.
    c.polygon([(852, 690), (916, 664), (940, 722), (876, 750)], KEY_HOT)
    c.polygon([(866, 696), (908, 680), (924, 716), (882, 734)], KEY)
    draw_text(c, 884, 694, "?", 3, INK)
    # Short motion ticks trailing it back toward the paw.
    for x0, y0, x1, y1 in ((838, 700, 800, 688), (846, 736, 806, 738),
                           (862, 764, 832, 786)):
        c.line(x0, y0, x1, y1, 9, rgb("#ffd166"))
    # Sweat drop of a cat who has been caught.
    c.polygon([(726, 238), (692, 316), (760, 316)], rgb("#7fd4ff"))
    c.circle(726, 322, 34, rgb("#7fd4ff"))
    c.circle(714, 312, 10, EYE_WHITE)
    # Big floating question mark: the denial itself.
    draw_text(c, 96, 96, "?", 16, rgb("#ffd166"))


def render():
    c = Canvas(W, H)
    draw_room(c)
    draw_monitor(c)
    draw_keyboard(c)
    draw_cat(c)
    draw_extras(c)
    return c


def write_png(c, path):
    raw = bytearray()
    stride = c.w * 3
    for y in range(c.h):
        raw.append(0)  # filter: none
        raw.extend(c.buf[y * stride:(y + 1) * stride])

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        out += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return out

    ihdr = struct.pack(">IIBBBBB", c.w, c.h, 8, 2, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", ihdr)
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(render(), path)
    print(f"wrote {path} ({size} bytes, {W}x{H})")


if __name__ == "__main__":
    main()
