#!/usr/bin/env python3
"""Skin epoca 2008-2010: escriptori Windows Vista (Aero) + Internet Explorer 7 + pagina de YouTube 2008.
Pantalla 16:10 (1440x900, K=1). Genera bgv.png, winv.png i layout_v.json."""
import json, math, random, os
OUT = "."
ASSET_LOGO = "nostalgia_yt2008_logo.png"
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import nostalgia_wmp as skin_wmp
def hexc(h, a=255):
    h = h.lstrip("#")
    if len(h) == 3: h = "".join(c * 2 for c in h)
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)
skin_wmp.hexc = hexc
from nostalgia_wmp import Cv, grad, bez
W, H, S = 1440, 900, 2
FD = "/usr/share/fonts/truetype/liberation/LiberationSans-"
def F(sz, bold=False, it=False):
    st = "BoldItalic" if bold and it else "Bold" if bold else "Italic" if it else "Regular"
    return ImageFont.truetype(FD + st + ".ttf", int(round(sz * S)))

# ---------------------------------------------------------------- dades de la peça (es pot passar per JSON)
DATA = dict(artist="Technoboy", title="Next Dimensional World", year=2008, dur=222,
            channel="onedayonevibe", views="2,847,113", ratings="31,406",
            related=[("Brennan Heart - Remember Remember", "03:41", "hardstyle247", "4,320,087"),
                     ("Noisecontrollers - Faster 'N Further", "04:12", "QdanceTV", "3,040,581"),
                     ("Frontliner - Spacer", "03:58", "hardstylemaniac", "1,875,421"),
                     ("Coone - Words From The Gang", "04:05", "ScantraxxTV", "2,210,320")])

# ---------------------------------------------------------------- geometria (px de sortida)
WIN = (14, 10, 1426, 850)               # finestra
CLI = (22, 38, 1418, 842)               # area client
PG_Y = 108                              # inici de la pagina
CL, CR = 70, 1350                       # marges de contingut
WELL = (CL, 246, 928, 522)              # x, y, w, h del video (16:9)
CTRL_H = 27
SB = 1022                               # x de la columna lateral
TX0 = WELL[0] + 60
TX1 = WELL[0] + WELL[2] - 292
TY = WELL[1] + WELL[3] + CTRL_H / 2

# ---------------------------------------------------------------- fons: Aurora (aproximacio procedural)
def wallpaper():
    yy, xx = np.mgrid[0:H, 0:W].astype("float32")
    u = xx / W; v = yy / H
    d = np.clip((u * 0.8 + (1 - v) * 0.6) / 1.4, 0, 1)
    c0 = np.array([4, 52, 60], "float32"); c1 = np.array([10, 118, 98], "float32"); c2 = np.array([120, 214, 160], "float32")
    t = d[..., None]
    img = np.where(t < 0.6, c0 + (c1 - c0) * (t / 0.6), c1 + (c2 - c1) * ((t - 0.6) / 0.4))
    # cintes de llum
    g = Image.new("RGB", (W, H), (0, 0, 0)); dr = ImageDraw.Draw(g)
    for k, (a, b, wd, cc) in enumerate([(60, 6, 46, (200, 255, 235)), (120, 14, 26, (255, 255, 255)), (190, 22, 14, (170, 240, 255))]):
        pts = bez((W * 0.28, H * 1.02), (W * 0.52, H * 0.80 - a), (W * 0.78, H * 0.80 + a * 0.2), (W * 1.04, H * 0.46 - a * 0.3), 60)
        dr.line(pts, fill=cc, width=wd)
    g = g.filter(ImageFilter.GaussianBlur(24))
    img = np.clip(img + np.asarray(g).astype("float32") * 0.55, 0, 255)
    glow = np.exp(-(((xx - W * 0.86) / 330) ** 2 + ((yy - H * 0.80) / 170) ** 2))[..., None]
    img = np.clip(img + glow * np.array([120, 170, 150], "float32"), 0, 255)
    return Image.fromarray(img.astype("uint8"))

# ---------------------------------------------------------------- utilitats
def fit(d, text, font, maxw):
    if d.textlength(text, font=font) <= maxw: return text
    while text and d.textlength(text + "...", font=font) > maxw: text = text[:-1]
    return text.rstrip() + "..."

def ie_icon(d, cx, cy, r):
    d.ellipse([(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S], fill=hexc("#2b7fd8"), outline=hexc("#0d4a9a"), width=S)
    d.ellipse([(cx - r * .55) * S, (cy - r * .55) * S, (cx + r * .55) * S, (cy + r * .55) * S], fill=hexc("#7fb8f0"))
    d.ellipse([(cx - r * .3) * S, (cy - r * .3) * S, (cx + r * .3) * S, (cy + r * .3) * S], fill=hexc("#ffffff"))
    d.arc([(cx - r * 1.25) * S, (cy - r * .6) * S, (cx + r * 1.25) * S, (cy + r * .6) * S], 200, 340, fill=hexc("#f2c230"), width=int(S * 1.6))

def vista_orb(cv, cx, cy, r):
    d = ImageDraw.Draw(cv.im)
    d.ellipse([(cx - r - 1.5) * S, (cy - r - 1.5) * S, (cx + r + 1.5) * S, (cy + r + 1.5) * S], fill=hexc("#0a1418", 220))
    cv.ell(cx, cy, r, fill="#1f6cc0")
    g = grad(int(2 * r * S), int(2 * r * S), [(0, "#7cc4ff"), (0.45, "#2f86dc"), (1, "#0c3f8c")])
    m = Image.new("L", g.size, 0); ImageDraw.Draw(m).ellipse([0, 0, g.size[0] - 1, g.size[1] - 1], fill=255)
    cv.im.paste(g, (int((cx - r) * S), int((cy - r) * S)), m)
    hl = Image.new("RGBA", cv.im.size, (0, 0, 0, 0))
    ImageDraw.Draw(hl).ellipse([(cx - r * .78) * S, (cy - r * .95) * S, (cx + r * .78) * S, (cy - r * .05) * S], fill=(255, 255, 255, 70))
    cv.im.alpha_composite(hl.filter(ImageFilter.GaussianBlur(S * 0.8)))
    # bandera Windows
    for dx, dy, col in [(-7.5, -8, "#f25022"), (0.5, -9.5, "#7fba00"), (-8.5, 0.5, "#00a4ef"), (-0.5, -1, "#ffb900")]:
        cv.rrect(cx + dx, cy + dy, cx + dx + 7.8, cy + dy + 8.2, fill=col, r=1.6)

def star(d, cx, cy, r, fill):
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5; rr = r if i % 2 == 0 else r * 0.42
        pts.append(((cx + rr * math.cos(a)) * S, (cy + rr * math.sin(a)) * S))
    d.polygon(pts, fill=hexc(fill))

# ---------------------------------------------------------------- construccio
def build():
    wp = wallpaper(); wp.save(os.path.join(OUT, "bgv.png"))
    cv = Cv(W, H, S, bg=(0, 0, 0, 0))
    d = ImageDraw.Draw(cv.im)
    x0, y0, x1, y1 = WIN
    # ombra de la finestra
    sh = Image.new("RGBA", cv.im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([(x0 + 2) * S, (y0 + 6) * S, (x1 + 2) * S, (y1 + 8) * S], radius=9 * S, fill=(0, 0, 0, 120))
    cv.im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(9 * S)))
    # marc Aero: fons borros + blanc
    big = wp.resize((W * S, H * S), Image.LANCZOS).filter(ImageFilter.GaussianBlur(10 * S))
    glass = Image.blend(big, Image.new("RGB", big.size, (225, 245, 240)), 0.38)
    fm = Image.new("L", cv.im.size, 0); ImageDraw.Draw(fm).rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], radius=8 * S, fill=255)
    cv.im.paste(glass, (0, 0), fm)
    d.rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], radius=8 * S, outline=hexc("#0c2a30", 235), width=S)
    d.rounded_rectangle([(x0 + 1) * S, (y0 + 1) * S, (x1 - 1) * S, (y1 - 1) * S], radius=7 * S, outline=hexc("#ffffff", 150), width=S)
    # titol
    ie_icon(d, x0 + 16, y0 + 14, 7.5)
    ttl = "YouTube - %s - %s - Windows Internet Explorer" % (DATA["artist"], DATA["title"])
    ft = F(13)
    ttl = fit(d, ttl, ft, 900)
    for ox, oy in [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, 1)]:
        d.text(((x0 + 34 + ox) * S, (y0 + 7 + oy) * S), ttl, font=ft, fill=hexc("#ffffff", 150))
    d.text(((x0 + 34) * S, (y0 + 7) * S), ttl, font=ft, fill=hexc("#101820"))
    # botons de finestra
    bx = x1 - 6
    for kind, wd in [("close", 46), ("max", 28), ("min", 28)]:
        bx0 = bx - wd
        if kind == "close":
            cv.grad_rect(bx0, y0 + 2, bx, y0 + 20, [(0, "#e8a49a"), (0.45, "#d0402e"), (0.55, "#b81f10"), (1, "#d8553f")], r=4)
        else:
            cv.grad_rect(bx0, y0 + 2, bx, y0 + 20, [(0, "#f2f8fb"), (0.5, "#bcd0d8"), (0.55, "#8fb0bc"), (1, "#c9dde4")], r=4)
        cv.rrect(bx0, y0 + 2, bx, y0 + 20, outline="#27434c", r=4, width=0.9)
        cx, cy = (bx0 + bx) / 2, y0 + 11
        c = "#ffffff" if kind == "close" else "#1b2f36"
        if kind == "close":
            cv.line((cx - 5, cy - 4), (cx + 5, cy + 4), c, 2.2); cv.line((cx - 5, cy + 4), (cx + 5, cy - 4), c, 2.2)
        elif kind == "max":
            cv.rrect(cx - 5, cy - 4, cx + 5, cy + 4, outline=c, width=1.6, r=0.5)
        else:
            cv.rrect(cx - 4.5, cy + 2, cx + 4.5, cy + 4.5, fill=c)
        bx = bx0 - 1
    # area client
    cx0, cy0, cx1, cy1 = CLI
    d.rectangle([cx0 * S, cy0 * S, cx1 * S, cy1 * S], fill=hexc("#ffffff"))
    d.rectangle([(cx0 - 1) * S, (cy0 - 1) * S, (cx1 + 1) * S, (cy1 + 1) * S], outline=hexc("#40525a"), width=S)
    # barra IE7 (fila 1)
    cv.grad_rect(cx0, cy0, cx1, cy0 + 40, [(0, "#eef3f8"), (0.5, "#dde7f0"), (1, "#cdd9e6")])
    cv.ell(48, cy0 + 20, 15, fill="#6a8aa5"); cv.ell(48, cy0 + 20, 13.6, fill="#2d7fd6")
    g = grad(26, 14, [(0, "#a8d4ff"), (1, "#2d7fd6")]); cv.im.paste(g.resize((52, 28)), (int(35 * S), int((cy0 + 7) * S)), None) if False else None
    cv.poly([(42, cy0 + 20), (51, cy0 + 14), (51, cy0 + 17.5), (55, cy0 + 17.5), (55, cy0 + 22.5), (51, cy0 + 22.5), (51, cy0 + 26)], "#ffffff")
    cv.ell(80, cy0 + 20, 15, fill="#8d9eb0"); cv.ell(80, cy0 + 20, 13.6, fill="#9db7d3")
    cv.poly([(88, cy0 + 20), (79, cy0 + 14), (79, cy0 + 17.5), (75, cy0 + 17.5), (75, cy0 + 22.5), (79, cy0 + 22.5), (79, cy0 + 26)], "#f4f8fc")
    cv.rrect(106, cy0 + 8, 1100, cy0 + 32, fill="#ffffff", outline="#7a8fa3", r=3, width=1)
    ie_icon(d, 119, cy0 + 20, 6.5)
    d.text((134 * S, (cy0 + 20) * S), "http://www.youtube.com/watch?v=" + "x7Gh2Qk9LmA", font=F(13), fill=hexc("#1c1c1c"), anchor="lm")
    cv.line((1062, cy0 + 12), (1062, cy0 + 28), "#c5d0dc", 1)
    cv.ell(1076, cy0 + 20, 7.5, fill="#4bb04b", outline="#2c7a2c"); cv.poly([(1073, cy0 + 20), (1079, cy0 + 16), (1079, cy0 + 24)], "#ffffff")
    cv.ell(1092, cy0 + 20, 7, fill="#d84a3a", outline="#8c261a"); cv.line((1089.5, cy0 + 17.5), (1094.5, cy0 + 22.5), "#ffffff", 1.6); cv.line((1089.5, cy0 + 22.5), (1094.5, cy0 + 17.5), "#ffffff", 1.6)
    cv.rrect(1112, cy0 + 8, 1405, cy0 + 32, fill="#ffffff", outline="#7a8fa3", r=3, width=1)
    d.text((1124 * S, (cy0 + 20) * S), "Live Search", font=F(13, it=True), fill=hexc("#8a8a8a"), anchor="lm")
    cv.ell(1385, cy0 + 19, 5.5, outline="#34608f", width=2); cv.line((1389, cy0 + 23), (1394, cy0 + 28), "#34608f", 2.4)
    # fila 2: favorits + pestanya + barra d'ordres
    r2 = cy0 + 40
    cv.grad_rect(cx0, r2, cx1, r2 + 28, [(0, "#dfe9f4"), (1, "#c4d3e4")])
    star(d, 40, r2 + 14, 8.5, "#e8b414"); d.text((54 * S, (r2 + 14) * S), "Favorites", font=F(12.5), fill=hexc("#223"), anchor="lm")
    tab_t = fit(d, "YouTube - %s - %s" % (DATA["artist"], DATA["title"]), F(12.5), 380)
    cv.grad_rect(150, r2 + 3, 580, r2 + 28, [(0, "#ffffff"), (1, "#eef3f9")], r=4, corners=(1, 1, 0, 0))
    cv.rrect(150, r2 + 3, 580, r2 + 28, outline="#7f93a8", r=4, width=1)
    ie_icon(d, 164, r2 + 15.5, 6); d.text((178 * S, (r2 + 15.5) * S), tab_t, font=F(12.5), fill=hexc("#111"), anchor="lm")
    cv.grad_rect(586, r2 + 8, 612, r2 + 28, [(0, "#d3deec"), (1, "#bccbde")], r=3, corners=(1, 1, 0, 0)); cv.rrect(586, r2 + 8, 612, r2 + 28, outline="#8da0b6", r=3, width=1)
    for i, (lab, wd) in enumerate([("Home", 70), ("Feeds", 68), ("Print", 62), ("Page", 64), ("Tools", 66)]):
        xx = 1005 + i * 74
        cv.rrect(xx, r2 + 6, xx + 14, r2 + 21, fill=["#5c9ad8", "#f09a2a", "#8a95a3", "#7fa3d0", "#8a95a3"][i], r=2)
        d.text(((xx + 20) * S, (r2 + 14) * S), lab, font=F(12), fill=hexc("#1d2430"), anchor="lm")
    cv.line((cx0, r2 + 28), (cx1, r2 + 28), "#9fb0c4", 1)
    # --- pagina (YouTube 2008)
    cv.rrect(1402, PG_Y, cx1, cy1, fill="#f0f0f0")
    cv.rrect(1404, PG_Y + 18, cx1 - 2, PG_Y + 300, fill="#d6d6d6", r=2); cv.rrect(1404, PG_Y + 18, cx1 - 2, PG_Y + 300, outline="#a8a8a8", r=2, width=0.8)
    cv.poly([(1410, PG_Y + 11), (1414, PG_Y + 5), (1418, PG_Y + 11)][:3], "#7a7a7a") if False else None
    # logo (retall de la captura real de referencia)
    lg = Image.open(ASSET_LOGO).convert("RGB")
    lh = 68; lw = int(round(lg.width * lh / lg.height))
    cv.im.paste(lg.resize((lw * S, lh * S), Image.LANCZOS), (int((CL - 4) * S), int((PG_Y - 1) * S)))
    # enllacos superiors
    lx = CR
    for i, t in enumerate(["Sign Up", "My Account", "History", "Help", "Log In", "Site:"][::-1]):
        f = F(13, bold=(t == "Sign Up"))
        wlen = d.textlength(t, font=f) / S
        d.text(((lx - wlen) * S, (PG_Y + 6) * S), t, font=f, fill=hexc("#1a3fb8"))
        d.line([((lx - wlen) * S, (PG_Y + 23) * S), (lx * S, (PG_Y + 23) * S)], fill=hexc("#1a3fb8"), width=S) if t != "Site:" else None
        lx -= wlen + 14
        if i < 5: d.text(((lx + 4) * S, (PG_Y + 6) * S), "|", font=F(13), fill=hexc("#444"))
    # pestanyes
    tabx = CL + 150
    for i, t in enumerate(["Videos", "Categories", "Channels", "Community"]):
        wd = 96 if i != 1 else 100
        if i == 0:
            cv.grad_rect(tabx, PG_Y + 38, tabx + wd, PG_Y + 66, [(0, "#f4f4f4"), (1, "#d8d8d8")], r=3, corners=(1, 1, 0, 0)); cv.rrect(tabx, PG_Y + 38, tabx + wd, PG_Y + 66, outline="#bdbdbd", r=3, width=0.8)
            col = "#111"
        else:
            cv.grad_rect(tabx, PG_Y + 38, tabx + wd, PG_Y + 66, [(0, "#e4ecfb"), (1, "#a9c0ee")], r=3, corners=(1, 1, 0, 0)); cv.rrect(tabx, PG_Y + 38, tabx + wd, PG_Y + 66, outline="#8da6dc", r=3, width=0.8)
            col = "#1a3fb8"
        d.text(((tabx + wd / 2) * S, (PG_Y + 52) * S), t, font=F(14, True), fill=hexc(col), anchor="mm")
        tabx += wd + 8
    cv.ell(CR - 108, PG_Y + 49, 10, fill="#8c8c8c"); cv.poly([(CR - 112, PG_Y + 53), (CR - 106, PG_Y + 47), (CR - 109, PG_Y + 47), (CR - 109, PG_Y + 44), (CR - 103, PG_Y + 44), (CR - 103, PG_Y + 50)], "#ffffff")
    d.text(((CR - 92) * S, (PG_Y + 49) * S), "Upload", font=F(14, True), fill=hexc("#1a3fb8"), anchor="lm")
    # franja de cerca
    cv.grad_rect(CL, PG_Y + 68, CR, PG_Y + 94, [(0, "#d5d5d5"), (1, "#b9b9b9")], r=9)
    cv.rrect(CL + 330, PG_Y + 72, CL + 740, PG_Y + 90, fill="#ffffff", outline="#a6a6a6", r=1)
    cv.rrect(CL + 750, PG_Y + 71, CL + 800, PG_Y + 91, fill="#f2f2f2", outline="#9d9d9d", r=2)
    d.text(((CL + 775) * S, (PG_Y + 81) * S), "Search", font=F(13), fill=hexc("#222"), anchor="mm")
    d.text(((CR - 78) * S, (PG_Y + 82) * S), "Google", font=F(20, it=True), fill=hexc("#8a8a8a"), anchor="mm")
    d.text(((CR - 134) * S, (PG_Y + 81) * S), "powered by", font=F(9.5, it=True), fill=hexc("#8e8e8e"), anchor="mm")
    # titol del video
    d.text((CL * S, (PG_Y + 100) * S), fit(d, "%s - %s" % (DATA["artist"], DATA["title"]), F(27, True), 1270), font=F(27, True), fill=hexc("#0a0a0a"))
    # pou del video + barra de control
    wx, wy, ww, wh = WELL
    cv.rrect(wx, wy, wx + ww, wy + wh, fill="#000000")
    cv.grad_rect(wx, wy + wh, wx + ww, wy + wh + CTRL_H, [(0, "#e8e8e8"), (0.5, "#cfcfcf"), (1, "#b5b5b5")])
    cv.rrect(wx, wy + wh + 0, wx + ww, wy + wh + CTRL_H, outline="#7c7c7c", width=1)
    cv.rrect(wx + 12, wy + wh + 6, wx + 18, wy + wh + 21, fill="#222"); cv.rrect(wx + 22, wy + wh + 6, wx + 28, wy + wh + 21, fill="#222")
    cv.line((wx + 40, wy + wh + 4), (wx + 40, wy + wh + 23), "#9a9a9a", 1)
    # solc de la barra de progres (la part vermella i el punt es dibuixen dinamicament)
    cv.rrect(TX0, TY - 5, TX1, TY + 5, fill="#a9a9a9", outline="#8c8c8c", r=1, width=1)
    # icones dreta
    ix = wx + ww - 222
    d.text((ix * S, TY * S + 0), "", font=F(10))
    cv.poly([(wx + ww - 168, TY - 3), (wx + ww - 162, TY - 3), (wx + ww - 155, TY - 8), (wx + ww - 155, TY + 8), (wx + ww - 162, TY + 3), (wx + ww - 168, TY + 3)], "#2a2a2a")
    for k in range(3): cv.line((wx + ww - 151 + k * 3, TY - 3 - k), (wx + ww - 151 + k * 3, TY + 3 + k), "#555", 1)
    cv.rrect(wx + ww - 135, TY - 9, wx + ww - 103, TY + 9, fill="#333", r=4); d.text(((wx + ww - 119) * S, TY * S), "HQ", font=F(13, True), fill=hexc("#ffffff"), anchor="mm")
    cv.rrect(wx + ww - 94, TY - 9, wx + ww - 58, TY + 9, fill="#cfcfcf", outline="#7b7b7b", r=4); cv.rrect(wx + ww - 88, TY - 4, wx + ww - 80, TY + 5, fill="#333")
    cv.rrect(wx + ww - 50, TY - 9, wx + ww - 12, TY + 9, fill="#2d2d2d", r=4); cv.poly([(wx + ww - 38, TY + 3), (wx + ww - 31, TY - 4), (wx + ww - 24, TY + 3)], "#f2f2f2")
    # valoracio
    ry = wy + wh + CTRL_H + 8
    cv.rrect(wx, ry, wx + ww, ry + 34, fill="#fafafa", outline="#cfcfcf", width=1.4)
    d.text(((wx + 10) * S, (ry + 17) * S), "Rate:", font=F(24, True), fill=hexc("#0a0a0a"), anchor="lm")
    for k in range(5): star(d, wx + 112 + k * 24, ry + 17, 10.5, "#d6361e")
    d.text(((wx + 250) * S, (ry + 17) * S), "%s ratings" % DATA["ratings"], font=F(15), fill=hexc("#6c6c6c"), anchor="lm")
    d.text(((wx + ww - 10) * S, (ry + 17) * S), "Views: %s" % DATA["views"], font=F(24, True), fill=hexc("#0a0a0a"), anchor="rm")
    # columna lateral
    cv.rrect(SB, 246, CR, 374, fill="#f1f1f1", outline="#cfcfcf", width=1)
    cv.rrect(SB + 10, 256, SB + 66, 312, fill="#2b3a4a", outline="#888", width=1)
    cv.grad_rect(SB + 12, 258, SB + 64, 310, [(0, "#4b6a85"), (1, "#16222e")])
    d.text(((SB + 38) * S, (283) * S), "ODOV", font=F(15, True), fill=hexc("#e9f2ff"), anchor="mm")
    d.text(((SB + 78) * S, 262) if False else ((SB + 78) * S, 266 * S), "From: ", font=F(14), fill=hexc("#777"))
    d.text(((SB + 78 + d.textlength("From: ", font=F(14)) / S) * S, 266 * S), DATA["channel"], font=F(14, True), fill=hexc("#1a3fb8"))
    d.text(((SB + 78) * S, 288 * S), "Joined: 1 year ago", font=F(13), fill=hexc("#777"))
    d.text(((SB + 78) * S, 308 * S), "Videos: 8", font=F(13), fill=hexc("#777"))
    cv.grad_rect(SB + 236, 280, SB + 316, 306, [(0, "#ffe27a"), (1, "#f2b824")], r=3); cv.rrect(SB + 236, 280, SB + 316, 306, outline="#d9a014", r=3, width=1)
    d.text(((SB + 276) * S, 293 * S), "Subscribe", font=F(13, True), fill=hexc("#6a4200"), anchor="mm")
    cv.line((SB + 8, 322), (CR - 8, 322), "#d9d9d9", 1)
    month = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
    rnd = random.Random(DATA["artist"] + DATA["title"])
    d.text(((SB + 10) * S, 334 * S), "Added: ", font=F(13), fill=hexc("#777"))
    d.text(((SB + 10 + d.textlength("Added: ", font=F(13)) / S) * S, 334 * S), "%s %d, %d" % (rnd.choice(month), rnd.randint(1, 28), DATA["year"]), font=F(13, True), fill=hexc("#111"))
    d.text(((SB + 10) * S, 352 * S), fit(d, "ODOV | Hardstyle Nostalgia", F(12.5), 312), font=F(12.5), fill=hexc("#111"))
    # relacionats
    cv.poly([(SB + 2, 386), (SB + 2, 398), (SB + 8, 392)], "#555")
    d.text(((SB + 18) * S, 392 * S), "More From: " + DATA["channel"], font=F(17, True), fill=hexc("#0a0a0a"), anchor="lm")
    cv.poly([(SB + 1, 416), (SB + 13, 416), (SB + 7, 424)], "#555")
    d.text(((SB + 18) * S, 421 * S), "Related Videos", font=F(18, True), fill=hexc("#0a0a0a"), anchor="lm")
    cv.rrect(SB + 266, 410, SB + 296, 430, fill="#efefef", outline="#bbb", r=2); cv.rrect(SB + 296, 410, SB + 324, 430, fill="#e2e2e2", outline="#bbb", r=2)
    cv.rrect(SB, 436, CR, 790, fill="#ffffff", outline="#c9c9c9", width=1)
    iy = 442
    cols = [("#3a2d2a", "#8b6f58"), ("#1d2d44", "#5a7aa0"), ("#2d1f33", "#9a5a7a"), ("#243b2a", "#7aa070")]
    for i, (name, dur, ch, vw) in enumerate(DATA["related"][:4]):
        th = grad(98, 70, [(0, cols[i % 4][1]), (1, cols[i % 4][0])])
        cv.im.paste(th.resize((98 * S, 70 * S)), (int((SB + 10) * S), int(iy * S)))
        cv.rrect(SB + 10, iy, SB + 108, iy + 70, outline="#9a9a9a", width=1)
        cv.rrect(SB + 14, iy + 52, SB + 30, iy + 66, fill="#e8e8e8", outline="#999", r=2); cv.line((SB + 22, iy + 55), (SB + 22, iy + 63), "#555", 1.6); cv.line((SB + 18, iy + 59), (SB + 26, iy + 59), "#555", 1.6)
        tf = F(14, True)
        words = name.split(); line1, line2 = "", ""
        for wd_ in words:
            if d.textlength((line1 + " " + wd_).strip(), font=tf) / S <= 200 and not line2: line1 = (line1 + " " + wd_).strip()
            else: line2 = (line2 + " " + wd_).strip()
        d.text(((SB + 118) * S, (iy + 2) * S), line1, font=tf, fill=hexc("#1a3fb8"))
        yy_ = iy + 20
        if line2:
            d.text(((SB + 118) * S, yy_ * S), fit(d, line2, tf, 200), font=tf, fill=hexc("#1a3fb8")); yy_ += 19
        d.text(((SB + 118) * S, yy_ * S), dur + " ", font=F(12.5), fill=hexc("#111"))
        xx_ = SB + 118 + d.textlength(dur + " ", font=F(12.5)) / S
        d.text((xx_ * S, yy_ * S), "From: ", font=F(12.5, True), fill=hexc("#111")); xx_ += d.textlength("From: ", font=F(12.5, True)) / S
        d.text((xx_ * S, yy_ * S), ch, font=F(12.5), fill=hexc("#1a3fb8"))
        d.text(((SB + 118) * S, (yy_ + 17) * S), "Views: " + vw, font=F(12.5), fill=hexc("#111"))
        iy += 86
        if i < 3: cv.line((SB + 10, iy - 8), (CR - 18, iy - 8), "#dcdcdc", 1)
    cv.rrect(CR - 12, 438, CR - 2, 786, fill="#f3f3f3", outline="#d4d4d4", width=0.8); cv.rrect(CR - 11, 470, CR - 3, 600, fill="#c8c8c8", outline="#9a9a9a", r=3, width=0.8)
    # --- barra de tasques Vista
    ty0 = 860
    cv.grad_rect(0, ty0, W, H, [(0, "#4c5c5c"), (0.08, "#2c3838"), (0.5, "#18201f"), (0.52, "#0b1110"), (1, "#0e1514")])
    cv.line((0, ty0 + 0.5), (W, ty0 + 0.5), "#97aeb0", 1)
    cv.line((0, ty0 + 1.5), (W, ty0 + 1.5), "#3b4a4b", 1)
    vista_orb(cv, 30, ty0 + 21, 21)
    ie_icon(d, 84, ty0 + 21, 11); cv.rrect(106, ty0 + 9, 128, ty0 + 31, fill="#e8b22c", r=3); cv.rrect(138, ty0 + 9, 160, ty0 + 31, fill="#6a9ad6", r=3)
    cv.grad_rect(184, ty0 + 5, 520, ty0 + 38, [(0, "#8fa9b0"), (0.5, "#4a6168"), (0.52, "#2c4047"), (1, "#42595f")], r=4)
    cv.rrect(184, ty0 + 5, 520, ty0 + 38, outline="#b9d0d5", r=4, width=1)
    ie_icon(d, 202, ty0 + 21.5, 8.5)
    d.text((218 * S, (ty0 + 21.5) * S), fit(d, "YouTube - %s - %s" % (DATA["artist"], DATA["title"]), F(13), 290), font=F(13), fill=hexc("#ffffff"), anchor="lm")
    for k, c in enumerate(["#9fb4b6", "#7aa0c8", "#c8c8c8", "#e0a030", "#78b078", "#a0a0d0"]):
        cv.rrect(1212 + k * 24, ty0 + 14, 1212 + k * 24 + 15, ty0 + 29, fill=c, r=3)
    d.text(((W - 14) * S, (ty0 + 21) * S), "1:18 PM", font=F(14), fill=hexc("#ffffff"), anchor="rm")
    img = cv.im.resize((W, H), Image.LANCZOS)
    img.save(os.path.join(OUT, "winv.png"))
    wx, wy, ww, wh = WELL
    json.dump({"video": [wx, wy, ww, wh], "tx": [TX0, TX1], "ty": TY, "size": [W, H], "ctrl_h": CTRL_H,
               "time_x": TX1 + 12, "dur": DATA["dur"]}, open(os.path.join(OUT, "layout_v.json"), "w"))
    print("ok")

def render(data, outdir, logo):
    global DATA, OUT, ASSET_LOGO
    DATA = dict(DATA); DATA.update(data); OUT = outdir; ASSET_LOGO = logo
    os.makedirs(outdir, exist_ok=True)
    build()
    return os.path.join(outdir, "layout_v.json")
