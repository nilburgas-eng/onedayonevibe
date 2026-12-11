# Escriptori 4:3 amb reproductor WMP ample (pou de vídeo 16:9). Només el WMP (sense Spotify/Buscamines).
import json, os
import nostalgia_wmp as m
from nostalgia_wmp import Cv, S
from PIL import Image

EXTRA = 210                 # unitats R afegides a l'amplada de la finestra
SLICE = (386, 390)          # banda buida que s'estira
W43, H43, K43 = 960, 720, 1.5
F = 1.18                    # escala de la finestra sobre l'escriptori
X0, Y0 = 40, 30             # cantonada superior-esquerra de la finestra (unitats R de l'escriptori)

def render(outdir):
    os.makedirs(outdir, exist_ok=True)
    # 1) WMP estret a 576x720 (hi-res, transparent)
    m.RW, m.RH = 576, 720
    w = Cv(576, 720, S, bg=(0, 0, 0, 0))
    m.wmp(w)
    src = w.im
    a, b = SLICE[0] * S, SLICE[1] * S
    left = src.crop((0, 0, a, src.height))
    band = src.crop((a, 0, b, src.height))
    right = src.crop((b, 0, src.width, src.height))
    wide = Image.new("RGBA", (src.width + EXTRA * S, src.height), (0, 0, 0, 0))
    wide.paste(left, (0, 0))
    wide.paste(band.resize(((SLICE[1] - SLICE[0] + EXTRA) * S, src.height), Image.LANCZOS), (a, 0))
    wide.paste(right, (a + (SLICE[1] - SLICE[0] + EXTRA) * S, 0))
    # escala i posició a l'escriptori (px de sortida = R * K43)
    sc = F * K43 / S
    wide_o = wide.resize((round(wide.width * sc), round(wide.height * sc)), Image.LANCZOS)
    ox = round((X0 - m.WL * F) * K43); oy = round((Y0 - m.T * F) * K43)

    # 2) fons Bliss complet + handle
    m.RW, m.RH = W43, H43
    m.BLISS_X = 0
    bg = Cv(W43, H43, S, bg=(0, 0, 0, 255))
    m.wallpaper(bg)
    m.handle(bg)
    bgim = bg.im.convert("RGB").resize((round(W43 * K43), round(H43 * K43)), Image.LANCZOS)
    bgim.save(os.path.join(outdir, "bg43w.png"))

    # 3) capa de finestra + barra de tasques (només WMP)
    full = Image.new("RGBA", bgim.size, (0, 0, 0, 0))
    full.alpha_composite(wide_o, (max(ox, 0), max(oy, 0))) if ox >= 0 and oy >= 0 else full.paste(wide_o, (ox, oy), wide_o)
    tb = Cv(W43, H43, S, bg=(0, 0, 0, 0))
    y0 = 692; RW = W43; RH = H43
    tb.grad_rect(0, y0, RW, RH, [(0, "#4d93f2"), (0.10, "#3b81f0"), (0.85, "#2a66dc"), (1, "#1f52bf")])
    tb.line((0, y0 + 0.5), (RW, y0 + 0.5), "#7db4fb", 1.2)
    tb.grad_rect(0, y0, 96, RH, [(0, "#74c46a"), (0.15, "#44a83c"), (0.85, "#2e8c2c"), (1, "#237022")], r=12, corners=(0, 1, 1, 0))
    for (dx, dy, col) in [(0, 0, "#f25022"), (7.2, 0.6, "#7fba00"), (-0.6, 7.2, "#00a4ef"), (6.6, 8, "#ffb900")]:
        tb.rrect(10 + dx, y0 + 6 + dy, 10 + dx + 6.4, y0 + 6 + dy + 6.4, fill=col, r=1)
    tb.text((34, y0 + 14), "start", tb.font("lbi", 16), "#ffffff", shadow="#1d5a1b", anchor="lm")
    for i, col in enumerate(["#e8b21c", "#2f7bdc", "#8bc34a", "#e53935"]):
        tb.ell(112 + i * 17, y0 + 14, 5.5, fill=col, outline="#ffffff", width=0.7)
    tb.line((184, y0 + 4), (184, RH - 4), "#2b5fc4", 1)
    tb.grad_rect(194, y0 + 3, 194 + 168, RH - 3, [(0, "#1b4fb8"), (1, "#2d68d8")], r=3.5)
    tb.rrect(194, y0 + 3, 194 + 168, RH - 3, outline="#12399a", r=3.5, width=0.8)
    tb.rrect(200, y0 + 9, 211, y0 + 20, fill="#cfd8f4", r=2)
    tb.text((218, y0 + 14), "Windows Media Player", tb.font("r", 9.6), "#ffffff", anchor="lm")
    tx = RW - 112
    tb.grad_rect(tx, y0, RW, RH, [(0, "#1493ec"), (1, "#0b79d6")])
    tb.line((tx, y0), (tx, RH), "#0a4aa8", 1)
    tb.ell(tx + 14, y0 + 14, 4.5, fill="#e8f0ff"); tb.ell(tx + 30, y0 + 14, 4.5, fill="#9ed0ff")
    tb.text((RW - 8, y0 + 14), "1:24 AM", tb.font("r", 10.2), "#ffffff", anchor="rm")
    full.alpha_composite(tb.im.resize(bgim.size, Image.LANCZOS))
    full.save(os.path.join(outdir, "win43w.png"))

    # 4) geometria
    def tx_(x): return (x - m.WL) * F + X0      # x R-estret -> escriptori
    def ty_(y): return (y - m.T) * F + Y0
    vx = tx_(m.VXr) * K43; vy = ty_(m.VYr) * K43
    vw = (m.VWr + EXTRA) * F * K43; vh = m.VHr * F * K43
    thumb_x0 = tx_(m.TRK0 - 2) * K43
    thumb_x1 = tx_(m.TRK1 + EXTRA - 34) * K43
    thumb_y = ty_(m.SEEK_Y) * K43
    L = {"video": [round(vx), round(vy), round(vw), round(vh)], "thumb_x": [round(thumb_x0), round(thumb_x1)],
         "thumb_y": round(thumb_y), "size": [round(W43 * K43), round(H43 * K43)]}
    json.dump(L, open(os.path.join(outdir, "layout43w.json"), "w"))
    # 5) thumb a la mida nova
    m.K = F * K43
    m.thumb_png(os.path.join(outdir, "thumb43w.png"))

    return os.path.join(outdir, "layout43w.json")
