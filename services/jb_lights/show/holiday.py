"""Holiday scenes (the owner, Dec 20: a Christmas / winter holiday set),
played by the Holiday Lights module's shows. Each is drawn on every part
from the same picture (inches in the shared cabinet coordinates, as in
bold.py), so it reads as one thing across the machine:

  bulbs      old-fashioned C9 Christmas bulbs on a string, each its own
             palette colour. Calm: all on, twinkling. Main: the classic
             chase, every third bulb off and running with the beat. Peak:
             all on full, the colours stepping down the string. On the
             footlights and the level bar a bulb is a block of pixels with
             a dark gap between.
  snow       snow falling down the upper panel, faster with the music and
             brighter on the beat, over a deep winter-blue night; the
             footlights a snow drift, brighter at the front, with glints;
             the level bar snow piled up as the spectrum, flakes falling on
             it.
  candycane  candy-cane stripes, slanted, rolling across the whole machine
             (one pole: the stripes line up across the parts) in time with
             the music, faster in the big parts.
  hearth     (the footlights and the level bar) a fireplace: embers
             glowing along the floor, slow and warm, and low flames on the
             level bar with sparks flying up. Its own fire colours (deep
             red to amber), whatever the palette, so it sits under the tree.
  tree       (the upper panel) a Christmas tree in the middle of a winter
             night: green, hung with twinkling ornaments, the star on top in
             the marquee bulbs flaring on the big moments and crashes; a
             gold garland spiralling up it in the big parts; light snow
             falling around it.

Palettes, by position: bulbs and candycane use the colours in turn; snow
the first colour for the flakes and the last for the night; tree the
first for the tree, the middle ones for the ornaments, the last for the
star. Colours are used as given (white stays white: snow and candy canes
are white; no vivid() here), so the show's palettes decide.
"""

import math
import random

from services.jb_lights.show.bold import (BLACK, LUT_N, UPPER_H, UPPER_W, fire_colour, lut, scale, steps_per_s,
                                         tier, tongue)

TAU = 2 * math.pi
BULB_COLS = 3                # a bulb on a grid: 2 columns lit, 1 dark
STRIPE_IN = 2.4              # a candy-cane stripe's width, inches (wide: the upper panel's lights are sparse)
SLANT = 0.6                  # the stripes' slant (inches across per inch down)
FLAKE_R = 1.3                # a snowflake's glow radius, inches (the upper panel's lights are ~1 in apart)
TREE_X, TREE_TOP, TREE_HALF = UPPER_W / 2, 1.0, 6.5   # the tree: centre, apex, half its base, inches
STAR_HALF = 2.3              # the star: marquee bulbs this far either side of the centre
HEARTH = ((150, 8, 0), (255, 40, 0), (255, 110, 0), (255, 170, 20))   # the fireplace's own colours


def _pal(cues) -> tuple:
    return tuple(cues.palette) or ((255.0, 255.0, 255.0),)


def twinkle(i: int, t: float, rate: float = 1.0) -> float:
    """0..1, each bulb at its own pace and phase (a string's shimmer)."""
    return 0.5 + 0.5 * math.sin(t * rate * (1.1 + (i * 0.618034) % 1.0 * 1.6) + i * 2.39996)


def bulb_level(cues, b: int, t: float) -> tuple[float, int]:
    """How lit bulb b is, and how far the colours have stepped down the string."""
    tr = tier(cues)
    step = int(cues.move)
    drive = cues.pulse["drive"]
    if tr == "calm":
        return 0.6 + 0.4 * twinkle(b, t, 0.9), 0
    if tr == "peak":
        return 0.85 + 0.15 * drive, step
    return (1.0 if (b + step) % 3 else 0.14) * (0.8 + 0.2 * drive), 0


def stripe(x: float, y: float, phase: float, pal) -> tuple:
    """The candy-cane colour at (x, y) inches: slanted stripes, rolling by phase."""
    v = (x + y * SLANT) / STRIPE_IN - phase
    return pal[math.floor(v) % len(pal)]


def cane_phase(cues) -> float:
    """Stripes rolled: half a stripe a step, a quarter when calm, a whole one in the big parts."""
    return cues.move * {"calm": 0.25, "peak": 1.0}.get(tier(cues), 0.5)


def snow_speed(cues) -> float:
    """Inches a second the flakes fall."""
    return (1.2 + 1.2 * min(2.0, steps_per_s(cues) / 2)) * {"calm": 0.6, "peak": 1.4}.get(tier(cues), 1.0)


class Flakes:
    """Snowflakes falling through a box (inches), each at its own speed and sway."""

    def __init__(self, n, x0, x1, y0, y1, seed):
        self.rnd = random.Random(seed)
        self.x0, self.x1, self.y0, self.y1 = x0, x1, y0, y1
        self.flakes = [[self.rnd.uniform(x0, x1), self.rnd.uniform(y0, y1), self.rnd.uniform(0.7, 1.3),
                        self.rnd.uniform(0, TAU)] for _ in range(n)]

    def step(self, dt, speed):
        span = self.y1 - self.y0
        for f in self.flakes:
            f[1] += dt * speed * f[2]
            if f[1] > self.y1 + FLAKE_R:
                f[1] -= span + 2 * FLAKE_R
                f[0] = self.rnd.uniform(self.x0, self.x1)

    def where(self, t):
        """(x, y) of each flake now, swaying side to side as it falls."""
        return [(x + 0.5 * math.sin(0.9 * t * s + ph), y) for x, y, s, ph in self.flakes]


def flake_light(x, y, spots, r=FLAKE_R) -> float:
    best = 0.0
    for fx, fy in spots:
        dx, dy = x - fx, y - fy
        d2 = dx * dx + dy * dy
        if d2 < r * r:
            best = max(best, 1 - math.sqrt(d2) / r)
    return best


class UpperHoliday:
    """The upper panel's holiday looks. xy: its pixels in inches, in chain order
    (the chain is the string the bulbs are on)."""

    def __init__(self, xy):
        self.xy = xy
        self.snow = Flakes(26, -0.5, UPPER_W + 0.5, -1.0, UPPER_H + 1.0, seed=21)
        self.night_snow = Flakes(9, -0.5, UPPER_W + 0.5, -1.0, UPPER_H + 1.0, seed=22)
        rnd = random.Random(7)
        self.tree = []                             # per pixel: (kind, which)
        for i, (x, y) in enumerate(xy):
            dx = abs(x - TREE_X)
            if y < 0.8 and dx <= STAR_HALF:
                self.tree.append(("star", 0))
            elif y >= TREE_TOP and dx <= (y - TREE_TOP) / (UPPER_H - TREE_TOP) * TREE_HALF:
                if y > UPPER_H - 0.9 and dx < 1.3:
                    self.tree.append(("trunk", 0))
                elif rnd.random() < 0.34:
                    self.tree.append(("ornament", rnd.randrange(1000)))
                else:
                    self.tree.append(("tree", i))
            else:
                self.tree.append(("sky", i))

    def bulbs(self, cues, snap, t, dt):
        pal = _pal(cues)
        n = len(pal)
        out = []
        for b in range(len(self.xy)):
            v, shift = bulb_level(cues, b, t)
            out.append(scale(pal[(b + shift) % n], v))
        return out

    def snowfall(self, cues, snap, t, dt):
        pal = _pal(cues)
        flake, night = pal[0], scale(pal[-1], 0.35)
        self.snow.step(dt, snow_speed(cues))
        spots = self.snow.where(t)
        hit = 0.7 + 0.3 * cues.pulse["drive"]
        out = []
        for x, y in self.xy:
            v = flake_light(x, y, spots)
            out.append(scale(flake, 0.35 + 0.65 * v * hit) if v > 0.12 else night)
        return out

    def candycane(self, cues, snap, t, dt):
        pal = _pal(cues)
        phase = cane_phase(cues)
        v = 0.85 + 0.15 * cues.pulse["drive"]
        return [scale(stripe(x, y, phase, pal), v) for x, y in self.xy]

    def tree_look(self, cues, snap, t, dt):
        pal = _pal(cues)
        n = len(pal)
        green, star = pal[0], pal[-1]
        ornaments = pal[1:-1] or pal
        tr = tier(cues)
        drive = cues.pulse["drive"]
        flare = max(drive if tr == "peak" else 0.0, cues.pulse["crash"], cues.lift)
        self.night_snow.step(dt, snow_speed(cues) * 0.6)
        spots = self.night_snow.where(t)
        step = int(cues.move)
        out = []
        for (kind, k), (x, y) in zip(self.tree, self.xy):
            if kind == "star":
                out.append(scale(star, 0.75 + 0.25 * flare + 0.1 * twinkle(k, t, 3.0)))
            elif kind == "trunk":
                out.append(scale(star, 0.25))
            elif kind == "ornament":
                c = ornaments[k % len(ornaments)]
                v = 0.45 + 0.45 * twinkle(k, t, 0.8)
                if tr != "calm" and (k + step) % 7 == 0:
                    v = 0.75 + 0.25 * drive            # a few pop on each step
                out.append(scale(c, v))
            elif kind == "tree":
                u = (y - TREE_TOP) / (UPPER_H - TREE_TOP)    # 0 the top .. 1 the base
                garland = tr == "peak" and ((1 - u) * 2.2 + (x - TREE_X) / TREE_HALF * 0.35 - cues.move * 0.25) % 1 < 0.16
                out.append(scale(star, 0.9) if garland else scale(green, 0.42 + 0.08 * twinkle(k, t, 0.5)))
            else:
                v = flake_light(x, y, spots, 0.7)
                out.append(scale(pal[0] if n == 1 else (235.0, 242.0, 255.0), v * 0.45) if v > 0.15 else BLACK)
        return out


class GridHoliday:
    """The footlights' and the level bar's holiday looks.

    cells: (index into the part's frame, column, row, x inches, y inches),
    rows counted from the back/top (0) to the front/bottom (rows - 1)."""

    def __init__(self, cells, cols, rows, seed):
        self.cells, self.cols, self.rows = cells, cols, rows
        self.size = len(cells)
        self.rnd = random.Random(seed)
        self.glint = [self.rnd.uniform(0, TAU) for _ in cells]
        self.fall = Flakes(max(4, cols // 4), -0.5, cols - 0.5, -2.0, rows, seed)   # in (column, row) units

    def blank(self):
        return [BLACK] * self.size

    def bulbs(self, cues, snap, t, dt):
        pal = _pal(cues)
        n = len(pal)
        out = self.blank()
        for i, col, row, x, y in self.cells:
            if col % BULB_COLS == BULB_COLS - 1:
                continue                                   # the gap between bulbs
            b = col // BULB_COLS
            v, shift = bulb_level(cues, b, t)
            out[i] = scale(pal[(b + shift) % n], v)
        return out

    def drift(self, cues, snap, t, dt):
        """The footlights: a snow drift, the front brightest, glinting."""
        pal = _pal(cues)
        snow, night = pal[0], pal[-1]
        hit = 0.75 + 0.25 * cues.pulse["drive"]
        out = self.blank()
        for (i, col, row, x, y), g in zip(self.cells, self.glint):
            front = row / max(1, self.rows - 1)
            height = 0.55 + 0.25 * math.sin(x * 0.45 + 0.3 * t) + 0.15 * math.sin(x * 1.3 - 0.2 * t)
            if front + 0.15 < 1 - height:
                out[i] = scale(night, 0.15)                 # above the drift: the night
                continue
            v = (0.45 + 0.4 * front) * hit
            if math.sin(t * 2.3 + g * 7) > 0.97:
                v = 1.0                                     # a glint
            out[i] = scale(snow, v)
        return out

    def piles(self, cues, snap, t, dt):
        """The level bar: snow piled up as the spectrum, flakes falling on it."""
        pal = _pal(cues)
        snow, night = pal[0], pal[-1]
        bands = snap.resample(self.cols) if snap is not None else [0.4] * self.cols
        self.fall.step(dt, snow_speed(cues) * 0.8)
        spots = self.fall.where(t)
        out = self.blank()
        for i, col, row, x, y in self.cells:
            u = (self.rows - 1 - row + 0.5) / self.rows       # 0 the bottom .. 1 the top
            h = 0.15 + 0.85 * min(1.0, bands[col] * (0.5 + 0.6 * cues.level))
            if u < h:
                out[i] = scale(snow, 0.55 + 0.45 * (1 - u / h))
            else:
                v = flake_light(col, row, spots, 0.9)
                out[i] = scale(snow, 0.8 * v) if v > 0.15 else scale(night, 0.12)
        return out

    def embers(self, cues, snap, t, dt):
        """The footlights: a fireplace's embers, glowing and shifting slowly."""
        ramp = lut(HEARTH)
        lift = 0.85 + 0.15 * cues.level
        out = self.blank()
        for (i, col, row, x, y), g in zip(self.cells, self.glint):
            front = row / max(1, self.rows - 1)
            heat = (0.25 + 0.45 * tongue(x * 0.9, t * 0.35, 1.0) + 0.2 * math.sin(t * 0.8 + g)) * (0.55 + 0.45 * front)
            out[i] = scale(ramp[max(0, min(LUT_N - 1, int(heat * (LUT_N - 1))))], (0.55 + 0.45 * heat) * lift)
        return out

    def hearth_bar(self, cues, snap, t, dt):
        """The level bar: low flames, a little higher with the music, sparks flying up on the beat."""
        ramp = lut(HEARTH)
        bands = snap.resample(self.cols) if snap is not None else [0.3] * self.cols
        out = self.blank()
        for (i, col, row, x, y), g in zip(self.cells, self.glint):
            u = (self.rows - 1 - row + 0.5) / self.rows        # 0 the bottom .. 1 the top
            h = (0.5 + 0.4 * min(1.0, bands[col] * (0.4 + 0.5 * cues.level))) * (0.75 + 0.5 * tongue(x * 2.0, t * 0.6, 1.0))
            c = fire_colour(ramp, 1 - u / h if h > 0 and u < h else 0.0)
            if c == BLACK and math.sin(t * 1.7 + g * 9) > 0.985 - 0.02 * cues.pulse["drive"]:
                c = scale(HEARTH[-1], 0.9)                     # a spark
            out[i] = c
        return out

    def candycane(self, cues, snap, t, dt):
        pal = _pal(cues)
        phase = cane_phase(cues)
        v = 0.85 + 0.15 * cues.pulse["drive"]
        out = self.blank()
        for i, col, row, x, y in self.cells:
            out[i] = scale(stripe(x, y, phase, pal), v)
        return out


def keys_bulbs(cues, row_x, t):
    """The keypad as a string of bulbs, each key its own colour."""
    pal = _pal(cues)
    out = {}
    for k, (i, x) in enumerate(sorted(row_x.items(), key=lambda kv: (kv[1], kv[0]))):
        v, shift = bulb_level(cues, k, t)
        out[i] = scale(pal[(k + shift) % len(pal)], v)
    return out


def keys_candycane(cues, row_x):
    pal = _pal(cues)
    phase = cane_phase(cues)
    v = 0.85 + 0.15 * cues.pulse["drive"]
    return {i: scale(stripe(x * UPPER_W, 0.0, phase, pal), v) for i, x in row_x.items()}
