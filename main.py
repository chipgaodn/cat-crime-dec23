#!/usr/bin/env python3
"""Cat Crime Scene: Wordless Comedy.

Deterministic, stdlib-only illustration: a tiny scanline rasterizer at 2x
supersampling, box-downsampled to a 1024x1024 PNG. No text anywhere.

The gag in one glance: a tuxedo cat sits bolt upright and impossibly proud
-- chin lifted, eyes pointedly looking away, one paw raised in surrender,
a single leaf stuck on its head like evidence -- beside an overturned
terracotta flowerpot, its plant toppled, soil arced across the floor, and
a trail of soil paw-prints leading straight to the cat.
"""
import math
import os
import struct
import zlib

OUT = 1024
SS = 2
W = OUT * SS
H = OUT * SS


def C(hexstr):
    h = hexstr.lstrip('#')
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


# palette -- sage conservatory wall, terracotta floor + pot, tuxedo cat
INK     = C('33241d')
WALL_T  = C('cfe0c8')
WALL_B  = C('a9c39b')
GLOW    = C('fff6d8')
FLOOR   = C('c98a5e')
FLOOR_D = C('a96f47')
FLOOR_L = C('ddaa7c')
RUG     = C('7d9b8a')
RUG_D   = C('64826f')
CAT     = C('3d3a44')   # charcoal tuxedo
CAT_L   = C('57535f')
CREAM   = C('fdf6e9')
PINK    = C('f0a3ab')
PINK_D  = C('d97f8c')
SOIL    = C('4e3220')
SOIL_L  = C('6e4a2e')
SOIL_D  = C('38241a')
POT     = C('c1623f')
POT_D   = C('9c4c30')
POT_L   = C('d9825c')
LEAF    = C('4e8a4a')
LEAF_D  = C('386b37')
LEAF_L  = C('6fae63')
GOLD    = C('f2c14e')
EYE_G   = C('7fb069')


class Canvas:
    def __init__(self):
        self.px = bytearray(W * H * 3)
        self.clip = None

    def _span(self, y, x0, x1, col):
        if y < 0 or y >= H:
            return
        if self.clip is not None:
            cx0, cy0, cx1, cy1 = self.clip
            if y < cy0 or y > cy1:
                return
            x0 = max(x0, cx0); x1 = min(x1, cx1)
        x0 = max(0, int(x0)); x1 = min(W - 1, int(x1))
        if x1 < x0:
            return
        i = (y * W + x0) * 3
        n = x1 - x0 + 1
        self.px[i:i + n * 3] = bytes(col) * n

    def vgradient(self, y0, y1, top, bot):
        for y in range(max(0, y0), min(H, y1)):
            t = (y - y0) / max(1, (y1 - y0 - 1))
            col = tuple(round(top[k] + (bot[k] - top[k]) * t) for k in range(3))
            self._span(y, 0, W - 1, col)

    def rect(self, x0, y0, x1, y1, col):
        for y in range(int(y0), int(y1) + 1):
            self._span(y, x0, x1, col)

    def ellipse(self, cx, cy, rx, ry, col, rot=0.0):
        if rot == 0.0:
            for y in range(int(cy - ry), int(cy + ry) + 1):
                t = (y - cy) / ry
                if abs(t) > 1:
                    continue
                dx = rx * math.sqrt(1 - t * t)
                self._span(y, cx - dx, cx + dx, col)
        else:
            pts = []
            ca, sa = math.cos(rot), math.sin(rot)
            for i in range(72):
                a = 2 * math.pi * i / 72
                ex, ey = rx * math.cos(a), ry * math.sin(a)
                pts.append((cx + ex * ca - ey * sa, cy + ex * sa + ey * ca))
            self.polygon(pts, col)

    def circle(self, cx, cy, r, col):
        self.ellipse(cx, cy, r, r, col)

    def polygon(self, pts, col):
        ys = [p[1] for p in pts]
        y_lo, y_hi = int(min(ys)), int(max(ys))
        n = len(pts)
        for y in range(y_lo, y_hi + 1):
            yc = y + 0.5
            xs = []
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= yc < y2) or (y2 <= yc < y1):
                    xs.append(x1 + (yc - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(y, xs[i], xs[i + 1], col)

    def thick_line(self, x1, y1, x2, y2, width, col, round_caps=True):
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length * width / 2, dx / length * width / 2
        self.polygon([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
                      (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], col)
        if round_caps:
            self.circle(x1, y1, width / 2, col)
            self.circle(x2, y2, width / 2, col)

    def polyline(self, pts, width, col):
        for i in range(len(pts) - 1):
            self.thick_line(pts[i][0], pts[i][1], pts[i + 1][0],
                            pts[i + 1][1], width, col)

    def ring(self, cx, cy, rx, ry, width, col, rot=0.0, a0=0.0, a1=2 * math.pi):
        steps = max(24, int(abs(a1 - a0) / (2 * math.pi) * 160))
        ca, sa = math.cos(rot), math.sin(rot)
        prev = None
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            ex, ey = rx * math.cos(a), ry * math.sin(a)
            p = (cx + ex * ca - ey * sa, cy + ex * sa + ey * ca)
            if prev is not None:
                self.thick_line(prev[0], prev[1], p[0], p[1], width, col)
            prev = p

    def blend_ellipse(self, cx, cy, rx, ry, col, alpha):
        for y in range(int(cy - ry), int(cy + ry) + 1):
            if y < 0 or y >= H:
                continue
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            x0 = max(0, int(cx - dx)); x1 = min(W - 1, int(cx + dx))
            base = (y * W + x0) * 3
            for x in range(x0, x1 + 1):
                u = (x - cx) / rx
                fall = max(0.0, 1.0 - (u * u + t * t))
                a = alpha * fall
                i = base + (x - x0) * 3
                self.px[i]     = int(self.px[i]     * (1 - a) + col[0] * a)
                self.px[i + 1] = int(self.px[i + 1] * (1 - a) + col[1] * a)
                self.px[i + 2] = int(self.px[i + 2] * (1 - a) + col[2] * a)


def S(v):
    return v * SS


def leaf(cv, cx, cy, length, width, rot, col, vein=True):
    """A pointed leaf: two arcs meeting at tip and base, plus a vein."""
    ca, sa = math.cos(rot), math.sin(rot)
    pts = []
    for i in range(25):
        t = i / 24                       # base -> tip along local x
        x = (t - 0.5) * length
        y = -width * math.sin(math.pi * t)
        pts.append((S(cx + x * ca - y * sa), S(cy + x * sa + y * ca)))
    for i in range(24, -1, -1):
        t = i / 24
        x = (t - 0.5) * length
        y = width * math.sin(math.pi * t) * 0.82
        pts.append((S(cx + x * ca - y * sa), S(cy + x * sa + y * ca)))
    cv.polygon(pts, INK)
    inner = [(cx + (px / SS - cx) * 0.88, cy + (py / SS - cy) * 0.88)
             for px, py in pts]
    cv.polygon([(S(px), S(py)) for px, py in inner], col)
    if vein:
        bx = cx - length * 0.44 * ca; by = cy - length * 0.44 * sa
        tx = cx + length * 0.46 * ca; ty = cy + length * 0.46 * sa
        cv.thick_line(S(bx), S(by), S(tx), S(ty), S(4), LEAF_D)


def draw(cv):
    # ---------- conservatory wall ----------
    cv.vgradient(0, int(S(706)), WALL_T, WALL_B)
    cv.blend_ellipse(S(760), S(210), S(430), S(340), GLOW, 0.5)
    cv.blend_ellipse(S(210), S(150), S(320), S(260), GLOW, 0.35)

    # arched window, upper right, morning sky (sky rows narrow with the
    # arch curve so no sky spills into the corners).
    wx0, wy0, wx1, wy1 = 640, 70, 934, 470
    cv.rect(S(wx0 - 12), S(190), S(wx1 + 12), S(wy1 + 12), INK)
    cv.ellipse(S((wx0 + wx1) / 2), S(190), S((wx1 - wx0) / 2 + 12), S(132), INK)
    cv.clip = (int(S(wx0)), int(S(wy0)), int(S(wx1)), int(S(wy1)))
    # sky gradient, row by row, narrowing with the arch above y=190
    sky_t, sky_b = C('b7dfec'), C('fdf0c4')
    for yy in range(wy0, wy1 + 1):
        t = (yy - wy0) / (wy1 - wy0)
        col = tuple(round(sky_t[k] + (sky_b[k] - sky_t[k]) * t)
                    for k in range(3))
        if yy < 190:
            tt = (yy - 190) / 120
            half = (wx1 - wx0) / 2 * math.sqrt(max(0.0, 1 - tt * tt))
            cv.rect(S((wx0 + wx1) / 2 - half), S(yy),
                    S((wx0 + wx1) / 2 + half), S(yy), col)
        else:
            cv.rect(S(wx0), S(yy), S(wx1), S(yy), col)
    cv.circle(S(856), S(150), S(40), C('ffd968'))
    cv.ellipse(S(730), S(170), S(64), S(20), C('ffffff'))
    cv.ellipse(S(776), S(154), S(44), S(17), C('ffffff'))
    cv.ellipse(S(700), S(452), S(150), S(58), C('9dc184'))
    cv.ellipse(S(890), S(462), S(140), S(52), C('84ad6c'))
    cv.clip = None
    # arch rim over the sky edge
    arch_cx, arch_cy = (wx0 + wx1) / 2, 190
    arch_rx, arch_ry = (wx1 - wx0) / 2, 120
    cv.ring(S(arch_cx), S(arch_cy), S(arch_rx + 5), S(arch_ry + 5), S(13),
            INK, a0=math.pi, a1=2 * math.pi)
    cv.rect(S(780), S(82), S(794), S(wy1), INK)
    cv.rect(S(wx0), S(292), S(wx1), S(306), INK)
    cv.rect(S(wx0 - 24), S(wy1 + 8), S(wx1 + 24), S(wy1 + 30), C('8a5a3b'))
    # one surviving plant on the sill, leaning away in horror
    cv.polygon([(S(676), S(482)), (S(686), S(438)), (S(730), S(438)),
                (S(722), S(482))], POT)
    cv.rect(S(684), S(430), S(732), S(444), POT_D)
    leaf(cv, 676, 406, 78, 20, -2.2, LEAF)
    leaf(cv, 700, 392, 88, 22, -1.85, LEAF_L)
    leaf(cv, 728, 404, 74, 19, -1.35, LEAF)

    # framed botanical print, upper left (no lettering, just a leaf)
    cv.rect(S(92), S(96), S(322), S(356), INK)
    cv.rect(S(106), S(110), S(308), S(342), C('fdf6e3'))
    leaf(cv, 207, 222, 168, 52, -1.25, LEAF)
    leaf(cv, 160, 282, 96, 30, -0.65, LEAF_L)
    # hanging planter, far left
    cv.thick_line(S(88), 0, S(88), S(430), S(5), INK)
    cv.polygon([(S(40), S(430)), (S(136), S(430)), (S(118), S(486)),
                (S(58), S(486))], POT_D)
    leaf(cv, 58, 410, 76, 18, -2.5, LEAF)
    leaf(cv, 92, 398, 86, 20, -1.7, LEAF_L)
    leaf(cv, 124, 414, 70, 17, -0.9, LEAF)

    # skirting board
    cv.rect(0, int(S(684)), W - 1, int(S(708)), C('f3e7cf'))
    cv.rect(0, int(S(684)), W - 1, int(S(690)), C('d9c9a8'))

    # ---------- terracotta tile floor ----------
    cv.rect(0, int(S(708)), W - 1, H - 1, FLOOR)
    cv.rect(0, int(S(708)), W - 1, int(S(722)), FLOOR_L)
    for y in (792, 880, 966):
        cv.rect(0, int(S(y)), W - 1, int(S(y + 6)), FLOOR_D)
    for x in (128, 384, 640, 896):
        cv.rect(S(x), S(722), S(x + 6), S(792), FLOOR_D)
        cv.rect(S(x + 128), S(880), S(x + 134), S(966), FLOOR_D)
        cv.rect(S(x), S(966), S(x + 6), S(1024), FLOOR_D)
    # round woven rug under the whole crime scene
    cv.ellipse(S(512), S(908), S(466), S(108), RUG_D)
    cv.ellipse(S(512), S(900), S(466), S(108), RUG)
    cv.ring(S(512), S(900), S(412), S(82), S(7), C('cfe0c8'))
    cv.ring(S(512), S(900), S(346), S(60), S(5), C('cfe0c8'))

    # soft shadows
    cv.blend_ellipse(S(368), S(892), S(240), S(44), C('6e3f22'), 0.42)
    cv.blend_ellipse(S(768), S(876), S(220), S(40), C('6e3f22'), 0.40)

    # ---------- soil spill: a dramatic arc from the pot ----------
    # main fan of soil, sweeping left toward the cat in a crescent
    for (cx, cy, rx, ry) in [(726, 856, 186, 52), (800, 884, 150, 44),
                             (632, 884, 104, 36), (872, 836, 92, 34),
                             (556, 908, 66, 24), (742, 908, 132, 34),
                             (664, 830, 92, 30)]:
        cv.ellipse(S(cx), S(cy), S(rx), S(ry), SOIL)
    for (cx, cy, rx, ry) in [(716, 846, 128, 34), (812, 876, 92, 26),
                             (628, 878, 62, 20)]:
        cv.ellipse(S(cx), S(cy), S(rx), S(ry), SOIL_L)
    # clumps and crumbs, denser near the pot, thinning along the arc
    clumps = [(902, 884, 17), (862, 912, 13), (806, 830, 12), (756, 922, 14),
              (700, 820, 11), (648, 916, 12), (592, 856, 10), (544, 930, 9),
              (940, 842, 10), (676, 944, 8), (590, 948, 7), (496, 884, 7),
              (952, 902, 8), (620, 812, 8), (742, 796, 7)]
    for (cx, cy, r) in clumps:
        cv.ellipse(S(cx), S(cy), S(r), S(r * 0.62), SOIL_D)
        cv.ellipse(S(cx - r * 0.3), S(cy - r * 0.25), S(r * 0.45),
                   S(r * 0.3), SOIL_L)
    # soil speckles flicked up the wall behind the pot
    for (cx, cy, r) in [(906, 640, 7), (940, 596, 5), (868, 612, 5),
                        (962, 668, 6), (884, 560, 4)]:
        cv.circle(S(cx), S(cy), S(r), SOIL)

    # paw-print trail in soil: from the spill, straight to the cat
    def paw(cx, cy, scale, rot, col=SOIL_D):
        ca, sa = math.cos(rot), math.sin(rot)
        def place(dx, dy):
            return (S(cx + (dx * ca - dy * sa) * scale),
                    S(cy + (dx * sa + dy * ca) * scale))
        px_, py_ = place(0, 6)
        cv.ellipse(px_, py_, S(16 * scale), S(13 * scale), col, rot=rot)
        for dx, dy in [(-18, -8), (-6, -16), (6, -16), (18, -8)]:
            tx, ty = place(dx, dy)
            cv.ellipse(tx, ty, S(7 * scale), S(9 * scale), col, rot=rot)
    paw(600, 928, 1.05, -0.95)
    paw(520, 956, 1.15, -1.3)
    paw(442, 952, 1.1, -1.6)
    paw(376, 930, 1.05, -1.85)   # ends right in front of the cat's feet

    # ---------- overturned flowerpot, on its side, mouth left ----------
    # toppled plant first (behind pot): stems spilling from the mouth
    for (x2, y2) in [(560, 700), (540, 772), (586, 646), (616, 812)]:
        cv.polyline([(S(664), S(752)), (S((664 + x2) / 2 - 14),
                     S((752 + y2) / 2)), (S(x2), S(y2))], S(9), LEAF_D)
    leaf(cv, 548, 686, 128, 36, -2.75, LEAF)
    leaf(cv, 532, 778, 118, 33, 2.9, LEAF_L)
    leaf(cv, 582, 632, 116, 32, -2.15, LEAF_L)
    leaf(cv, 610, 824, 104, 29, 0.55, LEAF)
    leaf(cv, 640, 700, 92, 26, -2.95, LEAF_D)
    # one broken stem, snapped clean
    cv.polyline([(S(664), S(780)), (S(596), S(806))], S(9), LEAF_D)
    cv.circle(S(592), S(808), S(7), C('cfe3b8'))

    # pot body: tapered cylinder lying on its side, base right, rim left
    body = [(S(662), S(668)), (S(856), S(700)), (S(884), S(728)),
            (S(884), S(828)), (S(856), S(856)), (S(662), S(842))]
    cv.polygon([(x + (S(8) if x > S(770) else -S(8)),
                 y + (S(8) if y > S(760) else -S(8))) for x, y in body], INK)
    cv.polygon(body, POT)
    # shading bands + a pale painted stripe
    cv.polygon([(S(770), S(686)), (S(812), S(692)), (S(812), S(852)),
                (S(770), S(850))], C('e8c39a'))
    cv.polygon([(S(838), S(696)), (S(858), S(700)), (S(858), S(854)),
                (S(838), S(852))], POT_L)
    # crack zigzagging from the rim
    cv.polyline([(S(680), S(716)), (S(716), S(742)), (S(700), S(772)),
                 (S(738), S(800))], S(6), POT_D)
    # fat rim + dark soil packed inside the mouth
    cv.ellipse(S(662), S(755), S(42), S(96), INK, rot=0.06)
    cv.ellipse(S(662), S(755), S(35), S(88), POT_L, rot=0.06)
    cv.ellipse(S(658), S(758), S(27), S(76), SOIL, rot=0.06)
    cv.ellipse(S(650), S(716), S(12), S(26), SOIL_L, rot=0.06)
    cv.ellipse(S(666), S(806), S(10), S(20), SOIL_D, rot=0.06)
    # base ring at the right end + drainage hole
    cv.ellipse(S(884), S(778), S(20), S(58), INK)
    cv.ellipse(S(884), S(778), S(14), S(50), POT_D)
    cv.circle(S(886), S(778), S(9), SOIL_D)
    # a shard that broke off, flung aside
    cv.polygon([(S(922), S(878)), (S(972), S(862)), (S(958), S(902)),
                (S(916), S(906))], INK)
    cv.polygon([(S(924), S(880)), (S(964), S(868)), (S(954), S(896)),
                (S(920), S(900))], POT_L)
    # watering can, untouched witness, far right
    cv.ellipse(S(952), S(742), S(46), S(52), INK)
    cv.ellipse(S(952), S(740), S(39), S(45), C('5b8a72'))
    cv.thick_line(S(922), S(716), S(884), S(676), S(14), C('5b8a72'))
    cv.ellipse(S(878), S(670), S(16), S(11), C('48705c'), rot=-0.7)
    cv.ring(S(966), S(700), S(30), S(30), S(9), C('48705c'),
            a0=math.pi * 1.0, a1=math.pi * 2.0)

    # ---------- the cat: proud, chin up, one paw raised ----------
    cx = 356

    # tail sweeping around the left flank, white tip held high
    tail_pts = [(S(cx - 118), S(856)), (S(cx - 196), S(864)),
                (S(cx - 236), S(820)), (S(cx - 228), S(756)),
                (S(cx - 192), S(718))]
    cv.polyline(tail_pts, S(48), INK)
    cv.polyline(tail_pts, S(36), CAT)
    cv.circle(S(cx - 192), S(718), S(19), CREAM)

    # sitting body, chest out (pear shape, extra upright)
    cv.ellipse(S(cx), S(708), S(154), S(188), INK)
    cv.ellipse(S(cx), S(704), S(144), S(178), CAT)
    cv.ellipse(S(cx - 112), S(816), S(72), S(64), INK)
    cv.ellipse(S(cx - 112), S(812), S(63), S(56), CAT)
    cv.ellipse(S(cx + 112), S(816), S(72), S(64), INK)
    cv.ellipse(S(cx + 112), S(812), S(63), S(56), CAT)
    # white tuxedo bib, puffed with pride
    cv.ellipse(S(cx + 6), S(730), S(82), S(134), CREAM)
    cv.ellipse(S(cx + 6), S(636), S(52), S(58), CREAM)
    # soil smudge on the bib -- the smoking gun
    cv.ellipse(S(cx + 44), S(700), S(13), S(9), SOIL, rot=0.5)
    cv.circle(S(cx + 62), S(716), S(5), SOIL)

    # hind feet planted wide; one is filthy with soil
    for fx, dirty in [(cx - 122, False), (cx + 122, True)]:
        cv.ellipse(S(fx), S(884), S(56), S(29), INK)
        cv.ellipse(S(fx), S(880), S(48), S(23), CREAM)
        for dx in (-24, 0, 24):
            cv.thick_line(S(fx + dx), S(864), S(fx + dx), S(882), S(5),
                          C('d8cbb2'))
        if dirty:
            cv.ellipse(S(fx + 8), S(886), S(34), S(15), SOIL)
            cv.ellipse(S(fx - 18), S(874), S(16), S(9), SOIL_L)

    # left front leg planted straight down, paw primly on the floor
    cv.polyline([(S(cx - 78), S(640)), (S(cx - 84), S(800))], S(56), INK)
    cv.polyline([(S(cx - 78), S(640)), (S(cx - 84), S(800))], S(44), CAT)
    cv.ellipse(S(cx - 84), S(838), S(40), S(30), INK)
    cv.ellipse(S(cx - 84), S(834), S(32), S(23), CREAM)

    # right front leg raised high in surrender, pads to the viewer
    shoulder = (S(cx + 88), S(622))
    elbow    = (S(cx + 164), S(516))
    wrist    = (S(cx + 178), S(402))
    cv.polyline([shoulder, elbow, wrist], S(58), INK)
    cv.polyline([shoulder, elbow, wrist], S(46), CAT)
    # white sock on the raised leg
    cv.polyline([(S(cx + 172), S(452)), wrist], S(40), CREAM)
    px_, py_ = cx + 182, 362
    cv.ellipse(S(px_), S(py_), S(47), S(54), INK)
    cv.ellipse(S(px_), S(py_), S(39), S(46), CREAM)
    cv.ellipse(S(px_), S(py_ + 15), S(19), S(15), PINK)
    for dx, dy in [(-24, -16), (-8, -27), (9, -27), (25, -15)]:
        cv.ellipse(S(px_ + dx), S(py_ + dy), S(8), S(10), PINK)
    # soil grains stuck to the raised paw
    cv.circle(S(px_ - 16), S(py_ + 30), S(5), SOIL)
    cv.circle(S(px_ + 20), S(py_ + 34), S(4), SOIL)

    # ears, tall and unbothered
    cv.polygon([(S(cx - 112), S(402)), (S(cx - 138), S(262)),
                (S(cx - 34), S(338))], INK)
    cv.polygon([(S(cx - 106), S(392)), (S(cx - 124), S(284)),
                (S(cx - 46), S(344))], CAT)
    cv.polygon([(S(cx - 100), S(378)), (S(cx - 112), S(312)),
                (S(cx - 60), S(350))], PINK)
    cv.polygon([(S(cx + 112), S(402)), (S(cx + 140), S(266)),
                (S(cx + 34), S(338))], INK)
    cv.polygon([(S(cx + 106), S(392)), (S(cx + 126), S(288)),
                (S(cx + 46), S(344))], CAT)
    cv.polygon([(S(cx + 100), S(378)), (S(cx + 114), S(316)),
                (S(cx + 60), S(350))], PINK)

    # head, chin lifted: face tilted up, muzzle high
    cv.ellipse(S(cx), S(448), S(150), S(136), INK)
    cv.ellipse(S(cx), S(444), S(140), S(126), CAT)
    cv.ellipse(S(cx - 96), S(470), S(52), S(66), CAT_L)   # cheek light
    # white muzzle blaze
    cv.ellipse(S(cx + 4), S(508), S(72), S(52), CREAM)
    cv.ellipse(S(cx + 4), S(478), S(30), S(40), CREAM)
    cv.blend_ellipse(S(cx - 98), S(516), S(32), S(19), PINK_D, 0.5)
    cv.blend_ellipse(S(cx + 106), S(516), S(32), S(19), PINK_D, 0.5)

    # eyes pointedly looking AWAY, up and to the left, half-lidded smug
    for side in (-1, 1):
        ex = cx + side * 60
        cv.ellipse(S(ex), S(440), S(40), S(46), INK)
        cv.ellipse(S(ex), S(440), S(34), S(40), C('ffffff'))
        cv.ellipse(S(ex - 17), S(426), S(18), S(24), EYE_G)   # iris away
        cv.ellipse(S(ex - 19), S(424), S(9), S(15), INK)
        cv.circle(S(ex - 25), S(414), S(7), C('ffffff'))
        # proud half-lid, kept high so the sideways glance still reads
        cv.ellipse(S(ex), S(402), S(37), S(15), CAT)
        cv.ring(S(ex), S(440), S(36), S(42), S(6), INK,
                a0=math.pi * 1.12, a1=math.pi * 1.88)
        # brow arched high in innocence
        cv.ring(S(ex), S(398), S(32), S(18), S(8), CREAM,
                a0=math.pi * 1.1, a1=math.pi * 1.9)

    # nose up in the air + tiny smug closed smile
    cv.polygon([(S(cx - 10), S(492)), (S(cx + 18), S(492)),
                (S(cx + 4), S(508))], PINK_D)
    cv.ring(S(cx - 12), S(516), S(16), S(12), S(6), INK,
            a0=math.pi * 0.08, a1=math.pi * 0.85)
    cv.ring(S(cx + 22), S(516), S(16), S(12), S(6), INK,
            a0=math.pi * 0.15, a1=math.pi * 0.92)
    # whiskers, serenely fanned
    for side in (-1, 1):
        for (dy, lift) in [(-12, -22), (4, -2), (20, 18)]:
            cv.thick_line(S(cx + side * 62), S(508 + dy),
                          S(cx + side * 190), S(508 + dy + lift),
                          S(4), C('fff8ec'))

    # the evidence: a single leaf stuck on top of the head, like a hat
    leaf(cv, cx + 26, 300, 132, 40, -0.5, LEAF_L)
    cv.thick_line(S(cx - 18), S(330), S(cx - 34), S(356), S(6), LEAF_D)
    # tilted halo of innocence, floating above the leaf
    cv.ring(S(cx + 30), S(216), S(82), S(22), S(16), C('c9932b'), rot=0.14)
    cv.ring(S(cx + 30), S(212), S(82), S(22), S(10), GOLD, rot=0.14)
    cv.blend_ellipse(S(cx + 30), S(212), S(144), S(48), C('ffe9a8'), 0.26)
    for (sx, sy, r) in [(cx - 96, 182, 12), (cx + 152, 168, 10),
                        (cx + 132, 252, 8)]:
        cv.polygon([(S(sx), S(sy - r)), (S(sx + r * 0.28), S(sy - r * 0.28)),
                    (S(sx + r), S(sy)), (S(sx + r * 0.28), S(sy + r * 0.28)),
                    (S(sx), S(sy + r)), (S(sx - r * 0.28), S(sy + r * 0.28)),
                    (S(sx - r), S(sy)), (S(sx - r * 0.28), S(sy - r * 0.28))],
                   GOLD)


def downsample(cv):
    rows = []
    px = cv.px
    for y in range(OUT):
        row = bytearray(OUT * 3)
        for x in range(OUT):
            r = g = b = 0
            for dy in range(SS):
                base = ((y * SS + dy) * W + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    r += px[i]; g += px[i + 1]; b += px[i + 2]
            n = SS * SS
            o = x * 3
            row[o] = r // n; row[o + 1] = g // n; row[o + 2] = b // n
        rows.append(bytes(row))
    return rows


def write_png(path, rows):
    raw = b''.join(b'\x00' + row for row in rows)

    def chunk(tag, data):
        c = struct.pack('>I', len(data)) + tag + data
        return c + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)

    png = (b'\x89PNG\r\n\x1a\n'
           + chunk(b'IHDR', struct.pack('>IIBBBBB', OUT, OUT, 8, 2, 0, 0, 0))
           + chunk(b'IDAT', zlib.compress(raw, 9))
           + chunk(b'IEND', b''))
    with open(path, 'wb') as f:
        f.write(png)
    return len(png)


def main():
    out_dir = os.environ.get('MAKEFUN_OUTPUT_DIR') or '/output'
    try:
        os.makedirs(out_dir, exist_ok=True)
    except OSError:
        out_dir = os.getcwd()
    path = os.path.join(out_dir, 'entry.png')
    cv = Canvas()
    draw(cv)
    size = write_png(path, downsample(cv))
    print(f'wrote {path} ({OUT}x{OUT}, {size} bytes)')


if __name__ == '__main__':
    main()
