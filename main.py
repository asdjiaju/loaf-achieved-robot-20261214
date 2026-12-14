#!/usr/bin/env python3
"""Loaf Achieved: A Flour-Dusted Robot's First Sourdough.

A tiny earnest kitchen robot, apron and face dusted white from losing a
fight with a bag of flour, hoists its first sourdough overhead: a
hilariously lopsided loaf, tall on one side and sagging off the other,
leaning on its board like it might slide off at any moment. One glowing
eye squints with pride; the other is wide with hope.

Pure-stdlib flat-shape renderer: shapes are rasterised at 2x into an
RGB framebuffer, box-downsampled to 1024x1024, and written as a PNG
with zlib. No randomness, so every run is byte-identical.
"""

import math
import os
import struct
import zlib

SS = 2            # supersampling factor
SIZE = 1024       # output is SIZE x SIZE
W = SIZE * SS     # framebuffer width/height

# palette (r, g, b)
WALL = (247, 214, 170)       # warm cream plaster
WALL_LOW = (240, 198, 148)
TILE = (168, 196, 178)       # sage backsplash
TILE_DARK = (146, 176, 158)
FLOOR = (196, 128, 82)       # terracotta wood
FLOOR_DARK = (170, 104, 64)
WOOD = (176, 116, 64)
WOOD_DARK = (140, 86, 44)
WOOD_LIGHT = (206, 150, 92)
WINDOW = (255, 240, 196)
WINDOW_FRAME = (146, 96, 58)
CURTAIN = (214, 110, 88)
SAGE = (122, 158, 132)       # cabinets
SAGE_DARK = (100, 134, 112)
METAL = (168, 216, 208)      # robot mint enamel
METAL_LIGHT = (205, 238, 230)
METAL_DARK = (104, 164, 158)
METAL_DEEP = (72, 124, 122)
SCREEN = (38, 58, 66)        # face screen
GLOW = (140, 240, 226)       # glowing eyes
GLOW_CORE = (230, 255, 248)
APRON = (250, 240, 218)
APRON_TRIM = (216, 96, 78)
FLOUR = (255, 252, 244)
CRUST = (222, 152, 62)       # golden sourdough
CRUST_DARK = (184, 108, 38)
CRUST_LIGHT = (244, 190, 102)
CRUMB = (252, 232, 190)
BLUSH = (248, 150, 138)
INK = (52, 42, 38)
WHITE = (255, 255, 255)
SHADOW = (96, 58, 40)
SACK = (222, 188, 138)
SACK_DARK = (192, 154, 104)
BOWL = (206, 92, 70)
BOWL_DARK = (172, 68, 50)

fb = bytearray(W * W * 3)


def _span(y, x0, x1, color, alpha=255):
    """Fill one horizontal run in framebuffer pixels."""
    if y < 0 or y >= W:
        return
    x0 = max(0, x0)
    x1 = min(W - 1, x1)
    if x1 < x0:
        return
    base = (y * W + x0) * 3
    n = x1 - x0 + 1
    if alpha >= 255:
        fb[base:base + n * 3] = bytes(color) * n
    else:
        r, g, b = color
        ia = 255 - alpha
        for i in range(base, base + n * 3, 3):
            fb[i] = (r * alpha + fb[i] * ia) // 255
            fb[i + 1] = (g * alpha + fb[i + 1] * ia) // 255
            fb[i + 2] = (b * alpha + fb[i + 2] * ia) // 255


def rect(x0, y0, x1, y1, color, alpha=255):
    for y in range(int(y0 * SS), int(y1 * SS) + 1):
        _span(y, int(x0 * SS), int(x1 * SS), color, alpha)


def ellipse(cx, cy, rx, ry, color, alpha=255, clip=None):
    """Filled ellipse; clip is an optional (ccx, ccy, cr) circle."""
    y_lo = int((cy - ry) * SS)
    y_hi = int((cy + ry) * SS)
    for y in range(y_lo, y_hi + 1):
        fy = (y + 0.5) / SS
        t = (fy - cy) / ry
        if t <= -1.0 or t >= 1.0:
            continue
        hw = rx * math.sqrt(1.0 - t * t)
        x0 = int((cx - hw) * SS)
        x1 = int((cx + hw) * SS)
        if clip is not None:
            ccx, ccy, cr = clip
            dt = (fy - ccy) / cr
            if dt <= -1.0 or dt >= 1.0:
                continue
            chw = cr * math.sqrt(1.0 - dt * dt)
            x0 = max(x0, int((ccx - chw) * SS))
            x1 = min(x1, int((ccx + chw) * SS))
        _span(y, x0, x1, color, alpha)


def circle(cx, cy, r, color, alpha=255, clip=None):
    ellipse(cx, cy, r, r, color, alpha, clip)


def polygon(points, color, alpha=255):
    """Scanline polygon fill. Points are (x, y) in output space."""
    ys = [p[1] for p in points]
    y_lo = int(min(ys) * SS)
    y_hi = int(max(ys) * SS)
    n = len(points)
    for y in range(y_lo, y_hi + 1):
        fy = (y + 0.5) / SS
        xs = []
        for i in range(n):
            x_a, y_a = points[i]
            x_b, y_b = points[(i + 1) % n]
            if (y_a <= fy < y_b) or (y_b <= fy < y_a):
                xs.append(x_a + (fy - y_a) * (x_b - x_a) / (y_b - y_a))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(y, int(xs[i] * SS), int(xs[i + 1] * SS), color, alpha)


def thick_line(x0, y0, x1, y1, width, color, alpha=255):
    """A line with round caps: offset quad plus end circles."""
    dx, dy = x1 - x0, y1 - y0
    length = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / length * width / 2.0, dx / length * width / 2.0
    polygon([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
             (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], color, alpha)
    circle(x0, y0, width / 2.0, color, alpha)
    circle(x1, y1, width / 2.0, color, alpha)


def polyline(points, width, color, alpha=255):
    for i in range(len(points) - 1):
        thick_line(points[i][0], points[i][1],
                   points[i + 1][0], points[i + 1][1], width, color, alpha)


def arc(cx, cy, rx, ry, a0, a1, width, color, alpha=255, steps=48):
    """Elliptical arc stroke, angles in degrees (0 = +x, clockwise)."""
    pts = []
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    polyline(pts, width, color, alpha)


def rrect(x0, y0, x1, y1, r, color, alpha=255):
    """Rounded rectangle."""
    rect(x0 + r, y0, x1 - r, y1, color, alpha)
    rect(x0, y0 + r, x1, y1 - r, color, alpha)
    for cx, cy in [(x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)]:
        circle(cx, cy, r, color, alpha)


def rot(points, cx, cy, deg):
    """Rotate points about (cx, cy) by deg degrees (clockwise)."""
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    return [(cx + (x - cx) * ca - (y - cy) * sa,
             cy + (x - cx) * sa + (y - cy) * ca) for x, y in points]


def rot_ellipse(cx, cy, rx, ry, deg, color, alpha=255, steps=56):
    pts = []
    for i in range(steps):
        a = 2 * math.pi * i / steps
        pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    polygon(rot(pts, cx, cy, deg), color, alpha)


def blob(cx, cy, r, color, alpha=255):
    """A flat irregular dusting: wide soft ellipses, not foam."""
    for dx, dy, rx, ry in [(0, 0, 1.15, 0.62), (-0.55, 0.16, 0.62, 0.4),
                           (0.58, 0.14, 0.66, 0.42), (-0.2, -0.3, 0.6, 0.36),
                           (0.3, -0.26, 0.55, 0.34)]:
        ellipse(cx + dx * r, cy + dy * r, rx * r, ry * r, color, alpha)


def handprint(cx, cy, s, color, alpha=200):
    """A floury handprint: palm plus four fingers and a thumb."""
    ellipse(cx, cy + 0.35 * s, 0.42 * s, 0.5 * s, color, alpha)
    for dx, dy, ln in [(-0.42, -0.55, 0.42), (-0.15, -0.72, 0.52),
                       (0.14, -0.7, 0.5), (0.4, -0.52, 0.38)]:
        thick_line(cx + dx * s, cy + 0.05 * s,
                   cx + dx * 1.15 * s, cy + (0.05 - ln) * s,
                   0.2 * s, color, alpha)
    thick_line(cx + 0.35 * s, cy + 0.4 * s, cx + 0.72 * s, cy + 0.12 * s,
               0.2 * s, color, alpha)


def draw_scene():
    # ---- warm kitchen: wall, window light, shelf, lamp ---------------
    rect(0, 0, SIZE, 760, WALL)
    rect(0, 560, SIZE, 760, WALL_LOW)
    # sage tile backsplash band
    rect(0, 548, SIZE, 712, TILE)
    for x in range(0, SIZE, 86):
        rect(x, 548, x + 4, 712, TILE_DARK)
    rect(0, 626, SIZE, 630, TILE_DARK)
    rect(0, 548, SIZE, 556, TILE_DARK)
    rect(0, 704, SIZE, 712, TILE_DARK)

    # window, upper left, morning sun coming through
    rrect(52, 58, 268, 330, 14, WINDOW_FRAME)
    rrect(68, 74, 252, 314, 8, WINDOW)
    circle(118, 138, 34, (255, 214, 110))            # sun
    ellipse(196, 262, 52, 26, (190, 220, 170))       # soft hills
    ellipse(118, 288, 48, 24, (164, 205, 150))
    rect(154, 74, 166, 314, WINDOW_FRAME)
    rect(68, 186, 252, 198, WINDOW_FRAME)
    polygon([(52, 58), (112, 58), (96, 250), (52, 300)], CURTAIN)
    polygon([(268, 58), (214, 58), (228, 250), (268, 300)], CURTAIN)
    rect(40, 330, 280, 348, WINDOW_FRAME)            # sill
    # a little plant on the sill
    polygon([(196, 330), (240, 330), (232, 296), (204, 296)], BOWL)
    for dx, dy in [(-16, -34), (0, -46), (16, -34), (-8, -24), (10, -26)]:
        ellipse(218 + dx, 296 + dy, 11, 20, (96, 160, 104))
    # light rays slanting in
    polygon([(90, 120), (260, 300), (470, 760), (180, 760)],
            (255, 244, 205), alpha=52)
    polygon([(70, 300), (240, 330), (560, 760), (330, 760)],
            (255, 244, 205), alpha=36)

    # shelf with jars, upper right
    rect(742, 238, 986, 256, WOOD_DARK)
    rect(742, 238, 986, 246, WOOD)
    for jx, jw, jh, jc in [(762, 52, 86, (238, 226, 198)),
                           (828, 44, 66, (214, 150, 110)),
                           (884, 58, 96, (238, 226, 198))]:
        rrect(jx, 238 - jh, jx + jw, 238, 10, jc)
        rrect(jx + 4, 238 - jh - 14, jx + jw - 4, 238 - jh + 4, 6, WOOD_DARK)
        ellipse(jx + jw / 2, 238 - jh / 2, jw * 0.3, jh * 0.3,
                FLOUR, alpha=170)
    # hanging utensils under the shelf
    for ux in (786, 856, 928):
        thick_line(ux, 256, ux, 292, 6, WOOD_DARK)
    ellipse(786, 312, 15, 22, METAL_DARK)            # ladle
    rect(848, 292, 864, 338, WOOD)                   # spatula
    circle(928, 310, 19, METAL_DARK)                 # small pan
    circle(928, 310, 13, (84, 84, 92))

    # pendant lamp, top right corner, warm glow
    thick_line(946, 0, 946, 66, 6, INK)
    polygon([(896, 118), (996, 118), (966, 62), (926, 62)], CURTAIN)
    ellipse(946, 122, 44, 12, (255, 224, 150))
    circle(946, 128, 120, (255, 230, 170), alpha=42)

    # low cabinets either side, counter top at the backsplash base
    rect(0, 712, SIZE, 884, SAGE)
    rect(0, 700, SIZE, 718, WOOD_LIGHT)
    rect(0, 700, SIZE, 706, WOOD)
    rrect(352, 736, 672, 884, 10, (104, 114, 116))   # oven behind robot
    rrect(376, 768, 648, 884, 8, (78, 88, 94))
    rect(376, 746, 648, 758, METAL_DARK)             # oven handle
    ellipse(512, 830, 150, 40, (255, 170, 90), alpha=70)  # oven glow
    for dx in (36, 168, 760, 892):
        rrect(dx, 738, dx + 104, 856, 8, SAGE_DARK)
        rrect(dx + 8, 746, dx + 96, 848, 6, SAGE)
        circle(dx + 52, 756, 7, WOOD_DARK)
    # a kettle silhouette on the right counter
    ellipse(806, 668, 42, 34, METAL_DARK)
    polygon([(764, 656), (738, 630), (752, 622), (776, 642)], METAL_DARK)
    arc(806, 648, 30, 26, 200, 340, 8, METAL_DEEP)
    # stacked bowls on the left counter
    ellipse(128, 704, 52, 10, SHADOW, alpha=50)
    rrect(92, 646, 158, 702, 10, (232, 170, 80))     # mug
    arc(164, 674, 20, 20, -80, 80, 11, (232, 170, 80))
    ellipse(125, 648, 33, 8, (150, 96, 58))          # cocoa
    polyline([(112, 634), (104, 618), (114, 602)], 6, WHITE, alpha=150)
    polyline([(140, 634), (148, 618), (138, 602)], 6, WHITE, alpha=120)

    # ---- floor --------------------------------------------------------
    rect(0, 884, SIZE, SIZE, FLOOR)
    rect(0, 884, SIZE, 892, FLOOR_DARK)
    for i in range(3):
        y = 928 + i * 40
        rect(0, y, SIZE, y + 4, FLOOR_DARK)
    for x in (150, 420, 700, 920):
        thick_line(x, 884, x - 60, SIZE, 4, FLOOR_DARK)

    # ---- ground shadows ----------------------------------------------
    ellipse(512, 952, 250, 40, SHADOW, alpha=70)
    ellipse(168, 952, 170, 30, SHADOW, alpha=60)
    ellipse(852, 950, 140, 28, SHADOW, alpha=60)

    # ---- spilled flour and the fallen bag, bottom left ----------------
    ellipse(238, 946, 196, 40, FLOUR)
    ellipse(238, 938, 150, 30, WHITE)
    blob(392, 928, 34, FLOUR, alpha=220)
    blob(96, 962, 30, FLOUR, alpha=220)
    # the bag, tipped on its side, mouth toward the robot
    sack = [(66, 848), (128, 826), (204, 824), (262, 852), (288, 896),
            (276, 940), (224, 962), (110, 962), (62, 936), (50, 892)]
    polygon(sack, SACK)
    polygon([(66, 848), (128, 826), (204, 824), (232, 848),
             (150, 868), (72, 886), (54, 880)], SACK_DARK, alpha=150)
    # folded cuff and open mouth with flour heaped in it
    polygon([(238, 846), (282, 868), (292, 924), (252, 946),
             (232, 900)], SACK_DARK)
    rot_ellipse(278, 898, 26, 40, 14, (168, 130, 88))
    rot_ellipse(282, 898, 19, 32, 14, FLOUR)
    blob(292, 922, 22, FLOUR, alpha=230)
    # stitched patch (no lettering anywhere)
    rrect(118, 872, 196, 928, 8, (240, 214, 170))
    for sx in range(126, 192, 14):
        thick_line(sx, 878, sx + 7, 878, 3, SACK_DARK)
        thick_line(sx, 922, sx + 7, 922, 3, SACK_DARK)
    # little wheat sprig drawn on the patch
    thick_line(157, 918, 157, 886, 4, (196, 150, 74))
    for wy in (888, 898, 908):
        ellipse(147, wy, 9, 5, (214, 170, 92))
        ellipse(167, wy, 9, 5, (214, 170, 92))
    # flour puffs still settling
    for px, py, pr in [(330, 858, 20), (366, 826, 14), (312, 812, 11)]:
        blob(px, py, pr, FLOUR, alpha=150)

    # floury footprints trailing from the bag to the robot
    for fx, fy, fa in [(348, 976, -16), (408, 952, 12),
                       (668, 966, -12), (724, 940, 14)]:
        rot_ellipse(fx, fy, 13, 21, fa, FLOUR, alpha=120)
        rot_ellipse(fx, fy + 26, 9, 8, fa, FLOUR, alpha=100)

    # ---- mixing bowl with leftover dough, bottom right -----------------
    ellipse(852, 940, 118, 22, BOWL_DARK)
    polygon([(742, 852), (962, 852), (922, 940), (782, 940)], BOWL)
    ellipse(852, 852, 110, 24, BOWL_DARK)
    ellipse(852, 848, 96, 19, FLOUR)
    blob(828, 836, 40, (246, 228, 192))              # dough blob
    blob(892, 842, 26, (246, 228, 192))
    blob(852, 896, 30, FLOUR, alpha=170)             # flour on the bowl
    # wooden spoon resting in it
    thick_line(892, 838, 966, 758, 15, WOOD)
    ellipse(888, 844, 24, 17, WOOD_LIGHT)
    # rolling pin on the floor
    rot_ellipse(742, 976, 86, 17, -8, WOOD_LIGHT)
    thick_line(664, 986, 622, 992, 13, WOOD_DARK)
    thick_line(820, 964, 862, 958, 13, WOOD_DARK)
    blob(742, 970, 26, FLOUR, alpha=160)

    # ---- robot arms, raised high (drawn before the body) ---------------
    # left arm reaches up-left, right arm up-right; board tilts down
    # to the right, so the right hand sits lower.
    for sx, sy, ex, ey, hx, hy in [(404, 700, 330, 522, 292, 332),
                                   (620, 700, 690, 556, 700, 392)]:
        polyline([(sx, sy), (ex, ey), (hx, hy)], 44, METAL_DARK)
        polyline([(sx, sy), (ex, ey), (hx, hy)], 34, METAL)
        circle(ex, ey, 21, METAL_DARK)               # elbow joint
        circle(ex, ey, 12, METAL_LIGHT)
        blob((ex + hx) / 2, (ey + hy) / 2, 17, FLOUR, alpha=200)
        blob(ex - 8, ey - 26, 13, FLOUR, alpha=180)

    # ---- robot body -----------------------------------------------------
    # stubby legs and big feet
    for lx in (452, 572):
        rect(lx - 26, 842, lx + 26, 922, METAL_DARK)
        ellipse(lx, 938, 62, 26, METAL_DEEP)
        ellipse(lx, 928, 56, 20, METAL_DARK)
        blob(lx - 18, 924, 16, FLOUR, alpha=210)     # floury toes
    # torso
    rrect(398, 636, 626, 868, 64, METAL_DARK)
    rrect(406, 644, 618, 860, 58, METAL)
    ellipse(512, 700, 92, 40, METAL_LIGHT, alpha=120)
    # shoulder caps
    circle(404, 700, 42, METAL_DARK)
    circle(620, 700, 42, METAL_DARK)
    circle(404, 700, 30, METAL)
    circle(620, 700, 30, METAL)
    blob(392, 676, 18, FLOUR, alpha=210)
    blob(634, 680, 15, FLOUR, alpha=210)
    # chest light peeking above the apron bib
    circle(512, 676, 15, (255, 196, 92))
    circle(512, 676, 8, (255, 232, 170))

    # apron: bib, skirt, straps, pocket, trim
    polygon([(452, 664), (572, 664), (596, 862), (428, 862)], APRON)
    polygon([(452, 664), (572, 664), (578, 716), (446, 716)], APRON)
    thick_line(458, 668, 486, 632, 15, APRON_TRIM)   # neck straps
    thick_line(566, 668, 538, 632, 15, APRON_TRIM)
    rect(440, 712, 584, 728, APRON_TRIM)             # waistband
    polygon([(430, 846), (594, 846), (596, 862), (428, 862)], APRON_TRIM)
    rrect(470, 786, 562, 850, 12, (242, 226, 196))   # pocket
    rrect(470, 786, 562, 808, 12, APRON_TRIM)
    # a wooden spoon tucked in the pocket
    thick_line(542, 794, 566, 738, 11, WOOD)
    ellipse(568, 730, 15, 20, WOOD_LIGHT)
    # flour all over the apron: splats, smears, one proud handprint
    blob(466, 736, 22, FLOUR, alpha=200)
    blob(562, 824, 20, FLOUR, alpha=195)
    blob(472, 842, 17, FLOUR, alpha=190)
    handprint(498, 758, 50, FLOUR, alpha=240)
    for px, py, pr in [(452, 800, 9), (580, 748, 8), (492, 700, 7),
                       (548, 690, 6)]:
        circle(px, py, pr, FLOUR, alpha=220)

    # ---- robot head -------------------------------------------------------
    rect(486, 606, 538, 652, METAL_DARK)             # neck
    # ear knobs
    circle(338, 516, 34, METAL_DARK)
    circle(686, 516, 34, METAL_DARK)
    circle(338, 516, 20, (255, 196, 92))
    circle(686, 516, 20, (255, 196, 92))
    blob(686, 492, 14, FLOUR, alpha=220)
    # round head
    rrect(340, 372, 684, 648, 120, METAL_DARK)
    rrect(348, 380, 676, 640, 114, METAL)
    ellipse(452, 428, 120, 52, METAL_LIGHT, alpha=130)
    # flour dumped on top of the head, sliding down one side
    blob(448, 398, 44, FLOUR, alpha=225)
    blob(548, 392, 32, FLOUR, alpha=215)
    blob(374, 452, 24, FLOUR, alpha=205)
    blob(646, 436, 20, FLOUR, alpha=200)
    for px, py, pr in [(408, 420, 10), (596, 404, 9), (356, 512, 9),
                       (668, 548, 8), (470, 376, 8)]:
        circle(px, py, pr, FLOUR, alpha=230)

    # face screen
    rrect(392, 436, 632, 612, 76, SCREEN)
    ellipse(470, 472, 96, 30, (86, 116, 124), alpha=110)
    # flour smeared across the screen's corner and cheek
    blob(408, 474, 20, FLOUR, alpha=205)
    blob(616, 584, 18, FLOUR, alpha=195)
    blob(440, 598, 13, FLOUR, alpha=185)

    # left eye: wide, glowing, hopeful, looking up at the loaf
    ellipse(462, 514, 40, 52, GLOW)
    ellipse(462, 508, 25, 35, GLOW_CORE)
    ellipse(462, 492, 13, 19, SCREEN)
    circle(456, 482, 6, WHITE)
    circle(472, 530, 5, WHITE)
    # raised hopeful brow
    arc(462, 452, 42, 24, 205, 335, 10, GLOW)
    # right eye: squinting shut with pride, a glowing happy arc
    arc(568, 522, 38, 34, 195, 345, 15, GLOW)
    arc(568, 522, 38, 34, 215, 325, 7, GLOW_CORE)
    # smug little brow over the squint
    arc(568, 466, 36, 20, 215, 330, 9, GLOW)
    # blush
    ellipse(428, 562, 30, 17, BLUSH, alpha=190)
    ellipse(600, 562, 30, 17, BLUSH, alpha=190)
    # small open smile, tongue showing
    arc(512, 548, 34, 30, 18, 162, 11, GLOW_CORE)
    ellipse(512, 574, 20, 12, (248, 138, 140))
    # a dab of flour on the chin
    blob(540, 604, 13, FLOUR, alpha=225)

    # ---- the board and the lopsided loaf, hoisted overhead --------------
    # board centre and tilt: right side droops 13 degrees
    bcx, bcy, tilt = 512, 300, 13
    board = [(bcx - 292, bcy - 15), (bcx + 292, bcy - 15),
             (bcx + 292, bcy + 15), (bcx - 292, bcy + 15)]
    # soft shadow the board throws on the wall
    polygon(rot([(x + 14, y + 34) for x, y in board], bcx, bcy, tilt),
            SHADOW, alpha=46)

    # loaf silhouette in board-local coords (origin at board centre,
    # board top at y=-15): a tall proud dome on the left collapsing
    # into a sagging tongue that droops past the right edge.
    loaf_local = [
        (-236, -18), (-254, -58), (-246, -118), (-208, -166),
        (-132, -202), (-60, -206), (2, -190), (42, -158),
        (70, -112), (96, -92), (140, -86), (192, -84),
        (240, -76), (282, -56), (308, -20), (314, 28),
        (300, 76), (270, 108), (238, 110), (216, 80),
        (206, 36), (196, -4), (150, -16), (60, -20),
        (-60, -20), (-170, -19),
    ]
    loaf = [(bcx + x, bcy + y) for x, y in loaf_local]
    loaf = rot(loaf, bcx, bcy, tilt)
    # crust shading: dark base, main gold, lit upper-left
    polygon([(x, y + 12) for x, y in loaf], CRUST_DARK)
    polygon(loaf, CRUST)
    dome = [(bcx + x, bcy + y) for x, y in [
        (-238, -30), (-240, -80), (-214, -132), (-164, -168),
        (-100, -182), (-40, -176), (6, -152), (30, -118),
        (-10, -96), (-90, -84), (-170, -70), (-222, -52)]]
    polygon(rot(dome, bcx, bcy, tilt), CRUST_LIGHT, alpha=190)
    # the sagging tongue, a shade darker where it folds over
    tongue = [(bcx + x, bcy + y) for x, y in [
        (196, -84), (240, -76), (282, -56), (308, -20), (314, 28),
        (300, 76), (270, 108), (238, 110), (216, 80), (206, 36),
        (196, -20)]]
    polygon(rot(tongue, bcx, bcy, tilt), CRUST_DARK, alpha=120)
    # a crease where the loaf folds
    crease = rot([(bcx + 196, bcy - 78), (bcx + 206, bcy - 20),
                  (bcx + 210, bcy + 40)], bcx, bcy, tilt)
    polyline(crease, 9, CRUST_DARK, alpha=170)
    # scoring slashes across the dome, pale crumb showing
    for sx, sy, ln in [(-176, -116, 34), (-102, -144, 40), (-28, -128, 34)]:
        px, py = rot([(bcx + sx, bcy + sy)], bcx, bcy, tilt)[0]
        rot_ellipse(px, py, ln, 8, tilt - 32, (240, 206, 148))
        rot_ellipse(px, py - 6, ln * 0.85, 4, tilt - 32, CRUST_DARK,
                    alpha=130)
    # one brave little slash on the sagging end
    px, py = rot([(bcx + 248, bcy - 42)], bcx, bcy, tilt)[0]
    rot_ellipse(px, py, 26, 7, tilt - 32, (240, 206, 148))
    # flour dusting still on the crust
    for fx, fy, fr in [(-212, -72, 24), (-64, -104, 20), (110, -64, 16),
                       (238, -24, 13)]:
        px, py = rot([(bcx + fx, bcy + fy)], bcx, bcy, tilt)[0]
        blob(px, py, fr, FLOUR, alpha=85)
    # highlight along the dome
    hl = rot([(bcx - 206, bcy - 118), (bcx - 158, bcy - 160),
              (bcx - 96, bcy - 176)], bcx, bcy, tilt)
    polyline(hl, 10, (255, 226, 160), alpha=110)

    # the board itself, in front of the loaf's base line
    polygon(rot(board, bcx, bcy, tilt), WOOD)
    top_edge = rot([(bcx - 292, bcy - 15), (bcx + 292, bcy - 15)],
                   bcx, bcy, tilt)
    thick_line(top_edge[0][0], top_edge[0][1], top_edge[1][0],
               top_edge[1][1], 9, WOOD_LIGHT)
    bot_edge = rot([(bcx - 292, bcy + 15), (bcx + 292, bcy + 15)],
                   bcx, bcy, tilt)
    thick_line(bot_edge[0][0], bot_edge[0][1], bot_edge[1][0],
               bot_edge[1][1], 9, WOOD_DARK)
    # wood grain + a dusting of flour on the board
    for gy in (-4, 6):
        g0, g1 = rot([(bcx - 260, bcy + gy), (bcx + 250, bcy + gy)],
                     bcx, bcy, tilt)
        thick_line(g0[0], g0[1], g1[0], g1[1], 4, WOOD_DARK, alpha=130)
    for fx, fy, fr in [(-250, -6, 16), (120, 2, 14), (-40, 4, 12)]:
        px, py = rot([(bcx + fx, bcy + fy)], bcx, bcy, tilt)[0]
        blob(px, py, fr, FLOUR, alpha=140)
    # handle hole near the low end
    hx, hy = rot([(bcx + 262, bcy)], bcx, bcy, tilt)[0]
    circle(hx, hy, 10, WOOD_DARK)
    circle(hx, hy, 6, WALL)

    # hands gripping the board from underneath, floury fingers
    for hx, hy in [(292, 332), (700, 392)]:
        circle(hx, hy, 30, METAL_DARK)
        circle(hx, hy, 23, METAL)
        for fdx in (-18, -6, 6, 18):
            thick_line(hx + fdx, hy - 8, hx + fdx, hy - 34, 12, METAL)
            circle(hx + fdx, hy - 35, 5, FLOUR, alpha=200)
        blob(hx - 6, hy + 10, 15, FLOUR, alpha=220)

    # flour dust still drifting in the warm air
    for px, py, pr, pa in [(300, 430, 7, 170), (724, 470, 6, 160),
                           (252, 620, 6, 150), (776, 640, 7, 150),
                           (420, 250, 6, 170), (640, 210, 5, 160),
                           (356, 716, 5, 140), (688, 742, 6, 140),
                           (512, 150, 5, 150), (180, 470, 5, 130)]:
        circle(px, py, pr, FLOUR, alpha=pa)
    # tiny proud sparkles by the loaf
    for sx, sy in [(302, 92), (878, 392), (700, 96)]:
        thick_line(sx - 13, sy, sx + 13, sy, 6, (255, 220, 130))
        thick_line(sx, sy - 13, sx, sy + 13, 6, (255, 220, 130))
        circle(sx, sy, 5, (255, 240, 190))


def downsample():
    """Box-downsample the 2x framebuffer to SIZE x SIZE RGB rows."""
    rows = []
    stride = W * 3
    for y in range(SIZE):
        top = (2 * y) * stride
        bot = top + stride
        row = bytearray(SIZE * 3)
        for x in range(SIZE):
            i = top + 6 * x
            j = bot + 6 * x
            o = 3 * x
            row[o] = (fb[i] + fb[i + 3] + fb[j] + fb[j + 3]) // 4
            row[o + 1] = (fb[i + 1] + fb[i + 4] + fb[j + 1] + fb[j + 4]) // 4
            row[o + 2] = (fb[i + 2] + fb[i + 5] + fb[j + 2] + fb[j + 5]) // 4
        rows.append(bytes(row))
    return rows


def write_png(path, rows):
    def chunk(tag, data):
        body = tag + data
        return (struct.pack(">I", len(data)) + body
                + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + row for row in rows)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    draw_scene()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"), downsample())


if __name__ == "__main__":
    main()
