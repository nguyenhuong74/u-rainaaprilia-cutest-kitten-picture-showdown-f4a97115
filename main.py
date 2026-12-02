#!/usr/bin/env python3
"""Cutest Kitten Picture Showdown entry.

Draws one endearing kitten picture (1024x1024 PNG) entirely with the
Python standard library: a small anti-aliased shape renderer plus a
hand-written PNG encoder. Deterministic, no network, no dependencies.
"""
import math
import os
import struct
import sys
import zlib

W = H = 1024


def clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else hi if v > hi else v


def smooth(edge0, edge1, x):
    t = clamp((x - edge0) / (edge1 - edge0))
    return t * t * (3.0 - 2.0 * t)


def lerp_color(a, b, t):
    return (a[0] + (b[0] - a[0]) * t,
            a[1] + (b[1] - a[1]) * t,
            a[2] + (b[2] - a[2]) * t)


class Canvas:
    def __init__(self):
        self.px = bytearray(W * H * 3)

    def blend(self, x, y, color, alpha):
        if alpha <= 0.0 or x < 0 or x >= W or y < 0 or y >= H:
            return
        if alpha > 1.0:
            alpha = 1.0
        i = (y * W + x) * 3
        inv = 1.0 - alpha
        self.px[i] = int(self.px[i] * inv + color[0] * alpha + 0.5)
        self.px[i + 1] = int(self.px[i + 1] * inv + color[1] * alpha + 0.5)
        self.px[i + 2] = int(self.px[i + 2] * inv + color[2] * alpha + 0.5)

    def background(self):
        top = (255, 238, 214)
        mid = (255, 214, 196)
        bot = (250, 183, 196)
        for y in range(H):
            t = y / (H - 1)
            c = lerp_color(top, mid, t * 2) if t < 0.5 else lerp_color(mid, bot, t * 2 - 1)
            row = y * W * 3
            for x in range(W):
                # soft radial glow behind the kitten + gentle vignette
                dx = (x - 512) / 720.0
                dy = (y - 470) / 720.0
                d = math.sqrt(dx * dx + dy * dy)
                glow = max(0.0, 1.0 - d) ** 2 * 26.0
                vig = smooth(0.75, 1.45, d) * 34.0
                i = row + x * 3
                self.px[i] = int(clamp(c[0] + glow - vig, 0, 255))
                self.px[i + 1] = int(clamp(c[1] + glow * 0.9 - vig, 0, 255))
                self.px[i + 2] = int(clamp(c[2] + glow * 0.7 - vig * 0.8, 0, 255))

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0, angle=0.0,
                color_bottom=None, feather=1.6):
        ca, sa = math.cos(angle), math.sin(angle)
        ext = math.sqrt((rx * ca) ** 2 + (ry * sa) ** 2) + feather + 3
        exty = math.sqrt((rx * sa) ** 2 + (ry * ca) ** 2) + feather + 3
        x0, x1 = max(0, int(cx - ext)), min(W - 1, int(cx + ext) + 1)
        y0, y1 = max(0, int(cy - exty)), min(H - 1, int(cy + exty) + 1)
        # approximate edge width in normalized units
        ew = feather / max(1.0, min(rx, ry))
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                dx, dy = x - cx, y - cy
                u = (dx * ca + dy * sa) / rx
                v = (-dx * sa + dy * ca) / ry
                r = math.sqrt(u * u + v * v)
                if r > 1.0 + ew:
                    continue
                a = alpha * (1.0 - smooth(1.0 - ew, 1.0 + ew, r))
                c = color
                if color_bottom is not None:
                    c = lerp_color(color, color_bottom, clamp(v * 0.5 + 0.5))
                self.blend(x, y, c, a)

    def circle(self, cx, cy, r, color, alpha=1.0, feather=1.6):
        self.ellipse(cx, cy, r, r, color, alpha, feather=feather)

    def polygon(self, pts, color, alpha=1.0, color_bottom=None):
        # convex polygon via signed distance to each edge (anti-aliased)
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        x0, x1 = max(0, int(min(xs)) - 3), min(W - 1, int(max(xs)) + 3)
        y0, y1 = max(0, int(min(ys)) - 3), min(H - 1, int(max(ys)) + 3)
        edges = []
        n = len(pts)
        cx = sum(xs) / n
        cy = sum(ys) / n
        for i in range(n):
            ax, ay = pts[i]
            bx, by = pts[(i + 1) % n]
            ex, ey = bx - ax, by - ay
            ln = math.hypot(ex, ey) or 1.0
            # normal pointing inward (toward centroid)
            nx, ny = -ey / ln, ex / ln
            if (cx - ax) * nx + (cy - ay) * ny < 0:
                nx, ny = -nx, -ny
            edges.append((ax, ay, nx, ny))
        span = max(1.0, max(ys) - min(ys))
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                d = 1e9
                for ax, ay, nx, ny in edges:
                    dd = (x - ax) * nx + (y - ay) * ny
                    if dd < d:
                        d = dd
                if d < -2.0:
                    continue
                a = alpha * smooth(-1.4, 1.4, d)
                c = color
                if color_bottom is not None:
                    c = lerp_color(color, color_bottom, clamp((y - min(ys)) / span))
                self.blend(x, y, c, a)

    def capsule(self, x1, y1, x2, y2, width, color, alpha=1.0):
        r = width / 2.0
        x0 = max(0, int(min(x1, x2) - r - 3))
        xhi = min(W - 1, int(max(x1, x2) + r + 3))
        y0 = max(0, int(min(y1, y2) - r - 3))
        yhi = min(H - 1, int(max(y1, y2) + r + 3))
        dx, dy = x2 - x1, y2 - y1
        ln2 = dx * dx + dy * dy or 1.0
        for y in range(y0, yhi + 1):
            for x in range(x0, xhi + 1):
                t = clamp(((x - x1) * dx + (y - y1) * dy) / ln2)
                px, py = x1 + dx * t, y1 + dy * t
                d = math.hypot(x - px, y - py)
                if d > r + 2.0:
                    continue
                self.blend(x, y, color, alpha * (1.0 - smooth(r - 1.2, r + 1.2, d)))

    def arc(self, cx, cy, r, width, a0, a1, color, alpha=1.0):
        steps = max(8, int(abs(a1 - a0) * r / 4))
        prev = None
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            p = (cx + r * math.cos(a), cy + r * math.sin(a))
            if prev is not None:
                self.capsule(prev[0], prev[1], p[0], p[1], width, color, alpha)
            prev = p

    def heart(self, cx, cy, size, color, alpha=1.0):
        r = size * 0.52
        self.circle(cx - r * 0.92, cy - size * 0.28, r, color, alpha)
        self.circle(cx + r * 0.92, cy - size * 0.28, r, color, alpha)
        self.polygon([(cx - size * 0.96, cy - size * 0.18),
                      (cx + size * 0.96, cy - size * 0.18),
                      (cx, cy + size * 1.05)], color, alpha)

    def sparkle(self, cx, cy, size, color, alpha=1.0):
        pts = []
        for i in range(8):
            ang = i * math.pi / 4.0
            rad = size if i % 2 == 0 else size * 0.22
            pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
        # draw as two slim diamonds (convex) instead of the star outline
        self.polygon([(cx, cy - size), (cx + size * 0.2, cy),
                      (cx, cy + size), (cx - size * 0.2, cy)], color, alpha)
        self.polygon([(cx - size, cy), (cx, cy - size * 0.2),
                      (cx + size, cy), (cx, cy + size * 0.2)], color, alpha)


# palette
CREAM = (255, 246, 230)
FUR_TOP = (252, 205, 142)
FUR_BOT = (244, 168, 96)
FUR_DARK = (222, 133, 62)
STRIPE = (205, 112, 48)
PINK = (249, 168, 184)
PINK_DEEP = (238, 110, 143)
BROWN = (92, 52, 36)


def draw_background(cv):
    cv.background()
    # dreamy bokeh
    bokeh = [(120, 150, 70), (905, 120, 58), (860, 300, 34), (150, 380, 30),
             (70, 640, 46), (955, 590, 52), (250, 90, 26), (700, 70, 30),
             (940, 820, 36), (90, 860, 28)]
    for x, y, r in bokeh:
        cv.circle(x, y, r, (255, 255, 255), 0.16, feather=r * 0.9)
        cv.circle(x, y, r * 0.55, (255, 255, 255), 0.10, feather=r * 0.7)
    # halo disc behind the head
    cv.circle(512, 480, 430, (255, 250, 235), 0.35, feather=90)
    # cushion the kitten sits on
    cv.ellipse(512, 1010, 620, 250, (140, 199, 186), 1.0,
               color_bottom=(96, 163, 152))
    cv.ellipse(512, 955, 560, 205, (168, 216, 203), 0.85,
               color_bottom=(120, 188, 175))
    for i in range(9):
        x = 90 + i * 108
        cv.circle(x, 972 + (i % 2) * 34, 13, (255, 255, 255), 0.28)
    # soft shadow under the kitten
    cv.ellipse(512, 945, 330, 62, (70, 90, 86), 0.22, feather=42)


def draw_kitten_base(cv):
    # tail curling in from the right
    cv.arc(820, 830, 150, 74, math.radians(-70), math.radians(150), FUR_BOT)
    cv.arc(820, 830, 150, 74, math.radians(95), math.radians(150), FUR_DARK, 0.55)
    # ears (behind head)
    cv.polygon([(228, 372), (292, 92), (486, 246)], FUR_BOT, 1.0,
               color_bottom=FUR_DARK)
    cv.polygon([(796, 372), (732, 92), (538, 246)], FUR_BOT, 1.0,
               color_bottom=FUR_DARK)
    cv.polygon([(282, 330), (316, 160), (438, 252)], PINK, 0.95,
               color_bottom=(244, 140, 164))
    cv.polygon([(742, 330), (708, 160), (586, 252)], PINK, 0.95,
               color_bottom=(244, 140, 164))
    # body
    cv.ellipse(512, 905, 275, 215, FUR_TOP, 1.0, color_bottom=FUR_BOT)
    cv.ellipse(512, 930, 165, 150, CREAM, 0.95)
    # fluffy head: main ellipse plus cheek fluff circles
    for ang_deg, rr in [(150, 62), (175, 70), (200, 66), (225, 58),
                        (30, 62), (5, 70), (-20, 66), (-45, 58),
                        (115, 52), (65, 52)]:
        a = math.radians(ang_deg)
        cv.circle(512 + 338 * math.cos(a), 505 + 292 * math.sin(a), rr, FUR_BOT)
    cv.ellipse(512, 500, 362, 322, FUR_TOP, 1.0, color_bottom=FUR_BOT)
    # gentle top light
    cv.ellipse(430, 330, 250, 150, (255, 232, 190), 0.35, feather=90)


def draw_face(cv):
    # forehead tabby stripes
    for dx, tilt, ln in [(-118, -0.32, 86), (-58, -0.14, 104), (0, 0.0, 112),
                         (58, 0.14, 104), (118, 0.32, 86)]:
        cv.ellipse(512 + dx, 268, 17, ln / 2, STRIPE, 0.5, angle=tilt)
    # cheek stripes
    for side in (-1, 1):
        for i, dy in enumerate((-38, 6, 50)):
            cv.ellipse(512 + side * 302, 540 + dy, 52, 13, STRIPE, 0.34,
                       angle=side * (0.18 + i * 0.12))
    # cream muzzle
    cv.ellipse(512, 660, 205, 142, CREAM, 0.97, color_bottom=(255, 238, 218))
    cv.ellipse(512, 612, 120, 78, (255, 250, 240), 0.8)
    # blush
    for side in (-1, 1):
        cv.ellipse(512 + side * 238, 632, 66, 38, (250, 150, 165), 0.55,
                   feather=30)
        cv.ellipse(512 + side * 238, 632, 40, 23, (248, 128, 152), 0.45,
                   feather=22)
    # eyes: huge, sparkly
    for side in (-1, 1):
        ex, ey = 512 + side * 138, 498
        cv.ellipse(ex, ey, 84, 100, (58, 34, 28))                    # outline
        cv.ellipse(ex, ey + 4, 76, 92, (122, 72, 34))                # iris
        cv.ellipse(ex, ey + 16, 66, 78, (196, 120, 52), 0.9)         # amber
        cv.ellipse(ex, ey + 34, 52, 58, (240, 176, 84), 0.85)        # glow
        cv.ellipse(ex, ey, 40, 58, (34, 20, 18))                     # pupil
        cv.circle(ex - 24, ey - 38, 21, (255, 255, 255), 0.98)       # highlights
        cv.circle(ex + 20, ey + 26, 11, (255, 255, 255), 0.9)
        cv.circle(ex + 30, ey - 14, 6, (255, 255, 255), 0.85)
        # upper lash line + little lashes
        cv.arc(ex, ey - 6, 88, 13, math.radians(195), math.radians(345), BROWN)
        for k, ang in enumerate((215, 245, 300, 332)):
            a = math.radians(ang)
            x1, y1 = ex + 86 * math.cos(a), ey - 6 + 98 * math.sin(a)
            x2 = x1 + 26 * math.cos(a - side * 0.35)
            y2 = y1 + 26 * math.sin(a - side * 0.35) - 6
            cv.capsule(x1, y1, x2, y2, 9, BROWN, 0.9)
    # brows: tiny worried-cute arcs
    for side in (-1, 1):
        cv.arc(512 + side * 138, 392, 62, 9,
               math.radians(205), math.radians(320), STRIPE, 0.65)
    # nose: small pink heart
    cv.heart(512, 622, 30, PINK_DEEP)
    cv.ellipse(500, 610, 11, 7, (255, 255, 255), 0.75, angle=-0.5)
    # mouth: classic kitten 'w'
    cv.arc(484, 648, 30, 8, math.radians(15), math.radians(165), BROWN)
    cv.arc(540, 648, 30, 8, math.radians(15), math.radians(165), BROWN)
    cv.capsule(512, 640, 512, 656, 7, BROWN, 0.85)
    # tiny tongue peeking out
    cv.ellipse(512, 692, 24, 17, (248, 140, 160), 0.95)
    cv.capsule(512, 682, 512, 700, 5, PINK_DEEP, 0.6)
    # whiskers
    for side in (-1, 1):
        for dy, tilt in ((-26, -0.16), (2, 0.02), (30, 0.2)):
            x1, y1 = 512 + side * 96, 646 + dy
            x2, y2 = 512 + side * 330, 646 + dy + tilt * 220
            cv.capsule(x1, y1, x2, y2, 5, (255, 252, 246), 0.85)
    # freckle dots on the muzzle
    for side in (-1, 1):
        for dx, dy in ((70, -6), (92, 8), (64, 16)):
            cv.circle(512 + side * dx, 648 + dy, 4, (214, 150, 110), 0.8)


def draw_finishing(cv):
    # short fur strokes around the cheeks and crown (deterministic)
    for i in range(46):
        a = math.radians(18 + i * 7.6)
        deg = math.degrees(a) % 360
        if 55 < deg < 125 or 215 < deg < 325:
            continue  # keep the chin and crown clean
        x1 = 512 + 348 * math.cos(a)
        y1 = 500 + 308 * math.sin(a)
        x2 = 512 + 326 * math.cos(a + 0.05)
        y2 = 500 + 288 * math.sin(a + 0.05)
        cv.capsule(x1, y1, x2, y2, 6, STRIPE, 0.14)
    # a soft cream shine inside each inner ear
    for side in (-1, 1):
        cv.ellipse(512 + side * 178, 252, 20, 42, (255, 214, 224), 0.55,
                   angle=side * -0.35, feather=16)
    # bow on the right ear
    bx, by = 752, 196
    cv.ellipse(bx - 52, by, 58, 36, PINK_DEEP, 1.0, angle=0.5,
               color_bottom=(214, 74, 116))
    cv.ellipse(bx + 52, by, 58, 36, PINK_DEEP, 1.0, angle=-0.5,
               color_bottom=(214, 74, 116))
    cv.ellipse(bx - 52, by - 6, 34, 18, (255, 170, 190), 0.8, angle=0.5)
    cv.ellipse(bx + 52, by - 6, 34, 18, (255, 170, 190), 0.8, angle=-0.5)
    cv.circle(bx, by, 24, (255, 196, 92))
    cv.circle(bx - 7, by - 8, 8, (255, 232, 170), 0.9)
    # yarn ball bottom-left with a loose string to the paw
    yx, yy, yr = 148, 902, 92
    cv.circle(yx + 8, yy + 14, yr, (120, 70, 80), 0.18, feather=18)
    cv.circle(yx, yy, yr, (246, 150, 175), 1.0)
    cv.circle(yx - 26, yy - 30, 52, (252, 182, 200), 0.8, feather=30)
    # wrapped-yarn bands: chords across the ball in three directions
    for direction in (-0.65, 0.45, 1.25):
        ux, uy = math.cos(direction), math.sin(direction)
        for offset in (-58, -30, -4, 24, 52):
            half = math.sqrt(max(1.0, 84 * 84 - offset * offset))
            mx, my = yx - uy * offset, yy + ux * offset
            cv.capsule(mx - ux * half, my - uy * half,
                       mx + ux * half, my + uy * half,
                       7, (222, 104, 140), 0.42)
    pts = [(228, 946), (292, 918), (330, 950), (386, 930)]
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        cv.capsule(x1, y1, x2, y2, 7, (238, 110, 143), 0.9)
    # front paws holding a little heart over the belly
    cv.heart(512, 902, 46, PINK_DEEP)
    cv.ellipse(492, 884, 16, 10, (255, 255, 255), 0.65, angle=-0.5)
    for side in (-1, 1):
        px, py = 512 + side * 128, 934
        cv.ellipse(px, py, 86, 62, FUR_TOP, 1.0, angle=side * -0.35,
                   color_bottom=FUR_BOT)
        cv.ellipse(px - side * 18, py + 8, 52, 38, CREAM, 0.95,
                   angle=side * -0.35)
        for k in (-1, 0, 1):
            cv.capsule(px + k * 30 - side * 10, py - 26,
                       px + k * 30 - side * 16, py + 2, 6, STRIPE, 0.55)
        # pink paw pads peeking at the inner edge
        cv.ellipse(px - side * 58, py - 6, 17, 23, PINK, 0.95,
                   angle=side * 0.4)
    # floating hearts and sparkles for the storybook feel
    for x, y, s, a in [(128, 252, 26, 0.85), (892, 392, 22, 0.8),
                       (848, 168, 16, 0.7), (178, 512, 15, 0.6)]:
        cv.heart(x, y, s, (244, 120, 155), a)
    for x, y, s in [(232, 140, 26), (884, 262, 30), (96, 420, 20),
                    (928, 520, 22), (660, 92, 18), (352, 84, 16)]:
        cv.sparkle(x, y, s, (255, 214, 110), 0.9)
        cv.circle(x, y, 5, (255, 244, 200), 0.95)


def write_png(path, cv):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += cv.px[y * stride:(y + 1) * stride]

    def chunk(kind, data):
        c = struct.pack(">I", len(data)) + kind + data
        return c + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main(argv):
    out = argv[1] if len(argv) > 1 else "/output/entry.png"
    cv = Canvas()
    draw_background(cv)
    draw_kitten_base(cv)
    draw_face(cv)
    draw_finishing(cv)
    try:
        os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
        size = write_png(out, cv)
    except OSError:
        out = os.path.join(os.getcwd(), "entry.png")
        size = write_png(out, cv)
    print(f"wrote {out} ({size} bytes, {W}x{H})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
