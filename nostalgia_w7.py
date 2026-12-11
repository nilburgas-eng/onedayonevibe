#!/usr/bin/env python3
"""Skin 2011-2013: Windows 7 (Aero) + Chrome + YouTube 2012 (barra negra de Google). Pantalla 16:9 1280x720 (K=1)."""
import json, math, random, sys, os
OUT = "."
ASSET_LOGO = "nostalgia_yt2012_logo.png"
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import nostalgia_wmp as skin_wmp
def hexc(h, a=255):
    h = h.lstrip("#")
    if len(h) == 3: h = "".join(c * 2 for c in h)
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)
skin_wmp.hexc = hexc
from nostalgia_wmp import Cv, grad
W, H, S = 1280, 720, 2
FD = "/usr/share/fonts/truetype/liberation/LiberationSans-"
def F(sz, bold=False, it=False):
    st = "BoldItalic" if bold and it else "Bold" if bold else "Italic" if it else "Regular"
    return ImageFont.truetype(FD + st + ".ttf", int(round(sz * S)))
DATA = dict(artist="Headhunterz", title="Dragonborn", year=2012, dur=225, channel="onedayonevibe", views="2,847,113",
            likes="31,406", dislikes="402",
            related=[("Wildstylez ft. Niels Geusebroek - Year Of Summer", "4:12", "QdanceTV", "3,040,581"),
                     ("Brennan Heart & Wildstylez - Lose My Mind", "3:58", "hardstyle247", "4,320,087"),
                     ("Coone - Partystarter", "4:05", "ScantraxxTV", "1,875,421"),
                     ("Frontliner - Symbols", "3:41", "hardstylemaniac", "2,210,320"),
                     ("D-Block & S-te-Fan - Loopmachine", "4:20", "QdanceTV", "1,104,982"),
                     ("Toneshifterz - R.A.W.", "4:33", "hardstyle247", "987,410")])
WELL = (56, 146, 800, 450); CTRL_H = 30
BX0, BX1 = WELL[0], WELL[0] + WELL[2]; BY = WELL[1] + WELL[3] + 2
TIME_X = WELL[0] + 84; TIME_Y = WELL[1] + WELL[3] + 17 + 2
def fit(d, text, font, maxw):
    if d.textlength(text, font=font) / S <= maxw: return text
    while text and d.textlength(text + "...", font=font) / S > maxw: text = text[:-1]
    return text.rstrip() + "..."
def build():
    cv = Cv(W, H, S, bg=(255, 255, 255, 255)); d = ImageDraw.Draw(cv.im)
    # pagina
    cv.rrect(0, 70, W, 680, fill="#f9f9f9")
    # --- Chrome: franja de pestanyes
    cv.grad_rect(0, 0, W, 34, [(0, "#bccbe3"), (1, "#a9bbd6")])
    cv.grad_rect(8, 6, 250, 34, [(0, "#f6f8fb"), (1, "#e9eef5")], r=6, corners=(1, 1, 0, 0)); cv.rrect(8, 6, 250, 34, outline="#6f819b", r=6, width=1)
    cv.rrect(16, 13, 30, 25, fill="#d62118", r=2); cv.poly([(21, 15.5), (21, 22.5), (27, 19)], "#fff")
    d.text((38 * S, 20 * S), fit(d, "%s - %s - YouTube" % (DATA["artist"], DATA["title"]), F(12), 188), font=F(12), fill=hexc("#1c1c1c"), anchor="lm")
    d.text((236 * S, 20 * S), "x", font=F(12), fill=hexc("#555"), anchor="mm")
    cv.grad_rect(256, 10, 340, 34, [(0, "#cbd7ea"), (1, "#b6c6de")], r=6, corners=(1, 1, 0, 0)); cv.rrect(256, 10, 340, 34, outline="#8497b3", r=6, width=1)
    d.text((268 * S, 22 * S), "New Tab", font=F(12), fill=hexc("#333"), anchor="lm")
    cv.rrect(346, 13, 366, 28, fill="#c7d4e8", outline="#8497b3", r=3)
    d.text((356 * S, 20.5 * S), "+", font=F(13, True), fill=hexc("#445"), anchor="mm")
    # botons de finestra (Aero)
    bx = W - 4
    for kind, wd in [("close", 46), ("max", 28), ("min", 28)]:
        bx0 = bx - wd
        if kind == "close": cv.grad_rect(bx0, 0, bx, 20, [(0, "#e8a49a"), (0.45, "#d0402e"), (0.55, "#b81f10"), (1, "#d8553f")], r=4, corners=(0, 0, 1, 1))
        else: cv.grad_rect(bx0, 0, bx, 20, [(0, "#f2f8fb"), (0.5, "#c9d9e4"), (0.55, "#9fb7c6"), (1, "#d2e1ea")], r=4, corners=(0, 0, 1, 1))
        cx, cy = (bx0 + bx) / 2, 9.5
        c = "#ffffff" if kind == "close" else "#22303a"
        if kind == "close": cv.line((cx - 5, cy - 4), (cx + 5, cy + 4), c, 2.2); cv.line((cx - 5, cy + 4), (cx + 5, cy - 4), c, 2.2)
        elif kind == "max": cv.rrect(cx - 5, cy - 4, cx + 5, cy + 4, outline=c, width=1.6, r=0.5)
        else: cv.rrect(cx - 4.5, cy + 2, cx + 4.5, cy + 4.5, fill=c)
        bx = bx0 - 1
    # --- barra d'eines Chrome
    cv.grad_rect(0, 34, W, 70, [(0, "#f1f4f9"), (1, "#dfe6f0")])
    cv.line((0, 69.5), (W, 69.5), "#8d9db4", 1)
    for cx, kind in [(24, "back"), (56, "fwd"), (88, "rel")]:
        cv.ell(cx, 52, 12, fill="#dde4ee", outline="#95a5bb", width=1)
        c = "#4a5a70" if kind != "fwd" else "#9aa8bb"
        if kind == "back": cv.poly([(cx - 6, 52), (cx, 46.5), (cx, 49.5), (cx + 5, 49.5), (cx + 5, 54.5), (cx, 54.5), (cx, 57.5)], c)
        elif kind == "fwd": cv.poly([(cx + 6, 52), (cx, 46.5), (cx, 49.5), (cx - 5, 49.5), (cx - 5, 54.5), (cx, 54.5), (cx, 57.5)], c)
        else: d.arc([(cx - 5) * S, 47 * S, (cx + 5) * S, 57 * S], 40, 330, fill=hexc(c), width=int(2 * S)); cv.poly([(cx + 4, 45), (cx + 7, 51), (cx + 1, 50)], c)
    cv.rrect(110, 40, 1196, 64, fill="#ffffff", outline="#8d9db4", r=3)
    cv.rrect(118, 46, 128, 58, fill="#3f9b3f", r=2); d.text((140 * S, 52 * S), "https://www.youtube.com/watch?v=Zp3kQ0xA9Lc", font=F(13), fill=hexc("#1c1c1c"), anchor="lm")
    pts = []
    for k in range(10):
        a = -math.pi / 2 + k * math.pi / 5; rr = 7.5 if k % 2 == 0 else 3.2
        pts.append(((1175 + rr * math.cos(a)) * S, (52 + rr * math.sin(a)) * S))
    d.polygon(pts, outline=hexc("#8a8a8a"), width=S)
    cv.rrect(1232, 42, 1252, 46, fill="#4a5a70"); cv.rrect(1232, 49, 1252, 53, fill="#4a5a70"); cv.rrect(1232, 56, 1252, 60, fill="#4a5a70")
    # --- barra negra de Google
    cv.grad_rect(0, 70, W, 98, [(0, "#2b2b2b"), (1, "#000000")])
    items = ["+You", "Search", "Images", "Maps", "Play", "YouTube", "News", "Gmail", "Drive", "Calendar", "More"]
    x = 36
    for it in items:
        f = F(12.5, bold=(it == "YouTube"))
        d.text((x * S, 84 * S), it, font=f, fill=hexc("#ffffff" if it == "YouTube" else "#c8c8c8"), anchor="lm")
        if it == "More": cv.poly([(x + d.textlength(it, font=f) / S + 5, 82), (x + d.textlength(it, font=f) / S + 12, 82), (x + d.textlength(it, font=f) / S + 8.5, 87)], "#c8c8c8")
        x += d.textlength(it, font=f) / S + 22
    cv.grad_rect(1176, 73, 1250, 95, [(0, "#4d90fe"), (1, "#357ae8")], r=2); d.text((1213 * S, 84 * S), "Sign in", font=F(12.5, True), fill=hexc("#ffffff"), anchor="mm")
    # --- capcalera YouTube
    cv.rrect(0, 98, W, 140, fill="#f1f1f1"); cv.line((0, 139.5), (W, 139.5), "#dcdcdc", 1)
    lg = Image.open(ASSET_LOGO).convert("RGB")
    la = np.asarray(lg).astype("float32"); lo = la.min(axis=2, keepdims=True)
    k = np.clip((lo - 175) / 60.0, 0, 1)
    la = la * (1 - k) + np.array([241, 241, 241], "float32") * k
    lg = Image.fromarray(la.astype("uint8")); lw = 88; lh = int(lg.height * lw / lg.width)
    cv.im.paste(lg.resize((lw * S, lh * S), Image.LANCZOS), (int(34 * S), int((119 - lh / 2) * S)))
    cv.rrect(150, 106, 680, 132, fill="#ffffff", outline="#c6c6c6", r=1)
    cv.grad_rect(680, 106, 724, 132, [(0, "#fcfcfc"), (1, "#ececec")], r=1); cv.rrect(680, 106, 724, 132, outline="#c6c6c6", r=1)
    cv.ell(700, 118, 6, outline="#444", width=2); cv.line((704, 122), (709, 127), "#444", 2.4)
    cv.grad_rect(1090, 106, 1184, 132, [(0, "#fcfcfc"), (1, "#ececec")], r=2); cv.rrect(1090, 106, 1184, 132, outline="#c6c6c6", r=2)
    d.text((1126 * S, 119 * S), "Upload", font=F(12.5, True), fill=hexc("#333"), anchor="mm")
    cv.line((1160, 106), (1160, 132), "#d0d0d0", 1); cv.poly([(1166, 117), (1176, 117), (1171, 123)], "#555")
    # --- reproductor
    wx, wy, ww, wh = WELL
    cv.rrect(wx, wy, wx + ww, wy + wh, fill="#000000")
    cv.grad_rect(wx, wy + wh, wx + ww, wy + wh + CTRL_H, [(0, "#2a2a2a"), (1, "#0e0e0e")])
    cv.rrect(BX0, BY - 2, BX1, BY + 3, fill="#3a3a3a")                 # fons de la barra de progres
    cv.rrect(BX0, BY - 2, BX0 + 560, BY + 3, fill="#5a5a5a")           # buffer (estatic, fins ~70%)
    cy_ = wy + wh + 17
    cv.poly([(wx + 14, cy_ - 8), (wx + 14, cy_ + 8), (wx + 28, cy_)], "#e6e6e6")
    cv.poly([(wx + 46, cy_ - 3), (wx + 51, cy_ - 3), (wx + 58, cy_ - 8), (wx + 58, cy_ + 8), (wx + 51, cy_ + 3), (wx + 46, cy_ + 3)], "#e6e6e6")
    for k in range(2): d.arc([(wx + 56 + k * 3) * S, (cy_ - 5 - k * 2) * S, (wx + 62 + k * 3) * S, (cy_ + 5 + k * 2) * S], -60, 60, fill=hexc("#e6e6e6"), width=S)
    rx = wx + ww
    cv.ell(rx - 168, cy_, 6.5, outline="#d6d6d6", width=2); cv.ell(rx - 168, cy_, 2.3, fill="#d6d6d6")
    cv.ell(rx - 136, cy_, 7, outline="#d6d6d6", width=1.8); cv.line((rx - 136, cy_ - 4), (rx - 136, cy_), "#d6d6d6", 1.5); cv.line((rx - 136, cy_), (rx - 133, cy_ + 2), "#d6d6d6", 1.5)
    cv.rrect(rx - 104, cy_ - 5, rx - 88, cy_ + 5, outline="#d6d6d6", width=1.6)
    cv.rrect(rx - 74, cy_ - 6, rx - 50, cy_ + 6, outline="#d6d6d6", width=1.6)
    for sx, sy in [(-1, -1), (1, -1), (-1, 1), (1, 1)]:
        fx, fy = rx - 20, cy_
        cv.line((fx + sx * 7, fy + sy * 7), (fx + sx * 3, fy + sy * 7), "#d6d6d6", 1.8); cv.line((fx + sx * 7, fy + sy * 7), (fx + sx * 7, fy + sy * 3), "#d6d6d6", 1.8)
    # titol, canal
    d.text((wx * S, 640 * S), fit(d, "%s - %s" % (DATA["artist"], DATA["title"]), F(19), 800), font=F(19), fill=hexc("#222"), anchor="lm")
    cv.rrect(wx, 662, wx + 46, 708, fill="#252d3a", outline="#9a9a9a", width=1)
    d.text(((wx + 23) * S, 685 * S), "ODOV", font=F(12, True), fill=hexc("#e9f2ff"), anchor="mm")
    d.text(((wx + 56) * S, 672 * S), DATA["channel"], font=F(13, True), fill=hexc("#1a1a1a"), anchor="lm")
    d.text(((wx + 56) * S, 690 * S), "203 videos", font=F(12), fill=hexc("#777"), anchor="lm")
    # columna lateral
    SB = 880; iy = 146
    for i, (name, dur, ch, vw) in enumerate(DATA["related"][:6]):
        cols = [("#3a2d2a", "#8b6f58"), ("#1d2d44", "#5a7aa0"), ("#2d1f33", "#9a5a7a"), ("#243b2a", "#7aa070"), ("#40301e", "#b08a50"), ("#261f2f", "#6a74a8")]
        th = grad(124, 70, [(0, cols[i][1]), (1, cols[i][0])])
        cv.im.paste(th.resize((124 * S, 70 * S)), (int(SB * S), int(iy * S)))
        cv.rrect(SB + 84, iy + 54, SB + 122, iy + 68, fill="#000000", r=1); d.text(((SB + 103) * S, (iy + 61.2) * S), dur, font=F(11, True), fill=hexc("#fff"), anchor="mm")
        tf = F(12.5, True); words = name.split(); l1, l2 = "", ""
        for w_ in words:
            if d.textlength((l1 + " " + w_).strip(), font=tf) / S <= 214 and not l2: l1 = (l1 + " " + w_).strip()
            else: l2 = (l2 + " " + w_).strip()
        d.text(((SB + 134) * S, (iy + 1) * S), l1, font=tf, fill=hexc("#222"))
        yy = iy + 18
        if l2: d.text(((SB + 134) * S, yy * S), fit(d, l2, tf, 214), font=tf, fill=hexc("#222")); yy += 17
        d.text(((SB + 134) * S, yy * S), "by " + ch, font=F(11.5), fill=hexc("#777")); d.text(((SB + 134) * S, (yy + 15) * S), vw + " views", font=F(11.5), fill=hexc("#777"))
        iy += 86
    # --- barra de tasques de Windows 7
    ty = 680
    cv.grad_rect(0, ty, W, H, [(0, "#8aa1bf"), (0.04, "#3f5370"), (0.5, "#1a2638"), (0.52, "#0c1522"), (1, "#101b2b")])
    cv.line((0, ty + 0.5), (W, ty + 0.5), "#b5c8de", 1)
    cv.ell(30, ty + 21, 19, fill="#0a1626")
    g = grad(36, 36, [(0, "#8fd0ff"), (0.45, "#2a7bd0"), (1, "#0b3a86")])
    m = Image.new("L", g.size, 0); ImageDraw.Draw(m).ellipse([0, 0, 35, 35], fill=255)
    cv.im.paste(g.resize((72, 72)), (int(12 * S), int((ty + 3) * S)), m.resize((72, 72)))
    for dx, dy, col in [(-7.5, -8, "#f25022"), (0.5, -9.5, "#7fba00"), (-8.5, 0.5, "#00a4ef"), (-0.5, -1, "#ffb900")]:
        cv.rrect(30 + dx, ty + 21 + dy, 30 + dx + 7.8, ty + 21 + dy + 8.2, fill=col, r=1.5)
    def tbicon(x, kind, active=False):
        if active:
            cv.grad_rect(x - 22, ty + 3, x + 22, ty + 37, [(0, "#9fb9d6"), (1, "#44607f")], r=4); cv.rrect(x - 22, ty + 3, x + 22, ty + 37, outline="#c4d6ea", r=4, width=1)
        else:
            pass
        if kind == "ie":
            cv.ell(x, ty + 20, 11, fill="#3a8be0", outline="#14509c", width=1.2); cv.ell(x, ty + 20, 5, fill="#cfe6ff"); d.arc([(x - 15) * S, (ty + 12) * S, (x + 15) * S, (ty + 28) * S], 200, 340, fill=hexc("#f2c230"), width=int(S * 2))
        elif kind == "folder":
            cv.rrect(x - 13, ty + 12, x + 13, ty + 29, fill="#f0c040", outline="#a77a10", r=2); cv.rrect(x - 13, ty + 9, x - 2, ty + 14, fill="#e0a830", r=1)
        elif kind == "wmp":
            cv.ell(x, ty + 20, 12, fill="#f0891c", outline="#b0560a", width=1.2); cv.poly([(x - 4, ty + 14), (x - 4, ty + 26), (x + 6, ty + 20)], "#ffffff")
        else:
            cv.ell(x, ty + 20, 12, fill="#e84a3c"); 
            d.pieslice([(x - 12) * S, (ty + 8) * S, (x + 12) * S, (ty + 32) * S], 30, 150, fill=hexc("#34a853")); d.pieslice([(x - 12) * S, (ty + 8) * S, (x + 12) * S, (ty + 32) * S], 150, 270, fill=hexc("#fbbc05"))
            cv.ell(x, ty + 20, 6, fill="#ffffff"); cv.ell(x, ty + 20, 4.4, fill="#4285f4")
    for i, (k, a) in enumerate([("ie", False), ("folder", False), ("wmp", False), ("chrome", True)]): tbicon(86 + i * 52, k, a)
    for k in range(5): cv.ell(1090 + k * 24, ty + 21, 6, fill=["#cfd8e4", "#8fb4e0", "#e0b030", "#b0b8c4", "#6fb06f"][k])
    d.text((1244 * S, (ty + 14) * S), "1:18 PM", font=F(12), fill=hexc("#ffffff"), anchor="rm"); d.text((1244 * S, (ty + 29) * S), "11/18/2012", font=F(12), fill=hexc("#ffffff"), anchor="rm")
    cv.grad_rect(W - 12, ty + 2, W, H - 2, [(0, "#a9c0da"), (1, "#5d7a9c")]); cv.line((W - 12, ty + 2), (W - 12, H - 2), "#d6e4f2", 1)
    img = cv.im.resize((W, H), Image.LANCZOS).convert("RGB"); img.save(os.path.join(OUT, "w7.png"))
    json.dump({"video": [wx, wy, ww, wh], "bar": [BX0, BX1, BY], "time": [TIME_X, TIME_Y], "size": [W, H], "dur": DATA["dur"]}, open(os.path.join(OUT, "layout_w7.json"), "w"))
    print("ok")

def render(data, outdir, logo):
    global DATA, OUT, ASSET_LOGO
    DATA = dict(DATA); DATA.update(data); OUT = outdir; ASSET_LOGO = logo
    os.makedirs(outdir, exist_ok=True)
    build()
    return os.path.join(outdir, "layout_w7.json")
