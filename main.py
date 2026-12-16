#!/usr/bin/env python3
"""Snowman on his first beach job: the melting ice cream seller.

Pure-stdlib flat-vector illustration rendered with a small scanline
rasterizer at 2x supersampling, downscaled to 1024x1024, written as PNG.
No text, no logos, no known characters: just a brave snowman vendor,
his cart, a grinning sun, and a puddle that tells the truth.
"""
import math
import os
import struct
import zlib

SS = 2
W = 1024 * SS
H = 1024 * SS
buf = bytearray(W * H * 3)


def C(hexs):
    return (int(hexs[1:3], 16), int(hexs[3:5], 16), int(hexs[5:7], 16))


def blend(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def fill_span(y, x0, x1, col):
    if y < 0 or y >= H:
        return
    x0 = max(0, x0)
    x1 = min(W - 1, x1)
    if x1 < x0:
        return
    i = (y * W + x0) * 3
    n = x1 - x0 + 1
    buf[i:i + n * 3] = bytes(col) * n


def poly(pts, col):
    """Scanline polygon fill; pts in 1024-space."""
    p = [(x * SS, y * SS) for x, y in pts]
    ys = [q[1] for q in p]
    y0, y1 = max(0, int(min(ys))), min(H - 1, int(max(ys)))
    n = len(p)
    for y in range(y0, y1 + 1):
        yc = y + 0.5
        xs = []
        for i in range(n):
            x1, yy1 = p[i]
            x2, yy2 = p[(i + 1) % n]
            if (yy1 <= yc < yy2) or (yy2 <= yc < yy1):
                xs.append(x1 + (yc - yy1) * (x2 - x1) / (yy2 - yy1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            fill_span(y, int(xs[i]), int(xs[i + 1]), col)


def ellipse(cx, cy, rx, ry, col):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    y0, y1 = max(0, int(cy - ry)), min(H - 1, int(cy + ry))
    for y in range(y0, y1 + 1):
        t = (y + 0.5 - cy) / ry
        if abs(t) >= 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        fill_span(y, int(cx - dx), int(cx + dx), col)


def circle(cx, cy, r, col):
    ellipse(cx, cy, r, r, col)


def capsule(x1, y1, x2, y2, w, col):
    """Thick line with round caps."""
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy) or 1
    nx, ny = -dy / L * w / 2, dx / L * w / 2
    poly([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
          (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], col)
    circle(x1, y1, w / 2, col)
    circle(x2, y2, w / 2, col)


def arc(cx, cy, rx, ry, a0, a1, w, col, steps=40):
    pts = [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / steps)),
            cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / steps)))
           for i in range(steps + 1)]
    for i in range(steps):
        capsule(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], w, col)


def bez(p0, p1, p2, p3, steps=28):
    out = []
    for i in range(steps + 1):
        t = i / steps
        u = 1 - t
        out.append((u**3 * p0[0] + 3 * u * u * t * p1[0] +
                    3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] +
                    3 * u * t * t * p2[1] + t**3 * p3[1]))
    return out


def blob(segments, col):
    pts = []
    for s in segments:
        pts += bez(*s)[:-1]
    poly(pts, col)


def rrect(x, y, w, h, r, col):
    poly([(x + r, y), (x + w - r, y), (x + w, y + r), (x + w, y + h - r),
          (x + w - r, y + h), (x + r, y + h), (x, y + h - r), (x, y + r)], col)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        circle(cx, cy, r, col)


def drop(cx, cy, r, col, tilt=0):
    """Teardrop: round bottom, pointy top, optional sideways lean."""
    pts = []
    for i in range(25):
        a = math.pi * i / 24  # 0..pi lower half via param below
        pts.append((cx + r * math.sin(a) * 1.0, cy + r * math.cos(a)))
    # rebuild properly: circle bottom + tapered top
    pts = []
    for i in range(33):
        a = 2 * math.pi * i / 32
        x = math.sin(a)
        y = -math.cos(a)  # -1 top .. 1 bottom
        taper = 1.0 if y > 0 else max(0.05, 1 + y * 0.92)
        pts.append((cx + r * x * taper + tilt * (-y if y < 0 else 0),
                    cy + r * (y if y > 0 else y * 1.9)))
    poly(pts, col)


def gradient(y0, y1, top, bottom):
    for y in range(int(y0 * SS), min(H, int(y1 * SS))):
        t = (y / SS - y0) / max(1, (y1 - y0))
        fill_span(y, 0, W - 1, blend(top, bottom, min(1, max(0, t))))


# ---------------------------------------------------------------- palette
SKY_T, SKY_B = C('#1f9be0'), C('#c8f2f7')
SEA_T, SEA_B = C('#17b6c9'), C('#0b7fae')
SAND_T, SAND_B = C('#ffe3a1'), C('#f6c66b')
WHITE, SNOW_SH = C('#ffffff'), C('#cfe6f5')
SNOW_DEEP = C('#a9cfe8')
INK = C('#22303c')
PINK, PINK_D = C('#ff6b9d'), C('#e84a7f')
RED = C('#e63946')
ORANGE = C('#f4841f')
BROWN, BROWN_D = C('#8a5a33'), C('#6b4226')
CREAM = C('#fff6e5')
TEAL = C('#0e9594')
YELLOW = C('#ffd23f')
DROP_C = C('#57c4e5')


def cone(cx, cy, s, scoop, drip=True):
    """Ice cream cone, scoop centre (cx,cy), scale s (~1 = 90px tall)."""
    poly([(cx - 26 * s, cy + 14 * s), (cx + 26 * s, cy + 14 * s),
          (cx, cy + 92 * s)], C('#e0a458'))
    poly([(cx - 26 * s, cy + 14 * s), (cx + 2 * s, cy + 14 * s),
          (cx, cy + 92 * s)], C('#c9853d'))
    for i in range(-2, 3):  # waffle cross-hatch
        capsule(cx + i * 11 * s - 14 * s, cy + 20 * s,
                cx + i * 5 * s + 8 * s, cy + 78 * s, 3 * s, C('#b97a35'))
        capsule(cx + i * 11 * s + 14 * s, cy + 20 * s,
                cx + i * 5 * s - 8 * s, cy + 78 * s, 3 * s, C('#b97a35'))
    circle(cx, cy, 34 * s, scoop)                      # scoop
    ellipse(cx - 12 * s, cy - 14 * s, 15 * s, 10 * s, blend(scoop, WHITE, 0.45))
    for dx, ln in ((-30, 20), (-8, 30), (16, 24), (30, 15)):  # melting skirt
        drop(cx + dx * s, cy + (18 + ln / 2) * s, 8 * s, scoop)
    if drip:
        drop(cx + 40 * s, cy + 66 * s, 6 * s, scoop)
    circle(cx, cy - 36 * s, 8 * s, RED)                 # cherry
    capsule(cx, cy - 42 * s, cx + 9 * s, cy - 56 * s, 3.5 * s, BROWN_D)


def draw():
    # ---- sky, sea, sand
    gradient(0, 452, SKY_T, SKY_B)
    gradient(452, 618, SEA_T, SEA_B)
    gradient(618, 1024, SAND_T, SAND_B)
    ellipse(512, 640, 760, 46, C('#ffe9b8'))            # wet-sand sheen
    for i in range(26):                                  # foam scallops
        x = i * 42 + (18 if i % 2 else -6)
        ellipse(x, 616 + (i % 3) * 7, 30, 9, WHITE)
    for i in range(14):
        ellipse(40 + i * 74, 662 + (i % 2) * 16, 34, 7, C('#fff3d0'))
    seed = 7
    for i in range(260):                                 # sand speckles
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        x = seed % 1024
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        y = 660 + seed % 350
        circle(x, y, 2.2, C('#eab75e') if i % 2 else C('#fff0c4'))
    for x, y, s in ((120, 520, 1), (330, 492, .7), (700, 540, .8),
                    (920, 500, .6), (560, 575, .55), (210, 575, .5)):
        arc(x, y, 26 * s, 8 * s, 200, 340, 4, C('#bdf0f7'))   # wavelets
    # distant sailboat, clear of the action
    poly([(512, 492), (512, 452), (538, 492)], WHITE)
    poly([(506, 492), (506, 462), (486, 492)], C('#ffd9e4'))
    poly([(480, 495), (546, 495), (534, 508), (490, 508)], RED)

    # ---- sun, top right, enjoying this far too much
    sx, sy = 846, 164
    for i in range(12):
        a = math.radians(i * 30 + 8)
        L = 148 if i % 2 == 0 else 118
        bx, by = sx + 92 * math.cos(a), sy + 92 * math.sin(a)
        px, py = -math.sin(a) * 17, math.cos(a) * 17
        poly([(bx + px, by + py), (bx - px, by - py),
              (sx + L * math.cos(a), sy + L * math.sin(a))], C('#ffb703'))
    circle(sx, sy, 96, C('#ffd23f'))
    circle(sx, sy, 84, C('#ffe066'))
    ellipse(sx - 30, sy - 34, 34, 20, C('#fff3b0'))
    for dx in (-36, 36):                                 # sunglasses
        rrect(sx + dx - 30, sy - 26, 60, 44, 16, INK)
        capsule(sx + dx - 18, sy - 16, sx + dx + 2, sy + 8, 7, C('#5b7a8c'))
    capsule(sx - 66, sy - 18, sx - 92, sy - 34, 8, INK)
    capsule(sx + 66, sy - 18, sx + 92, sy - 34, 8, INK)
    capsule(sx - 8, sy - 14, sx + 8, sy - 14, 8, INK)
    arc(sx, sy + 22, 40, 30, 15, 165, 9, C('#b25f00'))   # big grin
    ellipse(sx - 58, sy + 30, 15, 9, C('#ffb703'))
    ellipse(sx + 58, sy + 30, 15, 9, C('#ffb703'))

    # ---- clouds
    for cx, cy, s in ((150, 108, 1), (470, 70, .62), (640, 150, .5)):
        for dx, dy, r in ((-52, 8, 34), (0, -12, 46), (54, 8, 36), (6, 14, 40)):
            circle(cx + dx * s, cy + dy * s, r * s, WHITE)
        ellipse(cx, cy + 20 * s, 78 * s, 16 * s, C('#e8f7fb'))
    for cx, cy, s in ((330, 205, 1), (565, 255, .7)):    # gulls far off
        arc(cx - 16 * s, cy, 17 * s, 10 * s, 190, 345, 5, INK)
        arc(cx + 16 * s, cy, 17 * s, 10 * s, 195, 350, 5, INK)

    # ---- ice cream cart (left)
    ellipse(262, 902, 215, 30, C('#eec27a'))             # cart shadow
    capsule(430, 800, 486, 762, 13, BROWN_D)             # push handle
    capsule(486, 762, 486, 806, 13, BROWN_D)
    rrect(96, 618, 330, 238, 26, CREAM)                  # body
    rrect(96, 618, 330, 238, 26, CREAM)
    poly([(96, 800), (426, 800), (426, 830), (96, 830)], PINK)
    for i in range(6):                                   # side stripes
        poly([(118 + i * 52, 800), (142 + i * 52, 800),
              (142 + i * 52, 830), (118 + i * 52, 830)], WHITE)
    rrect(118, 640, 286, 128, 16, C('#bdeef7'))          # glass case
    rrect(118, 640, 286, 128, 16, C('#bdeef7'))
    for i, col in enumerate((PINK, C('#8ce8c3'), C('#c39bff'))):
        tx = 168 + i * 96
        ellipse(tx, 726, 42, 15, C('#9fb6c4'))           # tub rim
        circle(tx, 700, 36, col)                         # scoop mound
        ellipse(tx - 12, 686, 15, 9, blend(col, WHITE, 0.5))
        drop(tx - 34, 742, 8, col)
        drop(tx + 30, 750, 7, col)
        drop(tx + 4, 758, 6, col)
    capsule(140, 652, 210, 756, 12, WHITE)               # glass shine
    capsule(196, 652, 240, 720, 8, WHITE)
    cone(150, 560, 0.62, PINK)                           # cones on top rack
    cone(238, 548, 0.7, C('#8ce8c3'))
    cone(330, 560, 0.62, C('#ffd23f'))
    rrect(104, 606, 316, 22, 10, BROWN)                  # counter top
    for wx in (158, 366):                                # wheels
        circle(wx, 872, 40, INK)
        circle(wx, 872, 24, C('#e8eef2'))
        circle(wx, 872, 9, PINK_D)
        for a in range(0, 360, 60):
            capsule(wx, 872, wx + 21 * math.cos(math.radians(a)),
                    872 + 21 * math.sin(math.radians(a)), 5, C('#9fb6c4'))
    capsule(262, 856, 262, 896, 12, BROWN_D)             # stand leg
    # umbrella over the cart
    capsule(262, 618, 256, 336, 11, BROWN_D)
    ux, uy = 256, 336
    for i in range(8):
        a0 = math.radians(180 + i * 22.5)
        a1 = math.radians(180 + (i + 1) * 22.5)
        pts = [(ux, uy)]
        for k in range(7):
            a = a0 + (a1 - a0) * k / 6
            pts.append((ux + 218 * math.cos(a), uy + 138 * math.sin(a)))
        poly(pts, PINK if i % 2 == 0 else WHITE)
    for i in range(9):                                   # scalloped rim
        a = math.radians(180 + i * 22.5)
        circle(ux + 218 * math.cos(a), uy + 138 * math.sin(a), 17,
               PINK_D if i % 2 == 0 else C('#ffe3ee'))
    circle(ux, uy - 140, 13, PINK_D)
    capsule(ux, uy - 128, ux, uy - 96, 7, BROWN_D)
    # laughing gull on the umbrella
    gx, gy = 408, 252
    ellipse(gx, gy, 34, 22, WHITE)
    circle(gx + 30, gy - 16, 16, WHITE)
    poly([(gx + 42, gy - 20), (gx + 70, gy - 12), (gx + 42, gy - 6)],
         ORANGE)
    poly([(gx + 42, gy - 6), (gx + 64, gy + 2), (gx + 40, gy + 4)],
         C('#e06f00'))
    circle(gx + 34, gy - 20, 3.6, INK)
    arc(gx - 2, gy - 4, 22, 13, 200, 330, 6, C('#cfe0ea'))
    capsule(gx + 4, gy + 20, gx + 4, gy + 34, 4, ORANGE)
    capsule(gx + 16, gy + 20, gx + 16, gy + 34, 4, ORANGE)

    # ---- the puddle of truth
    ellipse(648, 918, 252, 62, C('#7fd4ec'))
    ellipse(648, 910, 224, 50, C('#a5e6f7'))
    ellipse(600, 898, 120, 26, C('#d8f6fd'))
    arc(648, 918, 196, 44, 15, 165, 5, WHITE)
    arc(560, 936, 90, 20, 15, 165, 4, WHITE)
    arc(760, 900, 70, 16, 15, 165, 4, WHITE)
    drop(452, 880, 9, DROP_C)
    drop(856, 862, 8, DROP_C)

    # ---- snowman, centre-right, slumping but smiling
    # slumped base blob
    blob([((470, 918), (452, 806), (520, 742), (648, 738)),
          ((648, 738), (782, 742), (848, 812), (830, 918)),
          ((830, 918), (740, 946), (560, 946), (470, 918))], SNOW_SH)
    blob([((486, 906), (472, 812), (534, 752), (640, 748)),
          ((640, 748), (758, 752), (818, 818), (806, 906)),
          ((806, 906), (716, 930), (566, 930), (486, 906))], WHITE)
    for dx in (520, 600, 690, 770):
        drop(dx, 916, 15, WHITE)
    ellipse(560, 800, 52, 30, C('#eef9ff'))              # belly highlight
    # belly (middle ball, leaning)
    ellipse(656, 664, 128, 116, SNOW_SH)
    ellipse(642, 656, 128, 116, WHITE)
    ellipse(590, 606, 46, 30, C('#eef9ff'))
    # striped apron
    blob([((566, 618), (640, 596), (722, 600), (740, 640)),
          ((740, 640), (752, 724), (730, 780), (650, 788)),
          ((650, 788), (566, 780), (546, 700), (566, 618))], TEAL)
    for i in range(5):
        x = 584 + i * 34
        capsule(x, 622, x - 6, 772, 11, C('#35b8b6'))
    rrect(612, 700, 76, 52, 10, C('#0b7d7c'))            # pocket
    cone(650, 676, 0.34, PINK, drip=False)               # pocket cone icon
    capsule(578, 620, 600, 580, 13, TEAL)                # apron straps
    capsule(726, 622, 704, 580, 13, TEAL)
    # bowtie
    poly([(648, 566), (596, 540), (596, 592)], RED)
    poly([(648, 566), (700, 540), (700, 592)], RED)
    circle(648, 566, 14, C('#c22533'))
    # head, tilted, sliding a little to his left
    ellipse(664, 442, 122, 114, SNOW_SH)
    ellipse(650, 434, 122, 114, WHITE)
    ellipse(596, 380, 44, 28, C('#eef9ff'))
    drop(560, 512, 13, WHITE)                            # chin drips
    drop(620, 540, 11, WHITE)
    drop(716, 528, 12, WHITE)
    drop(766, 470, 10, WHITE)
    drop(540, 440, 9, WHITE)
    # vendor cap, askew
    blob([((552, 374), (572, 288), (720, 272), (752, 354)),
          ((752, 354), (682, 328), (612, 336), (552, 374))], PINK)
    ellipse(618, 306, 34, 14, C('#ff8fb5'))
    blob([((552, 374), (612, 336), (682, 328), (752, 354)),
          ((752, 374), (680, 350), (610, 358), (552, 392))], WHITE)
    ellipse(762, 362, 52, 16, PINK_D)                    # brim
    circle(652, 294, 11, PINK_D)                           # cap button
    drop(748, 396, 9, WHITE)
    # face: brave grin, drooping carrot
    circle(602, 424, 11, INK)
    circle(692, 416, 11, INK)
    circle(606, 420, 3.6, WHITE)
    circle(696, 412, 3.6, WHITE)
    arc(602, 402, 20, 12, 195, 330, 7, INK)              # raised brows
    arc(692, 394, 20, 12, 210, 345, 7, INK)
    ellipse(566, 474, 26, 15, C('#ffb3c6'))              # cheeks
    ellipse(734, 464, 26, 15, C('#ffb3c6'))
    # carrot nose, wilting downward
    poly([(638, 438), (664, 446), (724, 492), (714, 506), (644, 464)],
         ORANGE)
    poly([(638, 438), (650, 444), (698, 482), (644, 464)], C('#ffa94d'))
    capsule(672, 458, 684, 444, 4, C('#d96c06'))
    capsule(696, 476, 706, 464, 4, C('#d96c06'))
    drop(720, 518, 7, DROP_C)                            # drip off the carrot
    # strained toothy grin
    blob([((578, 486), (630, 528), (700, 520), (722, 478)),
          ((722, 478), (700, 556), (606, 560), (578, 486))], C('#7c2d3e'))
    blob([((590, 492), (640, 524), (694, 516), (710, 486)),
          ((710, 500), (660, 528), (612, 522), (590, 492))], WHITE)
    for x in (622, 652, 682):
        capsule(x, 508, x - 2, 520, 3, C('#d8e6ee'))
    ellipse(652, 544, 30, 11, C('#e56b7f'))              # tongue
    # stick arms: left offers a melting cone, right gives a brave wave
    capsule(548, 640, 452, 566, 15, BROWN)
    capsule(452, 566, 428, 522, 11, BROWN)
    capsule(428, 522, 402, 496, 8, BROWN_D)
    capsule(428, 522, 444, 488, 8, BROWN_D)
    capsule(452, 566, 410, 548, 8, BROWN_D)
    cone(414, 452, 0.95, PINK)                           # the offered cone
    capsule(756, 632, 846, 540, 15, BROWN)
    capsule(846, 540, 862, 462, 11, BROWN)
    capsule(862, 462, 836, 424, 8, BROWN_D)
    capsule(862, 462, 878, 420, 8, BROWN_D)
    capsule(862, 462, 902, 442, 8, BROWN_D)
    drop(846, 560, 9, WHITE)                             # melting off his arm
    drop(788, 606, 8, WHITE)
    # sweat drops flying
    for cx, cy, r, tilt in ((512, 356, 13, -16), (470, 430, 11, -20),
                            (806, 340, 12, 16), (848, 436, 10, 20),
                            (560, 268, 10, -10), (770, 252, 9, 12)):
        drop(cx, cy, r, DROP_C, tilt=tilt)
        ellipse(cx - r * 0.3, cy + r * 0.4, r * 0.32, r * 0.45, WHITE)
    # steam wisps
    for cx, cy in ((520, 330),):
        pts = [(cx + 12 * math.sin(i / 3.2), cy - i * 9) for i in range(9)]
        for i in range(8):
            capsule(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                    6, C('#e3f6fc'))
    # coal buttons peeking above apron
    circle(648, 606, 9, INK)

    # ---- crab in the puddle, delighted, holding a mini cone
    cx, cy = 862, 938
    ellipse(cx, cy, 40, 26, RED)
    ellipse(cx - 12, cy - 10, 16, 8, C('#ff8fa3'))
    for dx in (-14, 14):
        capsule(cx + dx, cy - 20, cx + dx, cy - 40, 6, RED)
        circle(cx + dx, cy - 44, 9, WHITE)
        circle(cx + dx, cy - 44, 4.5, INK)
    arc(cx, cy - 2, 16, 10, 20, 160, 5, C('#8f1d2c'))
    circle(cx - 52, cy - 22, 20, RED)                    # claws
    circle(cx + 52, cy - 26, 22, RED)
    poly([(cx - 66, cy - 40), (cx - 44, cy - 34), (cx - 58, cy - 18)],
         C('#ff8fa3'))
    for i, dx in enumerate((-38, -22, 22, 38)):
        capsule(cx + dx, cy + 16, cx + dx * 1.5, cy + 34, 7, C('#c22533'))
    cone(cx - 58, cy - 92, 0.42, C('#8ce8c3'))

    # ---- beach props
    circle(122, 952, 46, WHITE)                          # beach ball
    for a0, col in ((200, RED), (290, YELLOW), (20, TEAL), (110, PINK)):
        pts = [(122, 952)]
        for k in range(9):
            a = math.radians(a0 + k * 11.25)
            pts.append((122 + 46 * math.cos(a), 952 + 46 * math.sin(a)))
        poly(pts, col)
    circle(122, 952, 11, WHITE)
    # starfish
    pts = []
    for i in range(10):
        a = math.radians(-90 + i * 36)
        r = 40 if i % 2 == 0 else 17
        pts.append((330 + r * math.cos(a), 956 + r * math.sin(a) * 0.8))
    poly(pts, ORANGE)
    circle(330, 956, 6, C('#ffd9a8'))
    for dx, dy in ((-18, -6), (18, -6), (0, 16), (-10, 8), (10, 8)):
        circle(330 + dx, 956 + dy, 3.4, C('#ffd9a8'))
    # bucket and spade
    poly([(918, 806), (986, 806), (976, 884), (928, 884)], TEAL)
    ellipse(952, 806, 34, 10, C('#35b8b6'))
    ellipse(952, 802, 26, 7, SAND_T)
    arc(952, 800, 32, 26, 180, 360, 6, YELLOW)
    capsule(990, 852, 1014, 800, 9, PINK)
    ellipse(1016, 788, 13, 20, PINK_D)
    # shells
    for cx, cy, col in ((226, 880, C('#ffd9e4')), (470, 966, WHITE),
                        (700, 978, C('#ffd9e4'))):
        ellipse(cx, cy, 20, 14, col)
        for dx in (-11, 0, 11):
            capsule(cx, cy + 10, cx + dx, cy - 10, 3.5, C('#e8b4c8'))
    # drip trail from cart to puddle
    for cx, cy, r in ((452, 928, 12), (408, 948, 9), (368, 930, 7)):
        ellipse(cx, cy, r * 1.7, r * 0.55, C('#a5e6f7'))


def downscale():
    out = bytearray(1024 * 1024 * 3)
    for y in range(1024):
        r0 = (2 * y) * W * 3
        r1 = (2 * y + 1) * W * 3
        o = y * 1024 * 3
        for x in range(1024):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            j = o + 3 * x
            out[j] = (buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) >> 2
            out[j + 1] = (buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1] +
                          buf[i1 + 4]) >> 2
            out[j + 2] = (buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2] +
                          buf[i1 + 5]) >> 2
    return bytes(out)


def write_png(path, rgb):
    raw = bytearray()
    for y in range(1024):
        raw.append(1)  # Sub filter
        row = rgb[y * 3072:(y + 1) * 3072]
        prev = bytearray(3)
        enc = bytearray(3072)
        for i, v in enumerate(row):
            enc[i] = (v - row[i - 3]) & 0xFF if i >= 3 else v
        raw += enc

    def chunk(tag, data):
        c = struct.pack('>I', len(data)) + tag + data
        return c + struct.pack('>I', zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b'\x89PNG\r\n\x1a\n' +
           chunk(b'IHDR', struct.pack('>IIBBBBB', 1024, 1024, 8, 2, 0, 0, 0)) +
           chunk(b'IDAT', zlib.compress(bytes(raw), 9)) +
           chunk(b'IEND', b''))
    with open(path, 'wb') as f:
        f.write(png)
    return len(png)


def main():
    draw()
    rgb = downscale()
    out = '/output/entry.png' if os.path.isdir('/output') else 'entry.png'
    n = write_png(out, rgb)
    print(out, n)


if __name__ == '__main__':
    main()
