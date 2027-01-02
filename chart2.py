import os, json, re, subprocess, base64, shutil, time
import librosa, numpy as np
from scipy.signal import find_peaks, butter, filtfilt
import requests

import odov_comu as OC
try:
    from portada import genera_portades, setmana_dates
except Exception as _e:      # si falta portada.py al repo, el video es fa igualment sense portada
    print(f"AVIS: no es pot carregar portada.py ({_e}); no es generara la portada")
    def genera_portades(*a, **k):
        return []
    setmana_dates = None
PORTADA_SRCS = {}            # pos -> (video, t_ini, t_fi): d'on es treu el fotograma de la portada
OUTPUT = os.path.expanduser("~/output")
FONTS  = os.path.expanduser("~/fonts")
os.makedirs(OUTPUT, exist_ok=True)

FONT_BEBAS     = f"{FONTS}/BebasNeue.ttf"
FONT_SEMIBOLD  = f"{FONTS}/Montserrat-SemiBold.ttf"
FONT_EXTRABOLD = f"{FONTS}/Montserrat-ExtraBold.ttf"
FONT_MEDIUM    = f"{FONTS}/Montserrat-Medium.ttf"
FONT_FALLBACK  = f"{FONTS}/Montserrat-Bold.ttf"

for font_path in [FONT_BEBAS, FONT_SEMIBOLD, FONT_EXTRABOLD, FONT_MEDIUM]:
    if not os.path.exists(font_path) or os.path.getsize(font_path) < 1000:
        if font_path == FONT_BEBAS: FONT_BEBAS = FONT_FALLBACK
        elif font_path == FONT_SEMIBOLD: FONT_SEMIBOLD = FONT_FALLBACK
        elif font_path == FONT_EXTRABOLD: FONT_EXTRABOLD = FONT_FALLBACK
        elif font_path == FONT_MEDIUM: FONT_MEDIUM = FONT_FALLBACK

ESTIL             = os.environ.get('ESTIL', 'energetic')
SETMANA_TEXT_ENV  = os.environ.get('SETMANA_TEXT', '')
GENERE            = os.environ.get('GENERE', 'electronica')
SPOTIFY_CLIENT_ID = os.environ.get('SPOTIFY_CLIENT_ID', '')
SPOTIFY_SECRET    = os.environ.get('SPOTIFY_CLIENT_SECRET', '')
COMPTE            = "@onedayonevibe"
SUBTITOL          = "Hard Dance"   # subtitol sota l'@ al final del video (abans: "Electronic Vibes Daily")
DURADA_CLIP       = 8
DURADA_TOP1       = 12
DURADA_OUTRO      = 2.0
FADE_DURADA       = 0.3

# Qualitat: els clips intermedis es guarden gairebe sense perdua (crf 12) i el video final es codifica una sola vegada mes (crf 16)
VIDEO_OPTS = "-c:v libx264 -preset slow -crf 16 -profile:v high -maxrate 24M -bufsize 48M -pix_fmt yuv420p -colorspace bt709 -color_primaries bt709 -color_trc bt709 -movflags +faststart"
VIDEO_OPTS_CLIP = "-c:v libx264 -preset fast -crf 12 -pix_fmt yuv420p -colorspace bt709 -color_primaries bt709 -color_trc bt709"

SPEED_FACTOR = 1.03   # acceleracio subtil audio+video. 1.0 = desactivat

COLOR_ACCENT = "0x00BFFF"

LOGO_PATH    = "logo.png"
LOGO_W       = 90
LOGO_OPACITY = 0.85
LOGO_MARGIN  = 30
LOGO_ACTIU   = os.path.exists(LOGO_PATH)

def trobar_fitxer_sense_distingir_majuscules(nom_base):
    for f in os.listdir('.'):
        if f.lower() == nom_base.lower():
            return f
    return None

# Aquest format fa servir "PLAYLIST IN BIO!" (primer) i "SAVE PLAYLIST" (despres) en lloc del Follow/Thanks.
# Fitxers a l'arrel del repo: sticker_playlist.png i sticker_save.png (valen les imatges originals, amb emblema i tot:
# el programa treu l'emblema i deixa nomes el boto). Si en falta algun, es fan servir Follow/Thanks.
def assegura_pillow():
    """Si Pillow no esta instal.lat (el workflow no el demana), l'instal.la en aquest moment."""
    try:
        import PIL  # noqa
        return True
    except ImportError:
        import sys as _sys
        for extra in ([], ['--break-system-packages']):
            r = subprocess.run([_sys.executable, '-m', 'pip', 'install', '-q', 'pillow'] + extra, capture_output=True, text=True)
            if r.returncode == 0:
                print("   Pillow instal.lat")
                return True
        print("   AVIS: no s'ha pogut instal.lar Pillow")
        return False

assegura_pillow()

def preparar_botons(p1, p2):
    """Deixa les dues imatges amb el mateix llenc, sense l'emblema de dalt i amb el boto alineat.
    Torna (ruta1, ruta2) o None si no es pot."""
    try:
        from PIL import Image
        dades = []
        for path in (p1, p2):
            im = Image.open(path).convert('RGBA')
            w, h = im.size
            px = im.getchannel('A').load()
            xs = range(int(w * 0.25), int(w * 0.75), 3)
            solid = [all(px[x, y] > 20 for x in xs) for y in range(h)]      # files on el boto es opac de punta a punta
            runs, ini = [], None
            for y, v in enumerate(solid + [False]):
                if v and ini is None:
                    ini = y
                if not v and ini is not None:
                    runs.append((ini, y - 1)); ini = None
            if not runs:
                return None
            top, bot = max(runs, key=lambda r: r[1] - r[0])                 # el tros opac mes alt = el boto
            clar = Image.new('RGBA', (int(w * 0.40), top), (0, 0, 0, 0))
            im.paste(clar, (int(w * 0.30), 0))                                # esborra l'emblema que hi ha per sobre
            bb = im.getchannel('A').point(lambda v: 255 if v > 20 else 0).getbbox()
            dades.append((im, bb, (top + bot) / 2))
        amp = max(d[1][2] - d[1][0] for d in dades) + 4
        amunt = max(d[2] - d[1][1] for d in dades) + 2
        avall = max(d[1][3] - d[2] for d in dades) + 2
        sortides = []
        for i, (im, bb, cy) in enumerate(dades):
            llenc = Image.new('RGBA', (amp, int(amunt + avall)), (0, 0, 0, 0))
            tros = im.crop(bb)
            llenc.alpha_composite(tros, ((amp - tros.size[0]) // 2, int(amunt - (cy - bb[1]))))
            os.makedirs(os.path.expanduser("~/videos"), exist_ok=True)
            ruta = os.path.expanduser(f"~/videos/boto_playlist_{i + 1}.png")
            llenc.save(ruta)
            sortides.append(ruta)
        print(f"   Botons preparats: {amp}x{int(amunt + avall)} px")
        return tuple(sortides)
    except Exception as e:
        print(f"   AVIS: no s'han pogut preparar els botons ({type(e).__name__}: {e})")
        return None

def trobar_sticker_tolerant(prefix):
    """Busca 'sticker_playlist...' sense distingir majuscules i amb qualsevol extensio .png/.PNG (tambe 'x.png.PNG').
    Mira primer a l'arrel del repo i, si no hi es, dins de qualsevol carpeta."""
    def valid(f):
        return f.lower().startswith(prefix) and '.png' in f.lower()
    cands = [f for f in os.listdir('.') if valid(f)]
    cands.sort(key=lambda n: (len(n), n))
    if cands:
        return cands[0]
    for arrel, dirs, fitxers in os.walk('.'):
        dirs[:] = [d for d in dirs if not d.startswith('.')]
        for f in sorted(fitxers, key=lambda n: (len(n), n)):
            if valid(f):
                return os.path.join(arrel, f)
    return None

_PL_PLAYLIST = trobar_sticker_tolerant("sticker_playlist")
_PL_SAVE     = trobar_sticker_tolerant("sticker_save")
print(f"Stickers nous trobats: playlist={_PL_PLAYLIST}, save={_PL_SAVE}")
if not (_PL_PLAYLIST and _PL_SAVE):
    _pngs = []
    for _arrel, _dirs, _fitxers in os.walk('.'):
        _dirs[:] = [d for d in _dirs if not d.startswith('.')]
        _pngs += [os.path.join(_arrel, f) for f in _fitxers if f.lower().endswith('.png')]
    print("   PNG que hi ha al repo: " + ", ".join(sorted(_pngs)))
_PL_PREP     = preparar_botons(_PL_PLAYLIST, _PL_SAVE) if (_PL_PLAYLIST and _PL_SAVE) else None
if _PL_PREP:
    STICKER_FOLLOW_PATH, STICKER_THANKS_PATH = _PL_PREP
    print("Stickers: Playlist in bio + Save playlist (v3)")
else:
    STICKER_FOLLOW_PATH = trobar_fitxer_sense_distingir_majuscules("sticker_follow.png") or "sticker_follow.png"
    STICKER_THANKS_PATH = trobar_fitxer_sense_distingir_majuscules("sticker_thanks.png") or "sticker_thanks.png"
    print("Stickers: Follow + Thanks (no trobo sticker_playlist.png / sticker_save.png)")
STICKER_ACTIU = os.path.exists(STICKER_FOLLOW_PATH) and os.path.exists(STICKER_THANKS_PATH)
STICKER_W = 220
STICKER_Y = 1180

# ---------- PROVA: logo fix a baix + boto FOLLOW a la meitat del video (igual que chart2) ----------
# True  = el logo surt sempre a baix, just sobre del @compte del final. A la meitat del video apareix el
#         boto FOLLOW (gran) just a sobre del logo, i despres el Thanks.
# False = comportament anterior (logo a la cantonada + Follow/Thanks al principi).
PROVA_FOLLOW_MIG = True
LOGO_CENTRE_W    = 120    # amplada del logo
LOGO_CENTRE_CY   = 1488   # centre vertical del logo: a baix, just sobre del @compte del final (y=1560)
FOLLOW_W         = 437    # amplada total del sticker (el boto visible en fa ~77%)
FOLLOW_GAP       = 14     # separacio entre el boto i el logo
THANKS_MIG       = True   # despres del Follow, mostrar el Thanks
FOLLOW_DURADA    = 3.2   # "Playlist in bio" (abans 2.1)
THANKS_DURADA    = 2.4   # "Save playlist" (abans 1.8)
CTA_FADE         = 0.3
LOGO_PER_CLIP    = LOGO_ACTIU and not PROVA_FOLLOW_MIG
STICKER_PER_CLIP = STICKER_ACTIU and not PROVA_FOLLOW_MIG
# valors per defecte (stickers de 1215x1295) per si no es pot llegir la imatge
DEF_FOLLOW = (0.47413, 0.78764, 1295 / 1215)
DEF_THANKS = (0.49807, 0.70039, 1295 / 1215)

def mesurar_cta(path, per_defecte):
    """Prepara un sticker per quedar-nos nomes amb el boto, sense l'emblema de dalt.
    Torna (y0, y1, aspect): primera fila despres de l'emblema, ultima fila visible (fraccions de l'alcada)
    i alcada/amplada de la imatge. Si no es pot llegir (p. ex. sense Pillow), torna 'per_defecte'."""
    try:
        from PIL import Image
        alfa = Image.open(path).convert('RGBA').getchannel('A')
        w, h = alfa.size
        if h / w < 0.8:                          # imatge molt ampla = ja es nomes el boto (sense emblema): s'usa sencera
            return 0.0, 1.0, h / w
        dades = alfa.tobytes()
        files = [dades[y * w:(y + 1) * w] for y in range(h)]
        visibles = [y for y in range(h) if max(files[y]) > 20]
        c0, c1 = int(w * 0.40), int(w * 0.60)          # franja central, per on baixa l'emblema
        y0 = None
        for y in range(visibles[0], h):
            if max(files[y][c0:c1]) <= 20:              # primera fila amb el centre buit: l'emblema ja ha acabat
                y0 = y
                break
        if y0 is None or y0 >= visibles[-1]:
            y0 = int(visibles[0] + 0.45 * (visibles[-1] - visibles[0]))
        return y0 / h, (visibles[-1] + 1) / h, h / w
    except Exception as e:
        print(f"   AVIS: no s'ha pogut mesurar el sticker ({e}), uso mides per defecte")
        return per_defecte


COVER_W  = 280
COVER_H  = 280
COVER_X  = 90
COVER_Y  = 500
X_INFO   = 410
# Colors del podi: el #3, #2 i #1 pugen de to (bronze, plata, or); la resta es queden en blanc.
COLORS_PODI = {3: '0xDE9250', 2: '0xD6DEE8', 1: '0xFFC82E'}
Y_NUM    = 500
Y_NOM1   = 640
Y_NOM2   = 710
Y_TITOL1  = 260
Y_TITOL1B = 330
Y_TITOL2  = 400
Y_ARTISTA = 790
Y_BAR    = 870
BAR_X    = 90
BAR_W    = 980
Y_OUTRO  = 1560
Y_OUTRO2 = 1618


def get_spotify_token():
    return OC.spotify_token(SPOTIFY_CLIENT_ID, SPOTIFY_SECRET)


def get_spotify_cover(nom_canco, artista, token):
    """Spotify -> Deezer -> iTunes (odov_comu.py). Funciona tambe sense token de Spotify."""
    d, font = OC.obtenir_portada(nom_canco, artista, token)
    if d:
        print(f"   (portada trobada a {font})")
    return d


def get_spotify_artist_image(artista, token):
    return OC.foto_artista_spotify(artista, token)


def get_youtube_thumbnail(yt_url):
    if not yt_url:
        return None
    m = re.search(r'(?:v=|youtu\.be/|shorts/|embed/)([A-Za-z0-9_-]{11})', yt_url)
    if not m:
        return None
    vid = m.group(1)
    for qualitat in ['maxresdefault', 'hqdefault']:
        try:
            r = requests.get(f"https://img.youtube.com/vi/{vid}/{qualitat}.jpg", timeout=15)
            if r.status_code == 200 and len(r.content) > 2000:
                return r.content
        except:
            pass
    return None


def partir_nom(nom, max_chars=22):
    if len(nom) <= max_chars:
        return nom, ""
    idx = nom.rfind(' ', 0, max_chars)
    if idx == -1:
        idx = max_chars
    return nom[:idx].strip(), nom[idx:].strip()


def trobar_moment_impactant(audio_path, duracio_total, estil='energetic'):
    try:
        audio, sr = librosa.load(audio_path, sr=22050, mono=True)
        hop_length = 512
        inici_cerca = min(30, duracio_total * 0.15)
        inici_sample = int(inici_cerca * sr)
        audio_tall = audio[inici_sample:]
        rms = librosa.feature.rms(y=audio_tall, frame_length=2048, hop_length=hop_length)[0]
        times = librosa.frames_to_time(np.arange(len(rms)), sr=sr, hop_length=hop_length)
        rms_smooth = np.convolve(rms, np.ones(50)/50, mode='same')
        nyq = sr / 2
        if estil == 'melodic':
            b, a = butter(4, [500/nyq, 4000/nyq], btype='band')
            audio_target = filtfilt(b, a, audio_tall)
        elif estil == 'vocal':
            b_voc, a_voc = butter(4, [750/nyq, 2500/nyq], btype='band')
            audio_vocal = filtfilt(b_voc, a_voc, audio_tall)
            rms_vocal = librosa.feature.rms(y=audio_vocal, frame_length=2048, hop_length=hop_length)[0]
            rms_vocal_smooth = np.convolve(rms_vocal, np.ones(50)/50, mode='same')
            rms_combined = rms_vocal_smooth * 0.6 + rms_smooth * 0.4
            llindar = np.max(rms_smooth) * 0.65
            candidats, _ = find_peaks(rms_smooth, height=llindar, distance=sr//hop_length*15)
            if len(candidats) == 0:
                candidats = [np.argmax(rms_smooth)]
            millor = max(candidats, key=lambda i: rms_combined[min(i, len(rms_combined)-1)])
            moment = max(inici_cerca, inici_cerca + times[min(millor, len(times)-1)] - 2)
            return moment
        else:
            b, a = butter(4, 100/nyq, btype='low')
            audio_target = filtfilt(b, a, audio_tall)
        rms_target = librosa.feature.rms(y=audio_target, frame_length=2048, hop_length=hop_length)[0]
        rms_target_smooth = np.convolve(rms_target, np.ones(50)/50, mode='same')
        llindar = np.max(rms_smooth) * 0.65
        candidats, _ = find_peaks(rms_smooth, height=llindar, distance=sr//hop_length*15)
        if len(candidats) == 0:
            candidats = [np.argmax(rms_smooth)]
        millor = max(candidats, key=lambda i: rms_target_smooth[min(i, len(rms_target_smooth)-1)])
        moment = max(inici_cerca, inici_cerca + times[min(millor, len(times)-1)] - 2)
        return moment
    except Exception as e:
        print(f"   Error deteccio: {e}")
        return 30.0


# =====================================================================================
#  MARQUES "NEW" i FLETXES (puja / baixa respecte la setmana anterior)
#  - L'historial es guarda a chart_historial.json (a l'arrel del repo, el workflow el puja).
#  - Un tema es reconeix per titol + artista (sense accents, sense (Extended Mix), sense feat...).
#  - Si no hi ha historial (primera vegada) no surt cap marca; la setmana seguent ja sortiran.
#  - Cada tema pot portar el camp 'prev' (des de la web app) per corregir a ma:
#      ''/absent = automatic | 'new' = NEW | '-' = sense marca | '7' = abans era el #7
# =====================================================================================
import unicodedata
from datetime import datetime, timezone

HIST_PATH     = "chart_historial.json"
MARQUES_ACTIU = os.environ.get('MARQUES', 'si').strip().lower() != 'no'
GUARDAR_HIST  = os.environ.get('GUARDAR_HISTORIAL', 'si').strip().lower() != 'no'
SUPLENTS_RAW  = os.environ.get('SUPLENTS', '')
HIST_MIN_DIES = 4      # una "setmana anterior" ha de tenir com a minim 4 dies; si es torna a generar abans, se sobreescriu
HIST_MAX      = 40     # maxim de setmanes guardades
BADGE_GAP     = 30     # separacio entre el numero (#5) i la marca
BADGE_DY      = 0      # ajust vertical fi de la marca respecte al numero (px)
ARA_UTC       = datetime.now(timezone.utc)


def _sense_accents(s):
    return ''.join(c for c in unicodedata.normalize('NFD', str(s or '')) if unicodedata.category(c) != 'Mn')


def norm_titol(s):
    s = _sense_accents(s).lower()
    s = re.sub(r'\([^)]*\)|\[[^\]]*\]', ' ', s)          # (Extended Mix), [Official Video]...
    s = re.sub(r'\s[-–—]\s.*$', ' ', s)          # " - Radio Edit"
    s = re.sub(r'[^a-z0-9]+', ' ', s)
    return s.strip()


def artistes_set(s):
    s = _sense_accents(s).lower()
    parts = re.split(r',|&|\+|/|\bfeat\.?(?=\s|$)|\bft\.?(?=\s|$)|\bfeaturing\b|\bvs\.?(?=\s|$)|\bwith\b|\bx\b', s)
    out = set()
    for p in parts:
        p = re.sub(r'[^a-z0-9]+', ' ', p).strip()
        if p:
            out.add(p)
    return out


def mateix_tema(a, b):
    ta = norm_titol(a.get('nom'))
    if not ta or ta != norm_titol(b.get('nom')):
        return False
    sa, sb = artistes_set(a.get('artista')), artistes_set(b.get('artista'))
    if not sa or not sb:
        return True
    return bool(sa & sb)


def llegir_historial():
    try:
        with open(HIST_PATH, encoding='utf-8') as f:
            h = json.load(f)
        if isinstance(h, dict) and isinstance(h.get('snapshots'), list):
            return h
    except Exception:
        pass
    return {'snapshots': []}


def _edat_dies(snap):
    try:
        d = datetime.fromisoformat(str(snap.get('data', '')).replace('Z', '+00:00'))
        return (ARA_UTC - d).total_seconds() / 86400
    except Exception:
        return 0


def trobar_referencia(hist, genere):
    cands = [s for s in hist.get('snapshots', []) if s.get('genere') == genere and _edat_dies(s) >= HIST_MIN_DIES]
    return max(cands, key=lambda s: s.get('data', '')) if cands else None


def marca_per_track(track, ref):
    """Torna ('new',) | ('up', n) | ('down', n) | ('same',) | None (sense marca)."""
    manual = str(track.get('prev', '') or '').strip().lower()
    pos = int(track['pos'])
    if manual in ('-', 'cap', 'none', 'no'):
        return None
    if manual in ('new', 'n', 'nou', 'nova'):
        return ('new',)
    prev = None
    if manual.isdigit():
        prev = int(manual)
    else:
        if ref is None:
            return None
        for r in ref.get('tracks', []):
            if mateix_tema(track, r):
                prev = int(r.get('pos') or 0) or None
                break
        if prev is None:
            return ('new',)
    d = prev - pos
    if d > 0:
        return ('up', d)
    if d < 0:
        return ('down', -d)
    return ('same',)


def text_marca(m):
    if not m:
        return '-'
    return {'new': 'NEW', 'up': f'UP +{m[1] if len(m) > 1 else 0}', 'down': f'DOWN -{m[1] if len(m) > 1 else 0}', 'same': '='}[m[0]]


def crear_badge(marca, path):
    """Dibuixa la marca (NEW / fletxa + posicions) en un PNG transparent. Torna (ample, alt) finals."""
    from PIL import Image, ImageDraw, ImageFont
    S = 3                     # supermostreig per tenir vores suaus
    H = 76 * S
    try:
        f = ImageFont.truetype(FONT_EXTRABOLD, 42 * S)
    except Exception:
        f = ImageFont.load_default()
    tipus = marca[0]
    if tipus == 'new':
        text, fg = 'NEW', (0, 0, 0, 255)
        tw = f.getlength(text)
        W = int(tw + 52 * S)
        img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((0, 0, W - 1, H - 1), radius=H // 2, fill=(255, 194, 26, 255))
        d.text((W / 2, H / 2), text, font=f, fill=fg, anchor='mm')
    else:
        if tipus == 'up':
            color, text = (36, 224, 112, 255), str(marca[1])
        elif tipus == 'down':
            color, text = (255, 72, 72, 255), str(marca[1])
        else:
            color, text = (235, 235, 235, 255), ''
        pad = 26 * S
        tri_w, tri_h = 34 * S, 30 * S
        if tipus == 'same':
            W = pad * 2 + 40 * S
        else:
            tw = f.getlength(text)
            W = int(pad + tri_w + 14 * S + tw + pad)
        img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((0, 0, W - 1, H - 1), radius=H // 2, fill=(0, 0, 0, 150))
        cy = H / 2
        if tipus == 'same':
            bx0, bx1 = (W - 40 * S) / 2, (W + 40 * S) / 2
            d.rounded_rectangle((bx0, cy - 15 * S, bx1, cy - 6 * S), radius=4 * S, fill=color)
            d.rounded_rectangle((bx0, cy + 6 * S, bx1, cy + 15 * S), radius=4 * S, fill=color)
        else:
            x0 = pad
            if tipus == 'up':
                pts = [(x0, cy + tri_h / 2), (x0 + tri_w, cy + tri_h / 2), (x0 + tri_w / 2, cy - tri_h / 2)]
            else:
                pts = [(x0, cy - tri_h / 2), (x0 + tri_w, cy - tri_h / 2), (x0 + tri_w / 2, cy + tri_h / 2)]
            d.polygon(pts, fill=color)
            d.text((x0 + tri_w + 14 * S, cy), text, font=f, fill=(255, 255, 255, 255), anchor='lm')
    img = img.resize((W // S, H // S), Image.LANCZOS)
    img.save(path)
    return img.size


def guardar_historial(tracks_video, suplents, genere, setmana):
    hist = llegir_historial()
    # si ja hi ha una generacio d'aquesta mateixa setmana (menys de HIST_MIN_DIES), es substitueix
    snaps = [s for s in hist['snapshots'] if not (s.get('genere') == genere and _edat_dies(s) < HIST_MIN_DIES)]
    llista = [{'pos': int(t['pos']), 'nom': t.get('nom', ''), 'artista': t.get('artista', '')} for t in tracks_video]
    llista += [{'pos': int(s['pos']), 'nom': s.get('nom', ''), 'artista': s.get('artista', '')} for s in suplents]
    snaps.append({'data': ARA_UTC.isoformat(timespec='seconds'), 'setmana': setmana, 'genere': genere, 'tracks': llista})
    snaps = sorted(snaps, key=lambda s: s.get('data', ''))[-HIST_MAX:]
    with open(HIST_PATH, 'w', encoding='utf-8') as f:
        json.dump({'snapshots': snaps}, f, ensure_ascii=False, indent=1)
    print(f"Historial guardat ({len(llista)} temes) a {HIST_PATH}")


TRACKS_RAW = os.environ.get('TRACKS', '')
print("Carregant tracks rebuts...")
tracks = json.loads(TRACKS_RAW)
setmana_text = SETMANA_TEXT_ENV
for t in tracks:
    if t.get('timestamp_manual') not in (None, '', 0):
        t['timestamp_manual'] = float(t['timestamp_manual'])
    else:
        t['timestamp_manual'] = None

if not tracks:
    print("ERROR: No s'han trobat tracks")
    exit(1)

print(f"\nTracks ({len(tracks)}):")
for t in tracks:
    print(f"  #{t['pos']}: {t['nom']} - {t['artista']}")

# ---------- marques NEW / fletxes ----------
suplents = []
try:
    suplents = json.loads(SUPLENTS_RAW) if SUPLENTS_RAW.strip() else []
    if not isinstance(suplents, list):
        suplents = []
except Exception as e:
    print(f"AVIS: no s'han pogut llegir els suplents ({e})")
    suplents = []

historial = llegir_historial()
referencia = trobar_referencia(historial, GENERE)
marques = {}
if not MARQUES_ACTIU:
    print("\nMarques NEW/fletxes: desactivades")
else:
    if referencia:
        print(f"\nMarques NEW/fletxes: comparant amb la setmana anterior ({referencia.get('setmana') or referencia.get('data')}, {len(referencia.get('tracks', []))} temes)")
    else:
        print("\nMarques NEW/fletxes: no hi ha historial anterior (primera vegada), no sortiran marques aquesta setmana")
    for t in tracks:
        m = marca_per_track(t, referencia)
        if m:
            marques[int(t['pos'])] = m
        print(f"   #{t['pos']}: {text_marca(m)}{'  (manual)' if str(t.get('prev', '') or '').strip() else ''}")

print("\nObtenint token de Spotify...")
spotify_token = get_spotify_token()
print("Token OK" if spotify_token else "Sense token Spotify")

if GENERE == 'hardstyle':
    titol_l1 = "THE #1 HARDSTYLE"
    titol_l2 = "TRACK THIS WEEK"
else:
    titol_l1 = "THE #1 ELECTRONIC"
    titol_l2 = "TRACK THIS WEEK"

clips_paths = []

max_pos = max(t['pos'] for t in tracks)
if PROVA_FOLLOW_MIG:
    print("\nPROVA ACTIVA: logo a baix + Follow/Thanks a la meitat del video")
elif STICKER_ACTIU:
    print(f"\nStickers Follow/Thanks actius, apareixeran al primer clip (#{max_pos})")

for track in tracks:
    pos              = track['pos']
    nom              = track['nom']
    artista          = track.get('artista', '')
    yt_url           = track.get('yt_url')
    video_manual     = track.get('video_manual')
    fons_alt         = track.get('fons_alt')
    fons_alt_yt      = track.get('fons_alt_yt')
    fons_alt_ts      = track.get('fons_alt_ts')
    timestamp_manual = track.get('timestamp_manual')
    nom_manual       = track.get('nom_manual')
    durada           = DURADA_TOP1 if pos == 1 else DURADA_CLIP
    es_ultim         = (pos == 1)
    es_primer        = (pos == max_pos)

    print(f"\nClip #{pos}: {nom} - {artista}")

    video_path = os.path.expanduser(f"~/videos/{pos:02d}.mp4")
    audio_path = os.path.expanduser(f"~/videos/{pos:02d}.wav")
    thumb_path = os.path.expanduser(f"~/videos/{pos:02d}_thumb.jpg")
    os.makedirs(os.path.expanduser("~/videos"), exist_ok=True)

    # ---------- PORTADA ----------
    cover_manual = track.get('cover_manual')
    cover_none   = track.get('cover_none', False)

    if cover_manual and cover_manual.startswith('http'):
        try:
            cover_data = requests.get(cover_manual, timeout=30).content
            if cover_data and len(cover_data) > 500:
                with open(thumb_path, 'wb') as f:
                    f.write(cover_data)
                print(f"   Portada manual OK ({cover_manual})")
        except Exception as e:
            print(f"   ERROR descarregant portada manual: {e}")
    elif cover_manual and os.path.exists(cover_manual) and os.path.getsize(cover_manual) > 1000:
        shutil.copy(cover_manual, thumb_path)
        print(f"   Portada manual OK ({cover_manual})")
    elif not cover_none:
        cover_url = track.get('cover_url')
        if cover_url:
            try:
                cover_data = requests.get(cover_url, timeout=15).content
                if cover_data and len(cover_data) > 1000:
                    with open(thumb_path, 'wb') as f:
                        f.write(cover_data)
                    print(f"   Portada directa OK")
            except:
                pass
        if not os.path.exists(thumb_path) or os.path.getsize(thumb_path) < 1000:
            cover_data = get_spotify_cover(nom, artista, spotify_token)
            if cover_data:
                with open(thumb_path, 'wb') as f:
                    f.write(cover_data)
                print(f"   Portada Spotify OK")
        if not os.path.exists(thumb_path) or os.path.getsize(thumb_path) < 1000:
            cover_data = get_youtube_thumbnail(yt_url)
            if cover_data:
                with open(thumb_path, 'wb') as f:
                    f.write(cover_data)
                print(f"   Portada YouTube OK (fallback)")
            else:
                print(f"   AVIS: cap portada trobada per aquest track")
    else:
        print(f"   Sense portada (marcat manualment)")

    # ---------- FONS ALTERNATIU (opcional: nomes la imatge; el so continua sent el del tema) ----------
    fons_path = None
    fons_ss = 0.0            # segon del fons des d'on comença la imatge
    fons_te_so = False       # només els fitxers pujats es poden fer servir com a vídeo principal si falta el del tema
    if fons_alt:
        fons_te_so = True
        fons_path = os.path.expanduser(f"~/videos/{pos:02d}_fons_alt.mp4")
        try:
            if os.path.exists(fons_path):
                os.remove(fons_path)
            if fons_alt.startswith('http'):
                r = requests.get(fons_alt, timeout=180, stream=True)
                if r.status_code == 200:
                    with open(fons_path, 'wb') as f:
                        for chunk in r.iter_content(chunk_size=1024 * 1024):
                            if chunk:
                                f.write(chunk)
                else:
                    print(f"   ERROR descarregant el fons alternatiu: HTTP {r.status_code}")
            elif os.path.exists(fons_alt):
                shutil.copy(fons_alt, fons_path)
        except Exception as e:
            print(f"   ERROR descarregant el fons alternatiu: {e}")
        if os.path.exists(fons_path) and os.path.getsize(fons_path) > 10000:
            print(f"   Fons alternatiu: {fons_alt}")
        else:
            print("   AVIS: no s'ha pogut obtenir el fons alternatiu; es farà servir el vídeo del tema")
            fons_path = None
    elif fons_alt_yt:
        fons_path = os.path.expanduser(f"~/videos/{pos:02d}_fons_alt.mp4")
        for _f in (fons_path, fons_path + '.part'):
            if os.path.exists(_f):
                os.remove(_f)
        print(f"   Fons alternatiu (YouTube): {fons_alt_yt}")
        try:
            _ini = float(fons_alt_ts) if fons_alt_ts not in (None, '') else 0.0
        except (TypeError, ValueError):
            _ini = 0.0
        _fmt = "bestvideo[height<=1080][vcodec!^=av01]/bestvideo[height<=1080]/best[height<=1080]/best"
        _base = (f'yt-dlp -4 -f "{_fmt}" --merge-output-format mp4 --cookies cookies.txt --js-runtime node '
                 f'--remote-components ejs:github -o "{fons_path}" "{fons_alt_yt}" --no-playlist -q')
        _ok = False
        if _ini > 0:
            # primer intent: baixar només el tros que cal (més ràpid si el vídeo és llarg)
            _a = max(0.0, _ini - 2.0)
            _b = _ini + durada * SPEED_FACTOR + 6.0
            os.system(f'{_base} --download-sections "*{_a:.0f}-{_b:.0f}" --force-keyframes-at-cuts')
            _ok = os.path.exists(fons_path) and os.path.getsize(fons_path) > 10000
            if _ok:
                fons_ss = _ini - int(_a)
            else:
                print("   AVIS: no s'ha pogut baixar només el tros; es baixa el vídeo sencer")
        if not _ok:
            for _f in (fons_path, fons_path + '.part'):
                if os.path.exists(_f):
                    os.remove(_f)
            os.system(_base)
            _ok = os.path.exists(fons_path) and os.path.getsize(fons_path) > 10000
            fons_ss = _ini
        if not _ok:
            print("   AVIS: no s'ha pogut baixar el fons alternatiu de YouTube; es farà servir el vídeo del tema")
            fons_path = None

    # ---------- VIDEO ----------
    if video_manual:
        print(f"   Video manual: {video_manual}")
        if video_manual.startswith('http'):
            ret = 1
            try:
                r = requests.get(video_manual, timeout=180, stream=True)
                if r.status_code == 200:
                    with open(video_path, 'wb') as f:
                        for chunk in r.iter_content(chunk_size=1024 * 1024):
                            if chunk:
                                f.write(chunk)
                    if os.path.getsize(video_path) > 10000:
                        ret = 0
                    else:
                        print(f"   ERROR: video manual descarregat buit")
                else:
                    print(f"   ERROR descarregant video manual: HTTP {r.status_code}")
            except Exception as e:
                print(f"   ERROR descarregant video manual: {e}")
        elif os.path.exists(video_manual) and os.path.getsize(video_manual) > 10000:
            shutil.copy(video_manual, video_path)
            ret = 0
        else:
            print(f"   ERROR: no s'ha trobat {video_manual}")
            ret = 1
    elif yt_url:
        font = yt_url
        print(f"   URL manual: {yt_url}")
        ret = os.system(f'yt-dlp -4 -f "bestvideo[height<=2160][vcodec!^=av01]+bestaudio[ext=m4a]/bestvideo[height<=2160][vcodec!^=av01]+bestaudio/bestvideo[height<=1440]+bestaudio/best[height<=1440]/best" --merge-output-format mp4 --cookies cookies.txt --js-runtime node --remote-components ejs:github -o "{video_path}" "{font}" --no-playlist -q')
    else:
        font = f"ytsearch1:{artista} {nom} official video"
        print(f"   Cerca: {artista} {nom}")
        ret = os.system(f'yt-dlp -4 -f "bestvideo[height<=2160][vcodec!^=av01]+bestaudio[ext=m4a]/bestvideo[height<=2160][vcodec!^=av01]+bestaudio/bestvideo[height<=1440]+bestaudio/best[height<=1440]/best" --merge-output-format mp4 --cookies cookies.txt --js-runtime node --remote-components ejs:github -o "{video_path}" "{font}" --no-playlist -q')

    fons_sense_so_del_tema = False
    if (ret != 0 or not os.path.exists(video_path) or os.path.getsize(video_path) < 10000) and fons_path and fons_te_so:
        print("   AVIS: no s'ha trobat el vídeo del tema; faig servir el fons alternatiu amb el seu propi so")
        shutil.copy(fons_path, video_path)
        ret = 0
        fons_sense_so_del_tema = True

    if ret != 0 or not os.path.exists(video_path) or os.path.getsize(video_path) < 10000:
        print(f"   No s'ha trobat videoclip - usant portada")
        print(f"   VISUAL #{pos}: ATENCIO, cap video: el clip sortira amb la portada quieta")
        output_path = f"{OUTPUT}/clip_{pos:02d}.mp4"
        if os.path.exists(thumb_path):
            os.system(f'ffmpeg -loop 1 -i "{thumb_path}" -f lavfi -i anullsrc=r=48000:cl=stereo -t {durada} -vf "scale=1080:1920:flags=lanczos:force_original_aspect_ratio=increase,crop=1080:1920,fps=30" {VIDEO_OPTS_CLIP} -r 30 -c:a aac -b:a 320k -ar 48000 -shortest "{output_path}" -y -loglevel error')
        else:
            os.system(f'ffmpeg -f lavfi -i color=c=black:s=1080x1920:d={durada} -f lavfi -i anullsrc=r=48000:cl=stereo -t {durada} -r 30 {VIDEO_OPTS_CLIP} -c:a aac -b:a 320k -ar 48000 -shortest "{output_path}" -y -loglevel error')
        mida = os.path.getsize(output_path) if os.path.exists(output_path) else 0
        if mida > 1000:
            print(f"   OK clip generat (fallback portada, {mida//1024} KB)")
        else:
            print(f"   ERROR: clip #{pos} no generat correctament (mida={mida})")
        clips_paths.append((pos, output_path))
        continue

    r = subprocess.run(["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", video_path], capture_output=True, text=True)
    info = json.loads(r.stdout)
    duracio_total = float(info['format']['duration'])
    for s in info.get('streams', []):
        if s.get('codec_type') == 'video':
            print(f"   RESOLUCIO BAIXADA: {s.get('width')}x{s.get('height')}")
            break

    os.system(f'ffmpeg -i "{video_path}" -vn -acodec pcm_s16le -ar 22050 -ac 1 "{audio_path}" -y -loglevel error')

    if timestamp_manual is not None:
        inici = float(timestamp_manual)
        print(f"   Timestamp manual: {int(inici//60):02d}:{int(inici%60):02d}")
    else:
        inici = trobar_moment_impactant(audio_path, duracio_total, ESTIL) if os.path.exists(audio_path) else 30.0

    if inici + durada > duracio_total:
        inici_original = inici
        inici = max(0, duracio_total - durada - 0.5)
        print(f"   AVIS: timestamp {int(inici_original//60):02d}:{int(inici_original%60):02d} + {durada}s superava la durada del video ({duracio_total:.1f}s). Ajustat a {int(inici//60):02d}:{int(inici%60):02d}")

    if fons_path and not fons_sense_so_del_tema:
        # imatge: el fons alternatiu (en bucle si es mes curt); so: el del tema a partir del moment triat
        mix_path = os.path.expanduser(f"~/videos/{pos:02d}_mix.mkv")
        if os.path.exists(mix_path):
            os.remove(mix_path)
        necessari = durada * SPEED_FACTOR + 1.0
        cmd_mix = (f'ffmpeg -y -loglevel error -ss {inici} -t {necessari:.3f} -i "{video_path}" '
                   f'-ss {fons_ss:.2f} -stream_loop -1 -i "{fons_path}" -map 1:v:0 -map 0:a:0 -t {necessari:.3f} '
                   f'-c:v libx264 -preset veryfast -crf 8 -pix_fmt yuv420p -c:a pcm_s16le "{mix_path}"')
        res_mix = subprocess.run(cmd_mix, shell=True, capture_output=True, text=True)
        if os.path.exists(mix_path) and os.path.getsize(mix_path) > 10000:
            video_path = mix_path
            inici = 0.0
            print("   Fons alternatiu aplicat (imatge del fons + so del tema)")
        else:
            print(f"   AVIS: no s'ha pogut combinar el fons alternatiu; es fa servir el vídeo del tema ({res_mix.stderr[-300:]})")

    if fons_path and not fons_sense_so_del_tema:
        print(f"   VISUAL #{pos}: imatge en moviment (fons alternatiu{' de YouTube' if fons_alt_yt and not fons_alt else ''})")
    else:
        print(f"   VISUAL #{pos}: videoclip original del tema")
    PORTADA_SRCS[pos] = (video_path, inici + 0.1 * durada, inici + 0.9 * durada)     # per triar el fotograma de la portada de TikTok

    output_path = f"{OUTPUT}/clip_{pos:02d}.mp4"
    setmana_disp = setmana_text if setmana_text else "TOP 10 OF THE WEEK"

    nom = nom_manual if nom_manual else nom
    nom_net = nom.replace("'", "").replace('"', '').replace(':', '-')
    nom_linia1, nom_linia2 = partir_nom(nom_net, max_chars=22)
    artista_net = artista.replace("'", "").replace('"', '').replace(':', '-')[:34]

    n_total = len(tracks)
    bar_progress = int(BAR_W * (n_total - pos + 1) / n_total)

    _amb_portada = os.path.exists(thumb_path) and os.path.getsize(thumb_path) > 1000
    _x_info = X_INFO if _amb_portada else BAR_X
    txt = []
    txt += OC.degradat_dalt(560, 0.55) + OC.degradat_baix(1480, 0.5)
    _hdr, _ = OC.capcalera([dict(text=OC.neteja(titol_l1), font=FONT_BEBAS, mida=84, color='white', gap=14), dict(text=OC.neteja(titol_l2), font=FONT_BEBAS, mida=84, color='white', gap=8), dict(text=OC.neteja(setmana_disp), font=FONT_SEMIBOLD, mida=40, color=COLOR_ACCENT, gap=16, filets=True, vora=2, ombra=2)])
    txt += _hdr
    _fitxa, _y_fi, _ = OC.fitxa(pos, nom, artista, _x_info, Y_NUM, dict(extrabold=FONT_EXTRABOLD, semibold=FONT_SEMIBOLD, medium=FONT_MEDIUM), color_num=COLORS_PODI.get(int(pos), 'white'))
    txt += _fitxa
    _y_bar = max(840, int(_y_fi) + 30)
    txt.append(f"drawbox=x={BAR_X}:y={_y_bar}:w={BAR_W}:h=5:color=white@0.15:t=fill")
    txt.append(f"drawbox=x={BAR_X}:y={_y_bar}:w={bar_progress}:h=5:color={COLOR_ACCENT}@0.9:t=fill")
    if es_ultim:
        compte_text = COMPTE.replace("'", "")
        t_aparicio = durada - DURADA_OUTRO + 0.3
        txt.append(f"drawtext=fontfile='{FONT_SEMIBOLD}':text='{compte_text}':fontsize=50:fontcolor=white@0.82:borderw=2:bordercolor=black@0.6:x=(w-text_w)/2:y={Y_OUTRO}:enable='gte(t,{t_aparicio})'")
        txt.append(f"drawtext=fontfile='{FONT_MEDIUM}':text='{SUBTITOL}':fontsize=30:fontcolor={COLOR_ACCENT}@0.70:borderw=1:bordercolor=black@0.5:x=(w-text_w)/2:y={Y_OUTRO2}:enable='gte(t,{t_aparicio})'")

    txt_str = ",".join(txt)
    has_thumb = os.path.exists(thumb_path) and os.path.getsize(thumb_path) > 1000

    input_parts = [f'-ss {inici} -i "{video_path}"']
    audio_idx = 0
    seguent_idx = 1

    thumb_idx = None
    if has_thumb:
        input_parts.append(f'-i "{thumb_path}"')
        thumb_idx = seguent_idx
        seguent_idx += 1

    logo_idx = None
    if LOGO_PER_CLIP:
        input_parts.append(f'-i "{LOGO_PATH}"')
        logo_idx = seguent_idx
        seguent_idx += 1

    badge_idx = None
    badge_x = badge_y = 0
    marca = marques.get(int(pos))
    if marca:
        try:
            badge_path = os.path.expanduser(f"~/videos/{pos:02d}_marca.png")
            bw, bh = crear_badge(marca, badge_path)
            from PIL import ImageFont
            f_num = ImageFont.truetype(FONT_EXTRABOLD, 130)
            ample_num = f_num.getlength(f"#{pos}")
            bb_num = f_num.getbbox(f"#{pos}", anchor='ls')     # drawtext posa la part de dalt de les xifres a y=Y_NUM
            centre_num = Y_NUM + (bb_num[3] - bb_num[1]) / 2
            badge_x = int(_x_info + ample_num + BADGE_GAP)
            badge_y = int(centre_num - bh / 2 + BADGE_DY)
            input_parts.append(f'-loop 1 -framerate 30 -i "{badge_path}"')
            badge_idx = seguent_idx
            seguent_idx += 1
            print(f"   Marca: {text_marca(marca)} ({bw}x{bh}px a x={badge_x})")
        except Exception as e:
            badge_idx = None
            print(f"   AVIS: no s'ha pogut crear la marca ({e})")

    sticker_follow_idx = None
    sticker_thanks_idx = None
    if es_primer and STICKER_PER_CLIP:
        input_parts.append(f'-loop 1 -i "{STICKER_FOLLOW_PATH}"')
        sticker_follow_idx = seguent_idx
        seguent_idx += 1
        input_parts.append(f'-loop 1 -i "{STICKER_THANKS_PATH}"')
        sticker_thanks_idx = seguent_idx
        seguent_idx += 1

    inputs = " ".join(input_parts)

    fc_parts = ["[0:v]scale=1080:1920:flags=lanczos:force_original_aspect_ratio=increase,crop=1080:1920:(iw-1080)/2:(ih-1920)/2,unsharp=5:5:0.4:5:5:0.0[bg]"]
    if has_thumb:
        fc_parts.append(
            f"[{thumb_idx}:v]scale={COVER_W}:{COVER_H}:flags=lanczos:force_original_aspect_ratio=decrease,"
            f"pad={COVER_W}:{COVER_H}:(ow-iw)/2:(oh-ih)/2:color=black@0,setsar=1[cover]"
        )
        fc_parts.append(f"[bg][cover]overlay={COVER_X}:{COVER_Y}[withcover]")
        fc_parts.append("[withcover]fps=30,colorchannelmixer=ra=0.90:ga=0.90:ba=0.90[colored]")
    else:
        fc_parts.append("[bg]fps=30,colorchannelmixer=ra=0.90:ga=0.90:ba=0.90[colored]")
    if badge_idx is not None:
        fc_parts.append(f"[colored]{txt_str}[txraw]")
        fc_parts.append(f"[{badge_idx}:v]format=rgba,fade=t=in:st=0.35:d=0.3:alpha=1[bdg]")
        fc_parts.append(f"[txraw][bdg]overlay={badge_x}:{badge_y}:shortest=0,setpts=PTS/{SPEED_FACTOR}[txted]")
    else:
        fc_parts.append(f"[colored]{txt_str},setpts=PTS/{SPEED_FACTOR}[txted]")
    fc_parts.append(f"[{audio_idx}:a]atempo={SPEED_FACTOR}[aout]")

    if es_primer and STICKER_PER_CLIP:
        fc_parts.append(
            f"[{sticker_follow_idx}:v]scale={STICKER_W}:-1:flags=lanczos,format=rgba,"
            f"fade=t=in:st=2.0:d=0.3:alpha=1,fade=t=out:st=3.8:d=0.3:alpha=1[stfollow]"
        )
        fc_parts.append(
            f"[{sticker_thanks_idx}:v]scale={STICKER_W}:-1:flags=lanczos,format=rgba,"
            f"fade=t=in:st=3.8:d=0.3:alpha=1,fade=t=out:st=5.3:d=0.3:alpha=1[stthanks]"
        )
        fc_parts.append(f"[txted][stfollow]overlay=(W-w)/2:{STICKER_Y}:enable='between(t,2.0,4.1)'[stk1]")
        fc_parts.append(f"[stk1][stthanks]overlay=(W-w)/2:{STICKER_Y}:enable='between(t,3.8,5.6)'[out]")
    else:
        fc_parts.append("[txted]copy[out]")

    if LOGO_PER_CLIP:
        fc_parts.append(f"[{logo_idx}:v]scale={LOGO_W}:-1:flags=lanczos,format=rgba,colorchannelmixer=aa={LOGO_OPACITY}[logo]")
        fc_parts.append(f"[out][logo]overlay=W-w-{LOGO_MARGIN}:{LOGO_MARGIN}[final]")
        mapa_final = "[final]"
    else:
        mapa_final = "[out]"

    fc = ";".join(fc_parts)
    cmd = f'ffmpeg {inputs} -t {durada} -filter_complex "{fc}" -map "{mapa_final}" -map "[aout]" {VIDEO_OPTS_CLIP} -r 30 -c:a aac -b:a 320k -ar 48000 "{output_path}" -y -loglevel error'

    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    mida = os.path.getsize(output_path) if os.path.exists(output_path) else 0
    if mida > 1000:
        print(f"   OK clip generat ({mida//1024} KB)")
    else:
        print(f"   ERROR: clip #{pos} no generat correctament (mida={mida})")
        print(f"   FFMPEG STDERR: {result.stderr[-2000:]}")
    clips_paths.append((pos, output_path))
    time.sleep(4)  # pausa entre temes perque YouTube no vegi 10 peticions seguides des de la mateixa IP

# ---------- MUNTATGE FINAL ----------
clips_paths.sort(key=lambda x: x[0], reverse=True)
clips_valids = []
for pos, path in clips_paths:
    if os.path.exists(path) and os.path.getsize(path) > 1000:
        clips_valids.append(path)
    else:
        print(f"   Clip #{pos} descartat: {path}")

if len(clips_valids) < 2:
    print("ERROR: No hi ha prou clips valids")
    exit(1)

print(f"\nMuntant video final amb {len(clips_valids)} clips...")
durades = []
for path in clips_valids:
    r = subprocess.run(["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", path], capture_output=True, text=True)
    durades.append(float(json.loads(r.stdout)['format']['duration']))

n_clips = len(clips_valids)
inputs_str = " ".join([f"-i '{p}'" for p in clips_valids])
video_filters = []
audio_filters = []
offset = durades[0] - FADE_DURADA
video_filters.append(f"[0:v][1:v]xfade=transition=fade:duration={FADE_DURADA}:offset={offset}[v01]")
audio_filters.append(f"[0:a][1:a]acrossfade=d={FADE_DURADA}[a01]")
for i in range(2, n_clips):
    prev_v = f"v0{i-1}"
    prev_a = f"a0{i-1}"
    out_v = f"v0{i}" if i < n_clips - 1 else "vfinal"
    out_a = f"a0{i}" if i < n_clips - 1 else "afinal"
    offset += durades[i-1] - FADE_DURADA
    video_filters.append(f"[{prev_v}][{i}:v]xfade=transition=fade:duration={FADE_DURADA}:offset={offset:.3f}[{out_v}]")
    audio_filters.append(f"[{prev_a}][{i}:a]acrossfade=d={FADE_DURADA}[{out_a}]")

overlay_filters = []
extra_inputs = ""
limit_durada = ""
mapa_video = "[vfinal]"
durada_final = sum(durades) - FADE_DURADA * (n_clips - 1)

if PROVA_FOLLOW_MIG and (LOGO_ACTIU or STICKER_ACTIU):
    idx = n_clips
    t0 = durada_final / 2                      # el Follow surt just a la meitat del video
    actual = "[vfinal]"

    # --- logo fix a baix, sempre visible ---
    logo_top = LOGO_CENTRE_CY - 49             # valor per defecte si no es pot llegir el logo
    if LOGO_ACTIU:
        try:
            from PIL import Image
            lw, lh = Image.open(LOGO_PATH).size
            logo_top = LOGO_CENTRE_CY - (LOGO_CENTRE_W * lh / lw) / 2
        except Exception:
            pass
        extra_inputs += f' -loop 1 -framerate 30 -i "{LOGO_PATH}"'
        logo_i = idx
        idx += 1
        overlay_filters.append(
            f"[{logo_i}:v]scale={LOGO_CENTRE_W}:-1:flags=lanczos,format=rgba,colorchannelmixer=aa={LOGO_OPACITY}[lgone]")
        overlay_filters.append(f"{actual}[lgone]overlay=(W-w)/2:{LOGO_CENTRE_CY}-h/2[vl2]")
        actual = "[vl2]"

    # --- boto FOLLOW (i despres THANKS) just a sobre del logo, sense l'emblema del sticker ---
    if STICKER_ACTIU:
        y0f, y1f, asp_f = mesurar_cta(STICKER_FOLLOW_PATH, DEF_FOLLOW)
        y0t, y1t, asp_t = mesurar_cta(STICKER_THANKS_PATH, DEF_THANKS)
        alt_boto = (y1f - y0f) * FOLLOW_W * asp_f              # alcada visible del boto Follow, en pixels
        sy = round(logo_top - FOLLOW_GAP - alt_boto)           # el Thanks va a la mateixa alcada
        print(f"   Follow mig: boto de {FOLLOW_W}px just sobre el logo (y={sy}), apareix a {t0:.1f}s de {durada_final:.1f}s")
        extra_inputs += f' -loop 1 -framerate 30 -i "{STICKER_FOLLOW_PATH}"'
        follow_i = idx
        idx += 1
        overlay_filters.append(
            f"[{follow_i}:v]scale={FOLLOW_W}:-1:flags=lanczos,format=rgba,crop=iw:ih*{y1f - y0f:.5f}:0:ih*{y0f:.5f},"
            f"fade=t=in:st={t0:.3f}:d={CTA_FADE}:alpha=1,"
            f"fade=t=out:st={t0 + FOLLOW_DURADA - CTA_FADE:.3f}:d={CTA_FADE}:alpha=1[stf]")
        etiqueta = "[vl3]" if THANKS_MIG else "[vout]"
        overlay_filters.append(
            f"{actual}[stf]overlay=(W-w)/2:{sy}:enable='between(t,{t0:.3f},{t0 + FOLLOW_DURADA:.3f})'{etiqueta}")
        actual = etiqueta
        if THANKS_MIG:
            t_th = t0 + FOLLOW_DURADA - CTA_FADE
            extra_inputs += f' -loop 1 -framerate 30 -i "{STICKER_THANKS_PATH}"'
            thanks_i = idx
            idx += 1
            overlay_filters.append(
                f"[{thanks_i}:v]scale={FOLLOW_W}:-1:flags=lanczos,format=rgba,crop=iw:ih*{y1t - y0t:.5f}:0:ih*{y0t:.5f},"
                f"fade=t=in:st={t_th:.3f}:d={CTA_FADE}:alpha=1,"
                f"fade=t=out:st={t_th + THANKS_DURADA - CTA_FADE:.3f}:d={CTA_FADE}:alpha=1[stt]")
            overlay_filters.append(
                f"{actual}[stt]overlay=(W-w)/2:{sy}:enable='between(t,{t_th:.3f},{t_th + THANKS_DURADA:.3f})'[vout]")
            actual = "[vout]"
    else:
        overlay_filters.append(f"{actual}copy[vout]")
        actual = "[vout]"
    mapa_video = "[vout]"
    limit_durada = f"-t {durada_final + 0.05:.3f}"

filter_complex = ";".join(video_filters + overlay_filters + audio_filters)
output_final = f"{OUTPUT}/chart_final.mp4"
cmd = f'ffmpeg {inputs_str}{extra_inputs} -filter_complex "{filter_complex}" -map "{mapa_video}" -map "[afinal]" {VIDEO_OPTS} -c:a aac -b:a 256k -ar 48000 {limit_durada} "{output_final}" -y -loglevel error'
ret_final = os.system(cmd)
if ret_final != 0 or not os.path.exists(output_final) or os.path.getsize(output_final) < 10000:
    print(f"ERROR: muntatge final ha fallat (codi {ret_final})")
else:
    r = subprocess.run(["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", output_final], capture_output=True, text=True)
    durada_total = float(json.loads(r.stdout)['format']['duration'])
    print(f"Video final generat! Durada: {durada_total:.1f}s amb {n_clips} clips")
    if GUARDAR_HIST:
        try:
            guardar_historial(tracks, suplents, GENERE, setmana_text)
        except Exception as e:
            print(f"AVIS: no s'ha pogut guardar l'historial ({e})")
    else:
        print("Historial: no es guarda (desactivat)")

    # ---------------- portades de TikTok (extra; si falla, el video ja esta fet) ----------------
    try:
        if PORTADA_SRCS:
            print("\nGenerant les portades...")
            _sub = "AUTO_SETMANA"
            _m = re.search(r'(?i)week\s+of\s+([A-Za-z]+)\s+(\d{1,2}),?\s+(\d{4})', setmana_text or '')
            if _m and setmana_dates:
                try:
                    import datetime as _dt
                    _d = _dt.datetime.strptime(f"{_m.group(1)} {_m.group(2)} {_m.group(3)}", "%B %d %Y").date()
                    _sub = setmana_dates(_d)
                except Exception as _e:
                    print(f"   AVIS: no s'ha pogut llegir la data de la setmana ({_e}); s'usa la setmana en curs")
            _fonts = [PORTADA_SRCS[k] for k in sorted(PORTADA_SRCS)]          # primer el #1
            _titol = f"{'HARDSTYLE' if GENERE == 'hardstyle' else 'EDM'} TOP {len(tracks)}"
            _fets = genera_portades(_fonts, titol=_titol, subtitol=_sub, kicker="",
                                    sortida=f"{OUTPUT}/chart_portada.png", etiqueta="CHART", marca="", n=4)
            print(f"   {len(_fets)} portades generades")
        else:
            print("\nPortada: no hi ha cap video d'on treure el fotograma")
    except Exception as _e:
        print(f"AVIS: portada no generada ({type(_e).__name__}: {_e})")
