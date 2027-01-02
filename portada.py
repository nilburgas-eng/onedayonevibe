# portada.py - v1.0 - PORTADA (MINIATURA) DEL PERFIL DE TIKTOK
# Estil: logo + "HARD [FORMAT]" a dalt, titol gran a sota, subtitol (dates de la setmana) i de fons un fotograma nitid del video.
# Compatible amb la crida que ja fan tots els generadors:
#     genera_portada(video, t_ini, t_fi, kicker, titol, subtitol, sortida)
# i amb les novetats:  etiqueta='RELEASES'  color='#FF3B5C'  marca='' (nomes 'HARD' als formats que ja el porten al nom: HARD STORIES/TALK/REWIND/NEWS)
# Va a l'arrel del repo, al costat de logo.png i dels altres .py.
import os, re, json, math, base64, subprocess, datetime, shutil
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1080, 1920
Y_CAPCALERA = 330          # a la graella del perfil TikTok es veu 3:4 centrat (y 240..1680): tot el text cau dins
AMPLE_TEXT = 940
LOGO = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'logo.png')
FONTS_DIR = os.environ.get('PORTADA_FONTS') or os.path.expanduser('~/fonts')
COLORS = {            # color de l'etiqueta segons el format (RELEASES, CHART i NOSTALGIA segueixen els colors de les portades de les playlists)
    'RELEASES': '#1E6FFF', 'CHART': '#E5383B', 'NOSTALGIA': '#FF8A1F',
    'NEWS': '#10B981', 'SETS': '#8B5CF6', 'DROPS': '#EC4899', 'TOP 10': '#14B8A6', 'TOP 5': '#FFB000',
    'GUESS': '#84CC16', 'ICONIC': '#D4AF37', 'HOOK': '#F43F5E',
    'REWIND': '#F5B700', 'TALK': '#FF8A1F', 'STORIES': '#2F8FE0',
    'EVOLUTION': '#06B6D4', 'THEN VS NOW': '#6366F1',
}
MESOS = ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC']


# ------------------------------------------------------------------ dates de la setmana
def setmana_dates(ref=None):
    """'DEC 28 - JAN 3': de dilluns a diumenge de la setmana de 'ref' (avui, hora de Madrid, si no es dona)."""
    if ref is None:
        try:
            from zoneinfo import ZoneInfo
            ref = datetime.datetime.now(ZoneInfo('Europe/Madrid')).date()
        except Exception:
            ref = datetime.date.today()
    dl = ref - datetime.timedelta(days=ref.weekday())
    dg = dl + datetime.timedelta(days=6)
    if dl.month == dg.month:
        return f"{MESOS[dl.month - 1]} {dl.day} – {dg.day}"
    return f"{MESOS[dl.month - 1]} {dl.day} – {MESOS[dg.month - 1]} {dg.day}"


def separa_titol_event(t):
    """'Sub Zero Project @ Defqon.1 2025' -> ('Sub Zero Project', 'Defqon.1 2025')."""
    m = re.split(r'\s+(?:@|at|a|-|–|—|\|)\s+', t or '', maxsplit=1)
    return (m[0].strip(), m[1].strip()) if len(m) == 2 else ((t or '').strip(), '')


# ------------------------------------------------------------------ fonts i text
def _font(noms, mida):
    cands = []
    for n in noms:
        cands += [os.path.join(FONTS_DIR, n), n]
    cands += ['/usr/share/fonts/truetype/google-fonts/ofl/anton/Anton-Regular.ttf',
              '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf']
    for c in cands:
        try:
            return ImageFont.truetype(c, mida)
        except Exception:
            continue
    return ImageFont.load_default()


def f_titol(m):  return _font(['Anton.ttf', 'Anton-Regular.ttf', 'BebasNeue.ttf'], m)
def f_text(m):   return _font(['Montserrat-ExtraBold.ttf', 'Montserrat-Bold.ttf'], m)


def amplada(text, font):
    b = font.getbbox(text)
    return b[2] - b[0]


def capa_text(text, font, color, inclina=0.20, vora=5, espai=0):
    """Capa RGBA amb el text (majuscules), en cursiva (inclinat) i amb vora negra. Torna la imatge."""
    text = text.upper()
    b = font.getbbox(text)
    tw, th = b[2] - b[0] + espai * len(text), font.size
    m = 30
    lay = Image.new('RGBA', (tw + 2 * m + int(th * abs(inclina)), th + 2 * m), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    x = m - b[0]
    if espai:
        for ch in text:
            d.text((x, m), ch, font=font, fill=color, stroke_width=vora, stroke_fill=(0, 0, 0, 230))
            x += font.getlength(ch) + espai
    else:
        d.text((x, m), text, font=font, fill=color, stroke_width=vora, stroke_fill=(0, 0, 0, 230))
    if inclina:
        lay = lay.transform(lay.size, Image.AFFINE, (1, inclina, -inclina * lay.height * 0.5, 0, 1, 0), Image.BICUBIC)
    return lay.crop(lay.getbbox()) if lay.getbbox() else lay


def ombra_de(lay, radi=10, alfa=0.75, desp=(0, 8)):
    a = lay.split()[3].point(lambda v: int(v * alfa))
    s = Image.new('RGBA', lay.size, (0, 0, 0, 0))
    s.putalpha(a)
    s = s.filter(ImageFilter.GaussianBlur(radi))
    return s, desp


def enganxa(img, lay, cx, y, ombra=True):
    """Posa 'lay' centrat a x=cx, amb la vora superior a y."""
    x = int(cx - lay.width / 2)
    if ombra:
        s, (dx, dy) = ombra_de(lay)
        img.alpha_composite(s, (x + dx, int(y) + dy)) if 0 <= x and x + s.width <= img.width else img.alpha_composite(s.crop((0, 0, min(s.width, img.width - x), s.height)), (max(0, x) + dx, int(y) + dy))
    img.alpha_composite(lay, (x, int(y)))


def hex_rgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


# ------------------------------------------------------------------ fotograma de fons
def _duracio(video):
    r = subprocess.run(['ffprobe', '-v', 'quiet', '-print_format', 'json', '-show_format', video], capture_output=True, text=True)
    try:
        return float(json.loads(r.stdout)['format']['duration'])
    except Exception:
        return 0.0


def _fotograma(video, t, mida=None):
    out = '/tmp/_portada_fr.png'
    if os.path.exists(out):
        os.remove(out)
    cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-ss', f'{max(0.0, t):.2f}', '-i', video, '-frames:v', '1']
    if mida:
        cmd += ['-vf', f'scale={mida}:-2']
    subprocess.run(cmd + [out], capture_output=True)
    if not os.path.exists(out) or os.path.getsize(out) < 500:
        return None
    im = Image.open(out).convert('RGB')
    im.load()
    return im


def puntua_fotograma(im):
    """Nitidesa + color + llum equilibrada. Descarta fotogrames cremats, foscos o gairebe monocroms."""
    g = np.asarray(im.convert('L'), dtype=np.float32)
    lap = (np.abs(g[1:-1, 1:-1] * 4 - g[:-2, 1:-1] - g[2:, 1:-1] - g[1:-1, :-2] - g[1:-1, 2:])).mean()
    hsv = np.asarray(im.convert('HSV'), dtype=np.float32)
    sat, llum = hsv[..., 1].mean() / 255, g.mean() / 255
    equilibri = 1 - abs(llum - 0.42) * 1.2
    punts = float(lap ** 0.5 * (0.4 + sat) * max(0.2, equilibri)) + 0.01
    if llum < 0.12 or llum > 0.80:      # fotograma fosc o cremat: queda darrer a la llista, pero no s'exclou (un festival de nit pot ser fosc del tot)
        punts *= 0.05
    return punts


def _candidats_font(video, t_ini, t_fi, n=12):
    """[(puntuacio, t)] dels fotogrames de la font, de mes a menys bo."""
    d = _duracio(video)
    if d > 0:
        t_fi = min(t_fi, d - 0.2)
    t_ini = max(0.0, min(t_ini, t_fi))
    temps = [t_ini + (t_fi - t_ini) * (k + 0.5) / n for k in range(n)] if t_fi > t_ini else [t_ini]
    punts = []
    for t in temps:
        im = _fotograma(video, t, 480)
        if im is not None:
            punts.append((puntua_fotograma(im), t))
    punts.sort(reverse=True)
    return punts


def tria_candidats(fonts, n=4):
    """fonts = [(video, t_ini, t_fi)], la primera es la del tema principal. Torna n candidats [(video, t)] diferents entre si:
    els 2 millors de la primera font i el millor de cadascuna de les altres (si nomes hi ha una font, els n millors separats)."""
    triats = []
    for k, (video, ti, tf) in enumerate(fonts):
        if not os.path.exists(video):
            continue
        punts = _candidats_font(video, float(ti or 0), float(tf if tf is not None else (ti or 0) + 5))
        quota = n if len(fonts) == 1 else (2 if k == 0 else 1)
        sep = 2.0 if len(fonts) == 1 else 3.0
        agafats = []
        for pt, t in punts:
            if all(abs(t - u) > sep for _, u in agafats) and len(agafats) < quota:
                agafats.append((pt, t))
        triats += [(pt, video, t) for pt, t in agafats]
    triats.sort(key=lambda z: -z[0])
    triats = triats[:n]
    if len(triats) > 1:
        millor = gemini_tria([(v, t) for _, v, t in triats])
        if millor is not None and 0 < millor < len(triats):
            triats.insert(0, triats.pop(millor))
    return [(v, t) for _, v, t in triats]


def gemini_tria(cands):
    """Opcional: amb GEMINI_API_KEY, Gemini tria el fotograma mes representatiu (sense text, logos ni cartells). Torna l'index o None."""
    clau = (os.environ.get('GEMINI_API_KEY') or '').strip()
    if not clau:
        return None
    try:
        import requests
        parts = [{'text': "These are candidate cover images for a hard dance / hardstyle TikTok video. Pick the best one: sharp, "
                  "representative of a festival or a DJ performance, good composition, with NO text, logos, title cards or watermarks. "
                  "Answer with JSON {\"best\": <index starting at 0>}."}]
        for video, t in cands:
            im = _fotograma(video, t, 384)
            if im is None:
                return None
            im.save('/tmp/_pc.jpg', quality=80)
            with open('/tmp/_pc.jpg', 'rb') as fh:
                parts.append({'inline_data': {'mime_type': 'image/jpeg', 'data': base64.b64encode(fh.read()).decode()}})
        base = os.environ.get('GEMINI_BASE') or 'https://generativelanguage.googleapis.com/v1beta'
        for model in (os.environ.get('GEMINI_MODELS') or 'gemini-3.8-flash,gemini-3.6-flash').split(','):
            r = requests.post(f"{base}/models/{model.strip()}:generateContent", timeout=90, headers={'x-goog-api-key': clau},
                              json={'contents': [{'role': 'user', 'parts': parts}],
                                    'generationConfig': {'responseMimeType': 'application/json', 'maxOutputTokens': 500}})
            if r.status_code != 200:
                continue
            txt = ''.join(p.get('text', '') for p in r.json()['candidates'][0]['content']['parts'])
            k = int(json.loads(txt[txt.find('{'):txt.rfind('}') + 1])['best'])
            if 0 <= k < len(cands):
                return k
    except Exception as e:
        print(f"   (Gemini no ha triat el fotograma de la portada: {type(e).__name__})")
    return None


def omple_vertical(im):
    """Retalla el fotograma a 1080x1920 (9:16) deixant la finestra on hi ha mes detall, i ajusta la mida."""
    w, h = im.size
    if w / h > W / H:                                     # mes ample que 9:16: es tria la franja amb mes energia
        nw = int(round(h * W / H))
        g = np.asarray(im.convert('L').resize((w // 4, h // 4)), dtype=np.float32)
        energia = np.abs(np.diff(g, axis=1)).sum(axis=0) + np.abs(np.diff(g, axis=0)).sum(axis=0)[:g.shape[1] - 1] * 0
        ample = max(1, nw // 4)
        cum = np.concatenate([[0], np.cumsum(energia)])
        millor, x0 = -1, (g.shape[1] - ample) // 2
        for x in range(0, max(1, g.shape[1] - ample)):
            v = cum[min(len(cum) - 1, x + ample)] - cum[x]
            v *= 1 - 0.35 * abs((x + ample / 2) - g.shape[1] / 2) / (g.shape[1] / 2)       # lleugera preferencia pel centre
            if v > millor:
                millor, x0 = v, x
        x0 = int(x0 * 4)
        im = im.crop((x0, 0, x0 + nw, h))
    else:
        nh = int(round(w * H / W))
        y0 = max(0, (h - nh) // 2)
        im = im.crop((0, y0, w, y0 + nh))
    return im.resize((W, H), Image.LANCZOS)


def degradats(img):
    arr = np.zeros((H, W), dtype=np.float32)
    dalt = np.clip(1 - np.arange(H) / 820.0, 0, 1) ** 1.6 * 0.72
    baix = np.clip((np.arange(H) - 1250) / 670.0, 0, 1) ** 1.5 * 0.45
    arr += (dalt + baix)[:, None]
    capa = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    capa.putalpha(Image.fromarray((np.clip(arr, 0, 1) * 255).astype(np.uint8)))
    img.alpha_composite(capa)


# ------------------------------------------------------------------ composicio
def capcalera(img, marca, etiqueta, color, y):
    fh = f_titol(92)
    t_marca = capa_text(marca, fh, (255, 255, 255, 255), inclina=0.18, vora=4) if marca else None
    t_tag = capa_text(etiqueta, fh, (255, 255, 255, 255) if sum(hex_rgb(color)) < 560 else (20, 20, 20, 255), inclina=0.18, vora=0)
    pad_x, pad_y = 30, 10
    tag_w, tag_h = t_tag.width + 2 * pad_x, t_tag.height + 2 * pad_y
    logo_h = int(tag_h * 1.15)
    logo = None
    if os.path.exists(LOGO):
        lg = Image.open(LOGO).convert('RGBA')
        logo = lg.resize((int(lg.width * logo_h / lg.height), logo_h), Image.LANCZOS)
    gap = 22
    ample = (logo.width + gap if logo else 0) + ((t_marca.width + gap) if t_marca else 0) + tag_w
    esc = min(1.0, 930 / ample)
    if esc < 1:                                        # un nom de format llarg: es redueix tot el bloc
        f = lambda im: im.resize((int(im.width * esc), int(im.height * esc)), Image.LANCZOS)
        t_marca = f(t_marca) if t_marca else None
        t_tag, logo = f(t_tag), (f(logo) if logo else None)
        tag_w, tag_h, gap, pad_x, pad_y = int(tag_w * esc), int(tag_h * esc), int(gap * esc), int(pad_x * esc), int(pad_y * esc)
        ample = (logo.width + gap if logo else 0) + ((t_marca.width + gap) if t_marca else 0) + tag_w
    x = (W - ample) // 2
    altura = max(tag_h, logo.height if logo else 0)
    cy = y + altura // 2
    if logo:
        s, (dx, dy) = ombra_de(logo, 8, 0.6, (0, 5))
        img.alpha_composite(s, (x + dx, cy - logo.height // 2 + dy))
        img.alpha_composite(logo, (x, cy - logo.height // 2))
        x += logo.width + gap
    if t_marca:
        enganxa_xy(img, t_marca, x, cy - t_marca.height // 2)
        x += t_marca.width + gap
    sk = int(tag_h * 0.18)                             # parallelogram inclinat com les lletres
    caixa = Image.new('RGBA', (tag_w + sk, tag_h), (0, 0, 0, 0))
    ImageDraw.Draw(caixa).polygon([(sk, 0), (tag_w + sk, 0), (tag_w, tag_h), (0, tag_h)], fill=hex_rgb(color) + (255,))
    s, (dx, dy) = ombra_de(caixa, 8, 0.6, (0, 6))
    img.alpha_composite(s, (x + dx, cy - tag_h // 2 + dy))
    img.alpha_composite(caixa, (x, cy - tag_h // 2))
    img.alpha_composite(t_tag, (x + sk // 2 + pad_x, cy - t_tag.height // 2))
    return y + altura


def enganxa_xy(img, lay, x, y):
    s, (dx, dy) = ombra_de(lay, 9, 0.7, (0, 6))
    img.alpha_composite(s, (x + dx, y + dy))
    img.alpha_composite(lay, (x, y))


def linies_titol(text, ample=AMPLE_TEXT, max_linies=2):
    """Majuscules; la mida mes gran (fins a 190 px) amb la qual el text cap a 'ample' en com a maxim 'max_linies' linies."""
    text = re.sub(r'\s+', ' ', (text or '').strip()).upper()
    if not text:
        return [], 100
    for mida in range(190, 69, -6):
        font = f_titol(mida)
        linies, cur = [], ''
        for p in text.split(' '):
            prova = (cur + ' ' + p).strip()
            if cur and amplada(prova, font) * 1.08 > ample:
                linies.append(cur)
                cur = p
            else:
                cur = prova
        linies.append(cur)
        if len(linies) <= max_linies and all(amplada(l, font) * 1.08 <= ample for l in linies):
            return linies, mida
    if max_linies < 3:          # titol molt llarg: s'accepta una tercera linia abans de reduir-lo fins a fer-lo il·legible
        return linies_titol(text, ample, max_linies + 1)
    for mida in range(66, 39, -4):      # darrer recurs: tres linies cada cop mes petites fins que hi capiguen
        font = f_titol(mida)
        linies, cur = [], ''
        for p in text.split(' '):
            prova = (cur + ' ' + p).strip()
            if cur and amplada(prova, font) * 1.08 > ample:
                linies.append(cur); cur = p
            else:
                cur = prova
        linies.append(cur)
        if all(amplada(l, font) * 1.08 <= ample for l in linies):
            return linies, mida
    return [text], 40


def _compon(fr, titol, subtitol, kicker, etiqueta, color, marca, sortida):
    img = omple_vertical(fr).convert('RGBA')
    degradats(img)
    y = capcalera(img, marca, etiqueta, color, Y_CAPCALERA)
    linies, mida = linies_titol(titol)
    y += 34
    font = f_titol(mida)
    for l in linies:
        lay = capa_text(l, font, (255, 255, 255, 255), inclina=0.10, vora=4)
        enganxa(img, lay, W / 2, y + (int(mida * 0.95) - lay.height) // 2)   # alcada de linia fixa: no depen de la vora ni de la inclinacio
        y += int(mida * 0.95)
    subs = ['' if not s else (setmana_dates() if s == 'AUTO_SETMANA' else s) for s in (subtitol, kicker)]
    for s in [x for x in subs if x]:
        y += 40
        lay = capa_text(s, f_text(50), (255, 255, 255, 255), inclina=0, vora=3, espai=3)
        lw = lay.width
        enganxa(img, lay, W / 2, y)
        cy = y + lay.height // 2
        d = ImageDraw.Draw(img)
        for lado in (-1, 1):                           # filets als costats, com «— 2026 —»
            x0 = W / 2 + lado * (lw / 2 + 28)
            x1 = x0 + lado * min(150, max(0, (W - 2 * 70 - lw) / 2 - 28))
            if abs(x1 - x0) > 20:
                d.line([(x0, cy), (x1, cy)], fill=hex_rgb(color) + (255,), width=4)
        y += lay.height
    os.makedirs(os.path.dirname(os.path.abspath(sortida)), exist_ok=True)
    img.convert('RGB').save(sortida, quality=95)
    return sortida


def genera_portades(fonts, titol='', subtitol='', kicker='', sortida='portada.png', etiqueta=None, color=None, marca='', n=4):
    """Genera fins a n portades diferents. La primera (la que Gemini considera millor) va a 'sortida'; les altres a
    'sortida_2.png', 'sortida_3.png'... Torna la llista de fitxers. fonts = [(video, t_ini, t_fi)]."""
    etiqueta = (etiqueta or 'TOP 5').upper()
    color = color or COLORS.get(etiqueta, '#FF3B5C')
    cands = tria_candidats(fonts, n)
    if not cands:
        raise RuntimeError("no s'ha pogut treure cap fotograma dels videos")
    base, ext = os.path.splitext(sortida)
    fitxers = []
    for k, (video, t) in enumerate(cands):
        fr = _fotograma(video, t)
        if fr is None:
            continue
        f = sortida if not fitxers else f"{base}_{len(fitxers) + 1}{ext}"
        _compon(fr, titol, subtitol, kicker, etiqueta, color, marca, f)
        fitxers.append(f)
        print(f"   Portada {len(fitxers)} guardada: {f} (fotograma a {t:.1f}s)")
    return fitxers


def genera_portada(video, t_ini=0.0, t_fi=None, kicker='', titol='', subtitol='', sortida='portada.png',
                   etiqueta=None, color=None, marca='', **_):
    """Compatible amb tots els generadors: una sola portada. subtitol='AUTO_SETMANA' posa les dates de la setmana (dilluns-diumenge)."""
    f = genera_portades([(video, t_ini, t_fi if t_fi is not None else float(t_ini or 0) + 5)], titol=titol, subtitol=subtitol,
                        kicker=kicker, sortida=sortida, etiqueta=etiqueta, color=color, marca=marca, n=1)
    return f[0]
