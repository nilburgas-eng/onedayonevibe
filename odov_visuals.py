# odov_visuals.py - v2.0 - BUSCADOR D'IMATGES PER A TEMES SENSE VIDEOCLIP
# Per cada tema busca quina imatge posar-hi, en tres nivells (i s'atura al primer que funciona be):
#   1. exacte   : un set on sona el MATEIX tema, aquell mateix tros. Es comprova escoltant (coincidencia d'audio),
#                 per tant el drop de la imatge cau just amb el del teu audio.
#   2. dj       : el mateix DJ punxant en un altre set, en un drop amb bona imatge, alineat amb el drop del tema.
#   3. festival : aftermovies i festivals, en el moment de mes impacte visual, alineat amb el drop del tema.
# No tria per tu: deixa fins a 4 propostes per tema (amb miniatura i minut) a top5releases_visuals.json.
#
#  TRACKS  JSON  [{pos, nom, artista, timestamp_manual?, yt_url?}]   (els mateixos que envia la web app)
#  GENERE  hard | electronic
import os, re, sys, json, math, time, glob, shutil, base64, subprocess, datetime, unicodedata
import numpy as np
try:
    import requests
except ImportError:                                   # sense 'requests' no hi ha revisio amb Gemini, pero la cerca funciona igual
    requests = None

# ------------------------------------------------------------------ configuracio
SR, NFFT, HOP, NB, NLOW = 11025, 2048, 512, 40, 8     # analisi d'audio: un fotograma cada 46 ms, 40 bandes de 40 Hz a 5 kHz (les 8 primeres, fins ~105 Hz, son el bombo)
FR = SR / HOP
VFPS = 5                                              # analisi de video: 5 fotogrames per segon, en gris i molt petits
CUT_DIF = 25.0                                        # canvi mitja de gris a partir del qual es compta un tall de pla
DURADA_CLIP, DURADA_TOP1, INICI_DEFECTE = 10.0, 14.0, 30.0     # els mateixos valors que top5releases.py
ESTIRS = (0.93, 0.95, 0.97, 1.0, 1.03, 1.05, 1.07)    # els DJ canvien el tempo: es proven estirades del tros de referencia
MIN_PIC, MIN_MARGE, MIN_Z, PIC_ALT, MARGE_ALT = 0.35, 0.12, 6.0, 0.60, 0.25   # llindars de la coincidencia d'audio (tot surt al registre: es poden ajustar)
MAX_SETS_TEMA, MAX_SETS_TOTAL, MAX_DROPS_TEMA = 5, 16, 5
MIN_DUR_SET, MAX_DUR_SET, MAX_DUR_AFTER = 12 * 60, 3 * 3600, 20 * 60
TEMPS_MAX = float(os.environ.get('TEMPS_MAX', 40 * 60))     # segons: passat aquest temps no comenca cap cerca nova
CLIENTS = ['', 'youtube:player_client=default,web_safari', 'youtube:player_client=tv,web_safari,mweb']
FORMAT_VIDEO_PETIT = 'bv*[height<=360]/bv*[width<=360]/b[height<=360]/wv*/w'
WORK = os.path.expanduser(os.environ.get('WORK', '~/vis_tmp'))
OUT_JSON = os.environ.get('OUT_JSON', 'top5releases_visuals.json')
GENERE = os.environ.get('GENERE', 'hard').strip() or 'hard'
T0 = time.time()
AVISOS = []

# --- revisio visual amb Gemini (mira fotogrames de cada proposta i descarta cartells, logos, text, entrevistes, plans estatics...)
CLAU = (os.environ.get('GEMINI_API_KEY') or '').strip()
BASE_GEMINI = os.environ.get('GEMINI_BASE') or 'https://generativelanguage.googleapis.com/v1beta'
MODELS_GEMINI = [m for m in (os.environ.get('GEMINI_MODELS') or 'gemini-3.8-flash,gemini-3.6-flash').split(',') if m.strip()]
VISIO_MIN = 6            # nota minima (0-10) perque una proposta dj/festival es mostri
VISIO_BONA = 7           # a partir d'aqui la confianca es 'mitjana' (o 'alta' en el nivell exacte)
VISIO_FALLS = [0]        # fallades seguides: a la tercera es deixa de provar
MIN_INICI_EXACTE = 20.0  # un 'exacte' que cau als primers segons d'un set es gairebe sempre una falsa coincidencia (intro, veu, ambient)
MAX_ANYS_SET = int(os.environ.get('VISUALS_MAX_ANYS') or 2)       # sets mes vells que aixo es penalitzen (temes nous: 2; per a un clàssic, puja-ho)
MAX_ANYS_FESTIVAL = MAX_ANYS_SET + 1
USATS = []               # (url, segon) ja proposats a altres temes: un mateix moment no es proposa dues vegades

PENALITZA = ('reaction', 'tutorial', 'lyric', 'slowed', 'reverb', 'karaoke', 'nightcore', '8d audio', 'loop', 'mashup',
             'cover by', 'review', 'how to', 'fl studio', 'podcast', 'interview', 'unboxing', 'gameplay')
FESTIVALS_SET = ('live', 'set', 'mainstage', 'closing', 'opening', 'defqon', 'qlimax', 'intents', 'reverze', 'decibel', 'tomorrowland',
                 'ultra', 'edc', 'awakenings', 'sunrise', 'creamfields', 'mysteryland', 'dominator', 'supremacy', 'hard bass', 'festival',
                 'q-dance', 'hardstyle.nl', 'pinkpop', 'loveland')


FORA_GENERE = ('tech house', 'techno', 'deep house', 'melodic', 'afro house', 'progressive', 'drum and bass', 'dnb', 'trance', 'lounge', 'chill')


def avis(t):
    print('AVIS:', t, flush=True)
    AVISOS.append(t)


def mmss(s):
    s = int(round(s))
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def queda_temps():
    return time.time() - T0 < TEMPS_MAX


# ------------------------------------------------------------------ YouTube (com odov_clips.py)
def yt(args, timeout=900):
    c = ['yt-dlp', '--js-runtime', 'node', '--remote-components', 'ejs:github', '--no-playlist', '-q', '--no-warnings', '--sleep-requests', '1']
    if os.path.exists('cookies.txt'):
        c += ['--cookies', 'cookies.txt']
    try:
        return subprocess.run(c + args, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(args, 1, '', 'massa lent')


def cerca(q, n=8):
    r = yt(['--flat-playlist', '--playlist-end', str(n), '-J', f'ytsearch{n}:{q}'], 180)
    try:
        ee = json.loads(r.stdout).get('entries') or []
    except (ValueError, AttributeError):
        avis(f"la cerca '{q}' ha fallat: {r.stderr.strip()[-150:]}")
        return []
    out = []
    for e in ee:
        if e and e.get('id'):
            out.append({'id': e['id'], 'url': f"https://www.youtube.com/watch?v={e['id']}", 'titol': e.get('title') or '',
                        'canal': e.get('channel') or e.get('uploader') or '', 'dur': float(e.get('duration') or 0),
                        'vistes': int(e.get('view_count') or 0), 'data': e.get('upload_date') or ''})
    return out


def info(url):
    r = yt(['-J', url], 180)
    try:
        d = json.loads(r.stdout)
    except ValueError:
        return None
    if not isinstance(d, dict):
        return None
    d = (d.get('entries') or [d])[0] or {}
    mides = [min(f.get('width') or 0, f.get('height') or 0) for f in d.get('formats') or []]
    return {'id': d.get('id'), 'titol': d.get('title') or '', 'canal': d.get('channel') or d.get('uploader') or '',
            'dur': float(d.get('duration') or 0), 'data': d.get('upload_date') or '', 'qualitat': max(mides, default=0)}


def baixar(url, base, fmt, extra=()):
    """Baixa a base.<ext>; torna el fitxer o None. Prova tres clients de YouTube."""
    for vell in glob.glob(glob.escape(base) + '.*'):
        os.remove(vell)
    for client in CLIENTS:
        yt(['-f', fmt, *extra, '-o', base + '.%(ext)s'] + (['--extractor-args', client] if client else []) + [url])
        ff = [x for x in glob.glob(glob.escape(base) + '.*') if not x.endswith('.part') and os.path.getsize(x) > 2000]
        if ff:
            return ff[0]
    return None


def baixar_tros(url, base, a, b, fmt):
    """Nomes el tros a-b (amb talls exactes: el segon 0 del fitxer es exactament el segon a del video)."""
    return baixar(url, base, fmt, ['--download-sections', f'*{max(0.0, a):.2f}-{b:.2f}', '--force-keyframes-at-cuts'])


# ------------------------------------------------------------------ audio: caracteristiques i coincidencia
def _matriu_bandes():
    f = np.fft.rfftfreq(NFFT, 1 / SR)
    vores = np.geomspace(40, 5000, NB + 1)
    M = np.zeros((len(f), NB), np.float32)
    for i in range(NB):
        m = (f >= vores[i]) & (f < vores[i + 1])
        if not m.any():                                  # banda massa estreta: s'hi posa el bin mes proper
            m[int(np.argmin(np.abs(f - (vores[i] * vores[i + 1]) ** 0.5)))] = True
        M[m, i] = 1
    return M


_M = None


def pcm(fitxer, ini=None, dur=None):
    cmd = ['ffmpeg', '-loglevel', 'error']
    if ini:
        cmd += ['-ss', f'{ini:.2f}']
    cmd += ['-i', fitxer]
    if dur:
        cmd += ['-t', f'{dur:.2f}']
    cmd += ['-vn', '-ac', '1', '-ar', str(SR), '-f', 's16le', '-']
    raw = subprocess.run(cmd, capture_output=True).stdout
    return np.frombuffer(raw[:len(raw) // 2 * 2], '<i2').astype(np.float32) / 32768


def caracteristiques(x):
    """Energia lineal per banda i fotograma: (n, NB). None si l'audio es massa curt."""
    global _M
    if len(x) < NFFT + HOP:
        return None
    if _M is None:
        _M = _matriu_bandes()
    n = 1 + (len(x) - NFFT) // HOP
    win = np.hanning(NFFT).astype(np.float32)
    F = np.empty((n, NB), np.float32)
    for a in range(0, n, 3000):
        b = min(n, a + 3000)
        idx = np.arange(a, b)[:, None] * HOP + np.arange(NFFT)[None, :]
        P = np.abs(np.fft.rfft(x[idx] * win, axis=1)) ** 2
        F[a:b] = P @ _M
    return F


def log_z(F):
    L = 10 * np.log10(F + 1e-9)
    return ((L - L.mean(0)) / (L.std(0) + 1e-3)).astype(np.float32)


def estirar(R, f):
    n = len(R)
    m = max(8, int(round(n * f)))
    pos = np.linspace(0, n - 1, m)
    i0 = np.floor(pos).astype(int)
    i1 = np.minimum(i0 + 1, n - 1)
    w = (pos - i0)[:, None]
    X = R[i0] * (1 - w) + R[i1] * w
    return (X - X.mean(0)).astype(np.float32)


class Set:
    """Un set ja escoltat: les seves caracteristiques i les sumes acumulades per calcular la coincidencia rapid."""
    def __init__(self, Fz, low):
        self.Fz, self.low, self.m = Fz, low, len(Fz)
        self.c1 = np.vstack([np.zeros((1, NB)), np.cumsum(Fz, 0, dtype=np.float64)])
        self.c2 = np.vstack([np.zeros((1, NB)), np.cumsum(Fz.astype(np.float64) ** 2, 0)])
        self.L = 1 << int(math.ceil(math.log2(self.m + 4 * int(DURADA_TOP1 * FR * 1.2) + 16)))


def coincidencia(R, S):
    """Millor lloc del set on sona el tros R (n x NB, z-score). Torna (fotograma, estirada, pic, z, segon_pic) o None."""
    best = None
    FS = np.fft.rfft(S.Fz, S.L, axis=0)
    for f in ESTIRS:
        Rf = estirar(R, f)
        n = len(Rf)
        if n >= S.m - 2:
            continue
        ER = float((Rf.astype(np.float64) ** 2).sum())
        FR_ = np.fft.rfft(Rf[::-1], S.L, axis=0)
        C = np.fft.irfft((FS * FR_).sum(1), S.L)[n - 1:S.m]
        s1 = S.c1[n:] - S.c1[:-n]
        s2 = S.c2[n:] - S.c2[:-n]
        E = (s2 - s1 ** 2 / n).sum(1)
        sc = C[:len(E)] / np.sqrt(E * ER + 1e-9)
        k = int(np.argmax(sc))
        if best is None or sc[k] > best[2]:
            med = float(np.median(sc))
            mad = float(np.median(np.abs(sc - med))) * 1.4826 + 1e-6
            # segon pic (lluny del primer): si n'hi ha un de gairebe igual, la coincidencia es dubtosa
            tmp = sc.copy()
            tmp[max(0, k - int(3 * FR)):k + int(3 * FR)] = -1
            best = (k, f, float(sc[k]), (float(sc[k]) - med) / mad, float(tmp.max()))
    return best


def trobar_drops(low, pre, post, sep=15.0, n_max=10):
    """Moments on els greus tornen de cop despres d'una part tranquil·la: [(segon, forca)] de mes a menys forts."""
    n, p, q = len(low), int(pre * FR), int(post * FR)
    if n < p + q + 4:
        return []
    c = np.concatenate([[0], np.cumsum(low, dtype=np.float64)])
    ref = float(np.percentile(low, 95)) + 1e-9
    idx = np.arange(p, n - q)
    abans = (c[idx] - c[idx - p]) / p
    despres = (c[idx + q] - c[idx]) / q
    forca = (despres - abans) / ref
    ok = (despres > 0.35 * ref) & (despres > 1.8 * (abans + 1e-12 * ref))
    forca = np.where(ok, forca, 0)
    llis5 = np.convolve(low, np.ones(5) / 5, 'same')
    out = []
    for k in np.argsort(-forca):
        if forca[k] <= 0.2 or len(out) >= n_max:
            break
        t = idx[k]
        if all(abs(t - u) > sep * FR for u, _ in out):
            lo, hi = max(2, t - int(1.5 * FR)), min(n - 2, t + int(1.5 * FR))
            pujada = [llis5[j + 2] - llis5[j - 2] for j in range(lo, hi)]     # el punt on mes rapid puja l'energia: l'atac del primer bombo
            out.append((lo + int(np.argmax(pujada)) if pujada else t, float(forca[k])))
    return [(u / FR, v) for u, v in sorted(out, key=lambda z: -z[1])]


# ------------------------------------------------------------------ video: energia visual
def fotogrames(video, ini=None, dur=None):
    cmd = ['ffmpeg', '-loglevel', 'error']
    if ini:
        cmd += ['-ss', f'{ini:.2f}']
    cmd += ['-i', video]
    if dur:
        cmd += ['-t', f'{dur:.2f}']
    cmd += ['-an', '-vf', f'fps={VFPS},scale=64:36:flags=area,format=gray', '-f', 'rawvideo', '-']
    raw = subprocess.run(cmd, capture_output=True).stdout
    n = len(raw) // 2304
    if n < 4:
        return np.zeros(0), np.zeros(0)
    a = np.frombuffer(raw[:n * 2304], np.uint8).reshape(n, 36, 64).astype(np.float32)
    return a.mean((1, 2)), np.concatenate([[0], np.abs(np.diff(a, axis=0)).mean((1, 2))])


def puntua_visual(lum, dif, T, dr, L, tol=3):
    """Nota 0-1 (pot sortir negativa) de la finestra que comença dr segons abans de l'ancora T i dura L.
    Premia moviment i llum, i un cop de llum just a l'ancora (flaix, pirotecnia); penalitza talls de pla i imatge fosca."""
    a, b = int(round((T - dr) * VFPS)), int(round((T - dr + L) * VFPS))
    if a < 0 or b > len(lum) or b - a < 6:
        return None
    d, l = dif[a:b], lum[a:b]
    tall = d > CUT_DIF
    mov = float(d[~tall].mean()) if (~tall).any() else 0.0
    i = int(round(T * VFPS))
    salts = [lum[min(len(lum) - 1, k + 2)] - lum[k] for k in range(max(0, i - tol), min(len(lum) - 2, i + tol + 1))]
    impacte = float(np.clip(max(salts, default=0) / 35.0, 0, 1))
    llum = float(np.clip((l.mean() - 25) / 60.0, 0, 1))
    pen = min(0.5, 0.12 * max(0, int(tall.sum()) - 2))
    nota = 0.40 * float(np.clip(mov / 7.0, 0, 1)) + 0.30 * impacte + 0.30 * llum - pen
    return {'nota': round(nota, 3), 'moviment': round(mov, 2), 'talls': int(tall.sum()), 'impacte': round(impacte, 2), 'llum': round(float(l.mean()), 1)}


def fotos(video, t0, L, anc, n=5):
    """Fotogrames (JPEG 384 px) d'una proposta: t0 = segon del fitxer on comenca el clip, L = durada, anc = segon del drop dins el clip."""
    punts = sorted({round(min(L - 0.3, max(0.2, x)), 2) for x in (0.10 * L, 0.35 * L, anc + 0.4, 0.70 * L, 0.95 * L)})[:n]
    res = []
    for k, x in enumerate(punts):
        f = f"{WORK}/foto_{k}.jpg"
        if os.path.exists(f):
            os.remove(f)
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-ss', f'{max(0.0, t0 + x):.2f}', '-i', video, '-frames:v', '1',
                        '-vf', 'scale=384:-2', '-q:v', '4', f], capture_output=True)
        if os.path.exists(f) and os.path.getsize(f) > 500:
            with open(f, 'rb') as fh:
                res.append(base64.b64encode(fh.read()).decode())
    return res


ESQUEMA_VISIO = {'type': 'object', 'properties': {
    'usable': {'type': 'boolean'}, 'score': {'type': 'integer'}, 'problem': {'type': 'string'}, 'reason': {'type': 'string'}},
    'required': ['usable', 'score', 'problem', 'reason']}


def revisio(fts, tema, tipus):
    """Gemini mira els fotogrames i diu si serveixen de fons per a un TikTok de hard dance. Torna {'score','usable','motiu'} o None si no es pot."""
    if not CLAU or requests is None or len(fts) < 3 or VISIO_FALLS[0] >= 3:
        return None
    prompt = (f"You choose background footage for a vertical TikTok video of a hard dance / hardstyle channel. The track is "
              f"'{tema['artista']} - {tema['nom']}'. The {len(fts)} images below are frames, in order, from ONE candidate clip of about 10 seconds "
              f"(source type: {tipus}). The drop of the track lands at the 3rd image.\n"
              "GOOD: festival crowd with hands up, main stage, big lights, lasers, pyro, fireworks, confetti, a DJ or MC performing on a big stage, "
              "energetic camera movement, bright colourful visuals, a clear peak of energy around the drop.\n"
              "BAD: title cards, logos, lineup/ticket/sponsor graphics, any big text or subtitles, interviews or people talking to camera, "
              "static or very dark or empty shots, lyric videos, screen recordings, slideshows, a small club or bar or a DJ in a room, "
              "a non-dance scene, very different music genre (techno club, tech house, lounge), blurry footage, watermarks covering the image.\n"
              "Reply as JSON: usable (false if the clip has any BAD frame that would ruin it), score 0-10 (10 = perfect hard dance festival "
              "energy with a peak at the drop), problem (one of: none, text, logo, static, dark, interview, wrong_genre, small_venue, other), "
              "reason (max 15 words).")
    parts = [{'text': prompt}] + [{'inline_data': {'mime_type': 'image/jpeg', 'data': b}} for b in fts]
    cos = {'contents': [{'role': 'user', 'parts': parts}],
           'generationConfig': {'responseMimeType': 'application/json', 'responseJsonSchema': ESQUEMA_VISIO, 'maxOutputTokens': 2000}}
    i_model = 0
    for intent in range(4):
        try:
            r = requests.post(f"{BASE_GEMINI}/models/{MODELS_GEMINI[i_model]}:generateContent", json=cos, timeout=120,
                              headers={'x-goog-api-key': CLAU})
        except requests.RequestException:
            time.sleep(5)
            continue
        if r.status_code in (401, 403):
            avis('Gemini no accepta la clau GEMINI_API_KEY: les propostes no es revisen visualment.')
            VISIO_FALLS[0] = 99
            return None
        if r.status_code == 404 and i_model + 1 < len(MODELS_GEMINI):
            i_model += 1
            continue
        if r.status_code == 400 and 'responseJsonSchema' in cos['generationConfig']:
            cos['generationConfig'] = {'maxOutputTokens': 2000}                       # alguna combinacio no agrada: JSON nomes per escrit
            parts[0]['text'] += "\nReturn ONLY a JSON object with keys usable, score, problem, reason."
            continue
        if r.status_code != 200:
            time.sleep(min(30, 5 * 2 ** intent))
            continue
        try:
            c = (r.json().get('candidates') or [{}])[0]
            text = ''.join(p.get('text', '') for p in (c.get('content') or {}).get('parts', []) if not p.get('thought'))
            text = re.sub(r'^\s*```(?:json)?|```\s*$', '', text.strip())
            d = json.loads(text[text.find('{'):text.rfind('}') + 1])
            VISIO_FALLS[0] = 0
            return {'score': max(0, min(10, int(d.get('score', 0)))), 'usable': bool(d.get('usable')),
                    'problema': str(d.get('problem', ''))[:20], 'motiu': str(d.get('reason', ''))[:140]}
        except (ValueError, TypeError, KeyError):
            continue
    VISIO_FALLS[0] += 1
    if VISIO_FALLS[0] == 3:
        avis("Gemini ha fallat tres vegades seguides: la resta de propostes no s'han revisat visualment.")
    return None


def aplica_visio(op, rev, estricte):
    """Posa el veredicte de la revisio a la proposta. Torna False si s'ha de descartar."""
    if rev is None:
        op['vista'] = None
        return True
    op['vista'] = rev
    dolent = (not rev['usable']) or rev['score'] < (3 if not estricte else VISIO_MIN)
    op['nota'] += f" Revisió visual {rev['score']}/10: {rev['motiu']}"
    if dolent:
        return False
    op['puntuacio'] = round(op['puntuacio'] + 0.08 * rev['score'], 3)
    if estricte:                                       # dj/festival: la confianca la marca la revisio
        op['confianca'] = 'mitjana' if rev['score'] >= VISIO_BONA else 'baixa'
    elif rev['score'] < VISIO_BONA and op['confianca'] == 'alta':
        op['confianca'] = 'mitjana'
    return True


def miniatura(video, t):
    f = f"{WORK}/mini.jpg"
    if os.path.exists(f):
        os.remove(f)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-ss', f'{max(0.0, t):.2f}', '-i', video, '-frames:v', '1',
                    '-vf', 'scale=256:-2', '-q:v', '5', f], capture_output=True)
    if os.path.exists(f) and os.path.getsize(f) > 500:
        with open(f, 'rb') as fh:
            return 'data:image/jpeg;base64,' + base64.b64encode(fh.read()).decode()
    return None


# ------------------------------------------------------------------ candidats
def artistes_de(artista):
    parts = re.split(r'\s*(?:&|,|\bx\b|\bfeat\.?|\bft\.?|\bvs\.?|\band\b|\bwith\b)\s*', artista, flags=re.I)
    return [p.strip() for p in parts if p.strip()][:3]


def norm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    return ' ' + ' '.join(re.findall(r'[a-z0-9]+', s)) + ' '


def nom_ok(text, artista):
    """L'artista apareix al text com a paraula sencera (BITCRUSHER no es BITCRUSHR) i no nomes com a lloc ('Live at BAQ')."""
    t, a = norm(text), norm(artista).strip()
    if not a or len(a) < 2:
        return False
    for m in re.finditer(r'(?<= )' + re.escape(a) + r'(?= )', t):
        abans = t[:m.start()].split()[-1:] or ['']
        if abans[0] in ('at', 'in', 'from', 'de', 'en', 'club', 'bar'):
            continue
        return True
    return False


def paraules(s):
    return [w for w in re.findall(r"[a-z0-9']+", s.lower()) if len(w) > 2]


def puntua_candidat(c, artistes, nom):
    t, ch = c['titol'].lower(), c['canal'].lower()
    s = 0.0
    if any(nom_ok(t, a) or nom_ok(ch, a) for a in artistes):
        s += 2
    pn = paraules(nom)
    if pn and all(w in norm(t) for w in pn):
        s += 3
    if any(k in t for k in FESTIVALS_SET):
        s += 1
    if any(k in t for k in PENALITZA):
        s -= 5
    if GENERE == 'hard' and any(k in t for k in FORA_GENERE) and not any(k in t for k in ('hard techno', 'hardtechno', 'hardstyle', 'hardcore', 'uptempo', 'rawstyle')):
        s -= 5                                              # un set de techno o tech house no es hard dance
    if c['data'][:4].isdigit() and datetime.date.today().year - int(c['data'][:4]) > MAX_ANYS_SET:
        s -= 5                                              # un set vell no porta el tema nou, i la imatge queda antiga
    s += min(2.0, math.log10(c['vistes'] + 10) / 3.5)
    if c['data'][:4].isdigit():
        anys = datetime.date.today().year - int(c['data'][:4])
        s += 1 if anys <= 1 else 0
    return s


def candidats_sets(tema, exclou_id):
    artistes = artistes_de(tema['artista']) or [tema['nom']]
    nom = tema['nom']
    any_ = datetime.date.today().year
    consultes = []
    for a in artistes[:2]:
        consultes += [f"{a} live set {any_}", f"{a} live set {any_ - 1}", f"{a} {nom} live"]
    consultes.append(f"{nom} {tema['artista']} live set")
    vistos, llista = set(), []
    for q in consultes:
        if not queda_temps():
            break
        for c in cerca(q, 8):
            if c['id'] in vistos or c['id'] == exclou_id or not (MIN_DUR_SET <= c['dur'] <= MAX_DUR_SET):
                continue
            vistos.add(c['id'])
            c['nota'] = puntua_candidat(c, artistes, nom)
            c['artista_ok'] = any(nom_ok(c['titol'], a) or nom_ok(c['canal'], a) for a in artistes)
            pn = paraules(nom)
            c['tema_ok'] = bool(pn) and all(w in norm(c['titol']) for w in pn)
            llista.append(c)
    llista.sort(key=lambda c: -c['nota'])
    # un set on no surt ni l'artista ni el tema no te cap motiu per ser-hi (abans entraven per coincidencia de paraules soltes)
    return [c for c in llista if c['nota'] > -1 and (c['artista_ok'] or c['tema_ok'])][:MAX_SETS_TEMA]


def candidats_festival(tema):
    artistes = artistes_de(tema['artista']) or [tema['nom']]
    any_ = datetime.date.today().year
    if GENERE == 'hard':
        consultes = [f"{artistes[0]} festival aftermovie", f"{artistes[0]} hardstyle mainstage live",
                     f"Defqon.1 {any_ - 1} official aftermovie", f"Qlimax {any_ - 1} official aftermovie", f"Intents Festival {any_ - 1} official aftermovie",
                     f"Reverze {any_ - 1} official aftermovie", f"Dominator {any_ - 1} official aftermovie", f"Hard Bass {any_ - 1} official aftermovie",
                     f"REBiRTH Festival {any_ - 1} aftermovie", f"Decibel outdoor {any_ - 1} official aftermovie", f"hardstyle festival aftermovie {any_ - 1}"]
    else:
        consultes = [f"{artistes[0]} festival aftermovie", f"Tomorrowland {any_ - 1} official aftermovie", f"Ultra Music Festival {any_ - 1} aftermovie",
                     f"EDC Las Vegas {any_ - 1} official aftermovie", f"Creamfields {any_ - 1} official aftermovie", f"Mysteryland {any_ - 1} aftermovie"]
    vistos, llista = set(), []
    for q in consultes:
        if not queda_temps():
            break
        for c in cerca(q, 5):
            t = c['titol'].lower()
            if c['id'] in vistos or not (60 <= c['dur'] <= MAX_DUR_AFTER) or not any(k in t for k in ('aftermovie', 'after movie', 'recap', 'highlights', 'official')):
                continue
            if any(k in t for k in PENALITZA):
                continue
            vistos.add(c['id'])
            c['nota'] = math.log10(c['vistes'] + 10) + (2 if artistes[0].lower() in t else 0) + (1 if 'official' in t else 0)
            anys = datetime.date.today().year - int(c['data'][:4]) if c['data'][:4].isdigit() else 3
            if anys > MAX_ANYS_FESTIVAL or any(str(y) in t for y in range(2005, datetime.date.today().year - MAX_ANYS_FESTIVAL)):
                continue                                    # aftermovies vells (Qlimax 2012, Defqon.1 2016...): la imatge queda antiga
            c['nota'] += 1.5 if anys <= 1 else 0
            llista.append(c)
    llista.sort(key=lambda c: -c['nota'])
    return llista[:(6 if CLAU else 4)]


# ------------------------------------------------------------------ referencia: el tros del teu tema
def referencia(tema):
    """Audio del tros que fara servir el generador (mateixa regla que top5releases.py per triar l'inici)."""
    durada = DURADA_TOP1 if tema['pos'] == 1 else DURADA_CLIP
    url, dur = tema.get('yt_url'), None
    if not url:
        r = cerca(f"{tema['artista']} {tema['nom']} official audio", 1)
        if not r:
            return None
        url, dur = r[0]['url'], r[0]['dur']
    ts = tema.get('timestamp_manual')
    inici = float(ts) if ts not in (None, '', 0) else INICI_DEFECTE
    if dur is None:
        d = info(url)
        dur = d['dur'] if d else 0
    if dur:
        inici = max(0.0, min(inici, dur - durada - 0.5))
    a = max(0.0, inici - 3.0)
    f = baixar_tros(url, f"{WORK}/ref_{tema['pos']}", a, inici + durada + 3.0, 'ba/b')
    if not f:
        return None
    x = pcm(f)
    os.remove(f)
    F = caracteristiques(x)
    if F is None:
        return None
    off = inici - a                                        # segon del fitxer on comença el clip
    i0, i1 = int(off * FR), int((off + durada) * FR)
    R = F[i0:i1]
    if len(R) < int(4 * FR):
        return None
    drops = [(t - off, v) for t, v in trobar_drops(F[:, :NLOW].sum(1), 2.5, 2.5, sep=4.0, n_max=5) if -0.3 <= t - off <= durada - 2.5]
    dr = max(0.0, drops[0][0]) if drops else None
    print(f"   referencia: inici {mmss(inici)}, durada {durada:.0f}s, drop al segon {('%.1f' % dr) if dr is not None else 'no detectat'}", flush=True)
    return {'url': url, 'inici': inici, 'durada': durada, 'R': log_z(R), 'dr': dr, 'anc_R': (off - i0 / FR) + (dr if dr is not None else 0.0)}


# ------------------------------------------------------------------ nivells
SETS = {}            # url -> Set (o None si no s'ha pogut escoltar): un set escoltat serveix per a tots els temes


def escoltar_set(c):
    if c['url'] in SETS:
        return SETS[c['url']]
    if len([v for v in SETS.values() if v is not None]) >= MAX_SETS_TOTAL or not queda_temps():
        return None
    print(f"   escolto: {c['titol'][:70]} ({mmss(c['dur'])})", flush=True)
    f = baixar(c['url'], f"{WORK}/set_{c['id']}", 'worstaudio/worst')
    S = None
    if f:
        x = pcm(f)
        os.remove(f)
        F = caracteristiques(x)
        if F is not None:
            S = Set(log_z(F), F[:, :NLOW].sum(1))
    else:
        avis(f"no s'ha pogut baixar l'audio de {c['url']}")
    SETS[c['url']] = S
    return S


def opcio_visual(url, a, b, T, dr, L):
    """Baixa un tros petit del video i el puntua; torna (nota_dict, miniatura, fotogrames) o (None, None, [])."""
    a = max(0.0, a)
    f = baixar_tros(url, f"{WORK}/v", a, b, FORMAT_VIDEO_PETIT)
    if not f:
        return None, None, []
    lum, dif = fotogrames(f)
    pv = puntua_visual(lum, dif, T - a, dr, L) if len(lum) else None
    mini = miniatura(f, T - a)
    fts = fotos(f, (T - dr) - a, L, dr) if CLAU else []
    os.remove(f)
    return pv, mini, fts


def ja_usat(url, inici, marge=25.0):
    return any(u == url and abs(i - inici) < marge for u, i in USATS)


def nivell_exacte(tema, ref, candidats):
    res = []
    L = ref['durada']
    anc = ref['dr'] if ref['dr'] is not None else 0.0
    for c in candidats:
        S = escoltar_set(c)
        if S is None:
            continue
        m = coincidencia(ref['R'], S)
        if m is None:
            continue
        k, f, pic, z, segon = m
        print(f"      {c['titol'][:50]}: pic {pic:.2f}, 2n pic {segon:.2f}, z {z:.1f}, estirada {f}", flush=True)
        if pic < MIN_PIC or z < MIN_Z or pic - segon < MIN_MARGE:      # el que de veritat delata una coincidencia falsa es que n'hi hagi una altra igual de bona
            continue
        alta = pic >= PIC_ALT and pic - segon >= MARGE_ALT
        if not alta and not (c.get('artista_ok') or c.get('tema_ok')):
            print("        descartat: coincidencia fluixa i el set no parla ni de l'artista ni del tema", flush=True)
            continue
        T = k / FR + ref['anc_R'] * f                       # segon del set on cau l'ancora (el drop; o l'inici del clip si no n'hi ha)
        ini = T - anc                                       # segon del set que correspon a l'inici del clip
        if ini < MIN_INICI_EXACTE:
            print(f"        descartat: el clip cauria al segon {ini:.0f} del set (intro: coincidencia sospitosa)", flush=True)
            continue
        pv, mini, fts = opcio_visual(c['url'], ini - 1, ini + L + 1, T, anc, L)
        res.append({'tipus': 'exacte', 'url': c['url'], 'inici': round(ini, 2), 'titol': c['titol'], 'canal': c['canal'], 'dur': c['dur'],
                    'confianca': 'alta' if alta else 'mitjana', 'puntuacio': round(pic + (pv['nota'] if pv else 0) * 0.3, 3),
                    'visual': pv, 'miniatura': mini, 'detall': {'pic': round(pic, 3), 'segon_pic': round(segon, 3), 'z': round(z, 1), 'estirada': f},
                    'nota': f"El tema sona al minut {mmss(T)} d'aquest set (coincidència {pic:.2f})."})
        if not aplica_visio(res[-1], revisio(fts, tema, 'same track in a live set'), False):
            print(f"        descartat per la revisio visual: {res[-1]['vista']['motiu']}", flush=True)
            res.pop()
    res.sort(key=lambda o: -o['puntuacio'])
    return res[:2]


def nivell_dj(tema, ref):
    L = ref['durada']
    anc = ref['dr'] if ref['dr'] is not None else 1.0
    cand = []
    for url, S in SETS.items():
        if S is None or url not in SETS_ARTISTA.get(tema['pos'], {}):
            continue
        for t, v in trobar_drops(S.low, 6.0, 8.0, sep=20.0, n_max=6):
            if t - anc >= 1:
                cand.append((v, t, url))
    cand.sort(reverse=True)
    res, fets = [], {}
    for v, t, url in cand:
        if len(res) >= MAX_DROPS_TEMA or not queda_temps():
            break
        if fets.get(url, 0) >= 2:
            continue
        if ja_usat(url, t - anc):
            continue
        fets[url] = fets.get(url, 0) + 1
        c = SETS_ARTISTA[tema['pos']][url]
        pv, mini, fts = opcio_visual(url, t - anc - 2, t - anc + L + 2, t, anc, L)
        if not pv:
            continue
        res.append({'tipus': 'dj', 'url': url, 'inici': round(t - anc, 2), 'titol': c['titol'], 'canal': c['canal'], 'dur': c['dur'],
                    'confianca': 'mitjana' if pv['nota'] >= 0.45 else 'baixa', 'puntuacio': round(pv['nota'] + 0.2 * min(1, v), 3),
                    'visual': pv, 'miniatura': mini,
                    'nota': f"El DJ punxa un drop al minut {mmss(t)} d'aquest set." + ('' if ref['dr'] is not None else ' (No he pogut detectar el drop del teu tros: alineació aproximada.)')})
        if not aplica_visio(res[-1], revisio(fts, tema, 'same DJ in another set'), True):
            print(f"        descartat per la revisio visual: {res[-1]['vista']['motiu']}", flush=True)
            res.pop()
    res.sort(key=lambda o: -o['puntuacio'])
    return res[:2]


def nivell_festival(tema, ref):
    L = ref['durada']
    anc = ref['dr'] if ref['dr'] is not None else 1.0
    res = []
    revisa = bool(CLAU) and requests is not None
    for c in candidats_festival(tema):
        if not queda_temps() or len(res) >= 6:
            break
        print(f"   aftermovie: {c['titol'][:70]} ({mmss(c['dur'])})", flush=True)
        f = baixar(c['url'], f"{WORK}/aft", FORMAT_VIDEO_PETIT)
        if not f:
            continue
        lum, dif = fotogrames(f)
        punts = []
        for i in range(int(anc * VFPS), len(lum)):
            T = i / VFPS
            pv = puntua_visual(lum, dif, T, anc, L, tol=1)          # al festival el flaix ha de caure just a l'ancora
            if pv:
                punts.append((pv['nota'], T, pv))
        punts.sort(key=lambda z: -z[0])
        triats = []
        for n_, T, pv in punts:
            if all(abs(T - u) > 12 for _, u, _ in triats):
                i = int(round(T * VFPS))                    # s'afina: el flaix arrenca just al fotograma on la llum puja mes de cop
                salts = [(lum[k + 1] - lum[k], k) for k in range(max(0, i - 3), min(len(lum) - 1, i + 4))]
                T2 = (max(salts)[1] + 1) / VFPS if salts and max(salts)[0] > 12 else T
                if not ja_usat(c['url'], T2 - anc):
                    triats.append((n_, T2, pv))
            if len(triats) == (4 if revisa else 2):           # amb revisio visual es miren mes moments i es queden els bons
                break
        for n_, T, pv in triats:
            op = {'tipus': 'festival', 'url': c['url'], 'inici': round(T - anc, 2), 'titol': c['titol'], 'canal': c['canal'], 'dur': c['dur'],
                  'confianca': 'mitjana' if n_ >= 0.5 else 'baixa', 'puntuacio': round(n_, 3), 'visual': pv, 'miniatura': miniatura(f, T),
                  'nota': f"Moment de més impacte visual, al minut {mmss(T)}." + ('' if ref['dr'] is not None else ' (Alineació aproximada.)')}
            if revisa:
                rev = revisio(fotos(f, max(0.0, T - anc), L, anc), tema, 'festival aftermovie')
                if not aplica_visio(op, rev, True):
                    print(f"        descartat per la revisio visual: {op['vista']['motiu']}", flush=True)
                    continue
            res.append(op)
        os.remove(f)
    res.sort(key=lambda o: -o['puntuacio'])
    return res[:2]


SETS_ARTISTA = {}    # pos -> {url: candidat}: els sets on toca l'artista del tema (per al nivell 2)


def cerca_tema(tema):
    print(f"\n#{tema['pos']} {tema['artista']} - {tema['nom']}", flush=True)
    ref = referencia(tema)
    if not ref:
        avis(f"#{tema['pos']}: no he pogut baixar el tros de referencia del tema")
        return {'pos': tema['pos'], 'nom': tema['nom'], 'artista': tema['artista'], 'opcions': [], 'avisos': ['No he pogut escoltar el tema.']}
    exclou = (re.search(r'(?:v=|youtu\.be/)([\w-]{11})', tema.get('yt_url') or '') or [None, None])[1]
    cands = candidats_sets(tema, exclou)
    opcions = nivell_exacte(tema, ref, cands)
    SETS_ARTISTA[tema['pos']] = {}
    if len([o for o in opcions if o['confianca'] == 'alta']) < 2:
        for c in cands:
            if c['artista_ok'] and escoltar_set(c) is not None:
                SETS_ARTISTA[tema['pos']][c['url']] = c
        opcions += nivell_dj(tema, ref)
    if len(opcions) < 3 and queda_temps():
        opcions += nivell_festival(tema, ref)
    if not CLAU:                                           # sense revisio visual, el que tenia confianca 'baixa' no es mostra (abans sortien sets sense relacio)
        opcions = [o for o in opcions if o['confianca'] != 'baixa' or o['tipus'] == 'festival']
    ordre = {'exacte': 0, 'dj': 1, 'festival': 2}
    opcions.sort(key=lambda o: (ordre[o['tipus']], -o['puntuacio']))
    opcions = opcions[:4]
    for o in opcions:
        USATS.append((o['url'], o['inici']))
    return {'pos': tema['pos'], 'nom': tema['nom'], 'artista': tema['artista'], 'inici_tema': round(ref['inici'], 2), 'durada': ref['durada'],
            'drop_tema': None if ref['dr'] is None else round(ref['dr'], 2), 'opcions': opcions, 'avisos': [] if opcions else ['No he trobat cap moment prou bo: millor posar-hi una imatge manualment.']}


def guardar(sortida):
    with open(OUT_JSON, 'w', encoding='utf-8') as fh:
        json.dump({'versio': 1, 'generat': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'genere': GENERE,
                   'temes': sortida, 'avisos': AVISOS}, fh, ensure_ascii=False)


def main():
    os.makedirs(WORK, exist_ok=True)
    temes = json.loads(os.environ.get('TRACKS') or '[]')
    if not temes:
        sys.exit('ERROR: no hi ha cap tema')
    sortida = []
    for t in sorted(temes, key=lambda x: x['pos']):
        if not queda_temps():
            avis(f"#{t['pos']}: s'ha acabat el temps; no el busco")
            sortida.append({'pos': t['pos'], 'nom': t['nom'], 'artista': t.get('artista', ''), 'opcions': [], 'avisos': ["S'ha acabat el temps."]})
            continue
        try:
            sortida.append(cerca_tema(t))
        except Exception as e:                              # un tema que falla no atura els altres
            avis(f"#{t['pos']}: ha fallat ({type(e).__name__}: {str(e)[:150]})")
            sortida.append({'pos': t['pos'], 'nom': t['nom'], 'artista': t.get('artista', ''), 'opcions': [], 'avisos': [f'Error: {type(e).__name__}']})
        guardar(sortida)                                    # es desa a cada tema: si s'acaba el temps, el que ja esta fet no es perd
    guardar(sortida)
    print(f"\nFet en {mmss(time.time() - T0)}. Propostes: " + ', '.join(f"#{s['pos']}={len(s['opcions'])}" for s in sortida), flush=True)
    if not any(s['opcions'] for s in sortida):
        print('::warning::No he trobat cap proposta. Potser cal renovar cookies.txt o YouTube ens frena.', flush=True)


if __name__ == '__main__':
    main()
