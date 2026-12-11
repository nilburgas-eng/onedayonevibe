#!/usr/bin/env python3
"""Skin ODOV v3: escriptori XP (Bliss) + Windows Media Player 9 (skin lavanda) + Spotify 2009 + Buscamines.
Dissenyada en unitats "R" (576x720, mateixa proporció 4:5 que el vídeo de referència) i exportada a 1080x1350.
Tot dibuixat amb codi; geometria i colors mesurats sobre el fotograma de referència de l'usuari."""
import json, math
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

RW, RH = 576, 720
OUT = (1080, 1350)
K = OUT[0] / RW            # 1.875
S = 4                      # supermostreig del llenç principal
FD = "/usr/share/fonts/truetype/"
FONTS = {"r": FD + "dejavu/DejaVuSansCondensed.ttf", "b": FD + "dejavu/DejaVuSansCondensed-Bold.ttf",
         "i": FD + "dejavu/DejaVuSansCondensed-Oblique.ttf", "bi": FD + "dejavu/DejaVuSansCondensed-BoldOblique.ttf",
         "lb": FD + "liberation/LiberationSans-Bold.ttf", "lbi": FD + "liberation/LiberationSans-BoldItalic.ttf",
         "lr": FD + "liberation/LiberationSans-Regular.ttf"}
import os
BLISS = os.environ.get("NOSTALGIA_BLISS", "nostalgia_bliss.webp")
BLISS_X = 380
PLAYLIST = "ODOV | Hardstyle Nostalgia"   # nom de la playlist (apareix a la finestra del Spotify)


def hexc(h, a=255):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def lerp(c0, c1, t):
    return tuple(int(c0[i] + (c1[i] - c0[i]) * t) for i in range(4))


def grad(w, h, stops, horizontal=False):
    n = w if horizontal else h
    g = Image.new("RGBA", (n, 1))
    px = g.load()
    cs = [(p, hexc(c)) for p, c in stops]
    for i in range(n):
        t = i / max(1, n - 1)
        col = cs[-1][1]
        for j in range(len(cs) - 1):
            if cs[j][0] <= t <= cs[j + 1][0]:
                col = lerp(cs[j][1], cs[j + 1][1], (t - cs[j][0]) / max(1e-6, cs[j + 1][0] - cs[j][0]))
                break
        px[i, 0] = col
    return g.resize((w, h)) if horizontal else g.transpose(Image.TRANSPOSE).resize((w, h))


class Cv:
    """Llenç amb coordenades lògiques (u) i supermostreig s."""

    def __init__(self, w, h, s, bg=(0, 0, 0, 0)):
        self.w, self.h, self.s = w, h, s
        self.im = Image.new("RGBA", (int(w * s), int(h * s)), bg)

    def font(self, style, size):
        return ImageFont.truetype(FONTS[style], max(1, int(round(size * self.s))))

    def grad_rect(self, x0, y0, x1, y1, stops, r=0, corners=(1, 1, 1, 1), horizontal=False):
        s = self.s
        w, h = int((x1 - x0) * s), int((y1 - y0) * s)
        if w <= 0 or h <= 0:
            return
        g = grad(w, h, stops, horizontal)
        m = Image.new("L", (w, h), 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=max(0, int(min(r * s, w / 2 - 3, h / 2 - 3))), fill=255, corners=tuple(bool(c) for c in corners))
        self.im.alpha_composite(self._lay(g, m, x0, y0))

    def _lay(self, g, m, x0, y0):
        layer = Image.new("RGBA", self.im.size, (0, 0, 0, 0))
        a = g.split()[3]
        layer.paste(g, (int(x0 * self.s), int(y0 * self.s)), ImageChops.multiply(m, a))
        return layer

    def rrect(self, x0, y0, x1, y1, fill=None, outline=None, r=0, width=1):
        s = self.s
        ImageDraw.Draw(self.im).rounded_rectangle([x0 * s, y0 * s, x1 * s - 1, y1 * s - 1], radius=int(min(r * s, (x1 - x0) * s / 2 - 1, (y1 - y0) * s / 2 - 1)),
                                                  fill=hexc(fill) if fill else None,
                                                  outline=hexc(outline) if outline else None, width=max(1, int(width * s)))

    def line(self, p0, p1, color, width=1):
        s = self.s
        ImageDraw.Draw(self.im).line([p0[0] * s, p0[1] * s, p1[0] * s, p1[1] * s], fill=hexc(color), width=max(1, int(width * s)))

    def ell(self, cx, cy, rx, ry=None, fill=None, outline=None, width=1):
        ry = rx if ry is None else ry
        s = self.s
        ImageDraw.Draw(self.im).ellipse([(cx - rx) * s, (cy - ry) * s, (cx + rx) * s, (cy + ry) * s],
                                        fill=hexc(fill) if fill else None, outline=hexc(outline) if outline else None, width=max(1, int(width * s)))

    def poly(self, pts, fill, outline=None):
        s = self.s
        ImageDraw.Draw(self.im).polygon([(x * s, y * s) for x, y in pts], fill=hexc(fill), outline=hexc(outline) if outline else None)

    def poly_grad(self, pts, stops, horizontal=False):
        s = self.s
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
        w, h = int((x1 - x0) * s) + 1, int((y1 - y0) * s) + 1
        g = grad(w, h, stops, horizontal)
        m = Image.new("L", (w, h), 0)
        ImageDraw.Draw(m).polygon([((x - x0) * s, (y - y0) * s) for x, y in pts], fill=255)
        self.im.alpha_composite(self._lay(g, m, x0, y0))

    def text(self, xy, t, font, fill="#ffffff", shadow=None, anchor="la", sh=0.5):
        d = ImageDraw.Draw(self.im)
        x, y = xy
        s = self.s
        if shadow:
            d.text(((x + sh) * s, (y + sh) * s), t, font=font, fill=hexc(shadow), anchor=anchor)
        d.text((x * s, y * s), t, font=font, fill=hexc(fill), anchor=anchor)


def bez(p0, p1, p2, p3, n=24):
    pts = []
    for i in range(n + 1):
        t = i / n
        a = (1 - t) ** 3; b = 3 * (1 - t) ** 2 * t; c = 3 * (1 - t) * t ** 2; d = t ** 3
        pts.append((a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]))
    return pts


# ------------------------------------------------------------------ geometria (unitats R)
T = 40                                  # part superior de la barra d'eines
WL, WR, WB = 19, 555, 573               # esquerra, dreta i baix de la finestra
VXr, VYr, VWr, VHr = 88 / K, 146 / K, 940 / K, 750 / K   # forat de vídeo (px de sortida 88,146,940,750)
SEEK_Y = VYr + VHr + 6                  # franja de seek
CTRL_Y = SEEK_Y + 24                    # panell de controls
TRK0, TRK1 = 136, 492                   # recorregut de la barra de seek


def wallpaper(cv):
    im = Image.open(BLISS).convert("RGB")
    sc = RH / im.height
    im = im.resize((int(im.width * sc), RH), Image.LANCZOS)
    crop = im.crop((BLISS_X, 0, BLISS_X + RW, RH)).resize((int(RW * S), int(RH * S)), Image.LANCZOS)
    cv.im.paste(crop.convert("RGBA"), (0, 0))


def wmp(cv):
    # --- ombra suau
    sh = Image.new("RGBA", cv.im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([(WL + 3) * S, (T + 8) * S, (WR + 3) * S, (WB + 8) * S], radius=16 * S, fill=(0, 0, 0, 70))
    cv.im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6 * S)))
    # --- silueta: cos principal + pestanya esquerra amb corba
    mask = Image.new("L", cv.im.size, 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle([200 * S, T * S, WR * S, WB * S], radius=14 * S, fill=255)
    md.rounded_rectangle([WL * S, (T + 10) * S, 215 * S, WB * S], radius=14 * S, fill=255)
    curve = bez((150, T + 10), (178, T + 10), (176, T), (206, T), 30)
    md.polygon([(x * S, y * S) for x, y in curve] + [(206 * S, (T + 24) * S), (150 * S, (T + 24) * S)], fill=255)
    body = grad(int(RW * S), int(RH * S), [(0, "#667aba"), (0.22, "#8d9ed8"), (0.5, "#aebde8"), (1, "#c6d6ea")], horizontal=True)
    layer = Image.new("RGBA", cv.im.size, (0, 0, 0, 0))
    layer.paste(body, (0, 0), mask)
    cv.im.alpha_composite(layer)
    # contorn lleuger
    edge = mask.filter(ImageFilter.MaxFilter(3))
    ring = ImageChops.subtract(edge, mask)
    rl = Image.new("RGBA", cv.im.size, (60, 72, 140, 150))
    cv.im.paste(rl, (0, 0), ring)
    # --- barra d'eines superior (clara)
    cv.grad_rect(207, T + 1.5, WR - 2, T + 36, [(0, "#e3ecfa"), (0.5, "#cfdaf1"), (1, "#c0cdea")], r=9, corners=(1, 1, 0, 0))
    cv.line((209, T + 1.6), (WR - 6, T + 1.6), "#f6f9ff", 1)
    cv.grad_rect(WL + 2, T + 12, 205, T + 36, [(0, "#8497d6"), (1, "#6f82c4")], r=9, corners=(1, 0, 0, 0))
    # icones rodones
    icons = [(215, "folder"), (257, "list"), (292, "burst"), (326, "bars")]
    cy = T + 17
    for cx, kind in icons:
        cv.ell(cx, cy, 12.5, fill="#9aa6c8")
        cv.ell(cx, cy, 11.4, fill="#f4f6fd")
        cv.grad_rect(cx - 10.5, cy - 10.5, cx + 10.5, cy + 10.5, [(0, "#fdfdff"), (1, "#c9d5f0")], r=10.5)
        c = "#3c4f8a"
        if kind == "folder":
            cv.rrect(cx - 6, cy - 3, cx + 6, cy + 5, outline=c, width=1.2, r=1); cv.rrect(cx - 6, cy - 5.5, cx - 1, cy - 2.5, fill=c, r=1)
        elif kind == "list":
            for k in (-4, 0, 4):
                cv.ell(cx - 5, cy + k, 1.3, fill=c); cv.line((cx - 2, cy + k), (cx + 6, cy + k), c, 1.6)
        elif kind == "burst":
            for a in range(0, 180, 30):
                cv.line((cx - 6 * math.cos(math.radians(a)), cy - 6 * math.sin(math.radians(a))), (cx + 6 * math.cos(math.radians(a)), cy + 6 * math.sin(math.radians(a))), c, 1.3)
        else:
            for k, hh in enumerate([5, 10, 7]):
                cv.rrect(cx - 6 + k * 4.6, cy + 5 - hh, cx - 3.6 + k * 4.6, cy + 5, fill=c)
    cv.line((236, T + 9), (236, T + 27), "#9aa5c9", 1)
    cv.line((489, T + 9), (489, T + 27), "#9aa5c9", 1)
    cv.line((503, T + 24), (513, T + 24), "#32467f", 2)
    cv.line((528.5, T + 14.5), (537.5, T + 23.5), "#32467f", 2); cv.line((528.5, T + 23.5), (537.5, T + 14.5), "#32467f", 2)
    # --- franja lateral esquerra amb relleu
    cv.grad_rect(WL + 2, T + 36, 41, WB - 10, [(0, "#7384c6"), (1, "#6677b9")], r=0)
    # --- pou del vídeo (bisell)
    cv.rrect(VXr - 6, VYr - 6, VXr + VWr + 6, VYr + VHr + 6, fill="#eef2fc", r=6)
    cv.rrect(VXr - 4.2, VYr - 4.2, VXr + VWr + 4.2, VYr + VHr + 4.2, fill="#9ba6bb", r=4)
    cv.rrect(VXr - 1.2, VYr - 1.2, VXr + VWr + 1.2, VYr + VHr + 1.2, fill="#46506a")
    cv.rrect(VXr, VYr, VXr + VWr, VYr + VHr, fill="#000000")
    # --- seek
    sy0, sy1 = SEEK_Y, SEEK_Y + 18
    for x0_, x1_, arrow in [(50, 98, "l"), (492, 544, "r")]:
        cv.grad_rect(x0_, sy0, x1_, sy1, [(0, "#f2f4fb"), (1, "#a7aeba")], r=9)
        cv.rrect(x0_, sy0, x1_, sy1, outline="#8c93a6", r=9, width=0.8)
        cx_ = (x0_ + x1_) / 2
        for dx in (-4, 4):
            d = -1 if arrow == "l" else 1
            cv.poly([(cx_ + dx - 3 * d, sy0 + 5), (cx_ + dx - 3 * d, sy1 - 5), (cx_ + dx + 3 * d, sy0 + 9)], "#6e7790")
    cv.grad_rect(TRK0 - 2, sy0 + 1, TRK1, sy1 - 1, [(0, "#86a898"), (0.35, "#a9cdb0"), (1, "#e4f1e4")], r=5)
    cv.rrect(TRK0 - 2, sy0 + 1, TRK1, sy1 - 1, outline="#7e9a8a", r=5, width=0.7)
    # --- panell de controls
    cy0, cy1 = CTRL_Y, WB - 2
    cv.grad_rect(42, cy0, 553, cy1, [(0, "#f3f5fd"), (0.35, "#e0e6f8"), (0.72, "#b7c9ea"), (1, "#acbfe4")], r=18, corners=(0, 0, 1, 1))
    cv.line((44, cy0 + 0.6), (551, cy0 + 0.6), "#ffffff", 1)
    mid = (cy0 + cy1) / 2 + 2
    # panell fosc dreta
    cv.grad_rect(402, cy0 + 8, 554, cy0 + 45, [(0, "#8191d0"), (0.6, "#6272b8"), (1, "#7787c8")], r=10, corners=(1, 0, 0, 1))
    cv.rrect(402, cy0 + 8, 554, cy0 + 45, outline="#5666a8", r=10, width=0.8)
    for k, (dx, dy, col) in enumerate([(0, 0, "#f25022"), (7, 1, "#7fba00"), (-1, 7, "#00a4ef"), (6, 8, "#ffb900")]):
        cv.rrect(442 + dx, cy0 + 17 + dy, 442 + dx + 6, cy0 + 17 + dy + 6, fill=col, r=1)
    cv.rrect(473, cy0 + 17, 495, cy0 + 35, outline="#ffffff", r=2, width=1.1); cv.rrect(477, cy0 + 21, 491, cy0 + 31, outline="#ffffff", r=1, width=1)
    cv.rrect(508, cy0 + 18, 523, cy0 + 31, outline="#ffffff", r=2, width=1.1); cv.rrect(512, cy0 + 22, 527, cy0 + 35, outline="#ffffff", r=2, width=1.1)
    for i in range(3):
        for j in range(3):
            cv.ell(540 + i * 3.2, cy0 + 24 + j * 3.2, 0.6, fill="#c9d3f1")

    def btn(cx, cy, r, glyph):
        cv.ell(cx, cy + 0.6, r + 1.2, fill="#8a96bb")
        cv.ell(cx, cy, r + 0.6, fill="#bbc0d1")
        cv.grad_rect(cx - r + 1, cy - r + 1, cx + r - 1, cy + r - 1, [(0, "#ffffff"), (0.5, "#f1f4fc"), (1, "#c9d6ee")], r=r - 1)
        c = "#4a5f93"
        if glyph == "play":
            cv.poly([(cx - 6, cy - 9), (cx - 6, cy + 9), (cx + 9, cy)], "#2d4b86")
        elif glyph == "stop":
            cv.rrect(cx - 4.2, cy - 4.2, cx + 4.2, cy + 4.2, fill=c, r=0.8)
        elif glyph == "prev":
            cv.poly([(cx + 4, cy - 5), (cx + 4, cy + 5), (cx - 3, cy)], c); cv.rrect(cx - 5.5, cy - 5, cx - 3.6, cy + 5, fill=c)
        elif glyph == "next":
            cv.poly([(cx - 4, cy - 5), (cx - 4, cy + 5), (cx + 3, cy)], c); cv.rrect(cx + 3.6, cy - 5, cx + 5.5, cy + 5, fill=c)
        else:
            cv.poly([(cx - 6, cy - 3), (cx - 2.5, cy - 3), (cx + 2, cy - 7), (cx + 2, cy + 7), (cx - 2.5, cy + 3), (cx - 6, cy + 3)], c)
            cv.line((cx + 5, cy - 3.5), (cx + 5, cy + 3.5), c, 1.1)

    btn(72, mid, 24, "play"); btn(120, mid, 15.5, "stop"); btn(161, mid, 15.5, "prev"); btn(201, mid, 15.5, "next"); btn(242, mid, 16, "vol")
    # volum (falca)
    cv.poly([(275, mid + 1), (377, mid - 6), (377, mid + 6), (275, mid + 2.2)], "#ecf0fa", outline="#9fa9cd")
    cv.poly([(275, mid + 1), (322, mid - 1.6), (322, mid + 3.5), (275, mid + 2.2)], "#8cc58c")
    cv.rrect(317, mid - 11, 330, mid + 11, fill="#cfe8cf", outline="#4aa84a", r=4, width=1.4)
    cv.rrect(321, mid - 6, 326, mid + 6, fill="#e8f1e8", r=1.5)


def thumb_png(path):
    w, h = 34, 18
    cv = Cv(w, h, 8)
    cv.rrect(0, 0, w, h, fill="#4aa84a", r=5)
    cv.grad_rect(1.4, 1.4, w - 1.4, h - 1.4, [(0, "#f2f5f2"), (1, "#c1cac4")], r=4)
    for dx in (-3, 0, 3):
        cv.line((w / 2 + dx, 4.5), (w / 2 + dx, h - 4.5), "#8d9a92", 1)
    im = cv.im.resize((int(round(w * K)), int(round(h * K))), Image.LANCZOS)
    im.save(path)


def taskbar(cv):
    y0 = 702
    cv.grad_rect(0, y0, RW, RH, [(0, "#4d93f2"), (0.12, "#397dee"), (0.85, "#2a66dc"), (1, "#1f52bf")])
    cv.line((0, y0 + 0.5), (RW, y0 + 0.5), "#7db4fb", 1)
    cv.grad_rect(0, y0, 57, RH, [(0, "#6fbf64"), (0.15, "#3fa538"), (0.85, "#2d8b2b"), (1, "#236f22")], r=9, corners=(0, 1, 1, 0))
    for (dx, dy, col) in [(0, 0, "#f25022"), (5.4, 0.4, "#7fba00"), (-0.4, 5.4, "#00a4ef"), (5, 6, "#ffb900")]:
        cv.rrect(6 + dx, y0 + 4 + dy, 6 + dx + 4.6, y0 + 4 + dy + 4.6, fill=col, r=0.8)
    cv.text((22, y0 + 9.5), "start", cv.font("lbi", 11.5), "#ffffff", shadow="#1d5a1b", anchor="lm")
    for i, col in enumerate(["#e8b21c", "#2f7bdc", "#8bc34a", "#e53935"]):
        cv.ell(70 + i * 12, y0 + 9, 4, fill=col, outline="#ffffff", width=0.5)
    x = 126
    for label, active, bw in [("Windows Media Player", True, 118), ("Spotify", False, 74), ("Minesweeper", False, 84)]:
        stops = [(0, "#1b4fb8"), (1, "#2d68d8")] if active else [(0, "#4b95f5"), (1, "#2f74e6")]
        cv.grad_rect(x, y0 + 2, x + bw, RH - 2, stops, r=2.5)
        cv.rrect(x, y0 + 2, x + bw, RH - 2, outline="#12399a" if active else "#6aa6f8", r=2.5, width=0.6)
        cv.text((x + 6, y0 + 9.5), label, cv.font("r", 7.6), "#ffffff", anchor="lm")
        x += bw + 4
    cv.grad_rect(504, y0, RW, RH, [(0, "#1493ec"), (1, "#0b79d6")])
    cv.line((504, y0), (504, RH), "#0a4aa8", 0.8)
    cv.text((RW - 6, y0 + 9.5), "1:24 AM", cv.font("r", 7.8), "#ffffff", anchor="rm")


def handle(cv):
    cv.text((24, 15), "ODOV | Hard Dance", cv.font("b", 12), "#ffffff", shadow="#0a2a6a", anchor="lm", sh=0.7)
    cv.text((24, 28), "@onedayonevibe", cv.font("r", 10), "#ffffff", shadow="#0a2a6a", anchor="lm", sh=0.7)


# ------------------------------------------------------------------ finestres secundàries (es dibuixen a mida XP nativa i s'escalen)
def luna_title(c, x0, y0, x1, h, title, active=False, size=13, icon=None):
    stops = ([(0, "#0997ff"), (0.08, "#0053ee"), (0.5, "#0050ee"), (0.88, "#0066ff"), (1, "#0055ea")] if active else
             [(0, "#b4c6f0"), (0.1, "#7a96df"), (0.5, "#7b97e0"), (1, "#8aa5e8")])
    c.grad_rect(x0, y0, x1, y0 + h, stops, r=8, corners=(1, 1, 0, 0))
    tx = x0 + 8
    if icon == "green":
        c.ell(x0 + 14, y0 + h / 2, 6.5, fill="#84bd00", outline="#ffffff", width=1); tx = x0 + 26
    elif icon == "mine":
        c.ell(x0 + 14, y0 + h / 2, 4.2, fill="#101010")
        for a in range(0, 360, 45):
            c.line((x0 + 14, y0 + h / 2), (x0 + 14 + 6.5 * math.cos(math.radians(a)), y0 + h / 2 + 6.5 * math.sin(math.radians(a))), "#101010", 1)
        tx = x0 + 26
    c.text((tx, y0 + h / 2 + 0.5), title, c.font("b", size), "#ffffff", shadow="#243b86", anchor="lm", sh=1)
    for i, kind in enumerate(["close", "max", "min"]):
        xr = x1 - 5 - i * 23
        col = ("#e5603c", "#b3331a") if kind == "close" else ("#3b7af3", "#1d4fc0")
        if not active:
            col = ("#e9a08a", "#c9806c") if kind == "close" else ("#b9c9ee", "#8aa1de")
        c.grad_rect(xr - 21, y0 + (h - 21) / 2, xr, y0 + (h + 21) / 2, [(0, col[0]), (1, col[1])], r=3.5)
        c.rrect(xr - 21, y0 + (h - 21) / 2, xr, y0 + (h + 21) / 2, outline="#ffffff", r=3.5, width=1)
        cx, cy = xr - 10.5, y0 + h / 2
        if kind == "close":
            c.line((cx - 4.5, cy - 4.5), (cx + 4.5, cy + 4.5), "#ffffff", 2); c.line((cx - 4.5, cy + 4.5), (cx + 4.5, cy - 4.5), "#ffffff", 2)
        elif kind == "max":
            c.rrect(cx - 4.5, cy - 4.5, cx + 4.5, cy + 4.5, outline="#ffffff", width=2)
        else:
            c.line((cx - 4.5, cy + 4.5), (cx + 1.5, cy + 4.5), "#ffffff", 2.4)


def paste_native(cv, sub, x, y, u):
    w = int(round(sub.w * u * cv.s)); h = int(round(sub.h * u * cv.s))
    im = sub.im.resize((w, h), Image.LANCZOS)
    cv.im.alpha_composite(im, (int(round(x * cv.s)), int(round(y * cv.s))))


SG = "#84bd00"


def spotify(cv, x, y, u=0.5625):
    W_, H_ = 700, 330
    c = Cv(W_, H_, 4)
    c.rrect(0, 0, W_, H_, fill="#7188cc", r=8)
    luna_title(c, 0, 0, W_, 30, PLAYLIST + " - Spotify", active=False, size=17, icon="green")
    bx0, bx1, by0 = 4, W_ - 4, 30
    c.rrect(bx0, by0, bx1, H_ - 4, fill="#1d1d1d")
    tb = 50
    c.grad_rect(bx0, by0, bx1, by0 + tb, [(0, "#4a4a4a"), (0.5, "#303030"), (1, "#262626")])
    c.line((bx0, by0 + tb), (bx1, by0 + tb), "#0d0d0d", 1)
    cy = by0 + tb / 2
    for i, d in enumerate([-1, 1]):
        cx = bx0 + 24 + i * 32
        c.ell(cx, cy, 11, fill="#5a5a5a", outline="#161616", width=1)
        c.poly([(cx - 3.5 * d, cy - 5.5), (cx - 3.5 * d, cy + 5.5), (cx + 5 * d, cy)], "#d9d9d9")
    px = bx0 + 150
    c.ell(px - 38, cy, 12, fill="#444444", outline="#161616", width=1); c.poly([(px - 34, cy - 5.5), (px - 34, cy + 5.5), (px - 43, cy)], "#e6e6e6")
    c.ell(px, cy, 17, fill="#555555", outline="#161616", width=1)
    c.rrect(px - 6, cy - 7, px - 2, cy + 7, fill="#f0f0f0"); c.rrect(px + 2, cy - 7, px + 6, cy + 7, fill="#f0f0f0")
    c.ell(px + 38, cy, 12, fill="#444444", outline="#161616", width=1); c.poly([(px + 34, cy - 5.5), (px + 34, cy + 5.5), (px + 43, cy)], "#e6e6e6")
    dx0, dx1 = bx0 + 215, bx0 + 395
    c.rrect(dx0, by0 + 7, dx1, by0 + tb - 7, fill="#161616", outline="#0a0a0a", r=4, width=1)
    c.text(((dx0 + dx1) / 2, by0 + 19), "Midnight Kick", c.font("b", 13), "#ffffff", anchor="mm")
    c.text(((dx0 + dx1) / 2, by0 + 34), "Demo Artist", c.font("r", 11), "#a8a8a8", anchor="mm")
    c.rrect(dx0 + 9, by0 + tb - 12, dx1 - 9, by0 + tb - 9, fill="#3a3a3a", r=1.5)
    c.rrect(dx0 + 9, by0 + tb - 12, dx0 + 60, by0 + tb - 9, fill=SG, r=1.5)
    c.rrect(bx1 - 120, by0 + 13, bx1 - 12, by0 + tb - 13, fill="#e9e9e9", outline="#0a0a0a", r=10, width=1)
    c.text((bx1 - 108, cy), "Search", c.font("i", 12), "#8a8a8a", anchor="lm")
    sbw = 142
    c.grad_rect(bx0, by0 + tb + 1, bx0 + sbw, H_ - 4, [(0, "#2c2c2c"), (1, "#1f1f1f")])
    c.line((bx0 + sbw, by0 + tb + 1), (bx0 + sbw, H_ - 4), "#0d0d0d", 1)
    yy = by0 + tb + 18
    for t in ["What's new", "Top lists", "Inbox"]:
        c.text((bx0 + 14, yy), t, c.font("r", 13), "#d0d0d0", anchor="lm"); yy += 24
    c.text((bx0 + 14, yy + 4), "PLAYLISTS", c.font("b", 10), "#7f7f7f", anchor="lm"); yy += 24
    c.text((bx0 + 14, yy), "Starred", c.font("r", 13), "#d0d0d0", anchor="lm"); yy += 24
    c.rrect(bx0, yy - 12, bx0 + sbw, yy + 12, fill="#3b3b3b"); c.rrect(bx0, yy - 12, bx0 + 3, yy + 12, fill=SG)
    fnt = c.font("b", 12)
    lab = PLAYLIST
    while c.s and fnt.getlength(lab + "..") / c.s > sbw - 22 and len(lab) > 4:
        lab = lab[:-1]
    c.text((bx0 + 14, yy), (lab + "..") if lab != PLAYLIST else lab, fnt, SG, anchor="lm")
    lx0 = bx0 + sbw + 1
    c.text((lx0 + 14, by0 + tb + 22), PLAYLIST, c.font("b", 19), "#ffffff", anchor="lm")
    hy = by0 + tb + 44
    c.rrect(lx0, hy, bx1, hy + 20, fill="#2b2b2b")
    for tx, t in [(lx0 + 36, "Track"), (lx0 + 200, "Artist"), (bx1 - 52, "Time")]:
        c.text((tx, hy + 10), t, c.font("b", 11), "#9a9a9a", anchor="lm")
    rows = [("Midnight Kick", "Demo Artist", "3:42", True), ("Reverse Bass Anthem", "Placeholder", "4:05", False),
            ("Supersaw Memories", "Sample Name", "3:58", False), ("Euphoria 2.0", "Test Project", "4:20", False)]
    for i, (a_, b_, c_, sel) in enumerate(rows):
        ry = hy + 20 + i * 24
        c.rrect(lx0, ry, bx1, ry + 24, fill="#3a4a1a" if sel else ("#222222" if i % 2 == 0 else "#262626"))
        col = SG if sel else "#d2d2d2"
        if sel:
            c.poly([(lx0 + 11, ry + 7.5), (lx0 + 11, ry + 16.5), (lx0 + 20, ry + 12)], SG)
        c.text((lx0 + 36, ry + 12.5), a_, c.font("r", 12.5), col, anchor="lm")
        c.text((lx0 + 200, ry + 12.5), b_, c.font("r", 12.5), col, anchor="lm")
        c.text((bx1 - 52, ry + 12.5), c_, c.font("r", 12.5), col, anchor="lm")
    paste_native(cv, c, x, y, u)


def seg7(c, x, y, d, w=11, h=21, th=2.6, on="#ff0000", off="#3a0000"):
    segs = {"a": (0.8, 0, w - 0.8, th), "b": (w - th, 0.8, w, h / 2), "c": (w - th, h / 2, w, h - 0.8),
            "d": (0.8, h - th, w - 0.8, h), "e": (0, h / 2, th, h - 0.8), "f": (0, 0.8, th, h / 2), "g": (0.8, h / 2 - th / 2, w - 0.8, h / 2 + th / 2)}
    lit = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd", "6": "afgedc", "7": "abc", "8": "abcdefg", "9": "abfgcd"}[d]
    for k, (a, b, c_, dd) in segs.items():
        c.rrect(x + a, y + b, x + c_, y + dd, fill=on if k in lit else off)


def minesweeper(cv, x, y, u=0.5625):
    import random
    N, CELL = 9, 16
    W_, H_ = 168, 256
    c = Cv(W_, H_, 6)
    random.seed(11)
    mines = set()
    while len(mines) < 10:
        mines.add((random.randrange(N), random.randrange(N)))
    near = lambda r, q: sum(((r + dr, q + dc) in mines) for dr in (-1, 0, 1) for dc in (-1, 0, 1) if (dr or dc))
    rev = set()
    zeros = [(r, q) for r in range(N) for q in range(N) if (r, q) not in mines and near(r, q) == 0]
    stack = [zeros[0]]
    while stack:
        r, q = stack.pop()
        if (r, q) in rev or not (0 <= r < N and 0 <= q < N) or (r, q) in mines:
            continue
        rev.add((r, q))
        if near(r, q) == 0:
            stack += [(r + dr, q + dc) for dr in (-1, 0, 1) for dc in (-1, 0, 1) if (dr or dc)]
    for (r, q) in list(rev):
        if near(r, q) == 0:
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    if 0 <= r + dr < N and 0 <= q + dc < N and (r + dr, q + dc) not in mines:
                        rev.add((r + dr, q + dc))
    c.rrect(0, 0, W_, H_, fill="#7b96e0", r=8)
    luna_title(c, 0, 0, W_, 30, "Minesweeper", active=False, size=13, icon="mine")
    c.rrect(4, 30, W_ - 4, H_ - 4, fill="#ece9d8")
    c.text((10, 40), "Game", c.font("r", 11), "#000000", anchor="lm"); c.text((48, 40), "Help", c.font("r", 11), "#000000", anchor="lm")
    px0, py0 = 4, 50
    c.rrect(px0, py0, W_ - 4, H_ - 4, fill="#c0c0c0")
    c.line((px0, py0 + 0.5), (W_ - 4, py0 + 0.5), "#ffffff", 3); c.line((px0 + 1, py0), (px0 + 1, H_ - 4), "#ffffff", 3)
    hx0, hy0, hw = 13, 60, 148 - 4
    hw = 146
    c.rrect(hx0, hy0, hx0 + hw, hy0 + 37, fill="#c0c0c0")
    c.line((hx0, hy0), (hx0 + hw, hy0), "#7b7b7b", 2); c.line((hx0, hy0), (hx0, hy0 + 37), "#7b7b7b", 2)
    c.line((hx0, hy0 + 37), (hx0 + hw, hy0 + 37), "#ffffff", 2); c.line((hx0 + hw, hy0), (hx0 + hw, hy0 + 37), "#ffffff", 2)

    def led(x0, val):
        c.rrect(x0, hy0 + 6, x0 + 41, hy0 + 31, fill="#000000")
        for i, ch in enumerate("%03d" % val):
            seg7(c, x0 + 2 + i * 13, hy0 + 8, ch)
    led(hx0 + 6, 7); led(hx0 + hw - 47, 42)
    sx = hx0 + hw / 2
    c.rrect(sx - 12, hy0 + 6, sx + 12, hy0 + 31, fill="#c0c0c0")
    c.line((sx - 12, hy0 + 6), (sx + 12, hy0 + 6), "#ffffff", 1.6); c.line((sx - 12, hy0 + 6), (sx - 12, hy0 + 31), "#ffffff", 1.6)
    c.line((sx - 12, hy0 + 31), (sx + 12, hy0 + 31), "#7b7b7b", 1.6); c.line((sx + 12, hy0 + 6), (sx + 12, hy0 + 31), "#7b7b7b", 1.6)
    c.ell(sx, hy0 + 18.5, 8.2, fill="#ffff00", outline="#000000", width=0.9)
    c.ell(sx - 3, hy0 + 16.5, 1.1, fill="#000000"); c.ell(sx + 3, hy0 + 16.5, 1.1, fill="#000000")
    c.line((sx - 4, hy0 + 21.5), (sx, hy0 + 23), "#000000", 1); c.line((sx, hy0 + 23), (sx + 4, hy0 + 21.5), "#000000", 1)
    gx0, gy0 = hx0, hy0 + 37 + 8
    c.rrect(gx0, gy0, gx0 + hw, gy0 + N * CELL + 6, fill="#7b7b7b")
    c.line((gx0, gy0 + N * CELL + 6), (gx0 + hw, gy0 + N * CELL + 6), "#ffffff", 3); c.line((gx0 + hw, gy0), (gx0 + hw, gy0 + N * CELL + 6), "#ffffff", 3)
    numc = {1: "#0000ff", 2: "#008000", 3: "#ff0000", 4: "#000080", 5: "#800000"}
    flags = sorted(mines)[:3]
    for r in range(N):
        for q in range(N):
            x0_, y0_ = gx0 + 3 + q * CELL, gy0 + 3 + r * CELL
            if (r, q) in rev:
                c.rrect(x0_, y0_, x0_ + CELL, y0_ + CELL, fill="#c0c0c0")
                c.line((x0_, y0_ + 0.5), (x0_ + CELL, y0_ + 0.5), "#7b7b7b", 1); c.line((x0_ + 0.5, y0_), (x0_ + 0.5, y0_ + CELL), "#7b7b7b", 1)
                n = near(r, q)
                if n:
                    c.text((x0_ + CELL / 2, y0_ + CELL / 2 + 0.5), str(n), c.font("lb", 13), numc.get(n, "#000000"), anchor="mm")
            else:
                c.rrect(x0_, y0_, x0_ + CELL, y0_ + CELL, fill="#c0c0c0")
                c.rrect(x0_, y0_, x0_ + CELL - 2, y0_ + 2, fill="#ffffff"); c.rrect(x0_, y0_, x0_ + 2, y0_ + CELL - 2, fill="#ffffff")
                c.rrect(x0_ + 2, y0_ + CELL - 2, x0_ + CELL, y0_ + CELL, fill="#7b7b7b"); c.rrect(x0_ + CELL - 2, y0_ + 2, x0_ + CELL, y0_ + CELL, fill="#7b7b7b")
                if (r, q) in flags:
                    c.poly([(x0_ + 8.5, y0_ + 3.5), (x0_ + 8.5, y0_ + 9), (x0_ + 4, y0_ + 6.2)], "#ff0000")
                    c.line((x0_ + 8.5, y0_ + 3.5), (x0_ + 8.5, y0_ + 12), "#000000", 1)
                    c.rrect(x0_ + 5, y0_ + 12, x0_ + 12, y0_ + 13.6, fill="#000000")
    paste_native(cv, c, x, y, u)


# ------------------------------------------------------------------ principal
def main():
    cv = Cv(RW, RH, S, bg=(0, 0, 0, 255))
    wallpaper(cv)
    minesweeper(cv, 24, 596)
    spotify(cv, 150, 586)
    wmp(cv)
    taskbar(cv)
    handle(cv)
    cv.im.convert("RGB").resize(OUT, Image.LANCZOS).save("skin_xp.png")
    thumb_png("thumb.png")
    vx, vy, vw, vh = 88, 146, 940, 750
    sy = int(round((SEEK_Y) * K))
    json.dump({"video": [vx, vy, vw, vh], "thumb_x": [int(round((TRK0 - 2) * K)), int(round((TRK1 - 34) * K))],
               "thumb_y": sy, "size": list(OUT)}, open("layout.json", "w"))
    print("ok", SEEK_Y, CTRL_Y)


if __name__ == "__main__":
    main()
