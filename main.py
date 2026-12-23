#!/usr/bin/env python3
"""He Framed the Mouse - a wordless cat-crime scene, drawn from scratch.

Pure standard library: a tiny scanline rasteriser (polygons, ellipses,
thick strokes, sampled beziers) renders the scene at 2x and box-downsamples
it for smooth edges, then a hand-written PNG encoder (zlib + struct)
writes the judged file. No PIL, no assets, no text anywhere in the image.
"""

import math
import os
import struct
import zlib

W = H = 1024
SS = 2                      # supersampling factor
CW, CH = W * SS, H * SS

INK = (74, 47, 35)          # warm dark brown outline
CREAM = (253, 243, 222)
WALL = (246, 231, 199)
WALL_LO = (238, 214, 172)
FLOOR = (196, 140, 96)
FLOOR_LO = (176, 119, 76)
RUG = (154, 84, 72)
RUG_RING = (222, 178, 128)
CAT = (238, 143, 60)        # orange tabby
CAT_DK = (205, 105, 38)
CAT_LT = (252, 196, 128)
CHEST = (255, 240, 216)
PINK = (244, 150, 155)
TERRA = (190, 92, 58)
TERRA_DK = (156, 68, 42)
TERRA_LT = (214, 122, 80)
SOIL = (96, 64, 44)
SOIL_DK = (72, 46, 32)
SOIL_LT = (128, 90, 60)
LEAF = (86, 150, 84)
LEAF_DK = (58, 116, 64)
LEAF_LT = (126, 186, 112)
MOUSE = (150, 156, 168)
MOUSE_DK = (112, 120, 136)
MOUSE_LT = (196, 202, 214)
PETAL = (245, 116, 148)
PETAL_DK = (220, 84, 120)
CENTRE = (250, 196, 64)
WHITE = (255, 252, 246)


class Canvas:
    def __init__(self):
        self.px = bytearray(CW * CH * 3)

    def _span(self, y, x0, x1, rgb):
        if y < 0 or y >= CH:
            return
        x0 = max(0, x0)
        x1 = min(CW - 1, x1)
        if x1 < x0:
            return
        i = (y * CW + x0) * 3
        n = x1 - x0 + 1
        self.px[i:i + n * 3] = bytes(rgb) * n

    def poly(self, pts, rgb):
        """Scanline fill of a polygon given in scene (1024) coordinates."""
        p = [(x * SS, y * SS) for x, y in pts]
        ys = [q[1] for q in p]
        y0, y1 = max(0, int(min(ys))), min(CH - 1, int(max(ys)))
        n = len(p)
        for y in range(y0, y1 + 1):
            yc = y + 0.5
            xs = []
            for i in range(n):
                ax, ay = p[i]
                bx, by = p[(i + 1) % n]
                if (ay <= yc < by) or (by <= yc < ay):
                    xs.append(ax + (yc - ay) * (bx - ax) / (by - ay))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(y, int(math.ceil(xs[i] - 0.5)),
                           int(math.floor(xs[i + 1] - 0.5)), rgb)

    def ellipse(self, cx, cy, rx, ry, rgb, rot=0.0, a0=0.0, a1=2 * math.pi):
        steps = 72
        pts = []
        cr, sr = math.cos(rot), math.sin(rot)
        for i in range(steps + 1):
            t = a0 + (a1 - a0) * i / steps
            ex, ey = rx * math.cos(t), ry * math.sin(t)
            pts.append((cx + ex * cr - ey * sr, cy + ex * sr + ey * cr))
        if a1 - a0 < 2 * math.pi - 1e-6:
            pts.append((cx, cy))
        self.poly(pts, rgb)

    def circle(self, cx, cy, r, rgb):
        self.ellipse(cx, cy, r, r, rgb)

    def stroke(self, pts, width, rgb, closed=False):
        """Thick polyline: a capsule per segment plus round joints."""
        seq = list(pts) + ([pts[0]] if closed else [])
        r = width / 2.0
        for (ax, ay), (bx, by) in zip(seq, seq[1:]):
            dx, dy = bx - ax, by - ay
            ln = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / ln * r, dx / ln * r
            self.poly([(ax + nx, ay + ny), (bx + nx, by + ny),
                       (bx - nx, by - ny), (ax - nx, ay - ny)], rgb)
            self.circle(ax, ay, r, rgb)
        if seq:
            self.circle(seq[-1][0], seq[-1][1], r, rgb)

    def arc(self, cx, cy, rx, ry, a0, a1, width, rgb, rot=0.0):
        steps = 48
        cr, sr = math.cos(rot), math.sin(rot)
        pts = []
        for i in range(steps + 1):
            t = a0 + (a1 - a0) * i / steps
            ex, ey = rx * math.cos(t), ry * math.sin(t)
            pts.append((cx + ex * cr - ey * sr, cy + ex * sr + ey * cr))
        self.stroke(pts, width, rgb)

    def shape(self, pts, rgb, outline=7):
        """Filled polygon with an ink outline."""
        self.poly(pts, rgb)
        if outline:
            self.stroke(pts, outline, INK, closed=True)

    def blob(self, cx, cy, rx, ry, rgb, rot=0.0, outline=7):
        self.ellipse(cx, cy, rx, ry, rgb, rot=rot)
        if outline:
            self.arc(cx, cy, rx, ry, 0, 2 * math.pi, outline, INK, rot=rot)


def bez(p0, p1, p2, p3, steps=28):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        u = 1 - t
        pts.append((
            u ** 3 * p0[0] + 3 * u * u * t * p1[0]
            + 3 * u * t * t * p2[0] + t ** 3 * p3[0],
            u ** 3 * p0[1] + 3 * u * u * t * p1[1]
            + 3 * u * t * t * p2[1] + t ** 3 * p3[1]))
    return pts


def leaf(cv, x, y, length, width, angle, rgb):
    """A pointed leaf from (x, y) heading along angle (radians)."""
    dx, dy = math.cos(angle), math.sin(angle)
    nx, ny = -dy, dx
    tip = (x + dx * length, y + dy * length)
    left = bez((x, y),
               (x + dx * length * 0.3 + nx * width,
                y + dy * length * 0.3 + ny * width),
               (x + dx * length * 0.75 + nx * width * 0.7,
                y + dy * length * 0.75 + ny * width * 0.7), tip)
    right = bez(tip,
                (x + dx * length * 0.75 - nx * width * 0.7,
                 y + dy * length * 0.75 - ny * width * 0.7),
                (x + dx * length * 0.3 - nx * width,
                 y + dy * length * 0.3 - ny * width), (x, y))
    cv.shape(left + right, rgb, outline=6)
    cv.stroke([(x, y), (x + dx * length * 0.82, y + dy * length * 0.82)],
              5, LEAF_DK)


def flower(cv, cx, cy, r, petal=PETAL, petal_dk=PETAL_DK):
    for k in range(6):
        a = k * math.pi / 3 + 0.35
        px, py = cx + math.cos(a) * r * 0.78, cy + math.sin(a) * r * 0.78
        cv.blob(px, py, r * 0.62, r * 0.44, petal if k % 2 else petal_dk,
                rot=a, outline=5)
    cv.blob(cx, cy, r * 0.42, r * 0.42, CENTRE, outline=5)
    cv.circle(cx - r * 0.12, cy - r * 0.1, r * 0.09, SOIL_DK)
    cv.circle(cx + r * 0.14, cy + r * 0.08, r * 0.09, SOIL_DK)


def paw_print(cv, cx, cy, s, angle):
    """A muddy paw print: one pad plus four toe beans."""
    dx, dy = math.cos(angle), math.sin(angle)
    nx, ny = -dy, dx
    cv.ellipse(cx, cy, s * 0.62, s * 0.5, SOIL_DK, rot=angle)
    for off, fwd in ((-0.72, 0.55), (-0.26, 0.82), (0.26, 0.82), (0.72, 0.55)):
        tx = cx + nx * off * s + dx * fwd * s
        ty = cy + ny * off * s + dy * fwd * s
        cv.ellipse(tx, ty, s * 0.24, s * 0.3, SOIL_DK, rot=angle)


def draw_room(cv):
    cv.poly([(0, 0), (W, 0), (W, 700), (0, 700)], WALL)
    cv.poly([(0, 700), (W, 700), (W, H), (0, H)], FLOOR)
    # floor boards
    for i, y in enumerate(range(742, H, 64)):
        cv.stroke([(0, y), (W, y)], 4, FLOOR_LO)
    for x in range(90, W, 210):
        cv.stroke([(x, 700), (x - 46, H)], 4, FLOOR_LO)
    # skirting board
    cv.poly([(0, 676), (W, 676), (W, 706), (0, 706)], CREAM)
    cv.stroke([(0, 676), (W, 676)], 5, WALL_LO)
    cv.stroke([(0, 706), (W, 706)], 5, FLOOR_LO)
    # soft sun patch high on the wall
    # round rug under the whole crime scene
    cv.ellipse(512, 856, 470, 138, RUG)
    cv.arc(512, 856, 470, 138, 0, 2 * math.pi, 8, INK)
    cv.arc(512, 856, 408, 112, 0, 2 * math.pi, 10, RUG_RING)
    cv.arc(512, 856, 330, 86, 0, 2 * math.pi, 7, RUG_RING)
    # a picture frame on the wall: a tiny fish portrait, no words
    cv.shape([(84, 84), (288, 84), (288, 268), (84, 268)], TERRA_DK,
             outline=7)
    cv.poly([(104, 104), (268, 104), (268, 248), (104, 248)], (214, 232, 226))
    cv.ellipse(180, 176, 52, 30, (120, 170, 196))
    cv.poly([(228, 176), (260, 150), (260, 202)], (96, 146, 178))
    cv.circle(160, 168, 6, INK)
    cv.arc(138, 186, 16, 10, 0.4, 2.4, 5, (96, 146, 178))


def draw_pot_and_soil(cv):
    # spilled soil: a broad mound reaching from the pot toward the cat
    mound = (bez((70, 846), (120, 764), (270, 730), (410, 758))
             + bez((410, 758), (530, 782), (584, 826), (566, 866))
             + bez((566, 866), (420, 902), (150, 900), (70, 846)))
    cv.shape(mound, SOIL, outline=7)
    cv.ellipse(292, 812, 196, 54, SOIL_LT)
    cv.ellipse(196, 844, 126, 34, SOIL_DK)
    cv.ellipse(430, 852, 110, 34, SOIL_LT)
    for cx, cy, r in ((612, 852, 12), (648, 884, 10), (588, 904, 9),
                      (76, 896, 10), (128, 926, 8), (470, 912, 9),
                      (356, 930, 8)):
        cv.circle(cx, cy, r, SOIL_DK)
        cv.circle(cx - r * 0.3, cy - r * 0.3, r * 0.45, SOIL_LT)

    # the overturned terracotta pot, mouth facing right, on its side
    body = [(88, 636), (272, 592), (304, 608), (304, 796), (272, 816),
            (88, 788)]
    cv.shape(body, TERRA, outline=8)
    cv.poly([(88, 636), (272, 592), (284, 638), (100, 686)], TERRA_LT)
    cv.poly([(100, 744), (284, 766), (272, 816), (88, 788)], TERRA_DK)
    cv.shape([(272, 580), (338, 592), (338, 814), (272, 828)], TERRA_DK,
             outline=8)
    cv.ellipse(338, 703, 28, 110, (70, 40, 28))
    cv.arc(338, 703, 28, 110, 0, 2 * math.pi, 7, INK)
    cv.ellipse(334, 703, 16, 90, SOIL_DK)
    cv.arc(92, 712, 18, 76, math.pi * 0.5, math.pi * 1.5, 12, TERRA_DK)
    cv.stroke([(156, 640), (188, 686), (164, 724), (200, 764)], 6, INK)
    # soil still pouring from the mouth
    cv.ellipse(366, 786, 52, 30, SOIL, rot=0.4)
    cv.circle(392, 824, 16, SOIL_DK)
    cv.circle(356, 838, 12, SOIL)

    # the plant sprawled out of the mouth, leaves fanning over the soil
    leaf(cv, 344, 676, 196, 46, 0.18, LEAF)
    leaf(cv, 348, 724, 176, 42, 0.62, LEAF_DK)
    leaf(cv, 340, 640, 154, 38, -0.34, LEAF_LT)
    leaf(cv, 336, 764, 140, 36, 1.05, LEAF)
    leaf(cv, 330, 612, 122, 32, -0.78, LEAF_DK)
    flower(cv, 556, 822, 32)
    flower(cv, 128, 852, 28, petal=(250, 170, 90), petal_dk=(238, 140, 66))


def draw_mouse(cv):
    """The framed suspect: a plush toy mouse sitting in the soil."""
    tail = bez((540, 848), (604, 868), (624, 826), (596, 806))
    cv.stroke(tail, 11, PINK)
    # body, upright and plump, planted in the spill
    cv.blob(500, 782, 76, 86, MOUSE, outline=8)
    cv.ellipse(494, 806, 45, 55, MOUSE_LT)
    cv.blob(454, 862, 35, 17, MOUSE_DK, outline=6)
    cv.blob(546, 862, 35, 17, MOUSE_DK, outline=6)
    # little arms held up in surrender
    cv.stroke([(444, 762), (398, 710)], 26, MOUSE)
    cv.circle(396, 706, 17, PINK)
    cv.arc(396, 706, 17, 17, 0, 2 * math.pi, 5, INK)
    cv.stroke([(556, 762), (600, 714)], 26, MOUSE)
    cv.circle(602, 710, 17, PINK)
    cv.arc(602, 710, 17, 17, 0, 2 * math.pi, 5, INK)
    # head with a pointed snout turned up at the cat
    cv.blob(500, 668, 63, 57, MOUSE, outline=8)
    snout = bez((540, 644), (596, 652), (608, 680), (588, 698)) + \
        bez((588, 698), (564, 710), (544, 704), (536, 692))
    cv.shape(snout, MOUSE_LT, outline=7)
    cv.blob(596, 676, 13, 11, PINK, outline=5)
    cv.blob(452, 614, 35, 35, MOUSE_DK, outline=7)
    cv.circle(452, 614, 21, PINK)
    cv.blob(550, 606, 33, 33, MOUSE_DK, outline=7)
    cv.circle(550, 606, 19, PINK)
    cv.circle(528, 660, 11, INK)
    cv.circle(532, 656, 4, WHITE)
    for dy in (-14, 0, 14):
        cv.stroke([(576, 686 + dy // 2), (640, 680 + dy)], 4, INK)
    for y in range(770, 848, 18):
        cv.stroke([(486, y), (504, y + 8)], 5, MOUSE_DK)
    # a dusting of soil on its head: planted evidence
    cv.ellipse(494, 618, 31, 13, SOIL_DK, rot=-0.25)
    cv.circle(472, 628, 9, SOIL_DK)
    cv.circle(518, 624, 8, SOIL)
    # soil heaped against its feet
    cv.ellipse(500, 880, 96, 22, SOIL)
    cv.circle(438, 872, 14, SOIL_DK)
    cv.circle(566, 874, 12, SOIL_DK)


def draw_cat(cv):
    """The culprit: huge, upright, chin high, pointing at the mouse."""
    # seated body: wide pear, chest out, shoulders broad
    body = (bez((664, 902), (598, 780), (610, 560), (686, 448))
            + bez((686, 448), (740, 384), (868, 384), (914, 456))
            + bez((914, 456), (962, 574), (960, 784), (926, 902))
            + bez((926, 902), (842, 930), (736, 928), (664, 902)))
    cv.shape(body, CAT, outline=9)
    # cream chest: a modest teardrop, not a surfboard
    chest = (bez((804, 492), (760, 590), (758, 716), (788, 812))
             + bez((788, 812), (806, 832), (832, 830), (846, 802))
             + bez((846, 844), (852, 668), (844, 568), (804, 492)))
    cv.poly(chest, CHEST)
    # tabby stripes tucked well inside the flanks
    for x, y, a in ((662, 584, 0.4), (656, 676, 0.3), (668, 766, 0.15),
                    (922, 588, -0.4), (928, 680, -0.3), (922, 770, -0.15)):
        cv.arc(x, y, 26, 14, a, a + 1.9, 12, CAT_DK)
    # haunch curves inside the silhouette
    cv.arc(700, 828, 62, 66, math.pi * 0.95, math.pi * 1.85, 7, CAT_DK)
    cv.arc(902, 828, 58, 66, math.pi * 1.15, math.pi * 2.05, 7, CAT_DK)
    # two front legs planted in a row, both paws muddy
    for lx in (764, 852):
        cv.stroke([(lx, 648), (lx, 858)], 56, CAT)
        cv.stroke([(lx - 28, 756), (lx - 28, 856)], 6, INK)
        cv.stroke([(lx + 28, 756), (lx + 28, 856)], 6, INK)
        cv.blob(lx, 886, 42, 25, CAT_LT, outline=7)
        for x in (lx - 16, lx, lx + 16):
            cv.stroke([(x, 872), (x, 894)], 5, CAT_DK)
        cv.ellipse(lx, 900, 36, 12, SOIL_DK)
    # tail curling out on the right, tip flicking up with soil on it
    tail = bez((934, 760), (992, 830), (972, 918), (900, 940))
    cv.stroke(tail, 50, INK)
    cv.stroke(tail, 40, CAT)
    for x, y in ((966, 836), (952, 898)):
        cv.arc(x, y, 21, 21, 0, 2 * math.pi, 7, CAT_DK)
    cv.circle(900, 940, 14, SOIL_DK)

    # the accusing arm, raised so the toe hovers clear above the mouse
    arm = bez((706, 536), (680, 504), (662, 492), (644, 496))
    cv.stroke(arm, 64, INK)
    cv.stroke(arm, 52, CAT)
    cv.stroke(bez((700, 514), (676, 484), (660, 474), (646, 476)), 10, CAT_DK)
    # pointing paw: curled toes on top, one long toe aimed at the suspect
    cv.blob(630, 502, 40, 36, CAT_LT, rot=-0.4, outline=8)
    cv.stroke([(612, 528), (590, 564)], 26, INK)
    cv.stroke([(612, 528), (590, 564)], 19, CAT_LT)
    cv.circle(588, 568, 13, CAT_LT)
    cv.arc(588, 568, 13, 13, 0, 2 * math.pi, 6, INK)
    for x, y in ((606, 480), (632, 474), (654, 490)):
        cv.arc(x, y, 11, 11, 0, 2 * math.pi, 5, CAT_DK)
    cv.ellipse(628, 510, 13, 10, PINK, rot=-0.4)

    # head held high, chin lifted, gaze sliding away in disdain
    cv.shape([(716, 268), (700, 150), (792, 214)], CAT, outline=8)
    cv.shape([(724, 246), (716, 182), (766, 220)], PINK, outline=5)
    cv.shape([(884, 226), (934, 122), (958, 252)], CAT, outline=8)
    cv.shape([(896, 222), (926, 160), (938, 238)], PINK, outline=5)
    cv.blob(812, 332, 128, 112, CAT, rot=-0.10, outline=9)
    for x in (776, 812, 848):
        cv.stroke([(x, 232), (x - 4, 272)], 11, CAT_DK)
    cv.ellipse(796, 398, 74, 46, CHEST)
    cv.blob(796, 372, 17, 12, PINK, outline=5)
    cv.arc(772, 398, 26, 16, 0.15 * math.pi, 0.95 * math.pi, 7, INK)
    cv.arc(822, 398, 26, 16, 0.05 * math.pi, 0.8 * math.pi, 7, INK)
    cv.stroke([(846, 412), (862, 402)], 7, INK)
    # heavy-lidded eyes, pupils slid up and away: butter would not melt
    for cx in (748, 856):
        cv.ellipse(cx, 332, 31, 18, WHITE)
        cv.arc(cx, 332, 31, 18, 0, 2 * math.pi, 6, INK)
        cv.circle(cx + 14, 328, 10, INK)
        cv.circle(cx + 17, 325, 3, WHITE)
        cv.poly([(cx - 35, 302), (cx + 35, 302), (cx + 35, 326),
                 (cx - 35, 326)], CAT)
        cv.stroke([(cx - 33, 326), (cx + 33, 326)], 8, INK)
        cv.arc(cx, 306, 30, 13, math.pi * 1.12, math.pi * 1.88, 6, CAT_DK)
    for dy, ln in ((-16, 96), (2, 108), (20, 92)):
        cv.stroke([(726, 388 + dy // 2), (726 - ln, 380 + dy)], 5, INK)
        cv.stroke([(866, 388 + dy // 2), (866 + ln - 14, 380 + dy)], 5, INK)
    cv.stroke([(700, 356), (736, 364)], 10, CAT_DK)
    cv.stroke([(704, 388), (738, 390)], 10, CAT_DK)
    cv.stroke([(894, 350), (926, 340)], 10, CAT_DK)
    # the flower from the pot, still stuck on its head
    flower(cv, 872, 218, 40)
    leaf(cv, 896, 240, 64, 20, 0.7, LEAF)


def draw_trail(cv):
    """Muddy paw prints leading from the soil straight to the cat."""
    prints = ((404, 938, 24, -0.2), (488, 958, 25, -0.05),
              (574, 942, 26, 0.1), (656, 960, 26, 0.0),
              (728, 940, 24, -0.25))
    for cx, cy, s, a in prints:
        paw_print(cv, cx, cy, s, a)


def render():
    cv = Canvas()
    draw_room(cv)
    draw_pot_and_soil(cv)
    draw_mouse(cv)
    draw_cat(cv)
    draw_trail(cv)
    # a few soil crumbs still falling near the pointing paw
    for cx, cy, r in ((548, 640, 7), (574, 676, 6), (530, 700, 5)):
        cv.circle(cx, cy, r, SOIL_DK)
    return cv


def downsample(cv):
    """Box-downsample the supersampled canvas to 1024x1024 RGB rows."""
    rows = []
    px, stride = cv.px, CW * 3
    for y in range(H):
        row = bytearray(W * 3)
        top = (y * SS) * stride
        bot = top + stride
        for x in range(W):
            i = top + x * SS * 3
            j = bot + x * SS * 3
            o = x * 3
            row[o] = (px[i] + px[i + 3] + px[j] + px[j + 3] + 2) >> 2
            row[o + 1] = (px[i + 1] + px[i + 4] + px[j + 1] + px[j + 4] + 2) >> 2
            row[o + 2] = (px[i + 2] + px[i + 5] + px[j + 2] + px[j + 5] + 2) >> 2
        rows.append(bytes(row))
    return rows


def png_bytes(rows):
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + row for row in rows)
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    data = png_bytes(downsample(render()))
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as fh:
        fh.write(data)
    os.chmod(path, 0o644)


if __name__ == "__main__":
    main()
