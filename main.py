#!/usr/bin/env python3
"""One Image: The Fridge at 3 A.M. — SILENT DISCO.

Pure-stdlib deterministic PNG generator. Draws the inside of a fridge at
3:00 a.m. where the leftovers are having a silent disco: every food wears
headphones, eyes closed, dancing to a different song (a different music
bubble over each head), while a crossed-out speaker and a SHHH sign keep
the joke silent. Writes /output/entry.png (1024x1024).

Composition: two shelves of three dancers each, a disco ball and the
3:00 AM clock up top, and the caption band between the shelves spelling
out the gag so it reads in about two seconds.
"""
import math
import os
import struct
import zlib

W = H = 1024
OUTPUT_PATH = "/output/entry.png"
SS = 2                      # supersampling factor for anti-aliasing
IW, IH = W * SS, H * SS
FB = bytearray(IW * IH * 3)

# ---------- palette ----------
INK      = (24, 28, 52)     # outline / dark navy
BG       = (10, 13, 34)
FRIDGE_O = (196, 222, 235)
ICE_TOP  = (224, 244, 250)
ICE_BOT  = (150, 205, 228)
SHELF    = (238, 250, 252)
SHELF_E  = (110, 168, 196)
PINK     = (255, 64, 150)
CYAN     = (0, 205, 230)
YELLOW   = (255, 205, 40)
WHITE    = (255, 255, 255)
CHEEK    = (255, 150, 170)


def _set(x, y, c):
    if 0 <= x < IW and 0 <= y < IH:
        i = (y * IW + x) * 3
        FB[i], FB[i + 1], FB[i + 2] = c


def _span(y, x0, x1, c):
    if y < 0 or y >= IH:
        return
    x0 = max(0, x0); x1 = min(IW - 1, x1)
    if x1 < x0:
        return
    i = (y * IW + x0) * 3
    FB[i:i + (x1 - x0 + 1) * 3] = bytes(c) * (x1 - x0 + 1)


def S(v):
    return int(round(v * SS))


def rect(x, y, w, h, c):
    for yy in range(S(y), S(y + h)):
        _span(yy, S(x), S(x + w) - 1, c)


def ellipse(cx, cy, rx, ry, c):
    cx, cy, rx, ry = S(cx), S(cy), S(rx), S(ry)
    for yy in range(cy - ry, cy + ry + 1):
        t = (yy - cy) / max(1, ry)
        dx = int(rx * math.sqrt(max(0.0, 1 - t * t)))
        _span(yy, cx - dx, cx + dx, c)


def circle(cx, cy, r, c):
    ellipse(cx, cy, r, r, c)


def ring(cx, cy, r, wdt, c):
    steps = max(24, int(r * 2))
    for i in range(steps + 1):
        a = 2 * math.pi * i / steps
        circle(cx + r * math.cos(a), cy + r * math.sin(a), wdt / 2, c)


def poly(pts, c):
    p = [(S(x), S(y)) for x, y in pts]
    ys = [q[1] for q in p]
    for yy in range(min(ys), max(ys) + 1):
        xs = []
        for i in range(len(p)):
            x0, y0 = p[i]; x1, y1 = p[(i + 1) % len(p)]
            if (y0 <= yy < y1) or (y1 <= yy < y0):
                xs.append(x0 + (yy - y0) * (x1 - x0) / (y1 - y0))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(yy, int(xs[i]), int(xs[i + 1]), c)


def poly_outline(pts, wdt, c):
    for i in range(len(pts)):
        line(pts[i][0], pts[i][1], pts[(i + 1) % len(pts)][0],
             pts[(i + 1) % len(pts)][1], wdt, c)


def line(x0, y0, x1, y1, wdt, c):
    d = math.hypot(x1 - x0, y1 - y0)
    steps = max(2, int(d * SS / 2))
    for i in range(steps + 1):
        t = i / steps
        circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, wdt / 2, c)


def arc(cx, cy, r, a0, a1, wdt, c):
    steps = max(8, int(abs(a1 - a0) * r))
    prev = None
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        p = (cx + r * math.cos(a), cy + r * math.sin(a))
        if prev:
            line(prev[0], prev[1], p[0], p[1], wdt, c)
        prev = p


def rrect(x, y, w, h, r, c):
    rect(x + r, y, w - 2 * r, h, c)
    rect(x, y + r, w, h - 2 * r, c)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        circle(cx, cy, r, c)


def rrect_outline(x, y, w, h, r, wdt, c):
    line(x + r, y, x + w - r, y, wdt, c)
    line(x + r, y + h, x + w - r, y + h, wdt, c)
    line(x, y + r, x, y + h - r, wdt, c)
    line(x + w, y + r, x + w, y + h - r, wdt, c)
    arc(x + r, y + r, r, math.pi, 1.5 * math.pi, wdt, c)
    arc(x + w - r, y + r, r, 1.5 * math.pi, 2 * math.pi, wdt, c)
    arc(x + w - r, y + h - r, r, 0, 0.5 * math.pi, wdt, c)
    arc(x + r, y + h - r, r, 0.5 * math.pi, math.pi, wdt, c)


# ---------- stroke font (unit box, y down) ----------
GLYPH = {
    'A': [[(0, 1), (.5, 0), (1, 1)], [(.22, .62), (.78, .62)]],
    'C': [[(.95, .2), (.6, 0), (.25, .08), (0, .35), (0, .65), (.25, .92), (.6, 1), (.95, .8)]],
    'D': [[(0, 0), (0, 1)], [(0, 0), (.55, 0), (.95, .25), (1, .5), (.95, .75), (.55, 1), (0, 1)]],
    'E': [[(1, 0), (0, 0), (0, 1), (1, 1)], [(0, .5), (.75, .5)]],
    'F': [[(1, 0), (0, 0), (0, 1)], [(0, .5), (.75, .5)]],
    'G': [[(.95, .2), (.6, 0), (.25, .08), (0, .35), (0, .65), (.25, .92), (.65, 1), (1, .85), (1, .55), (.55, .55)]],
    'H': [[(0, 0), (0, 1)], [(1, 0), (1, 1)], [(0, .5), (1, .5)]],
    'I': [[(.5, 0), (.5, 1)], [(.15, 0), (.85, 0)], [(.15, 1), (.85, 1)]],
    'K': [[(0, 0), (0, 1)], [(1, 0), (0, .5), (1, 1)]],
    'L': [[(0, 0), (0, 1), (1, 1)]],
    'M': [[(0, 1), (0, 0), (.5, .55), (1, 0), (1, 1)]],
    'N': [[(0, 1), (0, 0), (1, 1), (1, 0)]],
    'O': [[(.5, 0), (.9, .08), (1, .35), (1, .65), (.9, .92), (.5, 1), (.1, .92), (0, .65), (0, .35), (.1, .08), (.5, 0)]],
    'R': [[(0, 1), (0, 0), (.65, 0), (.95, .18), (.95, .38), (.65, .55), (0, .55)], [(.5, .55), (1, 1)]],
    'S': [[(.95, .15), (.6, 0), (.2, .05), (0, .25), (.15, .45), (.85, .58), (1, .78), (.8, .97), (.35, 1), (0, .85)]],
    'T': [[(0, 0), (1, 0)], [(.5, 0), (.5, 1)]],
    'V': [[(0, 0), (.5, 1), (1, 0)]],
    'Y': [[(0, 0), (.5, .45), (1, 0)], [(.5, .45), (.5, 1)]],
    '3': [[(.1, .12), (.55, 0), (.9, .15), (.85, .38), (.5, .48)], [(.5, .48), (.88, .6), (.9, .85), (.55, 1), (.1, .9)]],
    '0': [[(.5, 0), (.9, .08), (1, .35), (1, .65), (.9, .92), (.5, 1), (.1, .92), (0, .65), (0, .35), (.1, .08), (.5, 0)]],
    ':': [[(.5, .28), (.52, .3)], [(.5, .72), (.52, .74)]],
    '.': [[(.5, .94), (.52, .96)]],
    '!': [[(.5, 0), (.5, .68)], [(.5, .92), (.52, .94)]],
    "'": [[(.5, 0), (.42, .22)]],
    ' ': [],
}


def text_width(s, size):
    return len(s) * size * 0.72


def draw_text(s, cx, y, size, c, wdt=None):
    wdt = wdt or max(3.0, size * 0.16)
    x = cx - text_width(s, size) / 2
    for ch in s.upper():
        for stroke in GLYPH.get(ch, []):
            for i in range(len(stroke) - 1):
                line(x + stroke[i][0] * size * 0.62, y + stroke[i][1] * size,
                     x + stroke[i + 1][0] * size * 0.62,
                     y + stroke[i + 1][1] * size, wdt, c)
        x += size * 0.72


# ---------- scene pieces ----------
def headphones(cx, cy, rx, ry, c, cup):
    """Band over the head + two ear cups. cy = centre of head."""
    arc(cx, cy, rx, math.pi * 1.02, math.pi * 1.98, 13, INK)
    arc(cx, cy, rx, math.pi * 1.02, math.pi * 1.98, 8, c)
    for sx in (-1, 1):
        ex = cx + sx * rx
        rrect(ex - 17, cy - 26, 34, 58, 15, INK)
        rrect(ex - 12, cy - 21, 24, 48, 11, cup)
        circle(ex, cy + 3, 6, WHITE)


def face(cx, cy, scale=1.0, mouth='smile'):
    """Eyes-closed blissful face."""
    for sx in (-1, 1):
        arc(cx + sx * 30 * scale, cy - 6 * scale, 15 * scale,
            math.pi * 0.12, math.pi * 0.88, 7 * scale, INK)
        ellipse(cx + sx * 48 * scale, cy + 22 * scale, 13 * scale, 8 * scale, CHEEK)
    if mouth == 'o':
        ellipse(cx, cy + 30 * scale, 13 * scale, 16 * scale, INK)
        ellipse(cx, cy + 36 * scale, 7 * scale, 7 * scale, (200, 60, 90))
    elif mouth == 'grin':
        arc(cx, cy + 16 * scale, 24 * scale, math.pi * 0.08, math.pi * 0.92, 8 * scale, INK)
        line(cx - 20 * scale, cy + 30 * scale, cx + 20 * scale, cy + 30 * scale, 5 * scale, WHITE)
    else:
        arc(cx, cy + 14 * scale, 22 * scale, math.pi * 0.1, math.pi * 0.9, 8 * scale, INK)


def arm(x0, y0, x1, y1, c):
    line(x0, y0, x1, y1, 17, INK)
    line(x0, y0, x1, y1, 10, c)
    circle(x1, y1, 13, INK)
    circle(x1, y1, 9, c)


def leg(x0, y0, x1, y1, shoe):
    line(x0, y0, x1, y1, 16, INK)
    line(x0, y0, x1, y1, 9, (70, 80, 120))
    ellipse(x1 + 8, y1 + 4, 22, 11, INK)
    ellipse(x1 + 8, y1 + 1, 19, 9, shoe)


def note(x, y, s, c, double=False):
    ellipse(x, y, 11 * s, 8 * s, c)
    line(x + 10 * s, y - 2 * s, x + 10 * s, y - 38 * s, 5 * s, c)
    if double:
        ellipse(x + 34 * s, y - 6 * s, 11 * s, 8 * s, c)
        line(x + 44 * s, y - 8 * s, x + 44 * s, y - 44 * s, 5 * s, c)
        poly([(x + 8 * s, y - 40 * s), (x + 46 * s, y - 46 * s),
              (x + 46 * s, y - 34 * s), (x + 8 * s, y - 28 * s)], c)
    else:
        poly([(x + 10 * s, y - 38 * s), (x + 30 * s, y - 30 * s),
              (x + 28 * s, y - 16 * s), (x + 10 * s, y - 24 * s)], c)


def bubble(cx, cy, r, kind, c):
    """Thought bubble showing which song this dancer hears."""
    circle(cx - r * 0.55, cy + r * 0.95, 7, WHITE)
    circle(cx - r * 0.35, cy + r * 0.72, 10, WHITE)
    ellipse(cx, cy, r, r * 0.78, INK)
    ellipse(cx, cy, r - 5, r * 0.78 - 5, WHITE)
    if kind == 'note':
        note(cx - 8, cy + 16, 0.95, c)
    elif kind == 'double':
        note(cx - 24, cy + 18, 0.85, c, double=True)
    elif kind == 'heart':
        circle(cx - 13, cy - 8, 14, c); circle(cx + 13, cy - 8, 14, c)
        poly([(cx - 25, cy - 2), (cx + 25, cy - 2), (cx, cy + 30)], c)
        note(cx + 16, cy + 22, 0.55, INK)
    elif kind == 'bolt':
        poly([(cx + 6, cy - 30), (cx - 16, cy + 4), (cx - 1, cy + 4),
              (cx - 8, cy + 30), (cx + 18, cy - 6), (cx + 2, cy - 6)], c)
    elif kind == 'moon':
        circle(cx - 4, cy, 24, c)
        circle(cx + 9, cy - 8, 20, WHITE)
        note(cx + 14, cy + 24, 0.55, INK)
    elif kind == 'star':
        pts = []
        for i in range(10):
            a = -math.pi / 2 + i * math.pi / 5
            rr = 28 if i % 2 == 0 else 12
            pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
        poly(pts, c)
        note(cx + 18, cy + 26, 0.5, INK)


def motion(cx, cy, r, c):
    for a0 in (math.pi * 0.65, math.pi * 1.25):
        arc(cx, cy, r, a0, a0 + 0.55, 6, c)


# ---------- characters (baseline = shelf top) ----------
def milk(cx, base):
    # legs first (one kicked up)
    leg(cx - 34, base - 26, cx - 52, base - 4, PINK)
    leg(cx + 34, base - 26, cx + 78, base - 52, CYAN)
    # carton body
    body = [(cx - 68, base - 30), (cx - 68, base - 168), (cx - 40, base - 208),
            (cx + 40, base - 208), (cx + 68, base - 168), (cx + 68, base - 30)]
    poly(body, WHITE); poly_outline(body, 8, INK)
    poly([(cx - 68, base - 168), (cx - 40, base - 208), (cx + 40, base - 208),
          (cx + 68, base - 168)], (70, 150, 235))
    line(cx - 40, base - 208, cx + 40, base - 208, 9, INK)
    rect(cx - 68, base - 84, 136, 54, (70, 150, 235))
    draw_text("MILK", cx, base - 74, 30, WHITE, 5)
    arm(cx - 66, base - 130, cx - 118, base - 196, WHITE)   # both arms up
    arm(cx + 66, base - 130, cx + 112, base - 204, WHITE)
    face(cx, base - 128, 0.95, 'o')
    headphones(cx, base - 138, 76, 76, PINK, PINK)
    motion(cx, base - 120, 128, PINK)


def cheese(cx, base):
    leg(cx - 40, base - 22, cx - 84, base - 58, CYAN)
    leg(cx + 40, base - 22, cx + 56, base - 2, PINK)
    body = [(cx - 96, base - 28), (cx + 96, base - 28), (cx + 20, base - 196),
            (cx - 62, base - 176)]
    poly(body, (255, 190, 30)); poly_outline(body, 8, INK)
    for hx, hy, hr in ((-58, -58, 16), (58, -52, 12), (8, -162, 10), (-64, -128, 9)):
        circle(cx + hx, base + hy, hr, INK)
        circle(cx + hx, base + hy, hr - 4, (232, 150, 10))
    arm(cx - 74, base - 96, cx - 130, base - 70, (255, 190, 30))  # dab-ish
    arm(cx + 74, base - 96, cx + 124, base - 178, (255, 190, 30))
    face(cx - 4, base - 104, 1.0, 'grin')
    headphones(cx - 4, base - 112, 84, 84, CYAN, CYAN)
    motion(cx, base - 100, 140, CYAN)


def egg(cx, base):
    leg(cx - 30, base - 20, cx - 46, base - 2, YELLOW)
    leg(cx + 30, base - 20, cx + 76, base - 44, PINK)
    ellipse(cx, base - 108, 76, 96, INK)
    ellipse(cx, base - 108, 70, 90, WHITE)
    ellipse(cx, base - 92, 42, 42, INK)
    ellipse(cx, base - 92, 37, 37, (255, 165, 0))       # yolk belly
    arm(cx - 64, base - 118, cx - 116, base - 176, WHITE)
    arm(cx + 64, base - 118, cx + 118, base - 96, WHITE)
    face(cx, base - 146, 0.9, 'smile')
    headphones(cx, base - 140, 78, 78, (150, 80, 255), (150, 80, 255))
    motion(cx, base - 120, 126, (150, 80, 255))


def pickle(cx, base):
    leg(cx - 26, base - 24, cx - 64, base - 66, YELLOW)
    leg(cx + 26, base - 24, cx + 44, base - 2, CYAN)
    # tilted body: draw as rotated ellipse via polygon
    pts = []
    for i in range(40):
        a = 2 * math.pi * i / 40
        ex, ey = 58 * math.cos(a), 118 * math.sin(a)
        ca, sa = math.cos(-0.22), math.sin(-0.22)
        pts.append((cx + ex * ca - ey * sa, base - 138 + ex * sa + ey * ca))
    poly(pts, INK)
    pts2 = [(cx + (x - cx) * 0.9, base - 138 + (y - (base - 138)) * 0.94) for x, y in pts]
    poly(pts2, (70, 180, 70))
    for bx, by in ((-30, -210), (26, -196), (-38, -120), (34, -96), (-16, -58)):
        circle(cx + bx, base + by, 7, (45, 140, 45))
    arm(cx - 52, base - 150, cx - 116, base - 210, (70, 180, 70))
    arm(cx + 54, base - 140, cx + 118, base - 116, (70, 180, 70))
    face(cx + 6, base - 178, 0.95, 'o')
    headphones(cx + 10, base - 184, 66, 66, YELLOW, YELLOW)
    motion(cx, base - 150, 132, (70, 200, 90))


def ketchup(cx, base):
    leg(cx - 30, base - 22, cx - 50, base - 2, WHITE)
    leg(cx + 30, base - 22, cx + 82, base - 60, YELLOW)
    body = [(cx - 58, base - 28), (cx - 58, base - 176), (cx - 26, base - 212),
            (cx + 26, base - 212), (cx + 58, base - 176), (cx + 58, base - 28)]
    poly(body, (225, 40, 45)); poly_outline(body, 8, INK)
    rrect(cx - 24, base - 252, 48, 44, 8, INK)          # cap
    rrect(cx - 18, base - 246, 36, 34, 6, WHITE)
    ellipse(cx, base - 92, 44, 48, INK)                 # label
    ellipse(cx, base - 92, 39, 43, WHITE)
    circle(cx, base - 100, 19, (225, 40, 45))           # tomato
    poly([(cx - 12, base - 122), (cx + 12, base - 122), (cx, base - 110)], (70, 180, 70))
    arm(cx - 56, base - 150, cx - 112, base - 96, (225, 40, 45))
    arm(cx + 56, base - 150, cx + 108, base - 222, (225, 40, 45))
    face(cx, base - 182, 0.85, 'grin')
    headphones(cx, base - 178, 66, 66, CYAN, CYAN)
    motion(cx, base - 150, 124, (255, 90, 90))


def bowl(cx, base):
    leg(cx - 44, base - 18, cx - 88, base - 52, PINK)
    leg(cx + 44, base - 18, cx + 66, base - 2, CYAN)
    # noodle swirl on top
    for i, (ox, oy, r) in enumerate(((-52, -168, 34), (0, -188, 40), (52, -168, 34),
                                     (-26, -196, 30), (28, -198, 30))):
        circle(cx + ox, base + oy, r, INK)
        circle(cx + ox, base + oy, r - 5, (255, 214, 120))
    arc(cx - 30, base - 196, 20, 0, 5.2, 6, (232, 170, 60))
    arc(cx + 34, base - 192, 17, 1, 6.0, 6, (232, 170, 60))
    arc(cx - 52, base - 178, 22, math.pi, 2 * math.pi, 6, (232, 170, 60))
    arc(cx + 2, base - 200, 24, math.pi, 2 * math.pi, 6, (232, 170, 60))
    arc(cx + 52, base - 178, 20, math.pi, 2 * math.pi, 6, (232, 170, 60))
    line(cx - 78, base - 176, cx - 84, base - 132, 7, (255, 214, 120))  # dangling noodle
    circle(cx + 58, base - 206, 15, INK)                # meatball
    circle(cx + 58, base - 206, 11, (165, 85, 45))
    # bowl body (half-ellipse)
    pts = []
    for i in range(33):
        a = math.pi * i / 32
        pts.append((cx + 104 * math.cos(a), base - 150 + 122 * math.sin(a)))
    poly(pts, INK)
    pts2 = [(cx + (x - cx) * 0.93, base - 150 + (y - (base - 150)) * 0.92) for x, y in pts]
    poly(pts2, (120, 70, 220))
    rect(cx - 104, base - 160, 208, 18, INK)
    rect(cx - 98, base - 156, 196, 11, (160, 110, 245))
    arm(cx - 92, base - 108, cx - 146, base - 172, (255, 214, 120))
    arm(cx + 92, base - 108, cx + 148, base - 150, (255, 214, 120))
    face(cx, base - 96, 1.05, 'smile')
    headphones(cx, base - 162, 90, 90, PINK, PINK)
    motion(cx, base - 130, 158, PINK)


def shelf(y):
    rect(96, y, 832, 16, SHELF)
    rect(96, y + 16, 832, 10, SHELF_E)
    line(96, y, 928, y, 5, INK)


def draw():
    rect(0, 0, W, H, BG)
    # fridge shell + interior gradient
    rrect(42, 30, 940, 964, 36, FRIDGE_O)
    rrect_outline(42, 30, 940, 964, 36, 7, INK)
    for i in range(56):
        t = i / 55
        c = tuple(int(ICE_TOP[k] + (ICE_BOT[k] - ICE_TOP[k]) * t) for k in range(3))
        rect(78, 66 + i * 16, 868, 17, c)
    # side walls shading + door gasket hint
    rect(78, 66, 26, 896, (170, 214, 232))
    rect(920, 66, 26, 896, (170, 214, 232))
    # bulb glow
    for r, c in ((110, (255, 246, 200)), (76, (255, 240, 170)), (44, (255, 235, 150))):
        ellipse(512, 96, r, r * 0.55, c)
    # disco light spots on back wall
    for x, y, r, c in ((210, 300, 46, (255, 190, 220)), (512, 262, 52, (180, 240, 255)),
                       (814, 300, 46, (255, 240, 170)), (210, 640, 52, (180, 240, 255)),
                       (512, 606, 46, (255, 240, 170)), (814, 640, 52, (255, 190, 220))):
        circle(x, y, r, c)

    # title sign
    draw_text("SILENT DISCO", 512, 88, 52, INK, 11)
    draw_text("SILENT DISCO", 510, 86, 52, PINK, 8)
    # clock (left) + SHHH sign (right)
    rrect(104, 78, 148, 72, 14, INK)
    rrect(110, 84, 136, 60, 10, (18, 24, 48))
    draw_text("3:00", 158, 96, 36, CYAN, 6)
    draw_text("AM", 231, 116, 16, CYAN, 3)
    rrect(772, 78, 148, 72, 14, INK)
    rrect(778, 84, 136, 60, 10, WHITE)
    draw_text("SHHH!", 846, 98, 33, (225, 40, 45), 6)

    # disco ball
    line(512, 152, 512, 192, 6, INK)
    circle(512, 244, 52, INK)
    circle(512, 244, 47, (200, 220, 240))
    for dy in (-26, -9, 9, 26):
        arc(512, 244 + dy, 46, math.pi * 0.08, math.pi * 0.92, 3, (140, 170, 200))
    for dx in (-26, -9, 9, 26):
        line(512 + dx, 202, 512 + dx, 286, 3, (140, 170, 200))
    for x, y, c in ((488, 218, PINK), (530, 210, CYAN), (512, 252, YELLOW),
                    (540, 244, PINK), (484, 250, CYAN)):
        circle(x, y, 7, c)
    for x, y in ((428, 196), (596, 196), (452, 282), (572, 282)):
        line(x - 12, y, x + 12, y, 5, YELLOW)
        line(x, y - 12, x, y + 12, 5, YELLOW)

    # shelves + characters
    shelf(512)
    shelf(908)
    milk(218, 512)
    cheese(512, 512)
    egg(806, 512)
    pickle(218, 908)
    ketchup(512, 908)
    bowl(806, 908)

    # different-song bubbles
    bubble(330, 252, 52, 'note', PINK)
    bubble(640, 246, 52, 'bolt', (240, 170, 0))
    bubble(688, 340, 48, 'heart', (225, 40, 90))
    bubble(332, 646, 52, 'double', (70, 160, 60))
    bubble(648, 638, 50, 'moon', (90, 90, 220))
    bubble(672, 726, 48, 'star', (240, 170, 0))

    # middle shelf caption band
    rrect(162, 540, 700, 46, 20, INK)
    draw_text("EVERYONE HEARS A DIFFERENT SONG", 512, 551, 26, WHITE, 5)

    # crossed-out speaker, bottom-left corner
    rrect(318, 826, 86, 66, 10, INK)
    rrect(324, 832, 74, 54, 8, (60, 70, 110))
    poly([(340, 848), (354, 848), (370, 836), (370, 882), (354, 870), (340, 870)], WHITE)
    line(318, 826, 404, 892, 11, (225, 40, 45))
    line(404, 826, 318, 892, 11, (225, 40, 45))

    # cold mist at the bottom
    for x, y, r in ((180, 946, 60), (330, 956, 70), (512, 948, 76),
                    (700, 956, 70), (850, 946, 60)):
        ellipse(x, y + 8, r, 14, (214, 240, 248))
    # frost sparkles
    for x, y in ((140, 220), (884, 220), (140, 560), (884, 560), (140, 760), (884, 760)):
        line(x - 10, y, x + 10, y, 4, WHITE)
        line(x, y - 10, x, y + 10, 4, WHITE)


def encode_png():
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        row0 = (2 * y) * IW * 3
        row1 = (2 * y + 1) * IW * 3
        for x in range(W):
            i0 = row0 + 6 * x
            i1 = row1 + 6 * x
            for k in range(3):
                raw.append((FB[i0 + k] + FB[i0 + k + 3] +
                            FB[i1 + k] + FB[i1 + k + 3]) // 4)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))


def main():
    draw()
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    with open(OUTPUT_PATH, "wb") as fh:
        fh.write(encode_png())


if __name__ == "__main__":
    main()
