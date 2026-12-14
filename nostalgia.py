#!/usr/bin/env python3
"""ODOV | Hardstyle Nostalgia — motor de generacio.

Un video per tema. L'epoca (segons l'any) decideix el format:
  2002-2007  POV: CRT + Windows XP + Windows Media Player
  2008-2010  POV: LCD + Windows Vista + Internet Explorer 7 + YouTube 2008
  2011-2013  POV: LCD + Windows 7 + Chrome + YouTube 2012
  2014+      format "hook": clip a pantalla completa 9:16 + text + sticker (sense setup)
MODE=display (pantalla plana en lloc de POV) o FORMAT=hook (forcar el format hook) son opcionals.

Entrada (variables d'entorn): URL, INICI, FI, ARTISTA, TITOL, ANY, MODE, FORMAT, HOOK, HOOK_TEXT, PROMO, CROP_X
Sortida: ~/output/nostalgia_final.mp4
"""
import os, sys, re, json, math, random, subprocess, textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ.setdefault("NOSTALGIA_BLISS", os.path.join(HERE, "nostalgia_bliss.webp"))

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

WORK = os.path.expanduser(os.environ.get("NOSTALGIA_WORK", "~/nostalgia_work"))
OUTDIR = os.path.expanduser("~/output")
os.makedirs(WORK, exist_ok=True)
os.makedirs(OUTDIR, exist_ok=True)

FONT = os.path.join(HERE, "nostalgia_font.ttf")          # TikTok Sans ExtraBold
FONT_BOLD = os.path.join(HERE, "nostalgia_font_bold.ttf")  # TikTok Sans Bold
LIB = "/usr/share/fonts/truetype/liberation/LiberationSans-"
STICKER_PLAYLIST = os.path.join(HERE, "sticker_playlist.png")
STICKER_SAVE = os.path.join(HERE, "sticker_save.png")
LOGO = os.path.join(HERE, "logo.png")

MAX_SEGONS = 60
HOOK_Y = int(float(os.environ.get("HOOK_Y", "230") or 230))   # y de la 1a linia del hook (la 2a va 62 px mes avall)
FPS = 30


def W(*p):
    return os.path.join(WORK, *p)


def sh(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        print("ERROR en:", " ".join(str(c) for c in cmd)[:400])
        print(r.stderr[-2500:])
        sys.exit(1)
    return r


def parse_temps(valor, nom):
    s = str(valor).strip().replace(",", ".")
    if not s:
        print(f"ERROR: falta {nom}")
        sys.exit(1)
    try:
        t = 0.0
        for part in s.split(":"):
            t = t * 60 + float(part)
        return t
    except ValueError:
        print(f"ERROR: {nom} no es un temps valid: '{valor}'")
        sys.exit(1)


def mmss(s):
    s = int(s)
    return "%d:%02d" % (s // 60, s % 60)


# =====================================================================  epoques
def epoca_de(year, mode, fmt):
    if fmt == "hook" or year >= 2014:
        return "hook"
    if mode == "display":
        return {"xp": "xp", "vista": "vista", "w7": "w7"}[("xp" if year <= 2007 else "vista" if year <= 2010 else "w7")] + "_display"
    return "xp" if year <= 2007 else "vista" if year <= 2010 else "w7"


# cfg de les plaques POV. quad en coordenades de la imatge original (941 d'ample)
PLATES = {
    "xp": dict(plate="nostalgia_plate_crt.jpg", quad=[(112, 510), (727, 539), (718, 973), (120, 1013)], inset=0.006,
               amb=(0.80, 0.74, 0.68), crt=True, screen=(1440, 1080), eq="brightness=0.03:contrast=1.08:saturation=1.28:gamma=0.93",
               flicker=0.008, blur=1.0, halo=0.60, bloom_s=14, bloom=0.26, deg=(608, 1080), noise=9, unsharp="3:3:0.6",
               cam=(1.05, 1.45, 900), sticker_y=1315, note=(300, 1215)),
    "vista": dict(plate="nostalgia_plate_hp.jpg", quad=[(56, 434), (847, 452), (836, 931), (71, 952)], inset=0.003,
                  amb=(0.80, 0.76, 0.72), crt=False, screen=(1440, 900), eq="brightness=0.02:contrast=1.06:saturation=1.18:gamma=0.95",
                  flicker=0.005, blur=0.7, halo=0.55, bloom_s=12, bloom=0.20, deg=(640, 1138), noise=8, unsharp="3:3:0.5",
                  cam=(1.0, 1.6, 880), focus="video", sticker_y=1285, note=(250, 1220), shade_r=5, shade_v=0.16),
    "w7": dict(plate=["IMG_1311.jpeg", "nostalgia_plate_benq.jpg"], quad=[(34, 505), (889, 510), (880, 973), (43, 985)], inset=0.003,
               amb=(0.70, 0.68, 0.66), crt=False, screen=(1280, 720), eq="brightness=0.02:contrast=1.06:saturation=1.18:gamma=0.95",
               flicker=0.005, blur=0.7, halo=0.55, bloom_s=12, bloom=0.20, deg=(864, 1536), noise=8, unsharp="3:3:0.5",
               cam=(1.0, 1.6, 880), focus="video", sticker_y=1235, note=(250, 1170), shade_r=4, shade_v=0.14),
}

# =====================================================================  entrada
try:
    _OPC = json.loads(os.environ.get("OPCIONS", "") or "{}")
except Exception:
    _OPC = {}


def opt(nom, per_defecte=""):
    """Llegeix una opcio: primer del JSON OPCIONS (workflow), despres de la variable d'entorn."""
    v = _OPC.get(nom.lower())
    if v is None or v == "":
        v = os.environ.get(nom, per_defecte)
    return str(v)


URL = os.environ.get("URL", "").strip()
INICI = parse_temps(os.environ.get("INICI", ""), "INICI")
FI = parse_temps(os.environ.get("FI", ""), "FI")
ARTISTA = os.environ.get("ARTISTA", "").strip()
TITOL = os.environ.get("TITOL", "").strip()
ANY = int(re.sub(r"\D", "", os.environ.get("ANY", "") or "0") or 0)
MODE = opt("MODE", "pov").strip().lower()
FORMAT = opt("FORMAT", "auto").strip().lower()
HOOK = opt("HOOK", "none").strip()
HOOK_TEXT = opt("HOOK_TEXT", "").strip()
PROMO = opt("PROMO", "direct").strip().lower()
CROP_X = min(100, max(0, float(opt("CROP_X", "50") or 50))) / 100.0
LOCAL_CLIP = os.environ.get("CLIP_LOCAL", "").strip()   # nomes per provar sense YouTube

HOOKS = {
    "was_something": "{y} hardstyle sound was something",
    "sounded": "This is what {y} sounded like",
    "hits": "{y} hardstyle hits different",
    "pov": "POV: it's {y} and this just dropped",
    "there": "If you know this, you were there in {y}",
}


def hook_lines():
    if HOOK == "none" or not HOOK:
        return []
    txt = HOOK_TEXT if HOOK in ("lliure", "free", "text") else HOOKS.get(HOOK, "").format(y=ANY)
    txt = txt.strip()
    if not txt:
        return []
    if "\n" in txt:
        return [l.strip() for l in txt.split("\n") if l.strip()][:2]
    if len(txt) <= 22:
        return [txt]
    if "," in txt:
        a, b = txt.split(",", 1)
        if a.strip() and b.strip():
            return [a.strip() + ",", b.strip()]
    words = txt.split()
    best = None
    for i in range(1, len(words)):
        a, b = " ".join(words[:i]), " ".join(words[i:])
        sc = max(len(a), len(b))
        if best is None or sc < best[0]:
            best = (sc, a, b)
    return [best[1], best[2]]


# =====================================================================  descarrega
def baixar(url, a, b, path):
    pad = 2.0
    s = max(0.0, a - pad)
    e = b + pad
    formats = [
        "bestvideo[height<=1080][vcodec!^=av01]+bestaudio[ext=m4a]/bestvideo[height<=1080][vcodec!^=av01]+bestaudio/bestvideo[height<=1080]+bestaudio/best[height<=1080]/best",
        "best",
    ]
    raw = W("raw.mp4")
    for fmt in formats:
        if os.path.exists(raw):
            os.remove(raw)
        cmd = ["yt-dlp", "-4", "-f", fmt, "--download-sections", f"*{s:.2f}-{e:.2f}", "--force-keyframes-at-cuts",
               "--merge-output-format", "mp4", "--js-runtime", "node", "--remote-components", "ejs:github",
               "--no-playlist", "-o", raw, url]
        if os.path.exists("cookies.txt"):
            cmd[1:1] = ["--cookies", "cookies.txt"]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode == 0 and os.path.exists(raw) and os.path.getsize(raw) > 10000:
            break
        print("   YT-DLP:", r.stderr[-1200:])
    else:
        print("ERROR: no s'ha pogut baixar el tram")
        sys.exit(1)
    # tall exacte (reencodat gairebe sense perdua)
    sh(["ffmpeg", "-v", "error", "-y", "-ss", f"{a - s:.3f}", "-i", raw, "-t", f"{b - a:.3f}", "-c:v", "libx264", "-preset", "fast", "-crf", "12",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", path])


def durada_tema(url):
    cmd = ["yt-dlp", "-4", "--skip-download", "--print", "duration", "--no-playlist", "--js-runtime", "node", "--remote-components", "ejs:github", url]
    if os.path.exists("cookies.txt"):
        cmd[1:1] = ["--cookies", "cookies.txt"]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
        v = float(r.stdout.strip().split("\n")[-1])
        if 30 < v < 3600:
            return v
    except Exception:
        pass
    return None


def te_audio(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_type", "-of", "csv=p=0", path], capture_output=True, text=True)
    return "audio" in r.stdout


# =====================================================================  dades dels skins
CANALS = ["QdanceTV", "hardstyle247", "ScantraxxTV", "hardstylemaniac", "Q-dance", "HardstyleTV", "rawstyle4life"]


def carregar_playlist():
    p = os.path.join(HERE, "playlist_nostalgia.txt")
    res = []
    if os.path.exists(p):
        for l in open(p, encoding="utf-8"):
            m = re.match(r"\s*(\d{4})\s*\|\s*(.+?)\s*$", l)
            if m:
                res.append((int(m.group(1)), m.group(2)))
    return res


def skin_data(kind, dur):
    rnd = random.Random(ARTISTA + TITOL)
    pool = [t for y, t in carregar_playlist() if abs(y - ANY) <= 1 and t.lower() != f"{ARTISTA} - {TITOL}".lower()]
    rnd.shuffle(pool)
    n = 4 if kind == "vista" else 6
    base = ["Brennan Heart - Imaginary", "Noisecontrollers - Faster 'N Further", "Frontliner - Spacer", "Coone - Words From The Gang",
            "Headhunterz - Dragonborn", "Wildstylez - Year Of Summer"]
    for b in base:
        if len(pool) >= n:
            break
        pool.append(b)
    rel = []
    for name in pool[:n]:
        d = rnd.randint(195, 290)
        durs = ("%02d:%02d" if kind == "vista" else "%d:%02d") % (d // 60, d % 60)
        rel.append((name, durs, rnd.choice(CANALS), f"{rnd.randint(400000, 6500000):,}"))
    data = dict(artist=ARTISTA, title=TITOL, year=ANY, dur=int(dur), channel="onedayonevibe",
                views=f"{rnd.randint(600000, 5200000):,}", related=rel)
    if kind == "vista":
        data["ratings"] = f"{rnd.randint(9000, 42000):,}"
    else:
        data["likes"] = f"{rnd.randint(9000, 42000):,}"
        data["dislikes"] = f"{rnd.randint(150, 900):,}"
    return data


# =====================================================================  captions (text de reproduccio a la pantalla)
def make_caption(layout, vrect, sizes, margin, bottom, grad, out):
    VX, VY, VW, VH = vrect
    im = Image.new("RGBA", tuple(layout["size"]), (0, 0, 0, 0))
    g = Image.new("RGBA", (VW, grad))
    px = g.load()
    for y in range(grad):
        a = int(150 * (y / grad) ** 1.6)
        for x in range(VW):
            px[x, y] = (0, 0, 0, a)
    im.alpha_composite(g, (VX, VY + VH - grad))
    lines = [(ARTISTA, "Bold", sizes[0]), ("“" + TITOL + "”", "Bold", sizes[1]), (f"Hardstyle | {ANY}", "Regular", sizes[2])]
    # si el text no hi cap, redueix la lletra
    fixed = []
    for t, st, sz in lines:
        f = ImageFont.truetype(LIB + st + ".ttf", sz)
        while f.getlength(t) > VW - 2 * margin and sz > 14:
            sz -= 1
            f = ImageFont.truetype(LIB + st + ".ttf", sz)
        fixed.append((t, st, sz))
    lines = fixed
    y0 = VY + VH - bottom - sum(int(sz * 1.3) for _, _, sz in lines)
    sh_ = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ds = ImageDraw.Draw(sh_)
    y = y0
    for t, st, sz in lines:
        ds.text((VX + margin + 2, y + 2), t, font=ImageFont.truetype(LIB + st + ".ttf", sz), fill=(0, 0, 0, 255))
        y += int(sz * 1.3)
    im.alpha_composite(sh_.filter(ImageFilter.GaussianBlur(2)))
    d = ImageDraw.Draw(im)
    y = y0
    for t, st, sz in lines:
        d.text((VX + margin, y), t, font=ImageFont.truetype(LIB + st + ".ttf", sz), fill=(255, 255, 255, 255))
        y += int(sz * 1.3)
    im.save(out)


# =====================================================================  overlays dinamics (barra de progres + temps)
def dyn_vista(L, D, sf, dur, out_rgba):
    S = 3
    f = ImageFont.truetype(LIB + "Regular.ttf", 13 * S)
    TX0, TX1 = L["tx"]
    ty = L["ty"]
    rx0 = TX0 - 12
    rx1 = int(L["time_x"] + 110)
    ry0 = int(ty - 14)
    ry1 = int(ty + 14)
    w, h = rx1 - rx0, ry1 - ry0
    o = open(out_rgba, "wb")
    for i in range(int(round(D * FPS))):
        t = i / FPS
        p = min(1.0, sf + t / dur)
        im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        px = TX0 + (TX1 - TX0) * p
        bx = min(TX1, px + (TX1 - TX0) * 0.22)
        d.rounded_rectangle([(px - rx0) * S, (ty - 4 - ry0) * S, (bx - rx0) * S, (ty + 4 - ry0) * S], radius=S, fill=(214, 150, 150, 255))
        d.rounded_rectangle([(TX0 - rx0) * S, (ty - 4 - ry0) * S, (px - rx0) * S, (ty + 4 - ry0) * S], radius=S, fill=(200, 28, 22, 255))
        d.ellipse([(px - 8 - rx0) * S, (ty - 8 - ry0) * S, (px + 8 - rx0) * S, (ty + 8 - ry0) * S], fill=(88, 88, 88, 255))
        d.ellipse([(px - 6 - rx0) * S, (ty - 6 - ry0) * S, (px + 6 - rx0) * S, (ty + 6 - ry0) * S], fill=(205, 205, 205, 255))
        d.ellipse([(px - 3 - rx0) * S, (ty - 3 - ry0) * S, (px + 3 - rx0) * S, (ty + 3 - ry0) * S], fill=(120, 120, 120, 255))
        d.text(((L["time_x"] - rx0) * S, (ty - ry0) * S), "%s / %s" % (mmss(p * dur), mmss(dur)), font=f, fill=(70, 70, 70, 255), anchor="lm")
        o.write(np.asarray(im.resize((w, h), Image.LANCZOS)).tobytes())
    o.close()
    return dict(x=rx0, y=ry0, w=w, h=h)


def dyn_w7(L, D, sf, dur, out_rgba):
    S = 3
    f = ImageFont.truetype(LIB + "Regular.ttf", 12 * S)
    BX0, BX1, BY = L["bar"]
    TX, TY = L["time"]
    rx0, ry0 = BX0 - 8, BY - 10
    w = (BX1 - BX0) + 16
    h = int(TY + 12 - ry0)
    o = open(out_rgba, "wb")
    for i in range(int(round(D * FPS))):
        t = i / FPS
        p = min(1.0, sf + t / dur)
        im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        px = BX0 + (BX1 - BX0) * p
        d.rectangle([(BX0 - rx0) * S, (BY - 2 - ry0) * S, (px - rx0) * S, (BY + 3 - ry0) * S], fill=(204, 24, 30, 255))
        d.ellipse([(px - 6.5 - rx0) * S, (BY + 0.5 - 6.5 - ry0) * S, (px + 6.5 - rx0) * S, (BY + 0.5 + 6.5 - ry0) * S], fill=(204, 24, 30, 255), outline=(255, 255, 255, 230), width=S)
        d.text(((TX - rx0) * S, (TY - ry0) * S), "%s / %s" % (mmss(p * dur), mmss(dur)), font=f, fill=(225, 225, 225, 255), anchor="lm")
        o.write(np.asarray(im.resize((w, h), Image.LANCZOS)).tobytes())
    o.close()
    return dict(x=rx0, y=ry0, w=w, h=h)


# =====================================================================  video de pantalla (clip + skin + caption + progres)
AUDIO_FILTER = "loudnorm=I=-14:TP=-1.5:LRA=11,afade=t=in:st=0:d=0.2"


def fer_audio(clip, D, out):
    af = AUDIO_FILTER + f",afade=t=out:st={max(0, D - 0.4):.2f}:d=0.4"
    if te_audio(clip):
        sh(["ffmpeg", "-v", "error", "-y", "-i", clip, "-vn", "-af", af, "-ar", "48000", "-ac", "2", "-t", f"{D:.3f}", out])
    else:
        sh(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", f"{D:.3f}", out])


def toast_msn(out):
    """Avis tipus missatgeria de 2012 (cantonada inferior dreta): ambientacio, no promocio."""
    S = 3
    w, h = 310, 100
    im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # fons degradat blanc -> blau clar amb vora
    g = Image.new("RGBA", (w * S, h * S))
    gp = g.load()
    for y in range(h * S):
        t = y / (h * S)
        c = (int(250 - 30 * t), int(252 - 22 * t), int(255 - 8 * t), 255)
        for x in range(w * S):
            gp[x, y] = c
    mk = Image.new("L", (w * S, h * S), 0)
    ImageDraw.Draw(mk).rounded_rectangle([0, 0, w * S - 1, h * S - 1], radius=6 * S, fill=255)
    im.paste(g, (0, 0), mk)
    d.rounded_rectangle([0, 0, w * S - 1, h * S - 1], radius=6 * S, outline=(104, 134, 176, 255), width=S)
    d.rounded_rectangle([S * 2, S * 2, w * S - 2 * S, 22 * S], radius=5 * S, fill=(214, 228, 246, 255))
    f_s = ImageFont.truetype(LIB + "Regular.ttf", 11 * S)
    f_b = ImageFont.truetype(LIB + "Bold.ttf", 15 * S)
    f_r = ImageFont.truetype(LIB + "Regular.ttf", 14 * S)
    d.text((w * S - 12 * S, 12 * S), "\u00d7", font=f_b, fill=(90, 110, 140, 255), anchor="rm")
    # avatar: quadrat fosc amb un disc de vinil
    ax, ay, asz = 12 * S, 34 * S, 54 * S
    d.rounded_rectangle([ax, ay, ax + asz, ay + asz], radius=4 * S, fill=(14, 14, 18, 255), outline=(120, 140, 170, 255), width=S)
    av = next((p for p in (os.path.join(HERE, "nostalgia_avatar.png"), LOGO) if os.path.exists(p)), None)
    if av:
        # foto de perfil = logo del compte (logo.png), centrat sobre fons fosc sense deformar-lo
        a = Image.open(av).convert("RGBA")
        inner = asz - 2 * S
        marge = int(inner * 0.10)
        a.thumbnail((inner - 2 * marge, inner - 2 * marge), Image.LANCZOS)
        tile = Image.new("RGBA", (inner, inner), (14, 14, 18, 255))
        tile.alpha_composite(a, ((inner - a.width) // 2, (inner - a.height) // 2))
        mk2 = Image.new("L", tile.size, 0)
        ImageDraw.Draw(mk2).rounded_rectangle([0, 0, inner - 1, inner - 1], radius=3 * S, fill=255)
        im.paste(tile, (ax + S, ay + S), mk2)
    else:
        cxm, cym = ax + asz // 2, ay + asz // 2
        d.ellipse([cxm - 21 * S, cym - 21 * S, cxm + 21 * S, cym + 21 * S], fill=(0, 191, 255, 255))
        d.ellipse([cxm - 15 * S, cym - 15 * S, cxm + 15 * S, cym + 15 * S], fill=(18, 18, 24, 255))
        d.ellipse([cxm - 5 * S, cym - 5 * S, cxm + 5 * S, cym + 5 * S], fill=(0, 191, 255, 255))
    tx = ax + asz + 12 * S
    d.text((tx, 42 * S), "ODOV | Hard Dance", font=f_b, fill=(24, 52, 100, 255), anchor="lm")
    d.text((tx, 61 * S), "says:", font=f_s, fill=(110, 120, 135, 255), anchor="lm")
    d.text((tx, 79 * S), "what a banger! :D", font=f_r, fill=(30, 30, 30, 255), anchor="lm")
    K = 1.5    # mes gran del que seria real perque es llegeixi be al mobil
    W2, H2 = int(w * K), int(h * K)
    im.resize((W2, H2), Image.LANCZOS).save(out)
    return W2, H2


def pantalla_video(era, clip, audio, D, sf, dur, out):
    """Genera el video de pantalla (resolucio nativa del skin) amb l'audio."""
    enc = ["-map", "[o]", "-map", "AUD:a", "-t", f"{D:.3f}", "-r", str(FPS), "-c:v", "libx264", "-preset", "medium", "-crf", "16",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k"]
    if era == "xp":
        import nostalgia_xp
        lay = json.load(open(nostalgia_xp.render(W("xp"))))
        VX, VY, VW, VH = lay["video"]
        TX0, TX1 = lay["thumb_x"]
        TY = lay["thumb_y"]
        make_caption(lay, lay["video"], (54, 54, 47), 44, 50, 420, W("cap.png"))
        fg = (f"[0:v]scale={VW}:{VH}:force_original_aspect_ratio=increase,crop={VW}:{VH},setsar=1[v];"
              f"[1:v][2:v]overlay=0:0[w];[w][v]overlay={VX}:{VY}[b];[b][3:v]overlay=0:0[c];"
              f"[c][4:v]overlay=x='{TX0}+({TX1}-{TX0})*({sf}+t/{dur})':y={TY}[o]")
        ins = ["-i", clip, "-loop", "1", "-framerate", "30", "-t", f"{D}", "-i", W("xp", "bg43w.png"),
               "-loop", "1", "-framerate", "30", "-t", f"{D}", "-i", W("xp", "win43w.png"),
               "-loop", "1", "-framerate", "30", "-t", f"{D}", "-i", W("cap.png"),
               "-loop", "1", "-framerate", "30", "-t", f"{D}", "-i", W("xp", "thumb43w.png"), "-i", audio]
        aud = "5"
    else:
        data = skin_data(era, dur)
        if era == "vista":
            import nostalgia_vista as sk
            lay = json.load(open(sk.render(data, W("vista"), os.path.join(HERE, "nostalgia_yt2008_logo.png"))))
            dy = dyn_vista(lay, D, sf, dur, W("dyn.rgba"))
            make_caption(lay, lay["video"], (42, 42, 36), 34, 40, 330, W("cap.png"))
            bg = [W("vista", "bgv.png"), W("vista", "winv.png")]
            VX, VY, VW, VH = lay["video"]
            fg = (f"[0:v]scale={VW}:{VH}:force_original_aspect_ratio=increase,crop={VW}:{VH},setsar=1[v];"
                  f"[1:v][2:v]overlay=0:0[w];[w][v]overlay={VX}:{VY}[b];[b][3:v]overlay=0:0[c];[4:v]format=rgba[dyn];[c][dyn]overlay={dy['x']}:{dy['y']}[o]")
            ins = ["-i", clip, "-loop", "1", "-framerate", "30", "-t", f"{D}", "-i", bg[0], "-loop", "1", "-framerate", "30", "-t", f"{D}", "-i", bg[1],
                   "-loop", "1", "-framerate", "30", "-t", f"{D}", "-i", W("cap.png"),
                   "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{dy['w']}x{dy['h']}", "-framerate", "30", "-i", W("dyn.rgba"), "-i", audio]
            aud = "5"
        else:
            import nostalgia_w7 as sk
            lay = json.load(open(sk.render(data, W("w7"), os.path.join(HERE, "nostalgia_yt2012_logo.png"))))
            dy = dyn_w7(lay, D, sf, dur, W("dyn.rgba"))
            make_caption(lay, lay["video"], (34, 34, 29), 28, 34, 260, W("cap.png"))
            VX, VY, VW, VH = lay["video"]
            fg = (f"[0:v]scale={VW}:{VH}:force_original_aspect_ratio=increase,crop={VW}:{VH},setsar=1[v];"
                  f"[1:v][v]overlay={VX}:{VY}[b];[b][2:v]overlay=0:0[c];[3:v]format=rgba[dyn];[c][dyn]overlay={dy['x']}:{dy['y']}[o1];")
            ins = ["-i", clip, "-loop", "1", "-framerate", "30", "-t", f"{D}", "-i", W("w7", "w7.png"),
                   "-loop", "1", "-framerate", "30", "-t", f"{D}", "-i", W("cap.png"),
                   "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{dy['w']}x{dy['h']}", "-framerate", "30", "-i", W("dyn.rgba")]
            if True:   # l'avis de missatgeria es part de l'ambientacio: surt sempre
                tw, th = toast_msn(W("toast.png"))
                SWm, SHm = lay["size"]
                ts = 1.8
                te = min(ts + 4.4, D - 0.5)
                tx_, ty_ = SWm - tw - 10, 680 - th - 8
                fg += (f"[4:v]format=rgba,fade=t=in:st={ts}:d=0.2:alpha=1,fade=t=out:st={te - 0.3:.2f}:d=0.3:alpha=1[toast];"
                       f"[o1][toast]overlay=x={tx_}:y='{ty_}+{th + 8}*max(0,1-(t-{ts})/0.4)'[o]")
                ins += ["-loop", "1", "-framerate", "30", "-t", f"{D}", "-i", W("toast.png"), "-i", audio]
                aud = "5"
            else:
                fg += "[o1]null[o]"
                ins += ["-i", audio]
                aud = "4"
    open(W("fg.txt"), "w").write(fg)
    enc = [aud + ":a" if x == "AUD:a" else x for x in enc]
    sh(["ffmpeg", "-v", "error", "-y"] + ins + ["-filter_complex_script", W("fg.txt")] + enc + [out])
    return lay


# =====================================================================  plaques (POV): preparacio
def nota_adhesiva(width=240):
    """Post-it groc 'playlist in bio' (mode subtil)."""
    S = 3
    w = h = width * S
    im = Image.new("RGBA", (w + 80 * S, h + 80 * S), (0, 0, 0, 0))
    sh_ = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh_).rectangle([40 * S + 5 * S, 40 * S + 8 * S, 40 * S + w, 40 * S + h], fill=(0, 0, 0, 120))
    im.alpha_composite(sh_.filter(ImageFilter.GaussianBlur(7 * S)))
    d = ImageDraw.Draw(im)
    d.rectangle([40 * S, 40 * S, 40 * S + w, 40 * S + h], fill=(250, 226, 92, 255))
    d.rectangle([40 * S, 40 * S, 40 * S + w, 40 * S + 26 * S], fill=(238, 212, 70, 255))
    f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-BoldOblique.ttf", 34 * S)
    f2 = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-BoldOblique.ttf", 26 * S)
    ink = (40, 40, 90, 255)
    d.text((40 * S + w / 2, 40 * S + 88 * S), "playlist", font=f, fill=ink, anchor="mm")
    d.text((40 * S + w / 2, 40 * S + 134 * S), "in bio", font=f, fill=ink, anchor="mm")
    d.text((40 * S + w / 2, 40 * S + 196 * S), "↓", font=f2, fill=ink, anchor="mm")
    im = im.rotate(-5, resample=Image.BICUBIC, expand=True)
    return im.resize((im.width // S, im.height // S), Image.LANCZOS)


def prep_plate(key, cfg, promo):
    f = 1080 / 941
    q0 = cfg["quad"]
    cx = sum(p[0] for p in q0) / 4
    cy = sum(p[1] for p in q0) / 4
    k = cfg["inset"]
    q = [((x + (cx - x) * k) * f, (y + (cy - y) * k) * f) for x, y in q0]
    cands = cfg["plate"] if isinstance(cfg["plate"], list) else [cfg["plate"]]
    ruta = next((os.path.join(HERE, c) for c in cands if os.path.exists(os.path.join(HERE, c))), None)
    if not ruta:
        print("ERROR: no trobo la imatge de la placa:", cands)
        sys.exit(1)
    plate = Image.open(ruta).convert("RGB").resize((1080, 1920), Image.LANCZOS)
    m = Image.new("L", (1080, 1920), 0)
    ImageDraw.Draw(m).polygon(q, fill=255)
    mb = m.filter(ImageFilter.GaussianBlur(1.6))
    a = np.asarray(plate).astype("float32") / 255
    yy, xx = np.mgrid[0:1920, 0:1080]
    if promo == "subtle":
        nt = nota_adhesiva(230).convert("RGBA")
        base = plate.convert("RGBA")
        nx, ny = cfg["note"]
        base.alpha_composite(nt, (int(nx - nt.width / 2), int(ny - nt.height / 2)))
        a = np.asarray(base.convert("RGB")).astype("float32") / 255
    amb = a * np.array(cfg["amb"])
    vig = 1 - 0.32 * (((xx - 540) / 620) ** 2 + ((yy - 960) / 1250) ** 2)
    Image.fromarray((np.clip(amb * vig[..., None], 0, 1) * 255).astype("uint8")).save(W("plate.png"))
    mb.convert("RGB").save(W("mask.png"))
    t = np.clip(1 - ((xx - 250) / 700 + (yy - 700) / 800), 0, 1)
    band = np.exp(-((xx * 0.8 + yy * 0.6 - 820) / 130.0) ** 2) * 0.55
    refl = (np.clip(0.20 * t ** 2 + band * 0.16, 0, 1) * 255).astype("uint8")
    Image.composite(Image.fromarray(refl).convert("RGB"), Image.new("RGB", (1080, 1920), 0), mb).save(W("reflex.png"))
    # ombra de la pantalla (cantonades arrodonides + vinyeta)
    SW, SH = cfg["screen"]
    if cfg["crt"]:
        mm = Image.new("L", (SW, SH), 0)
        ImageDraw.Draw(mm).rounded_rectangle([5, 5, SW - 6, SH - 6], radius=70, fill=255)
        mm = np.asarray(mm.filter(ImageFilter.GaussianBlur(6))).astype("float32") / 255
        Y, X = np.mgrid[0:SH, 0:SW]
        r2 = ((X - SW / 2) / (SW / 2)) ** 2 + ((Y - SH / 2) / (SH / 2)) ** 2
        vg = 1 - 0.22 * np.clip(r2 - 0.25, 0, None)
        scan = 1 - 0.13 * (0.5 - 0.5 * np.cos(2 * np.pi * Y / 6.0))
        shade = np.clip(mm * vg * scan, 0, 1)
        # banda fosca de refresc (rodola)
        Yb = np.arange(2160)[:, None]
        bnd = 254 - 56 * (np.exp(-(((Yb - 540) / 116.0) ** 2)) + np.exp(-(((Yb - 1620) / 116.0) ** 2)))
        Image.fromarray(np.repeat(np.clip(bnd, 0, 255).astype("uint8"), 1440, axis=1)).convert("RGB").save(W("band_tall.png"))
    else:
        mm = Image.new("L", (SW, SH), 0)
        ImageDraw.Draw(mm).rounded_rectangle([1, 1, SW - 2, SH - 2], radius=cfg["shade_r"], fill=255)
        mm = np.asarray(mm.filter(ImageFilter.GaussianBlur(1.2))).astype("float32") / 255
        Y, X = np.mgrid[0:SH, 0:SW]
        r2 = ((X - SW / 2) / (SW / 2)) ** 2 + ((Y - SH / 2) / (SH / 2)) ** 2
        shade = np.clip(mm * (1 - cfg["shade_v"] * np.clip(r2 - 0.4, 0, None)), 0, 1)
    Image.fromarray((shade * 255).astype("uint8")).convert("RGB").save(W("shade.png"))
    return q


def hookgrad():
    y = np.arange(1920, dtype="float32")
    a = 140 * np.clip(1 - y / 640.0, 0, 1) ** 1.3
    arr = np.zeros((1920, 1080, 4), "uint8")
    arr[..., 3] = a[:, None].astype("uint8")
    Image.fromarray(arr, "RGBA").save(W("hookgrad.png"))


# =====================================================================  text del hook i stickers (part comuna)
def escriu(path, text):
    open(path, "w", encoding="utf-8").write(text)
    return path


def hook_drawtext(lines):
    """Cadena de filtres drawtext (retorna '' si no hi ha hook). La 1a linia va a HOOK_Y, la 2a 62 px mes avall."""
    out = []
    for i, ln in enumerate(lines[:2]):
        p = escriu(W(f"hook{i}.txt"), ln)
        out.append(f"drawtext=fontfile={FONT}:textfile={p}:expansion=none:fontsize=54:fontcolor=white:shadowcolor=black@0.9:shadowx=3:shadowy=3:"
                   f"x=(w-text_w)/2:y={HOOK_Y + 62 * i}")
    return ",".join(out)


def sticker_times(D):
    """Els stickers surten cap a la meitat del video: 'playlist in bio' 3.2 s i despres 'save playlist' 2.4 s."""
    s1 = max(1.0, D / 2 - 2.8)
    s2 = s1 + 3.2
    s3 = min(s2 + 2.4, D - 0.3)
    return s1, s2, s3


def stickers_filters(D, y, first, second):
    """Retorna (filtres_stickers_per_entrades, s1, s2). Entrades: indexs first (playlist) i second (save)."""
    s1, s2, s3 = sticker_times(D)
    f1 = (f"[{first}:v]scale=560:-1:flags=lanczos,format=rgba,fade=t=in:st={s1:.2f}:d=0.25:alpha=1,fade=t=out:st={s2:.2f}:d=0.25:alpha=1[st1];"
          f"[{second}:v]scale=560:-1:flags=lanczos,format=rgba,fade=t=in:st={s2:.2f}:d=0.25:alpha=1,fade=t=out:st={s3 - 0.25:.2f}:d=0.25:alpha=1[st2];")
    return f1, s1, s2


ENC_FINAL = ["-c:v", "libx264", "-preset", "medium", "-crf", "24", "-maxrate", "8M", "-bufsize", "16M", "-pix_fmt", "yuv420p",
             "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart"]


# =====================================================================  composicio POV
def comp_pov(key, screen_mp4, out, D, hl, promo, lay=None):
    cfg = PLATES[key]
    q = prep_plate(key, cfg, promo)
    hookgrad()
    (tlx, tly), (trx, try_), (brx, bry), (blx, bly) = q
    quad = f"x0={tlx:.1f}:y0={tly:.1f}:x1={trx:.1f}:y1={try_:.1f}:x2={blx:.1f}:y2={bly:.1f}:x3={brx:.1f}:y3={bry:.1f}"
    fl = cfg["flicker"]
    if cfg["crt"]:
        pre = ("[0:v]scale=1352:1014,pad=1440:1080:44:33:black,lenscorrection=k1=-0.06:k2=0:i=bilinear,format=gbrp,"
               f"eq={cfg['eq']},eq=brightness='{fl}*sin(2*PI*t*9)':eval=frame,format=rgb24,format=gbrp[s0];"
               "[4:v]format=gbrp[shade];[s0][shade]blend=all_mode=multiply,format=rgb24,format=gbrp[s1];"
               "[5:v]crop=1440:1080:0:'mod(t*140,1080)',format=gbrp[band];[s1][band]blend=all_mode=multiply,format=rgb24,format=gbrp[s2];[s2]")
    else:
        pre = ("[0:v]format=gbrp,"
               f"eq={cfg['eq']},eq=brightness='{fl}*sin(2*PI*t*9)':eval=frame,format=rgb24,format=gbrp[s0];"
               "[4:v]format=gbrp[shade];[s0][shade]blend=all_mode=multiply,format=rgb24,format=gbrp[s1];[s1]")
    A = (pre + f"scale=1080:1920,gblur=sigma={cfg['blur']},perspective={quad}:sense=destination:interpolation=cubic,format=gbrp,split=3[scr][scr2][scr3];"
         "[1:v]format=gbrp[plate];[2:v]format=gbrp[mask];[scr3]gblur=sigma=70[halo];"
         f"[plate][halo]blend=all_mode=screen:all_opacity={cfg['halo']},format=gbrp[p1];[p1][scr][mask]maskedmerge,format=gbrp[m1];"
         f"[scr2]gblur=sigma={cfg['bloom_s']}[bloom];[m1][bloom]blend=all_mode=screen:all_opacity={cfg['bloom']},format=gbrp[m2];"
         "[3:v]format=gbrp[refl];[m2][refl]blend=all_mode=screen:all_opacity=1,format=rgb24[o]")
    open(W("compA.txt"), "w").write(A)
    dw, dh = cfg["deg"]
    st, s1, s2 = stickers_filters(D, cfg["sticker_y"], 3, 4)
    B = f"[0:v]scale={dw}:{dh}:flags=bilinear,noise=alls={cfg['noise']}:allf=t,eq=saturation=0.97:contrast=1.04,unsharp={cfg['unsharp']},scale=1080:1920:flags=bicubic,format=yuva420p[cam];[cam][2:v]overlay=0:0,format=yuv420p[ch];"
    last = "ch"
    if promo == "direct":
        B += st
        B += f"[ch][st1]overlay=(W-w)/2:{cfg['sticker_y']}:format=auto[ch1];[ch1][st2]overlay=(W-w)/2:{cfg['sticker_y']}:format=auto[ch2];"
        last = "ch2"
    dt = hook_drawtext(hl)
    B += f"[{last}]{dt if dt else 'null'}[o]"
    open(W("compB.txt"), "w").write(B)
    ins_a = ["-i", screen_mp4, "-loop", "1", "-framerate", "30", "-i", W("plate.png"), "-loop", "1", "-framerate", "30", "-i", W("mask.png"),
             "-loop", "1", "-framerate", "30", "-i", W("reflex.png"), "-loop", "1", "-framerate", "30", "-i", W("shade.png")]
    if cfg["crt"]:
        ins_a += ["-loop", "1", "-framerate", "30", "-i", W("band_tall.png")]
    cmdA = ["ffmpeg", "-v", "error"] + ins_a + ["-filter_complex_script", W("compA.txt"), "-map", "[o]", "-t", f"{D:.3f}", "-r", str(FPS), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    z0, z1, ty = cfg["cam"]
    scx = sum(p[0] for p in q) / 4
    scy = sum(p[1] for p in q) / 4
    if cfg.get("focus") == "video" and lay:
        # el zoom s'acosta al reproductor del video (no a tota la pantalla): punt del reproductor -> coordenades de l'escena
        import cv2
        SWf, SHf = cfg["screen"]
        VXf, VYf, VWf, VHf = lay["video"]
        src = np.float32([[0, 0], [SWf, 0], [SWf, SHf], [0, SHf]])
        H = cv2.getPerspectiveTransform(src, np.float32(q))
        p = H @ np.array([VXf + VWf / 2, VYf + VHf / 2, 1.0])
        scx, scy = p[0] / p[2], p[1] / p[2]
    cmdC = [sys.executable, os.path.join(HERE, "nostalgia_cam.py"), f"{D:.3f}", f"{scx:.1f}", f"{scy:.1f}", "540", str(ty), str(z0), str(z1)]
    cmdB = (["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1080x1920", "-r", "30", "-i", "-", "-i", screen_mp4,
             "-loop", "1", "-framerate", "30", "-i", W("hookgrad.png"), "-loop", "1", "-framerate", "30", "-i", STICKER_PLAYLIST,
             "-loop", "1", "-framerate", "30", "-i", STICKER_SAVE, "-filter_complex_script", W("compB.txt"),
             "-map", "[o]", "-map", "1:a", "-t", f"{D:.3f}"] + ENC_FINAL + [out])
    pipeline([cmdA, cmdC, cmdB])


def pipeline(cmds):
    procs = []
    prev = None
    for i, c in enumerate(cmds):
        p = subprocess.Popen(c, stdin=prev.stdout if prev else None, stdout=subprocess.PIPE if i < len(cmds) - 1 else None, stderr=subprocess.PIPE)
        if prev:
            prev.stdout.close()
        procs.append(p)
        prev = p
    errs = []
    for p in procs:
        _, e = p.communicate()
        errs.append(e.decode(errors="ignore") if e else "")
    bad = [(p, e) for p, e in zip(procs, errs) if p.returncode not in (0, None)]
    if bad:
        for p, e in reversed(bad):
            if "Broken pipe" not in e or len(bad) == 1:
                print("ERROR al pipeline:", e[-2500:])
        sys.exit(1)


# =====================================================================  pantalla plana (display)
def comp_display(era, screen_mp4, out, D, hl, promo):
    hookgrad()
    SW, SH = {"xp": (1440, 1080), "vista": (1440, 900), "w7": (1280, 720)}[era]
    fh = int(round(1080 * SH / SW / 2) * 2)
    ypos = (1920 - fh) // 2 - 30
    sy = ypos + fh + 70
    st, s1, s2 = stickers_filters(D, sy, 3, 4)
    f = ("[0:v]split[a][b];[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,gblur=sigma=45,eq=brightness=-0.28:saturation=1.1[bg];"
         f"[b]scale=1080:{fh}:flags=lanczos[fg];[bg][fg]overlay=0:{ypos}[c0];[c0][2:v]overlay=0:0,format=yuv420p[ch];")
    last = "ch"
    if promo == "direct":
        f += st + f"[ch][st1]overlay=(W-w)/2:{sy}:format=auto[ch1];[ch1][st2]overlay=(W-w)/2:{sy}:format=auto[ch2];"
        last = "ch2"
    elif promo == "subtle":
        nota_adhesiva(200).save(W("nota.png"))
        f += f"[5:v]format=rgba,fade=t=in:st=1.0:d=0.4:alpha=1[nt];[{last}][nt]overlay=W-w-90:{ypos + fh + 10}:format=auto[c5];"
        last = "c5"
    dt = hook_drawtext(hl)
    f += f"[{last}]{dt if dt else 'null'}[o]"
    open(W("disp.txt"), "w").write(f)
    nota_in = W("nota.png") if os.path.exists(W("nota.png")) else STICKER_SAVE
    cmd = (["ffmpeg", "-v", "error", "-y", "-i", screen_mp4, "-i", screen_mp4, "-loop", "1", "-framerate", "30", "-i", W("hookgrad.png"),
            "-loop", "1", "-framerate", "30", "-i", STICKER_PLAYLIST, "-loop", "1", "-framerate", "30", "-i", STICKER_SAVE,
            "-loop", "1", "-framerate", "30", "-i", nota_in, "-filter_complex_script", W("disp.txt"), "-map", "[o]", "-map", "1:a", "-t", f"{D:.3f}"] + ENC_FINAL + [out])
    sh(cmd)


# =====================================================================  format hook (2014+): clip a pantalla completa
def caption_hook(out):
    im = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    # degradat a baix per llegir el text
    g = np.zeros((520, 1080, 4), "uint8")
    yy = np.arange(520, dtype="float32")
    g[..., 3] = (150 * np.clip(yy / 520.0, 0, 1) ** 1.5)[:, None].astype("uint8")
    im.alpha_composite(Image.fromarray(g, "RGBA"), (0, 1400))
    d = ImageDraw.Draw(im)
    maxw = 760
    items = [(ARTISTA, FONT, 50), ("“" + TITOL + "”", FONT_BOLD, 44), (f"Hardstyle | {ANY}", FONT_BOLD, 36)]
    y = 1255
    shd = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ds = ImageDraw.Draw(shd)
    rows = []
    for t, fp, sz in items:
        f = ImageFont.truetype(fp, sz)
        while f.getlength(t) > maxw and sz > 22:
            sz -= 1
            f = ImageFont.truetype(fp, sz)
        rows.append((t, f, sz))
    for t, f, sz in rows:
        ds.text((62, y + 3), t, font=f, fill=(0, 0, 0, 255))
        y += int(sz * 1.35)
    im.alpha_composite(shd.filter(ImageFilter.GaussianBlur(3)))
    d = ImageDraw.Draw(im)
    y = 1255
    for t, f, sz in rows:
        d.text((60, y), t, font=f, fill=(255, 255, 255, 255))
        y += int(sz * 1.35)
    im.save(out)


def comp_hook(clip, audio, out, D, hl, promo):
    hookgrad()
    caption_hook(W("caphook.png"))
    sy = 1190
    s1, s2, s3 = sticker_times(D)
    amb_st = promo == "direct" and D > 8
    cap_en = f":enable='not(between(t,{s1 - 0.05:.2f},{s3:.2f}))'" if amb_st else ""
    f = (f"[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920:(iw-1080)*{CROP_X:.3f}:(ih-1920)/2,setsar=1,format=yuv420p[v];"
         "[v][1:v]overlay=0:0[c0];"
         f"[2:v]format=rgba,fade=t=in:st=0.6:d=0.4:alpha=1[cap];[c0][cap]overlay=0:0:format=auto{cap_en}[c1];")
    last = "c1"
    n = 5
    if os.path.exists(LOGO):
        f += f"[3:v]scale=120:-1:flags=lanczos,format=rgba,colorchannelmixer=aa=0.85[lg];[{last}][lg]overlay=(W-w)/2:1428:format=auto[c2];"
        last = "c2"
    if amb_st:
        f += (f"[4:v]scale=560:-1:flags=lanczos,format=rgba,fade=t=in:st={s1:.2f}:d=0.25:alpha=1,fade=t=out:st={s2:.2f}:d=0.25:alpha=1[st1];"
              f"[5:v]scale=560:-1:flags=lanczos,format=rgba,fade=t=in:st={s2:.2f}:d=0.25:alpha=1,fade=t=out:st={s3 - 0.25:.2f}:d=0.25:alpha=1[st2];"
              f"[{last}][st1]overlay=(W-w)/2:{sy}:format=auto[c3];[c3][st2]overlay=(W-w)/2:{sy}:format=auto[c4];")
        last = "c4"
    elif promo == "subtle":
        nt = nota_adhesiva(200)
        nt.save(W("nota.png"))
        f += f"[6:v]format=rgba,fade=t=in:st=1.0:d=0.4:alpha=1[nt];[{last}][nt]overlay=W-w-150:1090:format=auto[c5];"
        last = "c5"
    dt = hook_drawtext(hl)
    f += f"[{last}]{dt if dt else 'null'}[o]"
    open(W("hookf.txt"), "w").write(f)
    logo_in = LOGO if os.path.exists(LOGO) else STICKER_SAVE
    nota_in = W("nota.png") if os.path.exists(W("nota.png")) else STICKER_SAVE
    cmd = (["ffmpeg", "-v", "error", "-y", "-i", clip, "-loop", "1", "-framerate", "30", "-i", W("hookgrad.png"),
            "-loop", "1", "-framerate", "30", "-i", W("caphook.png"), "-loop", "1", "-framerate", "30", "-i", logo_in,
            "-loop", "1", "-framerate", "30", "-i", STICKER_PLAYLIST, "-loop", "1", "-framerate", "30", "-i", STICKER_SAVE,
            "-loop", "1", "-framerate", "30", "-i", nota_in, "-i", audio,
            "-filter_complex_script", W("hookf.txt"), "-map", "[o]", "-map", "7:a", "-t", f"{D:.3f}"] + ENC_FINAL + [out])
    sh(cmd)


# =====================================================================  principal
def main():
    if not ARTISTA or not TITOL or not ANY:
        print("ERROR: falten ARTISTA, TITOL o ANY")
        sys.exit(1)
    if FI <= INICI:
        print("ERROR: el final ha de ser posterior a l'inici")
        sys.exit(1)
    D = FI - INICI
    if D > MAX_SEGONS:
        print(f"ERROR: el tram dura {D:.0f}s; el maxim son {MAX_SEGONS}s")
        sys.exit(1)
    era = epoca_de(ANY, MODE, FORMAT)
    hl = hook_lines()
    print(f"{ARTISTA} - {TITOL} ({ANY}) | era: {era} | tram {INICI:.1f}-{FI:.1f} ({D:.1f}s) | hook: {hl} | promo: {PROMO}")

    clip = W("clip.mp4")
    if LOCAL_CLIP:
        sh(["ffmpeg", "-v", "error", "-y", "-i", LOCAL_CLIP, "-ss", f"{INICI:.3f}", "-t", f"{D:.3f}", "-c:v", "libx264", "-preset", "fast", "-crf", "12",
            "-pix_fmt", "yuv420p", "-c:a", "aac", clip])
        total = None
    else:
        baixar(URL, INICI, FI, clip)
        total = durada_tema(URL)
    dur = total or 225.0
    sf = min(0.95, max(0.0, INICI / dur)) if total else 0.5
    if sf + D / dur > 1.0:
        sf = max(0.0, 1.0 - D / dur)
    audio = W("audio.wav")
    fer_audio(clip, D, audio)

    final = os.path.join(OUTDIR, "nostalgia_final.mp4")
    if os.path.exists(final):
        os.remove(final)
    if era == "hook":
        comp_hook(clip, audio, final, D, hl, PROMO)
    else:
        base = era.replace("_display", "")
        scr = W("screen.mp4")
        lay = pantalla_video(base, clip, audio, D, sf, dur, scr)
        if era.endswith("_display"):
            comp_display(base, scr, final, D, hl, PROMO)
        else:
            comp_pov(base, scr, final, D, hl, PROMO, lay)
    mb = os.path.getsize(final) / 1024 / 1024
    print(f"OK: {final} ({mb:.1f} MB)")


if __name__ == "__main__":
    main()
