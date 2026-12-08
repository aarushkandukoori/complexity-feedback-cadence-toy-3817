"""Minimal standard-library PNG plotting, used only when matplotlib is absent.

Provides an RGB canvas with lines (solid or dashed), rectangles, a 5x7
bitmap font (upper case, digits, basic punctuation), simple axes, and a
PNG writer built on zlib + struct.
"""

import math
import struct
import zlib

BLACK = (0, 0, 0)
WHITE = (255, 255, 255)

_F = {
    "A": (" ### ", "#   #", "#   #", "#####", "#   #", "#   #", "#   #"),
    "B": ("#### ", "#   #", "#   #", "#### ", "#   #", "#   #", "#### "),
    "C": (" ### ", "#   #", "#    ", "#    ", "#    ", "#   #", " ### "),
    "D": ("#### ", "#   #", "#   #", "#   #", "#   #", "#   #", "#### "),
    "E": ("#####", "#    ", "#    ", "#### ", "#    ", "#    ", "#####"),
    "F": ("#####", "#    ", "#    ", "#### ", "#    ", "#    ", "#    "),
    "G": (" ### ", "#   #", "#    ", "# ###", "#   #", "#   #", " ####"),
    "H": ("#   #", "#   #", "#   #", "#####", "#   #", "#   #", "#   #"),
    "I": (" ### ", "  #  ", "  #  ", "  #  ", "  #  ", "  #  ", " ### "),
    "J": ("  ###", "   # ", "   # ", "   # ", "   # ", "#  # ", " ##  "),
    "K": ("#   #", "#  # ", "# #  ", "##   ", "# #  ", "#  # ", "#   #"),
    "L": ("#    ", "#    ", "#    ", "#    ", "#    ", "#    ", "#####"),
    "M": ("#   #", "## ##", "# # #", "# # #", "#   #", "#   #", "#   #"),
    "N": ("#   #", "#   #", "##  #", "# # #", "#  ##", "#   #", "#   #"),
    "O": (" ### ", "#   #", "#   #", "#   #", "#   #", "#   #", " ### "),
    "P": ("#### ", "#   #", "#   #", "#### ", "#    ", "#    ", "#    "),
    "Q": (" ### ", "#   #", "#   #", "#   #", "# # #", "#  # ", " ## #"),
    "R": ("#### ", "#   #", "#   #", "#### ", "# #  ", "#  # ", "#   #"),
    "S": (" ####", "#    ", "#    ", " ### ", "    #", "    #", "#### "),
    "T": ("#####", "  #  ", "  #  ", "  #  ", "  #  ", "  #  ", "  #  "),
    "U": ("#   #", "#   #", "#   #", "#   #", "#   #", "#   #", " ### "),
    "V": ("#   #", "#   #", "#   #", "#   #", "#   #", " # # ", "  #  "),
    "W": ("#   #", "#   #", "#   #", "# # #", "# # #", "# # #", " # # "),
    "X": ("#   #", "#   #", " # # ", "  #  ", " # # ", "#   #", "#   #"),
    "Y": ("#   #", "#   #", " # # ", "  #  ", "  #  ", "  #  ", "  #  "),
    "Z": ("#####", "    #", "   # ", "  #  ", " #   ", "#    ", "#####"),
    "0": (" ### ", "#   #", "#  ##", "# # #", "##  #", "#   #", " ### "),
    "1": ("  #  ", " ##  ", "  #  ", "  #  ", "  #  ", "  #  ", " ### "),
    "2": (" ### ", "#   #", "    #", "   # ", "  #  ", " #   ", "#####"),
    "3": ("#####", "   # ", "  #  ", "   # ", "    #", "#   #", " ### "),
    "4": ("   # ", "  ## ", " # # ", "#  # ", "#####", "   # ", "   # "),
    "5": ("#####", "#    ", "#### ", "    #", "    #", "#   #", " ### "),
    "6": ("  ## ", " #   ", "#    ", "#### ", "#   #", "#   #", " ### "),
    "7": ("#####", "    #", "   # ", "  #  ", " #   ", " #   ", " #   "),
    "8": (" ### ", "#   #", "#   #", " ### ", "#   #", "#   #", " ### "),
    "9": (" ### ", "#   #", "#   #", " ####", "    #", "   # ", " ##  "),
    ".": ("     ", "     ", "     ", "     ", "     ", " ##  ", " ##  "),
    ",": ("     ", "     ", "     ", "     ", " ##  ", "  #  ", " #   "),
    "(": ("   # ", "  #  ", " #   ", " #   ", " #   ", "  #  ", "   # "),
    ")": (" #   ", "  #  ", "   # ", "   # ", "   # ", "  #  ", " #   "),
    "-": ("     ", "     ", "     ", " ### ", "     ", "     ", "     "),
    ">": ("#    ", " #   ", "  #  ", "   # ", "  #  ", " #   ", "#    "),
    "=": ("     ", "     ", "#####", "     ", "#####", "     ", "     "),
    ":": ("     ", " ##  ", " ##  ", "     ", " ##  ", " ##  ", "     "),
    "/": ("    #", "    #", "   # ", "  #  ", " #   ", "#    ", "#    "),
}

# Pre-compute lit pixel offsets per glyph.
FONT = {ch: [(gx, gy) for gy, row in enumerate(rows)
             for gx, c in enumerate(row) if c == "#"]
        for ch, rows in _F.items()}


def _dash_on(step, dash):
    """True if pixel number `step` along a path is drawn for this pattern."""
    if not dash:
        return True
    r = step % sum(dash)
    for k, seg in enumerate(dash):
        if r < seg:
            return k % 2 == 0
        r -= seg
    return True


def text_width(s, scale=1):
    return max(0, len(s) * 6 * scale - scale)


class Canvas:
    def __init__(self, w, h, bg=WHITE):
        self.w, self.h = w, h
        self.pix = bytearray(bytes(bg) * (w * h))

    def set(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.pix[i] = color[0]
            self.pix[i + 1] = color[1]
            self.pix[i + 2] = color[2]

    def dot(self, x, y, color, size=1):
        x0 = x - size // 2
        y0 = y - size // 2
        for yy in range(y0, y0 + size):
            for xx in range(x0, x0 + size):
                self.set(xx, yy, color)

    def line(self, x0, y0, x1, y1, color, width=1, dash=None, phase=0):
        """Bresenham line. Returns the dash phase at the end of the line."""
        x0, y0 = int(round(x0)), int(round(y0))
        x1, y1 = int(round(x1)), int(round(y1))
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        step = phase
        while True:
            if _dash_on(step, dash):
                self.dot(x0, y0, color, width)
            step += 1
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy
        return step

    def polyline(self, pts, color, width=1, dash=None):
        phase = 0
        for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
            phase = self.line(xa, ya, xb, yb, color, width, dash, phase)

    def rect(self, x0, y0, x1, y1, color):
        self.line(x0, y0, x1, y0, color)
        self.line(x1, y0, x1, y1, color)
        self.line(x1, y1, x0, y1, color)
        self.line(x0, y1, x0, y0, color)

    def fill_rect(self, x0, y0, x1, y1, color):
        for y in range(int(y0), int(y1) + 1):
            for x in range(int(x0), int(x1) + 1):
                self.set(x, y, color)

    def text(self, x, y, s, color=BLACK, scale=1, anchor="left",
             vertical=False):
        """Draw text. Horizontal: y is the top. Vertical: reads bottom-up,
        x is the left edge and the anchor applies along y."""
        s = s.upper()
        width = text_width(s, scale)
        if anchor == "center":
            offset = -(width // 2)
        elif anchor == "right":
            offset = -width
        else:
            offset = 0
        x, y = int(x), int(y)
        for n, ch in enumerate(s):
            for gx, gy in FONT.get(ch, ()):
                along = offset + (n * 6 + gx) * scale
                for a in range(scale):
                    for b in range(scale):
                        if vertical:
                            self.set(x + gy * scale + b, y - (along + a), color)
                        else:
                            self.set(x + along + a, y + gy * scale + b, color)

    def save(self, path):
        w, h = self.w, self.h
        stride = w * 3
        raw = b"".join(b"\x00" + bytes(self.pix[r * stride:(r + 1) * stride])
                       for r in range(h))

        def chunk(tag, data):
            return (struct.pack(">I", len(data)) + tag + data +
                    struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

        png = (b"\x89PNG\r\n\x1a\n" +
               chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) +
               chunk(b"IDAT", zlib.compress(raw, 9)) +
               chunk(b"IEND", b""))
        with open(path, "wb") as f:
            f.write(png)


def nice_ticks(lo, hi, n=5):
    """Round tick positions covering [lo, hi]."""
    span = hi - lo
    if span <= 0:
        return [lo]
    raw = span / n
    mag = 10 ** math.floor(math.log10(raw))
    step = mag * 10
    for m in (1, 2, 2.5, 5, 10):
        if m * mag >= raw:
            step = m * mag
            break
    t = math.ceil(lo / step - 1e-9) * step
    ticks = []
    while t <= hi + 1e-9:
        ticks.append(round(t, 10))
        t += step
    return ticks


class Axes:
    def __init__(self, canvas, box, xlim, ylim):
        self.cv = canvas
        self.x0, self.y0, self.x1, self.y1 = box
        self.xlim = xlim
        self.ylim = ylim

    def px(self, x):
        a, b = self.xlim
        return self.x0 + (x - a) / (b - a) * (self.x1 - self.x0)

    def py(self, y):
        a, b = self.ylim
        return self.y1 - (y - a) / (b - a) * (self.y1 - self.y0)

    def frame(self, xticks, yticks, xfmt, yfmt, xlabel, ylabel, title):
        cv = self.cv
        cv.rect(self.x0, self.y0, self.x1, self.y1, BLACK)
        for t in xticks:
            x = int(round(self.px(t)))
            cv.line(x, self.y1, x, self.y1 + 5, BLACK)
            cv.text(x, self.y1 + 9, xfmt(t), BLACK, 2, "center")
        ylabs = [yfmt(t) for t in yticks]
        for t, lab in zip(yticks, ylabs):
            y = int(round(self.py(t)))
            cv.line(self.x0 - 5, y, self.x0, y, BLACK)
            cv.text(self.x0 - 9, y - 7, lab, BLACK, 2, "right")
        cv.text((self.x0 + self.x1) // 2, self.y1 + 33, xlabel, BLACK, 2,
                "center")
        scale = 2 if text_width(ylabel, 2) <= (self.y1 - self.y0) else 1
        tick_w = max(text_width(s, 2) for s in ylabs) if ylabs else 0
        x = self.x0 - 9 - tick_w - 10 - 7 * scale
        cv.text(x, (self.y0 + self.y1) // 2, ylabel, BLACK, scale, "center",
                vertical=True)
        cv.text((self.x0 + self.x1) // 2, self.y0 - 22, title, BLACK, 2,
                "center")

    def plot(self, xs, ys, color=BLACK, width=1, dash=None):
        pts = [(self.px(x), self.py(y)) for x, y in zip(xs, ys)]
        self.cv.polyline(pts, color, width, dash)

    def errorbar(self, xs, ys, es, color=BLACK):
        self.plot(xs, ys, color, 1)
        for x, y, e in zip(xs, ys, es):
            X = int(round(self.px(x)))
            ya, yb = self.py(y - e), self.py(y + e)
            self.cv.line(X, ya, X, yb, color)
            self.cv.line(X - 4, ya, X + 4, ya, color)
            self.cv.line(X - 4, yb, X + 4, yb, color)
            self.cv.dot(X, int(round(self.py(y))), color, 7)

    def vline(self, x, color, dash=None):
        X = self.px(x)
        self.cv.line(X, self.y0, X, self.y1, color, 1, dash)

    def legend(self, entries, loc="upper left", scale=1):
        """entries: list of (label, color, width, dash, marker)."""
        cv = self.cv
        line_h = 9 * scale + 4
        wmax = max(text_width(e[0].upper(), scale) for e in entries)
        bw = 44 + wmax + 8
        bh = len(entries) * line_h + 8
        if loc == "center right":
            x = self.x1 - bw - 6
            y = (self.y0 + self.y1) // 2 - bh // 2
        else:
            x = self.x0 + 6
            y = self.y0 + 6
        cv.fill_rect(x, y, x + bw, y + bh, WHITE)
        cv.rect(x, y, x + bw, y + bh, (170, 170, 170))
        for n, (lab, col, wd, dash, marker) in enumerate(entries):
            cy = y + 6 + n * line_h + 3 * scale
            cv.line(x + 8, cy, x + 36, cy, col, wd, dash)
            if marker:
                cv.dot(x + 22, cy, col, 5)
            cv.text(x + 44, cy - 3 * scale, lab, BLACK, scale)
