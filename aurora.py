#!/usr/bin/env python3
"""Aurora over a frozen lake, drawn in the terminal with 24-bit colour characters.

Same scene as ThreeJS/ThreeJSASCIIAurora/index.html: three aurora curtains with rays, travelling folds and a bright
lower edge, a starry sky with a shooting star every few seconds, a spruce treeline, and a frozen
lake that mirrors the sky between snow drifts and cracks. Aurora strength drifts on a 32 s loop
(quiet arcs, breakup surge, active curtains with pink crowns, fade).

Pure standard library. Keys: Space pause, R restart, Q quit.
  python3 aurora.py            run full-screen
  python3 aurora.py --at 9     print one frame at t = 9 s and exit
  python3 aurora.py --bench 60 render 60 frames off-screen and print the frame time
"""
import argparse
import math
import os
import select
import shutil
import signal
import sys
import time

try:
    import termios
    import tty
except ImportError:  # not a POSIX terminal
    termios = tty = None

HZ = 0.40                      # horizon height (scene y grows upward, 0..1)
LOOP = 32.0                    # activity loop, seconds
SHOOT_EVERY, SHOOT_LIFE = 5.5, 0.9
CELL_ASPECT = 2.0              # a terminal cell is about twice as tall as it is wide
TARGET_FPS = 30.0

# cell classes pick a glyph family; eight brightness levels per family (same table as the web version)
GLYPHS = [
    ' ...::;+', '..**++++', '.:i|!1lI', '-=i1IHMM', ' ..^^AAA',
    ' .,:||!I', '.,_-~~==', "'--=**##", '-_/\\/\\/\\', ' .vvvVVV',
]
SKY, STAR, RAY, EDGE, TREE, REFL, SNOW, SHOOT, CRACK, TREE_REFL = range(10)

HUD_TEXT = (200, 220, 235)
HUD_DIM = (120, 140, 160)


# ---------- noise (ported from the shader) ----------
def fract(x):
    return x - math.floor(x)


def hash2(x, y):
    x = fract(x * 123.34)
    y = fract(y * 456.21)
    d = x * (x + 45.32) + y * (y + 45.32)
    return fract((x + d) * (y + d))


def noise(x, y):
    ix, iy = math.floor(x), math.floor(y)
    fx, fy = x - ix, y - iy
    fx = fx * fx * (3.0 - 2.0 * fx)
    fy = fy * fy * (3.0 - 2.0 * fy)
    a, b = hash2(ix, iy), hash2(ix + 1.0, iy)
    c, d = hash2(ix, iy + 1.0), hash2(ix + 1.0, iy + 1.0)
    top = a + (b - a) * fx
    return top + ((c + (d - c) * fx) - top) * fy


def noise1(x):
    i = math.floor(x)
    f = x - i
    f = f * f * (3.0 - 2.0 * f)
    a = hash2(i, 0.5)
    return a + (hash2(i + 1.0, 0.5) - a) * f


def fbm(x, y):
    s, a = 0.0, 0.5
    for _ in range(4):
        s += a * noise(x, y)
        x *= 2.03
        y *= 2.03
        a *= 0.5
    return s


def soft(z):
    return z / math.sqrt(1.0 + z * z)


def ss(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


def bump(x, c, w):
    return math.exp(-(((x - c) / w) ** 2))


# ---------- timeline (same formulas as the web version) ----------
def activity(t):
    c = t % LOOP
    on = ss(1.5, 4.0, c) * (1.0 - ss(21.0, 28.0, c))
    act = 0.42 + 0.72 * on + (0.10 * math.sin(c * 1.3) + 0.07 * math.sin(c * 0.47 + 1.0)) * on
    surge = bump(c, 3.6, 0.8)
    return {
        'act': act,
        'crown': bump(c, 9.0, 1.4) + 0.9 * bump(c, 16.5, 1.6),
        'pink_edge': bump(c, 12.5, 1.6),
        'surge': surge,
        'surge_x': 0.15 + (c - 2.4) * 0.55,
        'pct': min(100, round(act * 100)),
        'kp': max(0, min(9, round(act * 7.0 - 1.2 + 1.5 * surge))),
    }


def rnd(n, k):
    return fract(math.sin(n * 91.345 + k * 47.853) * 43758.5453)


def shooting_star(t, A):
    n = math.floor(t / SHOOT_EVERY)
    tau = t - n * SHOOT_EVERY - 0.8
    if tau < 0 or tau > SHOOT_LIFE:
        return None
    direction = -1.0 if rnd(n, 1) < 0.5 else 1.0
    ang = 0.35 + 0.35 * rnd(n, 2)
    dx, dy = math.cos(ang) * direction, -math.sin(ang)
    x0, y0 = A * (0.2 + 0.6 * rnd(n, 3)), 0.80 + 0.15 * rnd(n, 4)
    speed = 0.55
    return (x0 + dx * speed * tau, y0 + dy * speed * tau, dx, dy, math.sin(math.pi * tau / SHOOT_LIFE))


# ---------- scene pieces ----------
def edge_y(k, x, t, A):
    e = 0.82 - 0.13 * k - 0.01 * k * k
    e += 0.065 * math.sin(x * 1.1 + t * 0.11 + k * 2.0) + 0.028 * math.sin(x * 2.9 - t * 0.17 + k * 4.1)
    e += 0.010 * math.sin(x * 7.3 + t * 0.30 + k) + 0.012 * (noise1(x * 6.0 + t * 0.05 + k * 7.0) - 0.5)
    span = A + 0.8
    for j in (0, 1):
        direction = 1.0 if (k + j) % 2 == 0 else -1.0
        c = (0.25 + 0.95 * j + 0.6 * k + direction * t * (0.02 + 0.012 * j)) % span - 0.4
        h = (0.022 + 0.026 * hash2(k, j + 3.0)) * (1.0 if hash2(j, k + 9.0) < 0.5 else -1.0) * (1.0 - 0.4 * j)
        w = 0.018 + 0.045 * (0.5 + 0.5 * math.sin(t * 0.13 + k + j * 2.0))
        z = (x - c) / w
        e += h * (soft(z) + 0.45 * z * math.exp(-0.5 * z * z))
    return e


def ridge(x):
    return HZ + 0.006 + 0.030 * fbm(x * 1.4, 3.0) * ss(0.1, 0.6, noise1(x * 0.9 + 4.0))


def trees(x):
    best, sp = 0.0, 0.009
    i0 = math.floor(x / sp)
    for i in range(-3, 4):
        idx = i0 + i
        cx = (idx + 0.5) * sp + (hash2(idx, 1.0) - 0.5) * sp * 0.8
        cl = ss(0.30, 0.50, 0.7 * noise1(cx * 3.1 + 2.0) + 0.3 * noise1(cx * 11.0))
        hh = (0.022 + 0.034 * hash2(idx, 2.0)) * cl
        best = max(best, hh * (1.0 - abs(x - cx) / (hh * 0.32 + 1e-4)))
    cl0 = ss(0.30, 0.50, 0.7 * noise1(x * 3.1 + 2.0) + 0.3 * noise1(x * 11.0))
    return max(best, 0.012 * cl0)


# colour ramp of a curtain by height above its lower edge, tabulated
HZ_LUT_N, HZ_LUT_MAX = 640, 0.8


def _mix(a, b, f):
    return (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f)


def _build_luts():
    ramp, crown_mask, crown_add = [], [], []
    for i in range(HZ_LUT_N + 1):
        hz = i / HZ_LUT_N * HZ_LUT_MAX
        col = _mix((0.08, 1.0, 0.72), (0.04, 0.72, 0.62), ss(0.02, 0.16, hz))
        col = _mix(col, (0.32, 0.20, 0.78), 0.75 * ss(0.12, 0.36, hz))
        ramp.append(col)
        crown_mask.append(ss(0.05, 0.20, hz))
        crown_add.append(math.exp(-abs(hz - 0.12) / 0.07))
    return ramp, crown_mask, crown_add


RAMP, CROWN_MASK, CROWN_ADD = _build_luts()
BLUE = (0.25, 0.42, 1.0)
PINK = (1.0, 0.22, 0.55)
PINK_ADD = (1.0, 0.25, 0.62)


class Scene:
    """Static fields for one grid size, plus the per-frame render."""

    def __init__(self, cols, rows):
        self.C, self.R = cols, rows
        self.A = A = cols / (rows * CELL_ASPECT)
        self.px, self.pw = 1.0 / rows, A / cols
        self.xs = [(c + 0.5) / cols * A for c in range(cols)]
        # row 0 is the top of the screen
        self.ys = [1.0 - (r + 0.5) / rows for r in range(rows)]
        self.sky_rows = [r for r in range(rows) if self.ys[r] >= HZ]
        self.ice_rows = [r for r in range(rows) if self.ys[r] < HZ]
        self.land = [max(ridge(x), HZ + trees(x)) for x in self.xs]
        self.tree_top = [HZ + trees(x) for x in self.xs]

        # sky gradient (static), stars
        self.sky_base = {}
        for r in self.sky_rows:
            y = self.ys[r]
            h = min(1.0, max(0.0, (y - HZ) / (1.0 - HZ))) ** 0.6
            top, low = (0.012, 0.03, 0.10), (0.07, 0.15, 0.33)
            g = [low[i] + (top[i] - low[i]) * h for i in range(3)]
            self.sky_base[r] = [tuple(ch * (0.88 + 0.24 * fbm(x * 3.0, y * 4.0)) for ch in g) for x in self.xs]
        self.stars = {}
        G = 0.045
        for sy in range(int(HZ / G) - 1, int(1.0 / G) + 2):
            for sx in range(-1, int(A / G) + 2):
                if hash2(sx, sy) < 0.74:
                    continue
                spx = (sx + 0.15 + 0.7 * hash2(sx + 1.3, sy + 1.3)) * G
                spy = (sy + 0.15 + 0.7 * hash2(sx + 7.1, sy + 7.1)) * G
                c, r = math.floor(spx / self.pw), math.floor((1.0 - spy) / self.px)
                if 0 <= c < cols and 0 <= r < rows and self.ys[r] >= self.land[c]:
                    self.stars[(r, c)] = hash2(sx + 3.7, sy + 3.7)

        # frozen lake: mirror rows, snow, cracks, all static
        self.ice = {}
        for r in self.ice_rows:
            y = self.ys[r]
            depth = HZ - y
            Z = 0.35 / (depth + 0.012)
            row = []
            for c, x in enumerate(self.xs):
                X = (x - 0.5 * A) * Z
                my = 2.0 * HZ - y + 0.010 * (noise(x * 140.0, y * 25.0) - 0.5)
                rm = min(self.sky_rows[-1], max(0, math.floor((1.0 - my) / self.px)))
                gain = (0.34 + 0.26 * ss(0.25, 0.0, depth)) * (0.70 + 0.55 * noise1(x * 160.0))
                wx, wy = X * 1.6 + 3.0, Z * 2.0
                wx, wy = wx + 0.8 * (noise(wx * 1.7 + 7.0, wy * 1.7 + 7.0) - 0.5), wy + 0.4 * (noise(wx * 2.3 + 1.0, wy * 2.3 + 1.0) - 0.5)
                sn = fbm(wx, wy) + 0.22 * fbm(X * 5.0, Z * 8.0) - 0.15 * ss(0.08, 0.0, depth)
                snow = ss(0.64, 0.68, sn)
                tex = 0.80 + 0.35 * fbm(X * 8.0, Z * 14.0)
                crack = snow < 0.2 and abs(noise(X * 1.8 + 9.0, Z * 2.6) - 0.5) < 0.010 and depth > 0.07
                row.append((rm, gain, snow, tex, crack))
            self.ice[r] = row

    def render(self, t):
        """Returns (colours, classes, visible_star_count): colours[r][c] = (r, g, b) floats 0..1."""
        C, A, px = self.C, self.A, self.px
        xs, ys = self.xs, self.ys
        a = activity(t)
        act0, crown, pink_edge, surge, surge_x = a['act'], a['crown'], a['pink_edge'], a['surge'], a['surge_x']
        exp, sqrt = math.exp, math.sqrt
        line_w = 0.55 * px
        lut_scale = HZ_LUT_N / HZ_LUT_MAX

        # per curtain, per column: everything that depends on x and t only
        curtains = []
        for k in (0, 1, 2):
            act = act0 * (0.72, 1.0, 0.8)[k]
            dsign = -1.0 if k == 1 else 1.0
            cols = []
            for x in xs:
                e = edge_y(k, x, t, A)
                s = abs(edge_y(k, x + 0.003, t, A) - edge_y(k, x - 0.003, t, A)) / 0.006
                r1 = noise1(x * 75.0 + dsign * t * 0.9 + k * 31.0)
                r2 = noise1(x * 22.0 - dsign * t * 0.35 + k * 17.0)
                r3 = noise1(x * 6.5 + t * 0.12 + k * 5.0)
                rays = (0.05 + 0.95 * r1 ** 4 * (0.3 + 0.7 * r2) + 0.35 * r2 ** 5) * (0.35 + 0.9 * r3)
                ray_h = 0.04 + 0.20 * r2 * r3 + 0.06 * act0
                wall = ss(1.2, 7.0, s)
                sheet = 0.22 + 0.45 * r2 * (0.5 + r3)
                gain = (1.0 + 1.6 * wall) * act ** 1.5 * 1.3
                bp = 0.75 * ss(0.58, 0.82, noise1(x * 2.2 - t * 0.07 + k * 9.0))
                cpn = crown * ss(0.58, 0.88, noise1(x * 2.4 + k * 3.3 + 11.0))
                pinky = pink_edge * ss(0.35, 0.7, noise1(x * 2.5 + k * 6.0 + t * 0.1))
                lc = _mix((0.30, 0.95, 0.92), (1.0, 0.40, 0.90), pinky)
                line_amp = (0.22 + 0.55 * act) * (0.55 + 0.7 * r2) * (1.0 + 0.6 * wall)
                sg = surge * exp(-((x - surge_x) / 0.05) ** 2) * (1.6 if k == 1 else 0.2) * (0.5 + rays) if surge > 0.01 else 0.0
                cols.append((e, 1.0 / sqrt(1.0 + s * s), rays, ray_h, sheet, gain, bp, cpn, lc, line_amp, act, sg))
            curtains.append(cols)

        shoot = shooting_star(t, A)
        colours = [None] * self.R
        classes = [None] * self.R
        stars_vis = 0
        sky_base, stars, land, tree_top = self.sky_base, self.stars, self.land, self.tree_top

        for r in self.sky_rows:
            y = ys[r]
            base = sky_base[r]
            crow, krow = [None] * C, [SKY] * C
            for c in range(C):
                if y < land[c]:
                    if y < tree_top[c]:
                        crow[c] = (0.010, 0.018, 0.035)
                    else:
                        crow[c] = (0.035, 0.055, 0.10)
                    krow[c] = TREE
                    continue
                ar = ag = ab = 0.0
                edge = 0.0
                for cur in curtains:
                    e, inv_n, rays, ray_h, sheet, gain, bp, cpn, lc, line_amp, act, sg = cur[c]
                    d = y - e
                    if d < -0.06:
                        continue
                    if d > 0.0:
                        body = (rays * exp(-d / ray_h) + sheet * exp(-d / 0.045)) * gain
                        li = int(d * lut_scale)
                        if li > HZ_LUT_N:
                            li = HZ_LUT_N
                    else:
                        body = 0.25 * exp(d / 0.010) * gain
                        li = 0
                    if body > 0.002:
                        cr, cg, cb = RAMP[li]
                        if bp > 0.0:
                            cr += (BLUE[0] - cr) * bp
                            cg += (BLUE[1] - cg) * bp
                            cb += (BLUE[2] - cb) * bp
                        if cpn > 0.001:
                            cp = cpn * CROWN_MASK[li]
                            if cp > 1.0:
                                cp = 1.0
                            cr += (PINK[0] - cr) * cp
                            cg += (PINK[1] - cg) * cp
                            cb += (PINK[2] - cb) * cp
                            add = cp * (rays + 0.15) * CROWN_ADD[li] * 1.6 * act
                            ar += PINK_ADD[0] * add
                            ag += PINK_ADD[1] * add
                            ab += PINK_ADD[2] * add
                        ar += cr * body
                        ag += cg * body
                        ab += cb * body
                    dn = d * inv_n
                    q = dn / line_w
                    line = exp(-q * q) if -3.0 < q < 3.0 else 0.0
                    adn = -dn if dn < 0.0 else dn
                    lv = line * line_amp + (exp(-adn / 0.012) * 0.10 * act if adn < 0.08 else 0.0)
                    ar += lc[0] * lv
                    ag += lc[1] * lv
                    ab += lc[2] * lv
                    if line * line_amp > edge:
                        edge = line * line_amp
                    if sg > 0.0:
                        v = sg * (exp(-d / 0.07) if d > 0.0 else exp(d / 0.008))
                        ar += 0.55 * v
                        ag += v
                        ab += 0.95 * v
                b0 = base[c]
                cr, cg, cb = b0[0] + ar, b0[1] + ag, b0[2] + ab
                cls = SKY
                lum = ar if ar > ag else ag
                if ab > lum:
                    lum = ab
                hb = stars.get((r, c))
                if hb is not None:
                    sb = (0.35 + 0.65 * hb * hb) * (0.7 + 0.3 * math.sin(t * (1.3 + 3.0 * hb) + 40.0 * hb))
                    if sb > lum * 0.9:
                        cr, cg, cb = max(cr, 0.85 * sb), max(cg, 0.92 * sb), max(cb, sb)
                        cls = STAR
                        stars_vis += 1
                if shoot is not None:
                    qx, qy = xs[c] - shoot[0], y - shoot[1]
                    along = -(qx * shoot[2] + qy * shoot[3])
                    across = abs(qx * shoot[3] - qy * shoot[2])
                    if -px < along < 0.16 and across < 0.45 * max(px, self.pw):
                        b = shoot[4] * (1.0 - along / 0.16)
                        cr, cg, cb = max(cr, 0.9 * b), max(cg, 0.95 * b), max(cb, b)
                        cls = SHOOT
                if cls == SKY:
                    if edge > 0.35:
                        cls = EDGE
                    elif lum > 0.12:
                        cls = RAY
                crow[c] = (cr if cr < 1.0 else 1.0, cg if cg < 1.0 else 1.0, cb if cb < 1.0 else 1.0)
                krow[c] = cls
            colours[r], classes[r] = crow, krow

        # frozen lake: reuse the sky rows already computed for the mirror image
        amb = (0.10 * act0 * 0.12 + 0.25 * crown * 0.05, 0.75 * act0 * 0.12 + 0.10 * crown * 0.05, 0.65 * act0 * 0.12 + 0.45 * crown * 0.05)
        for r in self.ice_rows:
            crow, krow = [None] * C, [REFL] * C
            ice_row = self.ice[r]
            for c in range(C):
                rm, gain, snow, tex, crack = ice_row[c]
                sc = colours[rm][c]
                rr, rg, rb = sc[0] * gain, sc[1] * gain, sc[2] * gain
                ir, ig, ib = 0.012 + rr, 0.028 + rg, 0.065 + rb
                cls = TREE_REFL if classes[rm][c] == TREE else REFL
                if snow > 0.0:
                    sr = 0.33 * tex + amb[0] + rr * 0.10
                    sg_ = 0.45 * tex + amb[1] + rg * 0.10
                    sb_ = 0.68 * tex + amb[2] + rb * 0.10
                    ir += (sr - ir) * snow
                    ig += (sg_ - ig) * snow
                    ib += (sb_ - ib) * snow
                    if snow > 0.5:
                        cls = SNOW
                if crack:
                    ir, ig, ib = ir * 0.5 + 0.144, ig * 0.5 + 0.208, ib * 0.5 + 0.272
                    cls = CRACK
                crow[c] = (ir if ir < 1.0 else 1.0, ig if ig < 1.0 else 1.0, ib if ib < 1.0 else 1.0)
                krow[c] = cls
            colours[r], classes[r] = crow, krow
        return colours, classes, stars_vis


# ---------- terminal output ----------
def to_ansi(colours, classes, hud_lines, hud_right):
    """One frame as a string of 24-bit ANSI. Each cell: a glyph by class and brightness in the
    cell colour, over a dim background of the same colour (the soft glow under the characters)."""
    rows, cols = len(colours), len(colours[0])
    overlay = {}
    for i, text in enumerate(hud_lines):
        r = rows - len(hud_lines) + i
        for j, ch in enumerate(text[: cols - 2]):
            overlay[(r, 1 + j)] = ch
    for j, ch in enumerate(hud_right[: cols - 2]):
        overlay[(0, cols - 1 - len(hud_right) + j)] = ch
    out = []
    glyphs = GLYPHS
    for r in range(rows):
        crow, krow = colours[r], classes[r]
        parts = ['\x1b[%d;1H' % (r + 1)]
        last_fg = last_bg = None
        for c in range(cols):
            cr, cg, cb = crow[c]
            # dim underlay from this cell and its horizontal neighbours
            lr, lg, lb = crow[c - 1] if c > 0 else crow[c]
            rr, rg, rb = crow[c + 1] if c + 1 < cols else crow[c]
            br = int((0.30 * cr + 0.08 * (lr + rr)) * 255) // 6 * 6
            bg = int((0.30 * cg + 0.08 * (lg + rg)) * 255) // 6 * 6
            bb = int((0.30 * cb + 0.08 * (lb + rb)) * 255) // 6 * 6 + 6
            ch = overlay.get((r, c))
            if ch is not None:
                fr, fg, fb = HUD_TEXT if ch != ' ' else HUD_DIM
            else:
                v = cr if cr > cg else cg
                if cb > v:
                    v = cb
                lvl = int((v ** 0.75) * 8.0)
                ch = glyphs[krow[c]][lvl if lvl < 8 else 7]
                fr = min(255, int((cr * 1.35 + 0.05) * 255)) // 4 * 4
                fg = min(255, int((cg * 1.35 + 0.05) * 255)) // 4 * 4
                fb = min(255, int((cb * 1.35 + 0.05) * 255)) // 4 * 4
            fkey, bkey = (fr, fg, fb), (br, bg, bb)
            if fkey != last_fg:
                parts.append('\x1b[38;2;%d;%d;%dm' % fkey)
                last_fg = fkey
            if bkey != last_bg:
                parts.append('\x1b[48;2;%d;%d;%dm' % bkey)
                last_bg = bkey
            parts.append(ch)
        out.append(''.join(parts))
    return ''.join(out) + '\x1b[0m'


def hud(t, stars, paused):
    a = activity(t)
    line2 = 'aurora %3d%%   kp %d   stars %d' % (a['pct'], a['kp'], stars)
    return ['aurora . frozen lake' + ('   paused' if paused else ''), line2], 't %05.2fs' % t, line2


def term_size(default=(120, 40)):
    size = shutil.get_terminal_size(default)
    return max(20, size.columns), max(10, size.lines)


def snapshot(t, cols, rows):
    scene = Scene(cols, rows)
    colours, classes, stars = scene.render(t)
    lines, right, line2 = hud(t, stars, False)
    frame = to_ansi(colours, classes, lines, right)
    # snapshot: plain rows, no cursor positioning, so it can be piped or saved
    frame = frame.replace('\x1b[1;1H', '', 1)
    for r in range(2, rows + 1):
        frame = frame.replace('\x1b[%d;1H' % r, '\x1b[0m\n', 1)
    sys.stdout.write(frame + '\x1b[0m\n')
    sys.stdout.flush()
    print(line2, file=sys.stderr)


def bench(frames, cols, rows):
    scene = Scene(cols, rows)
    t0 = time.perf_counter()
    for i in range(frames):
        colours, classes, stars = scene.render(i / TARGET_FPS)
        lines, right, _ = hud(i / TARGET_FPS, stars, False)
        to_ansi(colours, classes, lines, right)
    dt = (time.perf_counter() - t0) / frames
    print('%dx%d: %.1f ms/frame (%.1f fps) over %d frames' % (cols, rows, dt * 1000, 1.0 / dt, frames))


def run():
    if not sys.stdin.isatty() or termios is None:
        sys.exit('aurora.py needs an interactive terminal (use --at T for a snapshot)')
    fd = sys.stdin.fileno()
    saved = termios.tcgetattr(fd)
    resized = [True]
    signal.signal(signal.SIGWINCH, lambda *_: resized.__setitem__(0, True))
    for sig in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, lambda n, _: sys.exit(128 + n))
    out = sys.stdout
    t, paused, scene = 0.0, False, None
    fps, fps_n, fps_t0 = 0.0, 0, time.perf_counter()
    try:
        tty.setcbreak(fd)
        out.write('\x1b[?1049h\x1b[?25l\x1b[2J')
        last = time.perf_counter()
        while True:
            if resized[0]:
                resized[0] = False
                cols, rows = term_size()
                scene = Scene(cols, rows)
                out.write('\x1b[2J')
            now = time.perf_counter()
            if not paused:
                t += min(0.1, now - last)
            last = now
            colours, classes, stars = scene.render(t)
            lines, right, _ = hud(t, stars, paused)
            right = '%s   %d fps' % (right, round(fps))
            out.write(to_ansi(colours, classes, lines, right))
            out.flush()
            fps_n += 1
            if now - fps_t0 >= 1.0:
                fps, fps_n, fps_t0 = fps_n / (now - fps_t0), 0, now
            wait = max(0.0, 1.0 / TARGET_FPS - (time.perf_counter() - now))
            ready, _, _ = select.select([fd], [], [], wait)
            if ready:
                key = os.read(fd, 32).decode(errors='ignore').lower()
                if 'q' in key:
                    break
                if ' ' in key:
                    paused = not paused
                if 'r' in key:
                    t = 0.0
    except KeyboardInterrupt:
        pass
    finally:
        out.write('\x1b[0m\x1b[?25h\x1b[?1049l')
        out.flush()
        termios.tcsetattr(fd, termios.TCSADRAIN, saved)


def main():
    p = argparse.ArgumentParser(description='Aurora over a frozen lake, in the terminal.')
    p.add_argument('--at', type=float, metavar='T', help='print one frame at time T seconds and exit')
    p.add_argument('--size', metavar='COLSxROWS', help='grid size for --at / --bench (default: terminal size)')
    p.add_argument('--bench', type=int, metavar='N', help='render N frames off-screen and print the frame time')
    args = p.parse_args()
    if args.size:
        try:
            cols, rows = (int(v) for v in args.size.lower().split('x'))
        except ValueError:
            p.error('--size must look like 120x40')
    else:
        cols, rows = term_size()
    if args.bench:
        bench(args.bench, cols, rows)
    elif args.at is not None:
        snapshot(args.at, cols, rows)
    else:
        run()


if __name__ == '__main__':
    main()
