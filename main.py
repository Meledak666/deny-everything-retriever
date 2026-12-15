"""Editorial cartoon: a golden retriever denying the exploded cushion.

Pure standard library. The scene is painted with scanline shapes on a
supersampled canvas, box-downsampled for anti-aliasing, and written as a
1024x1024 PNG to the harness output directory.
"""

import math
import os
import struct
import zlib

W = 1024
SS = 2
S = W * SS

INK = (58, 38, 28)
WALL = (250, 231, 199)
WALL_SHADE = (243, 214, 172)
FLOOR = (196, 132, 92)
RUG = (166, 74, 74)
RUG_EDGE = (128, 52, 58)
SOFA = (38, 116, 120)
SOFA_DARK = (27, 88, 94)
SOFA_LIGHT = (62, 142, 144)
CUSHION = (52, 132, 134)
FLUFF = (255, 252, 244)
FLUFF_SHADE = (232, 222, 204)
GOLD = (232, 164, 76)
GOLD_LIGHT = (247, 196, 112)
GOLD_DARK = (196, 124, 52)
CREAM = (255, 236, 198)
NOSE = (74, 44, 40)
TONGUE = (232, 120, 130)
BUBBLE = (255, 255, 255)

canvas = bytearray(bytes(WALL) * (S * S))


def _span(y, x0, x1, color):
    if y < 0 or y >= S:
        return
    x0 = max(0, int(x0))
    x1 = min(S - 1, int(x1))
    if x1 < x0:
        return
    start = (y * S + x0) * 3
    canvas[start : start + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)


def rect(x, y, w, h, color):
    for row in range(int(y * SS), int((y + h) * SS)):
        _span(row, x * SS, (x + w) * SS - 1, color)


def ellipse(cx, cy, rx, ry, color):
    for row in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
        dy = (row / SS - cy) / ry
        if abs(dy) >= 1:
            continue
        dx = rx * math.sqrt(1 - dy * dy)
        _span(row, (cx - dx) * SS, (cx + dx) * SS, color)


def polygon(points, color):
    ys = [p[1] for p in points]
    for row in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
        y = row / SS
        nodes = []
        for i in range(len(points)):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % len(points)]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            _span(row, nodes[i] * SS, nodes[i + 1] * SS, color)


def rounded_rect(x, y, w, h, r, color):
    rect(x + r, y, w - 2 * r, h, color)
    rect(x, y + r, w, h - 2 * r, color)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r), (x + r, y + h - r), (x + w - r, y + h - r)):
        ellipse(cx, cy, r, r, color)


def stamp(cx, cy, r, color):
    ellipse(cx, cy, r, r, color)


def thick_line(points, width, color):
    r = width / 2
    for i in range(len(points) - 1):
        x1, y1 = points[i]
        x2, y2 = points[i + 1]
        steps = max(2, int(math.hypot(x2 - x1, y2 - y1) / 3))
        for k in range(steps + 1):
            stamp(x1 + (x2 - x1) * k / steps, y1 + (y2 - y1) * k / steps, r, color)


def outline_ellipse(cx, cy, rx, ry, color, width=7):
    ellipse(cx, cy, rx + width / 2, ry + width / 2, INK)
    ellipse(cx, cy, rx - width / 2, ry - width / 2, color)


def bezier(p0, p1, p2, p3, n=28):
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        pts.append(
            (
                u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0],
                u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1],
            )
        )
    return pts

# Tiny stroke font on a 4x6 grid, only the glyphs the caption needs.
GLYPHS = {
    "W": [[(0, 0), (1, 6), (2, 2), (3, 6), (4, 0)]],
    "H": [[(0, 0), (0, 6)], [(4, 0), (4, 6)], [(0, 3), (4, 3)]],
    "A": [[(0, 6), (2, 0), (4, 6)], [(1, 4), (3, 4)]],
    "T": [[(0, 0), (4, 0)], [(2, 0), (2, 6)]],
    "C": [[(4, 1), (2, 0), (0, 2), (0, 4), (2, 6), (4, 5)]],
    "U": [[(0, 0), (0, 4), (2, 6), (4, 4), (4, 0)]],
    "S": [[(4, 1), (2, 0), (0, 1), (0, 3), (4, 3), (4, 5), (2, 6), (0, 5)]],
    "I": [[(2, 0), (2, 6)], [(0, 0), (4, 0)], [(0, 6), (4, 6)]],
    "O": [[(1, 0), (3, 0), (4, 2), (4, 4), (3, 6), (1, 6), (0, 4), (0, 2), (1, 0)]],
    "N": [[(0, 6), (0, 0), (4, 6), (4, 0)]],
    "?": [[(0, 1), (2, 0), (4, 1), (4, 3), (2, 4), (2, 5)], [(2, 6), (2, 6)]],
    " ": [],
}


def draw_text(text, x, y, scale, color, width=7):
    cursor = x
    for ch in text:
        for stroke in GLYPHS[ch]:
            pts = [(cursor + gx * scale, y + gy * scale) for gx, gy in stroke]
            if len(pts) == 1:
                stamp(pts[0][0], pts[0][1], width / 2, color)
            else:
                thick_line(pts, width, color)
        cursor += 5.4 * scale
    return cursor - x


def fluff_cloud(cx, cy, scale, seed):
    """A cluster of overlapping white puffs with a soft shaded underside."""
    puffs = [
        (0, 0, 46), (-42, 10, 34), (42, 8, 36), (-20, -24, 32), (24, -22, 30),
        (-62, 24, 24), (64, 24, 25), (0, 26, 34), (-34, 30, 26), (36, 30, 27),
    ]
    for i, (dx, dy, r) in enumerate(puffs):
        wobble = ((seed * (i + 3)) % 11) - 5
        ellipse(cx + (dx + wobble) * scale, cy + (dy + 7) * scale, r * scale, r * 0.82 * scale, FLUFF_SHADE)
    for i, (dx, dy, r) in enumerate(puffs):
        wobble = ((seed * (i + 3)) % 11) - 5
        ellipse(cx + (dx + wobble) * scale, cy + dy * scale, r * scale, r * 0.82 * scale, FLUFF)


def feather(x, y, angle, scale):
    pts = []
    for i in range(13):
        t = i / 12
        bend = math.sin(t * math.pi) * 10 * scale
        pts.append((x + math.cos(angle) * t * 52 * scale - math.sin(angle) * bend,
                    y + math.sin(angle) * t * 52 * scale + math.cos(angle) * bend))
    thick_line(pts, 9 * scale, FLUFF)
    thick_line(pts, 3 * scale, FLUFF_SHADE)


def draw_room():
    rect(0, 0, W, 760, WALL)
    rect(0, 760, W, W - 760, FLOOR)
    for x in range(-200, 1200, 170):
        thick_line([(x, 1024), (x + 260, 760)], 5, (176, 112, 78))
    rect(0, 748, W, 14, WALL_SHADE)
    ellipse(512, 918, 470, 96, RUG_EDGE)
    ellipse(512, 910, 452, 88, RUG)
    ellipse(512, 906, 380, 66, (182, 92, 88))
    # A crooked picture frame: the room itself looks startled.
    polygon([(96, 96), (286, 76), (300, 238), (110, 258)], INK)
    polygon([(112, 112), (272, 94), (284, 224), (124, 242)], (188, 216, 214))
    ellipse(198, 158, 42, 30, GOLD_LIGHT)
    polygon([(128, 228), (196, 158), (238, 204), (264, 176), (278, 222)], SOFA)
    # Small four-point sparkles where the fluff burst into the air.
    for cx, cy, r in ((356, 176, 22), (512, 138, 26), (268, 286, 18), (758, 286, 18)):
        polygon([(cx, cy - r), (cx + r // 4, cy - r // 4), (cx + r, cy), (cx + r // 4, cy + r // 4),
                 (cx, cy + r), (cx - r // 4, cy + r // 4), (cx - r, cy), (cx - r // 4, cy - r // 4)],
                (240, 190, 104))


def draw_sofa():
    # Backrest and arms.
    rounded_rect(128, 318, 768, 330, 58, INK)
    rounded_rect(140, 330, 744, 306, 50, SOFA)
    rounded_rect(168, 356, 318, 250, 42, SOFA_LIGHT)
    rounded_rect(538, 356, 318, 250, 42, SOFA_LIGHT)
    thick_line([(512, 356), (512, 606)], 8, SOFA_DARK)
    for x in (250, 390, 634, 774):
        stamp(x, 430, 9, SOFA_DARK)
        stamp(x, 520, 9, SOFA_DARK)
    # Seat base and side cushions.
    rounded_rect(118, 590, 788, 190, 46, INK)
    rounded_rect(130, 602, 764, 166, 40, SOFA_DARK)
    rounded_rect(150, 596, 300, 128, 34, CUSHION)
    rounded_rect(574, 596, 300, 128, 34, CUSHION)
    thick_line([(176, 624), (424, 624)], 6, SOFA_LIGHT)
    thick_line([(600, 624), (848, 624)], 6, SOFA_LIGHT)
    # The burst centre cushion: dark torn mouth with fabric flaps.
    polygon([(392, 612), (632, 612), (664, 724), (360, 724)], (24, 62, 66))
    polygon([(392, 612), (512, 668), (438, 724), (360, 724)], CUSHION)
    polygon([(632, 612), (512, 668), (590, 724), (664, 724)], SOFA_LIGHT)
    polygon([(438, 724), (512, 668), (590, 724)], (18, 48, 52))
    thick_line([(392, 612), (470, 650), (512, 668), (560, 646), (632, 612)], 9, INK)
    # Arms in front.
    rounded_rect(84, 500, 132, 286, 52, INK)
    rounded_rect(96, 512, 108, 262, 44, SOFA)
    rounded_rect(808, 500, 132, 286, 52, INK)
    rounded_rect(820, 512, 108, 262, 44, SOFA)
    ellipse(150, 540, 44, 30, SOFA_LIGHT)
    ellipse(874, 540, 44, 30, SOFA_LIGHT)
    rect(176, 782, 34, 62, INK)
    rect(814, 782, 34, 62, INK)

def draw_dog():
    # Tail thumping out to the right, very pleased with itself.
    tail = bezier((640, 690), (790, 700), (850, 620), (812, 540))
    thick_line(tail, 64, INK)
    thick_line(tail, 48, GOLD)
    thick_line(tail[14:], 30, GOLD_LIGHT)
    # Haunches planted wide in the wreckage.
    outline_ellipse(382, 682, 104, 92, GOLD)
    outline_ellipse(642, 682, 104, 92, GOLD)
    ellipse(356, 742, 76, 34, GOLD_LIGHT)
    ellipse(668, 742, 76, 34, GOLD_LIGHT)
    # Upright proud torso.
    polygon([(408, 760), (424, 500), (470, 420), (554, 420), (600, 500), (616, 760)], INK)
    polygon([(420, 752), (436, 506), (478, 434), (546, 434), (588, 506), (604, 752)], GOLD)
    polygon([(462, 752), (472, 540), (512, 486), (552, 540), (562, 752)], CREAM)
    for i in range(4):
        y = 574 + i * 46
        thick_line([(492, y), (506, y + 18)], 6, GOLD_LIGHT)
        thick_line([(532, y), (518, y + 18)], 6, GOLD_LIGHT)
    # Front legs straight down, paws buried in fluff.
    rect(438, 596, 54, 168, INK)
    rect(446, 596, 38, 168, GOLD_LIGHT)
    rect(532, 596, 54, 168, INK)
    rect(540, 596, 38, 168, GOLD_LIGHT)
    thick_line([(438, 600), (438, 756)], 7, INK)
    thick_line([(492, 600), (492, 756)], 7, INK)
    thick_line([(532, 600), (532, 756)], 7, INK)
    thick_line([(586, 600), (586, 756)], 7, INK)
    ellipse(462, 768, 44, 24, INK)
    ellipse(462, 764, 38, 19, CREAM)
    ellipse(562, 768, 44, 24, INK)
    ellipse(562, 764, 38, 19, CREAM)
    for x in (448, 466, 548, 566):
        thick_line([(x, 754), (x, 772)], 5, GOLD_DARK)
    # Floppy ears behind the head.
    ear_l = [(410, 278), (306, 322), (292, 500), (372, 566), (440, 476), (442, 336)]
    ear_r = [(614, 278), (718, 322), (732, 500), (652, 566), (584, 476), (582, 336)]
    polygon(ear_l, INK)
    polygon([(412, 296), (328, 340), (316, 488), (378, 540), (430, 462), (432, 346)], GOLD_DARK)
    polygon(ear_r, INK)
    polygon([(612, 296), (696, 340), (708, 488), (646, 540), (594, 462), (592, 346)], GOLD_DARK)
    thick_line(bezier((392, 350), (366, 420), (372, 470), (398, 506)), 10, GOLD)
    thick_line(bezier((632, 350), (658, 420), (652, 470), (626, 506)), 10, GOLD)
    # Head held high.
    outline_ellipse(512, 372, 152, 140, GOLD)
    ellipse(512, 300, 104, 62, GOLD_LIGHT)
    # Muzzle.
    outline_ellipse(512, 448, 92, 66, CREAM, width=6)
    ellipse(512, 416, 40, 27, NOSE)
    ellipse(498, 406, 13, 8, (150, 104, 96))
    thick_line([(512, 442), (512, 466)], 7, INK)
    # Smug closed smile, one corner lifted higher.
    thick_line(bezier((446, 470), (478, 496), (520, 500), (556, 478)), 9, INK)
    thick_line(bezier((556, 478), (572, 468), (580, 456), (578, 444)), 8, INK)
    # Half-lidded side-eye: looking away from the evidence.
    for cx in (448, 576):
        ellipse(cx, 356, 34, 30, (255, 255, 255))
        ellipse(cx + 13, 360, 15, 17, INK)
        stamp(cx + 18, 352, 5, (255, 255, 255))
        polygon([(cx - 38, 348), (cx + 38, 340), (cx + 38, 318), (cx - 38, 322)], GOLD)
        thick_line([(cx - 38, 348), (cx + 38, 340)], 9, INK)
    # One eyebrow raised in outrage at the suggestion.
    thick_line(bezier((404, 306), (436, 288), (472, 288), (494, 302)), 11, GOLD_DARK)
    thick_line(bezier((536, 314), (566, 302), (600, 304), (620, 318)), 11, GOLD_DARK)
    # Cheek blush of pure innocence.
    ellipse(402, 436, 30, 17, (244, 168, 130))
    ellipse(622, 436, 30, 17, (244, 168, 130))

def draw_explosion():
    # Torn cushion fabric kicked onto the floor either side of the dog.
    polygon([(214, 806), (330, 786), (366, 824), (318, 838), (348, 866), (226, 862)], INK)
    polygon([(228, 810), (324, 796), (348, 822), (312, 834), (334, 854), (238, 850)], CUSHION)
    polygon([(810, 806), (694, 786), (658, 824), (706, 838), (676, 866), (798, 862)], INK)
    polygon([(796, 810), (700, 796), (676, 822), (712, 834), (690, 854), (786, 850)], SOFA_LIGHT)
    thick_line([(330, 786), (318, 816), (348, 838), (330, 862)], 8, FLUFF)
    thick_line([(694, 786), (706, 816), (676, 838), (694, 862)], 8, FLUFF)
    # Halo of fluff beside the dog, then drifts in front of the sofa.
    fluff_cloud(306, 528, 0.95, 3)
    fluff_cloud(718, 528, 0.95, 7)
    fluff_cloud(252, 768, 1.0, 11)
    fluff_cloud(772, 768, 1.0, 13)
    fluff_cloud(196, 868, 0.95, 19)
    fluff_cloud(828, 868, 0.95, 23)
    fluff_cloud(512, 884, 1.15, 29)
    # A fluff wig the dog is pretending not to wear.
    fluff_cloud(512, 238, 0.92, 31)
    fluff_cloud(448, 772, 0.62, 37)
    fluff_cloud(580, 772, 0.62, 41)
    fluff_cloud(150, 536, 0.55, 59)
    fluff_cloud(874, 536, 0.55, 61)
    fluff_cloud(372, 852, 0.7, 67)
    fluff_cloud(656, 852, 0.7, 71)
    # One incriminating puff stuck to the corner of the mouth.
    fluff_cloud(584, 486, 0.34, 73)
    # Flying feathers and stray puffs.
    feather(238, 300, -0.7, 1.0)
    feather(760, 286, 2.5, 1.1)
    feather(168, 560, -0.25, 0.9)
    feather(820, 560, 2.9, 0.9)
    feather(330, 168, -0.5, 0.8)
    feather(668, 150, 2.7, 0.8)
    for x, y, r in ((214, 420, 20), (810, 424, 22), (286, 640, 17), (738, 642, 18),
                    (404, 150, 16), (628, 132, 15), (140, 700, 19), (884, 704, 19)):
        ellipse(x, y, r, r * 0.8, FLUFF)
        ellipse(x - r * 0.5, y + 4, r * 0.62, r * 0.5, FLUFF)


def draw_bubble():
    # Deadpan denial, delivered to nobody in particular.
    polygon([(640, 252), (612, 158), (700, 168)], INK)
    polygon([(642, 240), (624, 170), (688, 178)], BUBBLE)
    rounded_rect(552, 54, 438, 112, 48, INK)
    rounded_rect(562, 64, 418, 92, 40, BUBBLE)
    draw_text("WHAT CUSHION?", 592, 92, 5.4, INK, width=7)


def write_png(path):
    raw = bytearray()
    for y in range(W):
        raw.append(0)
        top = (2 * y) * S * 3
        bottom = (2 * y + 1) * S * 3
        for x in range(W):
            i = top + 6 * x
            j = bottom + 6 * x
            raw.append((canvas[i] + canvas[i + 3] + canvas[j] + canvas[j + 3]) // 4)
            raw.append((canvas[i + 1] + canvas[i + 4] + canvas[j + 1] + canvas[j + 4]) // 4)
            raw.append((canvas[i + 2] + canvas[i + 5] + canvas[j + 2] + canvas[j + 5]) // 4)

    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", W, W, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + chunk(b"IEND", b"")
    )
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    draw_room()
    draw_sofa()
    # Back fluff first so the dog sits inside the explosion, not on it.
    fluff_cloud(318, 512, 1.35, 43)
    fluff_cloud(706, 512, 1.35, 47)
    fluff_cloud(512, 640, 1.5, 53)
    draw_dog()
    draw_explosion()
    draw_bubble()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"))


if __name__ == "__main__":
    main()
