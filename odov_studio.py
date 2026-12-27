# odov_studio.py - v4.1 - MOTOR ODOV STUDIO (HARD STORIES, HARD RECAP, HARD NEWS...)
# Munta un video vertical 1080x1920 a partir d'un projecte JSON: text + imatge + un o diversos temes de musica.
#
# El projecte arriba per PROJECTE_JSON (des de l'app) o pel fitxer studio_<PROJECTE>.json de l'arrel.
# Sense cap dels dos, munta el projecte de prova del final d'aquest fitxer.
#
#  {
#    "titol":  "HARD STORIES #1", "artista": "HEADHUNTERZ",       <- petit, a l'obertura i al final
#    "font":   "https://youtu.be/XXXX",                       <- video font d'on surten els clips (opcional)
#    "musica": {"url": "...", "drop": "2:22", "bpm": 150, "obertura": true},
#    "plans": [
#      {"dur": 1.6, "text": "HEADHUNTERZ", "mode": "impacte", "clip": "1:35"},                   <- minut del video font
#      {"dur": 3.2, "text": "Una **altra** frase.", "clip": "https://youtu.be/YYYY?t=95"},       <- imatge alternativa
#      {"dur": 3.2, "text": "...", "foto": "nen.jpg"},                                           <- foto (repo o enllac)
#      {"dur": 0.4, "negre": true},
#      {"dur": 1.6, "drop": true, "clip": {"t": "0:10", "url": "...", "v": 0.6, "cx": 0.4}}
#    ]
#  }
#  Opcions d'un pla:  mode  narracio | impacte | dada | cita (amb "autor")      pos  dalt | centre | baix
#                     epoca present | passat | arxiu                            trans  tall | fosa
#                     enquadrament  ample | ple                                 illus  true (Illustrative footage)
#                     source  "DJ Mag" (surt petit a baix a l'esquerra)           lletra  mida maxima del text (p. ex. 130)
#                     follow  true (hi surt el boto de sticker_follow.png)
#  Opcions d'un clip: t, url, v (velocitat, 0.5 = camera lenta), cx, cx2, cy (0 a 1), estira, tall (false = no moure'l)
#
#  UN SOL TEMA:  "musica": {"url", "drop", "bpm", "obertura"}
#  "obertura": true  -> els plans d'abans del primer negre sonen amb el drop, i despres comenca la historia.
#
#  DIVERSOS TEMES (v2):
#    "musica": {"temes": {"rock": {"url": "...", "drop": "3:17.4", "bpm": 150, "titol": "Rock Civilization", "any": 2007}, ...}}
#    El pla on comenca cada tema porta  "tema": "rock".  El tema dura fins al pla que en posi un altre.
#    Si dins del tram hi ha un pla amb "drop": true, el drop del tema cau exactament alla.
#    Si no, el pla del tema pot portar  "entra": "drop"  (comenca amb el drop) o  "entra": "1:05"  (comenca per aquell minut, quadrat al compas).
#    El nom del tema i l'any surten en petit els primers segons del tram.
#
#  "lloc": "2007 · Arnhem"     -> any i lloc en petit, a dalt de la imatge
#  "captura": "djmag.png"      -> una captura de pantalla com a prova, en una targeta; "marca": [x0, y0, x1, y1] (0 a 1) en subratlla un tros
#  "amb_titol": true / false   -> forca o amaga el titol de l'episodi en aquell pla
#  Tots els talls cauen al pols de la musica que sona.
#
#    "drop": "auto"  -> el motor busca sol el drop gran del tema i t'ho diu als avisos.
#  BASES (v5): "tema": "base_calma" | "base_tensio" | "base_pujada" -> musica propia sota el narrador, sense etiqueta (els .mp3, a l'arrel).
#    La pujada s'acaba just a l'entrada de la canco seguent. "musica": {"base_db": -2} la fa mes fluixa.
#  NARRADOR (v3): el projecte porta  "narrador": {"veu": "Charon", "estil": "...", "pronuncia": {"Qlimax": "Climax"}, "audicio": [...]}
#    i cada pla narrat porta  "diu": "el tros de narracio que sona mentre es veu".  No cal "dur": la marca la veu.
#    Els plans seguits amb "diu" es diuen d'una tirada, com un paragraf, i la imatge canvia quan arriba la seva primera paraula.
#    Un pla sense "diu" es nomes musica.  "pausa": segons d'aire despres de l'ultima frase del paragraf.
#    La musica baixa sola quan parla. El video surt com a studio_final_narrador.mp4.
#    SUBTITOLS: el text de "diu" surt escrit paraula a paraula, quan es pronuncia.  **aixi** surt en blau.  [15,000|fifteen thousand] escriu
#    una cosa i en diu una altra.  DJ~Mag no es parteix mai.  Un pla "impacte" amb "text" mante el text gran.  "narrador": {"subtitols": false} els treu.
#
#  FONTS: "source" no surt a la pantalla; va a studio_descripcio.txt, darrere del text "descripcio". ("fonts_pantalla": true les mostra)
import time
import os, sys, json, re, glob, math, wave, shutil, subprocess
import numpy as np
import cv2
from PIL import ImageChops, Image, ImageDraw, ImageFont, ImageFilter, ImageOps

PROJECTE = (os.environ.get('PROJECTE') or '').strip()
OUTPUT = os.path.expanduser('~/output')
FONTS = os.path.expanduser('~/fonts')
WORK = os.path.expanduser('~/studio_work')
FINAL = f"{OUTPUT}/studio_final.mp4"
os.makedirs(OUTPUT, exist_ok=True)
shutil.rmtree(WORK, ignore_errors=True)
os.makedirs(WORK)

W, H, FPS, SR = 1080, 1920, 30, 48000
BLAU, BLANC = (0, 191, 255), (255, 255, 255)
AMPLE_Y, AMPLE_H = 190, 1540               # clip horitzontal: retallat a 1080x1540, amb una vora curta a dalt i a baix
LOGO_W, LOGO_CY = 84, 1505
POS = {'dalt': 600, 'centre': 940, 'baix': 1270}      # centre vertical del text (zona segura de TikTok)
rng = np.random.default_rng(4)

FORMAT_VIDEO = ('bestvideo[height<=2160][vcodec!^=av01]+bestaudio/bestvideo[height<=2160]+bestaudio/best[height<=2160]/best')
CLIENTS = ['', 'youtube:player_client=default,web_safari', 'youtube:player_client=tv,web_safari,mweb']
FORMAT_AUDIO = 'bestaudio[audio_channels<=?2]/bestaudio/best'
# El tram es desa sempre en Matroska: els videos bons de YouTube son WebM, i WebM no accepta H.264
DL_ARGS = 'ffmpeg_o:-c:v libx264 -preset veryfast -crf 10 -pix_fmt yuv420p -c:a pcm_s16le -f matroska'

AVISOS = []


def avis(t):
    print("AVIS:", t, flush=True)
    AVISOS.append(t)


def resum(titol, linies):
    if linies and os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as fh:
            fh.write(f"### {titol}\n" + ''.join(f"- {a}\n" for a in linies))


def anotar(tipus, t):
    """Deixa el missatge a la portada de l'execucio de GitHub, sense haver d'obrir el registre."""
    if os.environ.get('GITHUB_ACTIONS'):
        print(f"::{tipus}::" + str(t).replace('%', '%25').replace('\r', '').replace('\n', '%0A'), flush=True)


def error_inesperat(tipus, e, tb):
    import traceback
    linies = traceback.format_exception(tipus, e, tb)
    print(''.join(linies), flush=True)
    anotar('error', 'Error inesperat: ' + ''.join(linies)[-900:])


sys.excepthook = error_inesperat


def fatal(t):
    print("ERROR:", t, flush=True)
    anotar('error', t)
    resum('Error', [t])
    sys.exit(1)


def run(cmd):
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace')
    if r.returncode != 0:
        print("ORDRE:", ' '.join(str(c) for c in cmd)[:400])
        print(r.stdout[-3000:])
        raise RuntimeError("error d'ffmpeg/ordre")
    return r.stdout


def segons(v):
    """142, '2:22', '2:22.5', '1:02:03', '95s' o '1m35s' -> segons"""
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().lower().replace(',', '.')
    m = re.fullmatch(r'(?:(\d+)h)?(?:(\d+)m)?(?:([\d.]+)s?)?', s)
    if m and s:
        return int(m[1] or 0) * 3600 + int(m[2] or 0) * 60 + float(m[3] or 0)
    t = 0.0
    for tros in s.split(':'):
        t = t * 60 + float(tros)
    return t


def mmss(s):
    return f"{int(s // 60)}:{s % 60:04.1f}"


def llegir_clip(c, font):
    """'1:35' (minut del video font), un enllac amb ?t=95, o un objecte. -> dict amb url i t"""
    c = dict(c) if isinstance(c, dict) else ({'url': c} if str(c).startswith('http') else {'t': c})
    c['url'] = c.get('url') or font
    if c['url'] and c['url'].startswith('http'):
        m = re.search(r'[?&#](?:t|start)=([0-9hms.]+)', c['url'])
        if m and c.get('t') in (None, ''):
            c['t'] = m[1]
        vid = re.search(r'(?:youtu\.be/|[?&]v=|/shorts/|/live/|/embed/)([\w-]{11})', c['url'])
        if vid:
            c['url'] = f"https://www.youtube.com/watch?v={vid[1]}"
    c['t'] = segons(c.get('t') or 0)
    return c


# ----------------------------------------------------------------------------------------
#  PROJECTE
# ----------------------------------------------------------------------------------------
PROVA = {
    "titol": "HARD STORIES",
    "font": "https://youtu.be/0IIjOpc7S2Y",
    "musica": {"url": "https://youtu.be/pBKh6dVZ6yM", "drop": "2:22", "bpm": 150, "obertura": True},
    "plans": [
        {"dur": 1.6, "text": "HEADHUNTERZ", "mode": "impacte", "clip": "https://youtu.be/bZkK1DgipzQ?t=95"},
        {"dur": 1.6, "text": "**TEST**", "mode": "impacte", "clip": "https://youtube.com/shorts/QaN55A4yWYI?t=8"},
        {"dur": 0.4, "negre": True},
        {"dur": 3.2, "text": "This clip comes from **Qlimax 2003.**", "epoca": "arxiu",
         "clip": {"url": "https://youtu.be/-LMT0B2hJNQ", "t": "58:16", "v": 0.7}},
        {"dur": 3.2, "text": "This one, from the **main video.**", "clip": "0:54"},
        {"dur": 1.6, "clip": "0:57"},
        {"dur": 0.8, "clip": "1:00"},
        {"dur": 0.4, "negre": True},
        {"dur": 1.6, "drop": True, "clip": {"t": "0:04", "v": 0.8}},
        {"dur": 1.6, "clip": "0:08"},
        {"dur": 3.2, "text": "The drop lands **here.**", "clip": "https://youtube.com/shorts/QaN55A4yWYI?t=11"},
    ]}



def net(t):
    """'Headhunterz', 'studio_headhunterz.json' o ' "headhunterz" ' -> 'headhunterz'"""
    t = re.sub(r'\.json$', '', t.strip().strip('"\'`').strip().lower().split('/')[-1])
    return re.sub(r'[^a-z0-9]', '', re.sub(r'^studio[_ -]', '', t))


cru = (os.environ.get('PROJECTE_JSON') or '').strip()
if cru and not cru.startswith('{'):        # han escrit el nom a la casella del JSON
    PROJECTE, cru = cru, ''
if cru:
    try:
        CFG = json.loads(cru)
    except Exception as e:
        fatal(f"el projecte que ha arribat no es un JSON valid: {e}")
elif PROJECTE and net(PROJECTE) != 'prova':
    projectes = {net(f): f for f in sorted(glob.glob('studio_*.json'))}
    cami = projectes.get(net(PROJECTE))
    if not cami:
        fatal(f"no trobo el projecte '{PROJECTE}'. A l'arrel del repo hi ha: {', '.join(projectes) or 'cap'}")
    print("Projecte:", cami)
    try:
        with open(cami, encoding='utf-8-sig') as fh:
            CFG = json.load(fh)
    except ValueError as e:
        fatal(f"{cami} no es un JSON valid: {e}")
else:
    print("Cap projecte indicat: munto el projecte de prova")
    CFG = PROVA

PLANS = CFG.get('plans') or []
MUS = CFG.get('musica') or {}
NOMES_VEUS = bool(CFG.get('nomes_veus'))   # "nomes_veus": true = nomes l'audicio de veus (studio_veus.mp3), sense musica ni video
if NOMES_VEUS:
    PLANS, MUS = [{'negre': True, 'tema': '-'}], {'temes': {}}
if not PLANS:
    fatal("el projecte no te cap pla")
TEMES = {} if NOMES_VEUS else MUS.get('temes') or {'tema': {k: v for k, v in MUS.items() if k not in ('titol', 'any')}}
BASES = {}                                 # musica propia de la serie: nomes omple forats sota el narrador
for nom in sorted({str(p.get('tema')) for p in PLANS if str(p.get('tema') or '').startswith('base_')} - set(TEMES)) if not NOMES_VEUS else []:
    fb = os.path.join(os.path.dirname(os.path.abspath(__file__)), nom + '.mp3')
    if not os.path.exists(fb):
        fatal(f"falta la base {nom}.mp3 a l'arrel del repositori")
    BASES[nom] = TEMES[nom] = {'base': fb, 'bpm': 150}
for nom, tm in TEMES.items():
    if tm.get('base'):
        continue
    if not tm.get('url') or tm.get('drop') in (None, ''):
        fatal(f"falta la musica ({nom}): cal l'enllac i el minut del drop")
for n, p in enumerate(PLANS):
    p['n'] = n + 1
    p['sub'] = (p.get('diu') or '').strip()
    p['diu'] = re.sub(r'\[([^|\]]*)\|([^\]]*)\]', r'\2', p['sub']).replace('**', '').replace('~', ' ')
    p['dur'] = float(p.get('dur') or 3.2)
    p['text'] = '' if p.get('negre') else (p.get('text') or '').strip()
    p['epoca'] = p.get('epoca') or 'present'
    p['mode'] = p.get('mode') or 'narracio'
    if not p['sub'] or (CFG.get('narrador') or {}).get('subtitols') is False or (p['text'] and p['mode'] == 'impacte'):
        p['sub'] = ''
    else:
        p['text'] = ''                     # els subtitols ocupen el lloc del text
    if p.get('captura'):
        p['foto'] = p['captura']
    if not p.get('negre') and not p.get('foto'):
        if p.get('clip') in (None, ''):
            fatal(f"el pla {n + 1} no te ni clip ni foto")
        p['clip'] = llegir_clip(p['clip'], CFG.get('font'))
        if not p['clip']['url']:
            fatal(f"el pla {n + 1} demana un minut del video font, pero no hi ha cap video font")
NARRAT = any(p['diu'] for p in PLANS)
if NARRAT:
    FINAL = f"{OUTPUT}/studio_final_narrador.mp4"
if not MUS.get('temes') and not NOMES_VEUS:     # projecte d'un sol tema: es tradueix al sistema de trams
    if not any(p.get('drop') for p in PLANS):
        tot, acc, cand = sum(p['dur'] for p in PLANS), 0.0, []
        for i, p in enumerate(PLANS):
            if i and not p.get('negre'):
                cand.append((abs(acc - 0.65 * tot), i))
            acc += p['dur']
        if not cand:
            fatal("calen almenys dos plans")
        PLANS[min(cand)[1]]['drop'] = True
        avis(f"cap pla esta marcat com a drop: el poso al pla {min(cand)[1] + 1}")
    PLANS[0]['tema'] = 'tema'
    i_d = next(i for i, p in enumerate(PLANS) if p.get('drop'))
    i_n = next((i for i, p in enumerate(PLANS) if p.get('negre')), None)
    if MUS.get('obertura') and i_n and i_n < i_d:
        PLANS[0]['entra'] = 'drop'
        PLANS[i_n + 1]['tema'] = 'tema'
        PLANS[i_n + 1].setdefault('fade', float(MUS.get('fade', 1.5)))
    else:
        PLANS[0].setdefault('fade', float(MUS.get('fade', 1.5)))
if not PLANS[0].get('tema'):
    fatal("el primer pla ha de dir quin tema sona (\"tema\": \"...\")")
TRAMS = []                                 # [{tema, a, b, drop}] plans a..b-1 amb el mateix tema
for i, p in enumerate(PLANS):
    if p.get('tema') and not NOMES_VEUS:
        if p['tema'] not in TEMES:
            fatal(f"el pla {i + 1} demana el tema '{p['tema']}', que no es a la llista: {', '.join(TEMES)}")
        TRAMS.append({'tema': p['tema'], 'a': i})
for k, tr in enumerate(TRAMS):
    tr['b'] = TRAMS[k + 1]['a'] if k + 1 < len(TRAMS) else len(PLANS)
    tr['drop'] = next((i for i in range(tr['a'], tr['b']) if PLANS[i].get('drop')), None)
I_DROPS = {i for i, p in enumerate(PLANS) if p.get('drop')}


# ----------------------------------------------------------------------------------------
#  BAIXADES
# ----------------------------------------------------------------------------------------
def yt_base():
    c = ['yt-dlp', '--js-runtime', 'node', '--remote-components', 'ejs:github', '--no-playlist', '-q']
    if os.path.exists('cookies.txt'):
        c += ['--cookies', 'cookies.txt']
    return c


ERROR_YT = ['']


def provar(cmd, fitxer, intents=2):
    for i in range(intents):
        for f in glob.glob(glob.escape(os.path.splitext(fitxer)[0]) + '.*'):
            os.remove(f)
        r = subprocess.run(cmd, capture_output=True, text=True, errors='replace')
        if r.returncode == 0 and os.path.exists(fitxer) and os.path.getsize(fitxer) > 5000:
            return True
        ERROR_YT[0] = (r.stderr or r.stdout).strip()[-300:]
        print(f"   intent {i + 1} fallit: {ERROR_YT[0]}", flush=True)
    return False


def baixar_musica(url, k='tema'):
    """Sempre sencera: si es demana un tram, YouTube el pot tornar desplacat i el drop no cauria al lloc."""
    out, cru_ = f"{WORK}/{k}.wav", f"{WORK}/{k}_yt.wav"
    if os.path.exists(url):
        cru_ = url
    else:
        for n, client in enumerate(CLIENTS + CLIENTS[:1]):     # YouTube a vegades falla un moment: canvia de client i espera
            if n:
                time.sleep(8 * n)
            if provar(yt_base() + ['-f', FORMAT_AUDIO, '-x', '--audio-format', 'wav'] + (['--extractor-args', client] if client else []) +
                      ['-o', f"{WORK}/{k}_yt.%(ext)s", url], cru_, 1):
                break
        else:
            return None
    run(['ffmpeg', '-y', '-loglevel', 'error', '-i', cru_, '-vn', '-ar', str(SR), '-ac', '2', '-c:a', 'pcm_s16le', out])
    return out


def baixar_tram(url, a, b, base):
    """-> (fitxer, segon del video on comenca el fitxer) o None"""
    if os.path.exists(url):
        return url, 0.0
    millor = None
    for k, client in enumerate(CLIENTS):   # si YouTube nomes dona baixa qualitat, prova altres clients i es queda el millor
        f = f"{base}_{k}.mkv"
        if not provar(yt_base() + ['-f', FORMAT_VIDEO, '--merge-output-format', 'mkv', '--download-sections', f'*{a:.2f}-{b:.2f}',
                                   '--force-keyframes-at-cuts', '--downloader-args', DL_ARGS] +
                      (['--extractor-args', client] if client else []) + ['-o', f, url], f, 1):
            continue
        w, h, _ = sonda(f)
        if millor is None or min(w, h) > millor[0]:
            millor = (min(w, h), f)
        if min(w, h) >= 1080 or millor[0] <= QUALITAT.get(url, 0):
            break
    if not millor:
        return None
    QUALITAT[url] = millor[0]              # els altres clips del mateix video ja no insisteixen
    print(f"   {millor[0]}p", flush=True)
    return millor[1], a


QUALITAT = {}


# ----------------------------------------------------------------------------------------
#  MUSICA: drop exacte i BPM real
# ----------------------------------------------------------------------------------------
TEMA = None                                # el tema que s'esta analitzant
HOP = 96                                   # 2 ms


def greus(a, b):
    """Energia per sota de ~150 Hz entre a i b, un valor cada 2 ms. -> (envolupant, segon d'inici)"""
    a = max(0.0, a)
    x = TEMA[int(a * SR):int(b * SR)].mean(axis=1)
    if len(x) < SR:
        return np.zeros(1), a
    n = 1 << int(math.ceil(math.log2(len(x))))
    F = np.fft.rfft(x, n) / (1 + (np.fft.rfftfreq(n, 1 / SR) / 150.0) ** 8)
    g = np.fft.irfft(F, n)[:len(x)]
    m = len(g) // HOP
    e = np.sqrt((g[:m * HOP].reshape(m, HOP) ** 2).mean(axis=1))
    return np.convolve(e, np.ones(5) / 5, 'same'), a


def trobar_drop(dur):
    """"drop": "auto" -> el drop gran del tema: on el bombo entra de cop despres del tros tranquil mes clar. -> (segon, altres candidats)"""
    e, _ = greus(0, dur)
    dt = HOP / SR
    ac = np.r_[0, np.cumsum(e.astype(np.float64) ** 2)]
    def niv(a, b):
        a, b = max(0, int(a / dt)), min(len(e), int(b / dt))
        return math.sqrt((ac[b] - ac[a]) / max(1, b - a)) if b > a else 0.0
    ts = np.arange(max(20.0, .25 * dur), min(.9 * dur, dur - 14), .1)
    fort = max(niv(t, t + 10) for t in ts) + 1e-9
    punts = []
    for t in ts:
        despres, abans = niv(t, t + 10) / fort, niv(t - 10, t - .3) / fort
        punts.append(despres * min(3.0, math.log2((despres + .02) / (abans + .02))) + .5 * min(2.0, math.log2((niv(t, t + .8) + .02 * fort) / (niv(t - .9, t - .1) + .02 * fort))))
    punts, tria = np.array(punts), []
    while len(tria) < 3:
        i = int(punts.argmax())
        if punts[i] < .3 and tria:
            break
        tria.append(float(ts[i]))
        punts[np.abs(ts - ts[i]) < 12] = -9
    return tria[0], tria[1:]


def ajustar_drop(marca):
    """Dins de +-0,5 s, el cop de bombo on el tema canvia de debo. -> (segon, es clar?)"""
    e, a0 = greus(marca - 2.5, marca + 3.5)
    dt = HOP / SR
    if len(e) < 1000 or e.max() < 1e-4:
        return marca, False
    k, sep = int(0.030 / dt), int(0.12 / dt)
    puja = np.zeros_like(e)
    puja[k:] = np.maximum(0, e[k:] - e[:-k])
    i0, i1 = max(k, int((marca - 0.5 - a0) / dt)), min(len(e) - 1, int((marca + 0.5 - a0) / dt))
    zona = puja[i0:i1 + 1]
    if len(zona) < 10 or zona.max() < 0.12 * e.max():
        return marca, False
    cand = []
    for i in range(i0, i1 + 1):
        v = puja[i]
        if v >= 0.35 * zona.max() and v == puja[max(0, i - sep):i + sep + 1].max():
            abans = np.sqrt((e[max(0, i - k - int(0.8 / dt)):i - k] ** 2).mean() + 1e-10)
            despres = np.sqrt((e[i:i + int(0.8 / dt)] ** 2).mean() + 1e-10)
            canvi = math.log2(despres / abans)
            cand.append((v / zona.max() + 0.8 * min(canvi, 3.0) - 0.4 * abs(a0 + i * dt - marca), canvi, i))
    if not cand:
        return marca, False
    _, canvi, i = max(cand)
    j0 = max(0, i - 2 * k)
    base, cim, j = e[j0:i + 1].min(), e[i], i
    while j > j0 and e[j] > base + 0.15 * (cim - base):
        j -= 1
    return a0 + j * dt, canvi > 0.6


def mesurar_bpm(drop, bpm, ample=False):
    """Afina el BPM (+-3%, o de 145 a 176 si es "auto") amb els bombos dels 16 s de despres del drop."""
    e, _ = greus(drop - 0.2, drop + 16.0)
    dt = HOP / SR
    if len(e) * dt < 6:
        return bpm, False
    k = int(0.020 / dt)
    o = np.zeros_like(e)
    o[k:] = np.maximum(0, e[k:] - e[:-k])
    o = np.convolve(o, np.hanning(15) / np.hanning(15).sum(), 'same')
    prova, punts = np.arange(145, 176, 0.02) if ample else np.arange(bpm * 0.97, bpm * 1.03, 0.02), []
    for q in prova:
        per = 60.0 / q
        cops = np.arange(0, int((len(o) * dt - per) / per)) * per
        idx = ((cops[None, :] + np.arange(0, per, 0.004)[:, None]) / dt).astype(int)
        punts.append(o[idx].mean(axis=1).max())
    punts = np.array(punts)
    if punts.max() < 2.5 * o.mean():
        return bpm, False
    q = float(np.median(prova[punts >= 0.985 * punts.max()]))
    return (float(round(q)) if abs(q - round(q)) < 0.06 else round(q, 2)), True


print("Baixant la musica...", flush=True)
for k, (nom, tm) in enumerate(TEMES.items()):
    if nom not in {tr['tema'] for tr in TRAMS}:
        continue
    if tm.get('base'):                     # ja ve a 150 BPM, tallada al pols i equalitzada
        so_ = np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', tm['base'], '-ar', str(SR), '-ac', '2', '-f', 'f32le', '-'],
                                           capture_output=True).stdout, '<f4').reshape(-1, 2)
        if len(so_) < SR:
            fatal(f"no s'ha pogut llegir {nom}.mp3")
        pujada = nom.endswith('pujada')
        if not pujada:
            n_b = int(round(len(so_) / SR / 1.6)) * int(1.6 * SR)      # compassos sencers, perque el bucle no perdi el pols
            so_ = np.tile(np.vstack([so_, np.zeros((max(0, n_b - len(so_)), 2), np.float32)])[:n_b], (max(1, math.ceil(300 * SR / n_b)), 1))
        tm.update(so=so_, marca=0.0, dur=len(so_) / SR, drop_s=0.0, bpm_dit=150.0, bpm_s=150.0, pols=.4, guany=1.0, pujada=pujada, cursor=0.0)
        continue
    de = f" ({tm.get('titol') or nom})" if MUS.get('temes') else ''
    fw = baixar_musica(tm['url'], f"tema{k}")
    if not fw and tm.get('reserva'):       # "reserva": {"url", "drop"} = una altra pujada del mateix tema
        avis(f"la musica{de} no s'ha pogut baixar: faig servir l'enllac de reserva")
        tm.update(tm['reserva'])
        fw = baixar_musica(tm['url'], f"tema{k}")
    if not fw:
        fatal(f"no s'ha pogut baixar la musica{de}. Prova de renovar cookies.txt al Drive o canvia l'enllac. Motiu: {ERROR_YT[0]}")
    with wave.open(fw, 'rb') as w_:
        TEMA = np.frombuffer(w_.readframes(w_.getnframes()), dtype='<i2').reshape(-1, 2).astype(np.float32) / 32768.0
    auto_bpm = str(tm.get('bpm') or '').strip().lower() == 'auto'      # "bpm": "auto" -> es mesura entre 145 i 176
    bpm_dit, dur = 160.0 if auto_bpm else float(tm.get('bpm') or 150), len(TEMA) / SR
    if str(tm['drop']).strip().lower() == 'auto':
        marca, altres = trobar_drop(dur)
        avis(f"drop trobat sol{de}: {mmss(marca)}" + (f" (altres possibles: {', '.join(mmss(q) for q in altres)})" if altres else '') + ". Escolta'l")
    else:
        marca = segons(tm['drop'])
    if marca > dur - 2:
        fatal(f"el drop marcat{de} ({mmss(marca)}) queda fora del tema, que dura {mmss(dur)}")
    drop, clar = ajustar_drop(marca) if tm.get('ajust', True) else (marca, True)
    if not clar:
        avis(f"el drop de {mmss(marca)}{de} no es gaire clar: escolta'l i, si cal, corregeix el minut")
    bpm, mesurat = mesurar_bpm(drop, bpm_dit, auto_bpm)
    if auto_bpm and mesurat:
        bpm_dit = bpm
    if not mesurat:
        avis(f"no s'ha pogut mesurar el BPM{de}: faig servir {bpm_dit:g}")
    fort = float(np.sqrt((TEMA[int(drop * SR):int((drop + 8) * SR)] ** 2).mean()))
    tm.update(so=TEMA, marca=marca, dur=dur, drop_s=drop, bpm_dit=bpm_dit, bpm_s=bpm, pols=60.0 / bpm,
              guany=min(4.0, 0.2 / max(fort, 1e-3)))        # tots els temes sonen igual de forts, siguin del 2006 o del 2017
    print(f" - {tm.get('titol') or nom}: drop {mmss(marca)} -> {drop:.2f} s | {bpm:g} BPM", flush=True)

def rampa(x, entra, surt):
    x = x.copy()
    a, b = min(len(x), int(entra * SR)), min(len(x), int(surt * SR))
    if a:
        x[:a] *= np.linspace(0, 1, a)[:, None]
    if b:
        x[-b:] *= np.linspace(1, 0, b)[:, None]
    return x


def desar_wav(x, fitxer):
    with wave.open(fitxer, 'wb') as w_:
        w_.setnchannels(2)
        w_.setsampwidth(2)
        w_.setframerate(SR)
        w_.writeframes((np.clip(x * 0.9, -1, 1) * 32767).astype('<i2').tobytes())


NAR = CFG.get('narrador') or {}
CLAU = (os.environ.get('GEMINI_API_KEY') or '').strip()
ESTIL = NAR.get('estil') or 'calm, warm documentary narrator, natural and understated, with quiet excitement'
ERROR_VEU = ['']
US_VEU = [0.0]                             # segons de veu generats


def decodificar(fitxer):
    r_ = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', fitxer, '-af',
                         'highpass=f=75,equalizer=f=3200:t=q:w=1:g=2,acompressor=threshold=-22dB:ratio=2.5:attack=8:release=140',
                         '-ar', str(SR), '-ac', '2', '-f', 's16le', '-'], capture_output=True).stdout
    x = np.frombuffer(r_[:len(r_) // 4 * 4], '<i2').reshape(-1, 2).astype(np.float32) / 32768
    if len(x) < SR // 5:
        return None
    n = np.sqrt((x[:len(x) // 480 * 480].reshape(-1, 960) ** 2).mean(axis=1))      # un valor cada 10 ms
    viu = np.where(n > 0.03 * n.max())[0]
    x = x[max(0, viu[0] * 480 - 1000):viu[-1] * 480 + 6000]
    return rampa(x * (0.17 / max(1e-4, float(np.sqrt((n[n > .15 * n.max()] ** 2).mean())))), .01, .05)


def dir_frase(text, veu, fitxer, estil=None):
    """Text -> veu amb Gemini. Torna l'audio o None."""
    import base64
    import requests
    dit = text
    for a, b in (NAR.get('pronuncia') or {}).items():
        dit = dit.replace(a, b)
    paraules_ = len(re.sub(r'<[^>]*>', '', dit).split())
    base = os.environ.get('GEMINI_BASE') or 'https://generativelanguage.googleapis.com/v1beta'
    error = ''
    for intent in range(6):
        model = ('gemini-3.8-flash-tts', 'gemini-3.8-flash-lite-tts')[intent >= 4]
        cos = {'model': model, 'response_format': {'type': 'audio'}, 'generation_config': {'speech_config': [{'voice': veu}]},
               'input': [{'type': 'user_input', 'content': [{'type': 'text', 'text': dit,
                                                             'annotations': [{'type': 'speech_metadata', 'style': estil or ESTIL}]}]}]}
        try:
            q = requests.post(f"{base}/interactions", json=cos, timeout=120, headers={'x-goog-api-key': CLAU})
            if q.status_code == 200:
                dades = [c['data'] for st in q.json().get('steps', []) if st.get('type') == 'model_output'
                         for c in st.get('content', []) if c.get('type') == 'audio' and c.get('data')]
                if dades:
                    with open(fitxer, 'wb') as fh:
                        fh.write(base64.b64decode(dades[-1]))
                    x = decodificar(fitxer)
                    if x is not None:
                        US_VEU[0] += len(x) / SR
                        if paraules_ / 6 < len(x) / SR < paraules_ / 1.1 + 1.5:
                            return x
                        error = f"durada estranya ({len(x) / SR:.1f} s)"
                    else:
                        error = 'audio buit'
                else:
                    error = 'resposta sense audio'
            else:
                try:
                    error = f"{q.status_code}: {q.json()['error']['message'][:250]}"
                except Exception:
                    error = f"{q.status_code}: {q.text[:200]}"
                if q.status_code in (401, 403):
                    break
        except Exception as e:
            error = type(e).__name__
        print(f"   veu, intent {intent + 1}: {error}", flush=True)
        time.sleep(float(os.environ.get('ESPERA_VEU') or 6 * (intent + 1)))
    ERROR_VEU[0] = error
    return None


def fer_audicio():
    """La mateixa frase amb diverses veus, per triar-ne una."""
    if not (CLAU and NAR.get('audicio')):
        return
    x, frase_ = [], NAR.get('frase_audicio') or 'All of this started with one free ticket.'
    numeros = 'one two three four five six seven eight nine ten'.split()
    for k, v in enumerate(NAR['audicio']):     # "Puck" o {"veu": "Puck", "estil": "..."}
        v = v if isinstance(v, dict) else {'veu': v}
        y = dir_frase(f"Number {numeros[k % 10]}. {frase_}", v['veu'], f"{WORK}/aud{k}.wav", v.get('estil'))
        if y is None:
            avis(f"la veu {k + 1} ({v['veu']}) no s'ha pogut gravar: {ERROR_VEU[0]}")
            continue
        print(f"   {k + 1}. {v['veu']}: comenca al segon {sum(map(len, x)) / SR:.0f}", flush=True)
        x += [y, np.zeros((int(.9 * SR), 2), np.float32)]
    if x:
        desar_wav(np.concatenate(x), f"{WORK}/aud.wav")
        run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f"{WORK}/aud.wav", '-b:a', '192k', f"{OUTPUT}/studio_veus.mp3"])


if NOMES_VEUS:
    if not CLAU:
        fatal("falta el secret GEMINI_API_KEY (Settings > Secrets and variables > Actions)")
    print("Audicio de veus...", flush=True)
    fer_audicio()
    if not os.path.exists(f"{OUTPUT}/studio_veus.mp3"):
        fatal(f"no s'ha pogut gravar cap veu. Motiu: {ERROR_VEU[0]}")
    print("AUDICIO FETA: studio_veus.mp3", flush=True)
    sys.exit(0)


def normal(w):
    return re.sub(r'[^a-z0-9]', '', w.lower())


UNITATS = 'zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split()
DESENES = '- - twenty thirty forty fifty sixty seventy eighty ninety'.split()
SONS = [('tch', 'CH'), ('sch', 'SH'), ('ch', 'CH'), ('sh', 'SH'), ('th', 'TH'), ('ph', 'F'), ('ck', 'K'), ('qu', 'K W'), ('ng', 'NG'), ('ee', 'IY'), ('ea', 'IY'),
        ('oo', 'UW'), ('ou', 'AW'), ('ow', 'OW'), ('ai', 'EY'), ('ay', 'EY'), ('oa', 'OW'), ('au', 'AO'), ('ie', 'IY'), ('ar', 'AA R'), ('er', 'ER'),
        ('or', 'AO R'), ('a', 'AE'), ('b', 'B'), ('c', 'K'), ('d', 'D'), ('e', 'EH'), ('f', 'F'), ('g', 'G'), ('h', 'HH'), ('i', 'IH'), ('j', 'JH'), ('k', 'K'),
        ('l', 'L'), ('m', 'M'), ('n', 'N'), ('o', 'AA'), ('p', 'P'), ('q', 'K'), ('r', 'R'), ('s', 'S'), ('t', 'T'), ('u', 'AH'), ('v', 'V'), ('w', 'W'),
        ('x', 'K S'), ('y', 'IY'), ('z', 'Z')]


def en_lletres(n):
    """2003 -> two thousand three, 2012 -> twenty twelve, 150 -> one hundred fifty"""
    if n < 20:
        return UNITATS[n]
    if n < 100:
        return DESENES[n // 10] + (' ' + UNITATS[n % 10] if n % 10 else '')
    if 1100 <= n < 2000 or 2010 <= n < 2100:
        return en_lletres(n // 100) + ' ' + (en_lletres(n % 100) if n % 100 else 'hundred')
    q, nom = (1000, 'thousand') if n >= 1000 else (100, 'hundred')
    return en_lletres(n // q) + ' ' + nom + (' ' + en_lletres(n % q) if n % q else '')


def casar(cru, ws):
    """Casa el guio amb la veu, paraula per paraula i en ordre (alineacio forcada): no se'n pot saltar cap. cru = 16 kHz mono. -> segons"""
    try:
        from pocketsphinx import Decoder
    except ImportError:
        subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'pocketsphinx'], check=True)
        from pocketsphinx import Decoder
    d = Decoder(lm=None, loglevel='FATAL', beam=1e-100, wbeam=1e-80, pbeam=1e-100)
    text, primera = [], []                 # paraules del diccionari i quina es la primera de cada paraula del guio
    for w in ws:
        n = re.sub(r"[^a-z0-9' -]", '', w.lower().replace(',', '')).strip("'")
        n = re.sub(r'\d+', lambda m: ' ' + en_lletres(int(m[0])) + ' ', {'dj': 'dee jay', "10's": 'tens'}.get(n, n)).replace('-', ' ')
        primera.append(len(text))
        for q in n.split():
            if d.lookup_word(q) is None:   # nom propi: pronuncia aproximada, n'hi ha prou per situar-lo
                sons, x = [], re.sub(r'(.)\1', r'\1', q.replace("'", ''))
                while x:
                    a, b = next((o for o in SONS if x.startswith(o[0])), (x[0], ''))
                    sons += b.split()
                    x = x[len(a):]
                d.add_word(q, ' '.join(sons), True)
            text.append(q)
    d.set_align_text(' '.join(text))
    d.start_utt()
    cru = np.concatenate([np.zeros(4800, np.float32), cru, np.zeros(9600, np.float32)])     # aire al principi (0,3 s) i al final
    d.process_raw((np.clip(cru, -1, 1) * 32000).astype('<i2').tobytes(), full_utt=True)
    d.end_utt()
    quan = [max(0.0, g.start_frame / 100 - .3) for g in d.seg() if g.word[0] not in '<([']
    if 0 < len(text) - len(quan) <= 2 and len(quan) > 5:      # si es menja l'ultima paraula, la situa darrere de la penultima
        quan += [quan[-1] + .3 * (i + 1) for i in range(len(text) - len(quan))]
    if len(quan) != len(text):
        raise ValueError(f"{len(quan)} de {len(text)} paraules")
    return [quan[min(i, len(quan) - 1)] for i in primera]


def alinear(so, trossos, k):
    """(segon en que comenca cada tros, segon de cada paraula per trossos) dins de l'audio. Escolta la veu amb Whisper i ho casa amb el guio; el que no
    reconeix ho reparteix segons la llargada del text."""
    dites = [net_veu(t) for t in trossos]
    ws, inici = [], []                     # paraules del guio i index de la primera de cada tros
    for t in dites:
        inici.append(len(ws))
        ws += t.split()
    pes = np.cumsum([0] + [len(w) + 1 + (7 if w[-1] in '.?!:' else 3 if w[-1] in ',;' else 0) for w in ws]).astype(float)
    dur = len(so) / SR
    ancores = {0: 0.0, len(ws): dur + .05}
    desar_wav(so, f"{WORK}/oida{k}.wav")
    cru = np.frombuffer(subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', f"{WORK}/oida{k}.wav", '-ar', '16000', '-ac', '1', '-f', 'f32le', '-'],
                                       capture_output=True, check=True).stdout, '<f4').copy()
    try:
        quan = casar(cru, ws)
        lent = max(range(len(ws)), key=lambda i: (quan + [dur])[i + 1] - quan[i])
        print(f"   paragraf {k + 1}: {len(ws)} paraules casades amb la veu", flush=True)
        if (quan + [dur])[lent + 1] - quan[lent] > 2.5:
            avis(f"al paragraf {k + 1} del narrador la paraula \"{ws[lent]}\" dura massa: escolta'l")
        return [quan[i] for i in inici], [quan[i:j] for i, j in zip(inici, inici[1:] + [len(ws)])]
    except Exception as e:
        avis(f"no s'ha pogut casar la veu amb el guio ({type(e).__name__}: {str(e)[:120]}): ho provo amb Whisper")
    try:
        from faster_whisper import WhisperModel
        import difflib
        if 'w' not in OIDA:
            OIDA['w'] = WhisperModel('base.en', device='cpu', compute_type='int8')
        segs, _ = OIDA['w'].transcribe(cru, word_timestamps=True, language='en', condition_on_previous_text=False)
        sent = [(normal(w.word), float(w.start)) for sg in segs for w in (sg.words or [])]
        m = difflib.SequenceMatcher(None, [normal(w) for w in ws], [w for w, _ in sent], autojunk=False)
        n_ok = 0
        for a, b, n in m.get_matching_blocks():
            for q in range(n):
                n_ok += 1
                if a + q:
                    ancores[a + q] = sent[b + q][1]
        print(f"   paragraf {k + 1}: {n_ok} de {len(ws)} paraules reconegudes", flush=True)
        if n_ok < 0.6 * len(ws):
            avis(f"el narrador podria haver dit malament el paragraf {k + 1}: escolta'l (\"{trossos[0][:40]}...\")")
    except Exception as e:
        avis(f"no s'ha pogut escoltar la veu per quadrar els talls ({type(e).__name__}: {str(e)[:120]}): els reparteixo segons el text")
    ks = sorted(ancores)
    quan = np.interp(pes[:-1], [pes[q] for q in ks], np.maximum.accumulate([ancores[q] for q in ks]))
    return [float(quan[i]) for i in inici], [[float(x) for x in quan[i:j]] for i, j in zip(inici, inici[1:] + [len(ws)])]


OIDA = {}


def net_veu(t):
    for a, b in (NAR.get('pronuncia') or {}).items():
        t = t.replace(a, b)
    return re.sub(r'<[^>]*>', ' ', t)


def treure_pauses(so, maxim):
    """Escurca els silencis de mes de 'maxim' segons i treu els del principi i el final; les paraules no es toquen."""
    pas = SR // 100
    e = np.sqrt((so[:len(so) // pas * pas].reshape(-1, pas * 2) ** 2).mean(1))
    sona = np.where(e > .02 * np.percentile(e, 95))[0]
    if len(sona) < 10:
        return so
    trossos, a = [], max(0, sona[0] - 6)
    for u, v in zip(sona, sona[1:]):
        if (v - u) / 100 > maxim:
            m = int(maxim * 50)
            trossos.append((a, u + m))
            a = v - m
    trossos.append((a, min(len(e), sona[-1] + 20)))
    return np.concatenate([rampa(so[x * pas:y * pas].copy(), .004, .004) for x, y in trossos])


def tros_de_presa(presa, k):
    """"presa": ["veu_xxx.wav", 0, 36.3] -> aquell tros d'una gravacio guardada a la release (per partir un paragraf sense tornar-lo a gravar)"""
    import requests
    repo = os.environ.get('GITHUB_REPOSITORY')
    nom, a, b = presa
    fitxer = f"{WORK}/presa{k}.wav"
    try:
        if os.path.exists(nom):
            x = decodificar(nom)
        else:
            q = requests.get(f"https://github.com/{repo}/releases/download/studio_generat/{nom}", timeout=90)
            q.raise_for_status()
            with open(fitxer, 'wb') as fh:
                fh.write(q.content)
            x = decodificar(fitxer)
        print(f"   paragraf {k + 1}: tros de la presa guardada ({a}-{b} s)", flush=True)
        return x[int(a * SR):int(b * SR)].copy()
    except Exception as e:
        avis(f"no s'ha pogut reaprofitar la presa {nom} ({str(e)[:80]}): el paragraf {k + 1} es torna a gravar")
        return None


def veu_guardada(text, versio, k):
    """La mateixa frase amb la mateixa veu nomes es grava un cop: la presa es guarda a la release i les execucions seguents la reaprofiten.
    Per tornar a gravar un paragraf: "veu_versio": 2 al seu primer pla."""
    import hashlib
    import requests
    veu = NAR.get('veu') or 'Charon'
    nom = 'veu_' + hashlib.sha1(json.dumps([text, veu, ESTIL, NAR.get('pronuncia'), versio], sort_keys=True).encode()).hexdigest()[:14] + '.wav'
    fitxer, repo = f"{OUTPUT}/{nom}", os.environ.get('GITHUB_REPOSITORY')
    if repo:
        try:
            q = requests.get(f"https://github.com/{repo}/releases/download/studio_generat/{nom}", timeout=90)
            if q.status_code == 200 and len(q.content) > 5000:
                with open(fitxer, 'wb') as fh:
                    fh.write(q.content)
                x = decodificar(fitxer)
                os.remove(fitxer)              # ja es a la release
                if x is not None:
                    print(f"   paragraf {k + 1}: presa guardada", flush=True)
                    return x
        except requests.RequestException:
            pass
    return dir_frase(text, veu, fitxer)


PAUSES = [0.0]
BLOCS_VEU = []                             # paragrafs: {plans, so, inicis, t0}
if NARRAT:
    if not CLAU:
        fatal("el projecte porta narrador i falta el secret GEMINI_API_KEY (Settings > Secrets and variables > Actions)")
    for i, p in enumerate(PLANS):
        if p['diu'] and not p.get('negre'):
            if i and PLANS[i - 1]['diu'] and not p.get('drop'):
                BLOCS_VEU[-1]['plans'].append(i)
            else:
                BLOCS_VEU.append({'plans': [i]})
    print(f"Narrador: {len(BLOCS_VEU)} paragrafs...", flush=True)
    for k, bl in enumerate(BLOCS_VEU):
        trossos = [PLANS[i]['diu'] for i in bl['plans']]
        bl['so'] = tros_de_presa(PLANS[bl['plans'][0]]['presa'], k) if PLANS[bl['plans'][0]].get('presa') else None
        if bl['so'] is None:
            bl['so'] = veu_guardada(' '.join(trossos), PLANS[bl['plans'][0]].get('veu_versio') or 1, k)
        if bl['so'] is None:
            fatal(f"no s'ha pogut generar la veu del narrador. Motiu: {ERROR_VEU[0]}")
        abans = len(bl['so'])
        bl['so'] = treure_pauses(bl['so'], float(NAR.get('pausa_max') or 0.6))
        PAUSES[0] += (abans - len(bl['so'])) / SR
        ppm = 60 * len(net_veu(' '.join(trossos)).split()) / max(1, len(bl['so']) / SR)
        obj = float(NAR.get('ritme') or 0)     # paraules per minut: si va mes lenta, l'accelera una mica sense canviar el to
        q = float(NAR.get('velocitat') or 0) or (min(1.12, obj / ppm) if 0 < ppm < obj else 1.0)      # "velocitat": 1.08 = un 8% mes rapid
        if abs(q - 1) > .005:
            q = min(1.25, max(.85, q))
            desar_wav(bl['so'], f"{WORK}/lent{k}.wav")
            cru = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', f"{WORK}/lent{k}.wav", '-af', f"atempo={q:.4f}", '-ar', str(SR), '-ac', '2',
                                  '-f', 'f32le', '-'], capture_output=True, check=True).stdout
            bl['so'] = np.frombuffer(cru, '<f4').reshape(-1, 2).copy() / 0.9
            print(f"   paragraf {k + 1}: {ppm:.0f} paraules/min, velocitat x{q:.2f}", flush=True)
        bl['inicis'], quan_ = alinear(bl['so'], trossos, k)
        for i, q in zip(bl['plans'], quan_):
            PLANS[i]['bloc'], PLANS[i]['quan'] = bl, q
    fer_audicio()


def polsos(i, p, pos, n_, pols, bpm_dit):
    """Quants polsos dura el pla. Amb narrador, fins que arriba la primera paraula del pla seguent (a mig pols si cal)."""
    bl = p.get('bloc')
    if not bl:
        return max(1, int(round(p['dur'] / (60.0 / bpm_dit))))
    k = bl['plans'].index(i)
    if k == 0:
        bl['t0'] = pos + (0.05 if i == 0 else 0.15)
    if k == len(bl['plans']) - 1:          # final de paragraf: aire i pols sencer
        fi = bl['t0'] + len(bl['so']) / SR - .08 + float(p.get('pausa') or 0.25)
        return max(1.0, math.ceil(n_ + (fi - pos) / pols - .05) - n_)
    x = (bl['t0'] + bl['inicis'][k + 1] - .06 - pos) / pols
    if PLANS[i + 1].get('tema'):
        return max(1.0, round(n_ + x) - n_) if n_ % 1 == 0 else max(1.5, round(n_ + x) - n_)
    return max(1.0, round(2 * x) / 2)


t_ = 0.0
for tr in TRAMS:                           # cada pla dura un nombre enter de polsos del tema que sona
    tm = TEMES[tr['tema']]
    tr['t0'], n_ = t_, 0
    for p in PLANS[tr['a']:tr['b']]:
        p['t0'] = t_ + n_ * tm['pols']
        n_ += polsos(p['n'] - 1, p, p['t0'], n_, tm['pols'], tm['bpm_dit'])
        p['t1'] = t_ + n_ * tm['pols']
    t_ += n_ * tm['pols']
    tr['t1'] = t_
    ent = PLANS[tr['a']].get('entra')
    if tm.get('base'):                     # la pujada acaba just quan entra la canco; les altres segueixen on s'havien quedat
        if tr['drop'] is not None:
            fatal(f"el pla {tr['drop'] + 1} es un drop, pero hi sona una base: el drop ha de ser una canco de l'artista")
        tr['m0'] = max(0.0, tm['dur'] - (tr['t1'] - tr['t0'])) if tm['pujada'] else tm['cursor']
        if tm['pujada'] and tr['t1'] - tr['t0'] > tm['dur'] + .05:
            fatal(f"la pujada del pla {tr['a'] + 1} dura {tr['t1'] - tr['t0']:.1f} s i la base nomes en te {tm['dur']:.1f}")
        tm['cursor'] = (tm['cursor'] + tr['t1'] - tr['t0'] + 1.5) // 1.6 * 1.6 % 150
    elif tr['drop'] is not None:           # segon del tema on comenca el tram
        tr['m0'] = tm['drop_s'] - (PLANS[tr['drop']]['t0'] - tr['t0'])
    elif ent in (None, '', 'drop'):
        tr['m0'] = tm['drop_s']
    else:                                  # al compas (4 polsos) mes proper al minut demanat
        tr['m0'] = tm['drop_s'] + 4 * tm['pols'] * round((segons(ent) - tm['drop_s']) / (4 * tm['pols']))
        while tr['m0'] < 0:
            tr['m0'] += 4 * tm['pols']
for p in PLANS:
    p['f0'], p['f1'] = int(round(p['t0'] * FPS)), int(round(p['t1'] * FPS))
    p['dur'] = (p['f1'] - p['f0']) / FPS
TOTAL = PLANS[-1]['f1'] / FPS
print(f"{len(PLANS)} plans, {TOTAL:.1f} s, {len(TRAMS)} trams de musica, drops al segon " + (', '.join('%.1f' % PLANS[i]['t0'] for i in sorted(I_DROPS)) or '-'), flush=True)


# ----------------------------------------------------------------------------------------
#  AUDIO: un tram per tema, tall net al pols i cues als negres i als canvis de tema
# ----------------------------------------------------------------------------------------
def cua(so, fi, durada, vol):
    """Ressonancia curta del tema quan es talla, perque el negre no soni a error."""
    n = int(durada * SR)
    src = so[max(0, int((fi - 0.25) * SR)):max(0, int(fi * SR))]
    if len(src) < 1000:
        return np.zeros((n, 2), np.float32)
    ir = rng.normal(size=(n, 2)) * np.exp(-np.arange(n) / SR * 5.5)[:, None]
    m = 1 << int(math.ceil(math.log2(len(src) + n)))
    t = np.fft.irfft(np.fft.rfft(src, m, axis=0) * np.fft.rfft(ir, m, axis=0), m, axis=0)[len(src):len(src) + n]
    return (rampa(t / max(1e-6, np.abs(t).max()) * vol * np.abs(src).max(), 0, durada * 0.5)).astype(np.float32)


def filtre(x, tall, passa_alts):
    """Filtre suau (12 dB/octava) fet amb FFT"""
    n = 1 << int(math.ceil(math.log2(max(2, len(x)) + 4800)))
    f = np.fft.rfftfreq(n, 1 / SR)
    g = 1 / (1 + (f / tall) ** 4) ** .5
    g = 1 - g if passa_alts else g
    return np.fft.irfft(np.fft.rfft(x, n, axis=0) * g[:, None], n, axis=0)[:len(x)].astype(np.float32)


def eco(so, fi, pols, vol=0.42):
    """Sortida de DJ: l'ultim pols del tema vell es repeteix a tempo, sense greus, i s'apaga sota el tema nou."""
    n = int(pols * SR)
    x = so[max(0, int(fi * SR) - n):max(0, int(fi * SR))]
    if len(x) < 1000:
        return np.zeros((10, 2), np.float32)
    x = filtre(rampa(x, .01, .06), 450, True)
    out = np.zeros((n * 4, 2), np.float32)
    for k in range(4):
        out[k * n:k * n + len(x)] += x * vol * .55 ** k
    return out


def onada(so, m0, durada, vol=0.5):
    """Reverberacio invertida del primer cop del tema nou: creix i empeny cap a l'entrada."""
    n = int(durada * SR)
    x = so[max(0, int(m0 * SR)):int((m0 + .3) * SR)]
    if len(x) < 1000 or n < 1000:
        return np.zeros((10, 2), np.float32)
    ir = rng.normal(size=(n, 2)) * np.exp(-np.arange(n) / n * 5)[:, None]
    m = 1 << int(math.ceil(math.log2(len(x) + n)))
    t = np.fft.irfft(np.fft.rfft(x, m, axis=0) * np.fft.rfft(ir, m, axis=0), m, axis=0)[:n][::-1].astype(np.float32)
    t = filtre(t, 220, True)
    return rampa(t / max(1e-6, np.abs(t).max()) * vol * np.abs(x).max(), durada * .6, .004)


def rms(x):
    return float(np.sqrt((x ** 2).mean())) if len(x) else 0.0


MIX = np.zeros((int(TOTAL * SR), 2), np.float32)
FLUIX = 0.2 * 10 ** (-5.5 / 20)            # les parts tranquil-les queden uns 5 dB per sota del drop, siguin del tema que siguin


VEU_RMS = rms(np.concatenate([b['so'] for b in BLOCS_VEU])) if NARRAT and BLOCS_VEU else 0.12
NIVELL_BASE = VEU_RMS * 10 ** (-(10.3 - 3) / 20) * 10 ** (float(MUS.get('base_db') or 0) / 20)      # 10 dB per sota de la veu (3 els posa la baixada)


def posar(x, at):
    i = int(at * SR)
    n = min(len(x), len(MIX) - i)
    if n > 0:
        MIX[i:i + n] += x[:n]


for k, tr in enumerate(TRAMS):
    tm, blocs, ini = TEMES[tr['tema']], [], None
    nom_t = f" ({tm.get('titol') or tr['tema']})" if MUS.get('temes') else ''
    so = tm['so'] * tm['guany']
    for i in range(tr['a'], tr['b'] + 1):      # trossos seguits sense negre
        if i == tr['b'] or PLANS[i].get('negre'):
            if ini is not None:
                blocs.append((ini, i))
            ini = None
        elif ini is None:
            ini = i
    for a, b in blocs:
        t0, t1 = PLANS[a]['t0'], PLANS[b - 1]['t1']
        m0, entra = tr['m0'] + t0 - tr['t0'], 0.02
        if a in I_DROPS or (a == tr['a'] and abs(m0 - tm['drop_s']) < 0.01):
            entra = 0.003
        if tm.get('base'):
            entra = 0.25
        if a == tr['a'] and PLANS[a].get('fade') is not None:
            entra = float(PLANS[a]['fade'])
        if m0 < 0:
            avis(f"el tema{nom_t} no te prou musica abans del drop: {-m0:.1f} s queden en silenci")
            t0, m0 = t0 - m0, 0.0
        if m0 + t1 - t0 > tm['dur'] + 0.05:
            avis(f"el tema{nom_t} s'acaba abans que el seu tram")
        tros = so[int(m0 * SR):int((m0 + t1 - t0) * SR)].copy()
        if tm.get('base'):
            posar(rampa(tros * (NIVELL_BASE / max(1e-4, rms(tros))), entra, 0.6 if b == len(PLANS) else 0.02), t0)
            continue
        fi_f = max(0, min(len(tros), int((tm['drop_s'] - m0) * SR))) if m0 < tm['drop_s'] - .01 else (0 if tr['drop'] is not None or abs(tr['m0'] - tm['drop_s']) < .01 else len(tros))
        if fi_f > SR // 2:                     # tot el que sona abans del drop es puja fins al mateix nivell
            tros[:fi_f] *= min(2.2, max(1.0, FLUIX / max(1e-4, rms(tros[:fi_f]))))
        posar(rampa(tros, entra, 0.6 if b == len(PLANS) else 0.01), t0)
        if a > 0 and (a == tr['a'] or a in I_DROPS):
            d_ = min(t0, 2 * tm['pols'])
            posar(onada(so, m0, d_), t0 - d_)
        if b < len(PLANS):
            if PLANS[b].get('negre'):
                d, abans = PLANS[b]['t1'] - PLANS[b]['t0'], b + 1 in I_DROPS
                posar(cua(so, m0 + t1 - t0, d if abans else max(d, 1.0), 0.35 if abans else 0.5), t1)
            else:                              # canvi de tema: la ressonancia del vell lliga amb l'entrada del nou
                posar(eco(so, m0 + t1 - t0, tm['pols']), t1)
nivell = np.sqrt((MIX[:len(MIX) // 4800 * 4800].reshape(-1, 9600) ** 2).mean(axis=1))      # un valor cada 0,1 s
buits, ini = [], None
for i, x in enumerate(np.append(nivell < 0.02 * np.percentile(nivell, 90), False)):
    ini = i if x and ini is None else ini
    if not x and ini is not None:
        if i - ini >= 7:
            buits.append((ini / 10, i / 10))
        ini = None
for a, b in buits:
    if NARRAT and any(bl['t0'] < b and bl['t0'] + len(bl['so']) / SR > a for bl in BLOCS_VEU):
        continue                           # hi parla el narrador i l'omple el llit musical
    avis(f"gairebe no se sent res entre el segon {a:.1f} i el {b:.1f}")


desar_wav(MIX, f"{WORK}/mix.wav")


def baixada(mus):
    """dB que baixa la musica sota la veu a cada moment: uns 10 quan va forta i nomes 3-6 a les parts tranquil-les, perque sempre s'hi noti"""
    pas = SR // 20
    k = len(mus) // pas
    e = np.convolve((mus[:k * pas].reshape(k, -1) ** 2).mean(1), np.ones(30) / 30, 'same')
    db = np.clip(10 + .65 * (10 * np.log10(e + 1e-12) + 14), 3, 10)
    return np.interp(np.arange(len(mus)) / pas, np.arange(k) + .5, db)[:, None].astype(np.float32)


def baixar_per_la_veu(so):
    """La musica baixa segons la veu que sona de debo: s'avanca una mica, aguanta entre paraules i puja a les pauses."""
    pas = SR // 100
    n = len(so) // pas
    e = np.sqrt((so[:n * pas].reshape(n, -1) ** 2).mean(axis=1))
    parla = e > 0.12 * max(1e-6, np.percentile(e[e > 0], 95) if (e > 0).any() else 1)
    mante = np.convolve(parla, np.ones(61), 'full')[25:25 + n] > 0        # 0,25 s abans i 0,35 s despres
    g, x = np.zeros(n), 0.0
    for q in range(n):
        x = min(1.0, x + 1 / 18) if mante[q] else max(0.0, x - 1 / 45)
        g[q] = x
    for d in sorted(I_DROPS):                  # als drops torna de cop
        a = int(PLANS[d]['t0'] * 100)
        b = a
        while b < n and not mante[b]:
            b += 1
        if a > 10 and b > a:
            g[a:b] = 0
    g = np.interp(np.arange(len(MIX)) / pas, np.arange(n), 3 * g ** 2 - 2 * g ** 3)
    return g[:, None].astype(np.float32)       # 0 = sense veu, 1 = parla


def llit_musical(mus, parla, baixa):
    """Que la veu no quedi mai sola: una ressonancia llarga i suau de la mateixa musica (o sigui, sempre en to) omple els forats
    que deixa el tema mentre el narrador parla. On la musica ja sona prou, no hi afegeix res."""
    n = int(4.5 * SR)
    ir = rng.normal(size=(n, 2)) * np.exp(-np.arange(n) / SR * 1.3)[:, None]
    m = 1 << int(math.ceil(math.log2(len(mus) + n)))
    t = np.stack([np.fft.irfft(np.fft.rfft(mus[:, c], m) * np.fft.rfft(ir[:, c], m), m)[:len(mus)] for c in (0, 1)], 1).astype(np.float32)
    t = filtre(filtre(t, 160, True), 2600, False)
    pas = SR // 20                             # nivells cada 0,05 s
    k = len(mus) // pas

    def nivells(x, finestra):
        e = (x[:k * pas].reshape(k, -1) ** 2).mean(1)
        return np.sqrt(np.convolve(e, np.ones(finestra) / finestra, 'same'))
    objectiu = 10 ** (-32 / 20)
    falta = np.clip(1 - nivells(mus * 10 ** (-baixa / 20), 9) / objectiu, 0, 1)
    falta = np.convolve(falta, np.hanning(15) / np.hanning(15).sum(), 'same')
    vol = np.minimum(objectiu / np.maximum(nivells(t, 21), 1e-6), 50 * objectiu / max(1e-6, float(np.abs(t).max()))) * falta
    vol = np.interp(np.arange(len(mus)) / pas, np.arange(k) + .5, vol)[:, None].astype(np.float32)
    return t * vol * parla


if NARRAT:
    VEU = np.zeros_like(MIX)
    for bl in BLOCS_VEU:
        a = int(bl['t0'] * SR)
        x = bl['so'][:len(VEU) - a]
        VEU[a:a + len(x)] += x
    parla_ = baixar_per_la_veu(VEU)
    baixa_ = baixada(MIX)
    MIX = MIX * 10 ** (-baixa_ * parla_ / 20) + llit_musical(MIX, parla_, baixa_) + VEU
    desar_wav(MIX, f"{WORK}/mix.wav")


# ----------------------------------------------------------------------------------------
#  CLIPS I FOTOS
# ----------------------------------------------------------------------------------------
try:
    CARES = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_alt2.xml')
    CARES = None if CARES.empty() else CARES
except Exception:
    CARES = None


def sonda(fitxer):
    d = json.loads(run(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', fitxer]))
    v = next(s for s in d['streams'] if s['codec_type'] == 'video')
    w, h = int(v['width']), int(v['height'])
    if any(abs(int(float(sd.get('rotation', 0) or 0))) in (90, 270) for sd in v.get('side_data_list', [])):
        w, h = h, w
    return w, h, float(d['format'].get('duration', 0) or 0)


def mostres(fitxer, ss, durada, n, w, h):
    """n fotogrames repartits, reduits a 640 px d'ample"""
    hh = max(2, int(640 * h / w) // 2 * 2)
    r = subprocess.run(['ffmpeg', '-loglevel', 'error', '-ss', f"{ss:.3f}", '-t', f"{durada:.3f}", '-i', fitxer, '-vf',
                        f"fps={n / max(durada, 0.1):.4f},scale=640:{hh}", '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'],
                       capture_output=True).stdout
    return np.frombuffer(r[:len(r) // (640 * hh * 3) * (640 * hh * 3)], np.uint8).reshape(-1, hh, 640, 3)


def talls(fitxer):
    try:
        from scenedetect import detect, ContentDetector
        ll = detect(fitxer, ContentDetector(threshold=24.0, min_scene_len=6))
        return [e[0].seconds if hasattr(e[0], 'seconds') else e[0].get_seconds() for e in ll[1:]]
    except Exception as e:
        print("   (sense deteccio de talls:", str(e)[:120], ")")
        return []


def buscar_cara(fr):
    """-> (x, y) entre 0 i 1 de la cara mes estable, o None. Nomes si surt a mes d'un fotograma."""
    if CARES is None or len(fr) < 2:
        return None
    h, w = fr.shape[1:3]
    cares = []
    for i, f in enumerate(fr):
        for (x, y, a, b) in CARES.detectMultiScale(cv2.equalizeHist(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)), 1.08, 6,
                                                  minSize=(int(h * .11),) * 2):
            cares.append((i, (x + a / 2) / w, (y + b / 2) / h, a / w))
    millor = None
    for c in cares:
        grup = [d for d in cares if abs(d[1] - c[1]) < 0.12 and abs(d[2] - c[2]) < 0.15]
        pes = len({d[0] for d in grup}) * (1 + 3 * c[3])
        if len({d[0] for d in grup}) >= max(2, len(fr) // 2) and (millor is None or pes > millor[0]):
            millor = (pes, float(np.median([d[1] for d in grup])), float(np.median([d[2] for d in grup])))
    return millor[1:] if millor else None


def preparar_clip(p, k):
    c = p['clip']
    v = min(4.0, max(0.25, float(c.get('v') or 1.0)))
    llarg = p['dur'] * v
    a = max(0.0, c['t'] - 1.0)
    r = baixar_tram(c['url'], a, c['t'] + llarg + 1.5, f"{WORK}/clip{k}")
    if not r:
        avis(f"pla {p['n']}: no s'ha pogut baixar el clip ({c['url']} al {mmss(c['t'])}). {ERROR_YT[0][-160:]}")
        return
    fitxer, desp = r
    w, h, dur = sonda(fitxer)
    ss = c['t'] - desp
    if ss > dur - 0.3:
        avis(f"pla {p['n']}: el video no arriba al {mmss(c['t'])}")
        return
    if os.path.exists(c['url']):           # fitxer local sencer: en treballem nomes el tros
        a0 = max(0.0, ss - 1.0)
        run(['ffmpeg', '-y', '-loglevel', 'error', '-ss', f"{a0:.3f}", '-t', f"{llarg + 2.5:.3f}", '-i', fitxer, '-an',
             '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '10', f"{WORK}/clip{k}.mp4"])
        fitxer, ss = f"{WORK}/clip{k}.mp4", ss - a0
        w, h, dur = sonda(fitxer)
    if c.get('tall', True):                # que el pla no porti a dins un canvi de camera del video original
        tt = talls(fitxer)
        if any(ss + 0.05 < x < ss + llarg - 0.05 for x in tt):
            vores = [0.0] + tt + [dur]
            # l'escena triada es la que hi ha una mica despres del minut marcat; no se'n surt mai cap a la del costat
            x0, x1 = next(((q, z) for q, z in zip(vores, vores[1:]) if q <= ss + 0.25 < z), (0.0, dur))
            if x1 - x0 >= llarg + 0.08:
                nou = min(max(ss, x0 + 0.04), x1 - llarg - 0.04)
                print(f"   pla {p['n']}: moc l'inici {nou - ss:+.2f} s per no agafar un canvi de camera")
                ss = nou
            elif (x1 - x0 - 0.08) / p['dur'] >= 0.36:
                v = (x1 - x0 - 0.08) / p['dur']
                ss, llarg = x0 + 0.04, p['dur'] * v
                print(f"   pla {p['n']}: l'escena es curta ({x1 - x0:.1f} s); l'alenteixo a x{v:.2f} perque ompli el pla")
            elif c.get('alt'):             # "alt": [clips de recanvi] per si l'escena triada es massa curta
                print(f"   pla {p['n']}: l'escena nomes dura {x1 - x0:.1f} s; provo el clip de recanvi", flush=True)
                p['clip'] = {**llegir_clip(c['alt'][0], c['url']), 'alt': c['alt'][1:]}
                return preparar_clip(p, k)
            else:
                avis(f"pla {p['n']}: l'escena triada nomes dura {x1 - x0:.1f} s i es veura un canvi de camera")
    if ss + llarg > dur + 0.1:
        avis(f"pla {p['n']}: el clip s'acaba abans que el pla; l'ultima imatge queda congelada")
    fr = mostres(fitxer, ss, llarg, 6, w, h)
    y0, y1, x0, x1 = 0, h, 0, w
    if len(fr) > 1:                        # treu les bandes negres
        m = fr.max(axis=3).max(axis=0)
        fy, fx = np.where(np.percentile(m, 90, axis=1) > 26)[0], np.where(np.percentile(m, 90, axis=0) > 26)[0]
        if len(fy) and len(fx) and (fy[-1] - fy[0]) > 0.4 * m.shape[0] and (fx[-1] - fx[0]) > 0.3 * m.shape[1]:
            e = w / 640
            if fy[0] > 3 or fy[-1] < m.shape[0] - 4:
                y0, y1 = int((fy[0] + 1) * e), int(fy[-1] * e)
            if fx[0] > 3 or fx[-1] < m.shape[1] - 4:
                x0, x1 = int((fx[0] + 1) * e), int(fx[-1] * e)
    if c.get('retalla_baix'):              # treu subtitols cremats a la part de sota
        y1 = int(y0 + (y1 - y0) * (1 - min(.4, float(c['retalla_baix']))))
    cw, ch = (x1 - x0) // 2 * 2, (y1 - y0) // 2 * 2
    e = 640 / w
    retall = fr[:, int(y0 * e):max(int(y0 * e) + 2, int(y1 * e)), int(x0 * e):max(int(x0 * e) + 2, int(x1 * e))]
    p['cara'] = buscar_cara(np.ascontiguousarray(retall))
    p['video'] = dict(fitxer=fitxer, ss=ss, v=v, x=x0 // 2 * 2, y=y0 // 2 * 2, w=cw, h=ch, estira=float(c.get('estira') or 1.0))
    p['mida'] = (cw, ch * p['video']['estira'])
    p['cx'] = c.get('cx') if c.get('cx') is not None else (p['cara'][0] if p['cara'] else 0.5)
    p['cx2'] = c.get('cx2') if c.get('cx2') is not None else p['cx']
    p['cy'] = c.get('cy') if c.get('cy') is not None else (p['cara'][1] if p['cara'] else 0.5)


def fer_targeta(p, a):
    """Captura de pantalla dins d'una targeta amb les puntes rodones, ombra i, si cal, un subratllat blau."""
    k = min(900 / a.shape[1], 760 / a.shape[0])
    w, h = int(a.shape[1] * k), int(a.shape[0] * k)
    if k > 1.6:
        avis(f"pla {p['n']}: la captura es petita ({a.shape[1]}x{a.shape[0]}) i es veura borrosa")
    im = Image.fromarray(cv2.cvtColor(cv2.resize(a, (w, h), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC), cv2.COLOR_BGR2RGB)).convert('RGBA')
    ms = Image.new('L', (w * 2, h * 2), 0)
    ImageDraw.Draw(ms).rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), 44, fill=255)
    im.putalpha(ms.resize((w, h), Image.LANCZOS))
    x, y = (W - w) // 2, 760 - h // 2
    L = Image.new('RGBA', (W, H))
    om = Image.new('L', (W, H), 0)
    ImageDraw.Draw(om).rounded_rectangle((x, y + 14, x + w, y + h + 14), 22, fill=210)
    L.putalpha(om.filter(ImageFilter.GaussianBlur(28)))
    L.alpha_composite(im, (x, y))
    p['targeta'] = np.array(L)
    if p.get('marca'):
        a0, b0, a1, b1 = (float(v) for v in p['marca'])
        p['ratlla'] = [int(x + a0 * w), int(y + b1 * h) + 6, int(x + a1 * w)]


def preparar_foto(p, k):
    f = p['foto']
    if str(f).startswith('http'):
        try:
            import requests
            r = requests.get(f, timeout=60, headers={'User-Agent': 'Mozilla/5.0'})
            r.raise_for_status()
            with open(f"{WORK}/foto{k}", 'wb') as fh:
                fh.write(r.content)
            f = f"{WORK}/foto{k}"
        except Exception as e:
            avis(f"pla {p['n']}: no s'ha pogut baixar la foto ({str(e)[:100]})")
            return
    try:
        im = ImageOps.exif_transpose(Image.open(f)).convert('RGB')
    except Exception:
        avis(f"pla {p['n']}: no puc obrir la foto {p['foto']}")
        return
    im.thumbnail((3000, 3000), Image.LANCZOS)
    a = cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2BGR)
    s = cv2.resize(a, (640, max(2, int(640 * a.shape[0] / a.shape[1]))), interpolation=cv2.INTER_AREA)
    p['cara'] = buscar_cara(np.stack([s, s]))
    p['imatge'], p['mida'] = a, (a.shape[1], a.shape[0])
    p['cx'] = p['cx2'] = p['cara'][0] if p['cara'] else 0.5
    p['cy'] = p['cara'][1] if p['cara'] else 0.5
    if p.get('captura'):
        p['cara'] = None
        fer_targeta(p, a)


print("Preparant clips...", flush=True)
for k, p in enumerate(PLANS):
    if p.get('negre'):
        continue
    print(f" - pla {p['n']}", flush=True)
    (preparar_foto if p.get('foto') else preparar_clip)(p, k)
    if 'mida' not in p:
        continue
    vertical = p['mida'][0] / p['mida'][1] < 0.7
    p['ple'] = (p.get('enquadrament') == 'ple') if p.get('enquadrament') else (vertical or k in I_DROPS)
    if 'targeta' in p:
        continue
    amp = max(W / p['mida'][0], (H if p['ple'] else AMPLE_H) / p['mida'][1])
    if amp > 2.2 and p['epoca'] != 'arxiu':
        avis(f"pla {p['n']}: l'original es petit ({p['mida'][0]:.0f}x{p['mida'][1]:.0f}) i es veura tou; busca'l en mes qualitat o posa-hi epoca arxiu")
bons = [p for p in PLANS if 'mida' in p]
if not bons:
    fatal("no s'ha pogut baixar cap clip. Segurament cal renovar cookies.txt al Drive. " + ERROR_YT[0])
for k, p in enumerate(PLANS):              # un clip que falla no deixa mai la pantalla en negre
    if not p.get('negre') and 'mida' not in p:
        q = min(bons, key=lambda q: (abs(q['n'] - p['n']), q['n']))
        for c in ('video', 'imatge', 'mida', 'cara', 'cx', 'cx2', 'cy', 'ple', 'targeta', 'ratlla'):
            if c in q:
                p[c] = q[c]
        avis(f"pla {p['n']}: hi poso la imatge del pla {q['n']}")


# ----------------------------------------------------------------------------------------
#  TEXT
# ----------------------------------------------------------------------------------------
_f = {}


FITXERS = {'Marca': 'BarlowCondensed-ExtraBoldItalic', 'Titol': 'BarlowCondensed-Bold', 'Etiqueta': 'BarlowCondensed-SemiBold', 'Sub': 'Montserrat-SemiBold'}
FOSC = (7, 11, 18)


def lletra(nom, mida):
    if (nom, mida) not in _f:
        cami = f"{FONTS}/{FITXERS[nom]}.ttf"
        if not os.path.exists(cami):
            fatal(f"falta la lletra {FITXERS[nom]}.ttf: puja tambe l'odov_studio.yml nou a .github/workflows/")
        _f[(nom, mida)] = ImageFont.truetype(cami, mida)
    return _f[(nom, mida)]


def paraules(linia):
    ws, cur = [], []
    for i, part in enumerate(linia.split('**')):
        for tros in re.findall(r'\s+|\S+', part):
            if tros.isspace():
                if cur:
                    ws.append(cur)
                    cur = []
            else:
                cur.append((tros, i % 2 == 1))
    return ws + [cur] if cur else ws


def ample(f, l):
    return sum(f.getlength(t.replace('~', ' ')) for w in l for t, _ in w) + f.getlength(' ') * (len(l) - 1)


def partir(ws, n):
    if n == 1:
        yield [ws]
        return
    for i in range(1, len(ws) - n + 2):
        for resta in partir(ws[i:], n - 1):
            yield [ws[:i]] + resta


def frase(l):
    return l[-1][-1][0][-1:] in '.!?:'


def maquetar(text, maxim, w_max, linies_max, nom='Sub'):
    """La mida mes gran que hi cap, linies equilibrades i, si es pot, sense partir frases."""
    fixes = [paraules(l) for l in text.split('\n') if l.replace('*', '').strip()]
    ws = [w for l in fixes for w in l]
    n_frases = sum(frase([w]) for w in ws[:-1]) + 1
    millor = None
    for mida in range(maxim, 39, -2):
        f = lletra(nom, mida)
        if len(fixes) > 1:
            if all(ample(f, l) <= w_max for l in fixes):
                return mida, fixes
            continue
        opc = []
        for n in range(1, min(linies_max, len(ws)) + 1):
            for ls in partir(ws, n):
                am = [ample(f, l) for l in ls]
                if max(am) <= w_max:
                    opc.append(((max(am) - min(am)) / w_max + 0.3 * n - 0.45 * sum(frase(l) for l in ls[:-1]), ls))
        if opc:
            ls = min(opc, key=lambda o: o[0])[1]
            millor = millor or (mida, ls)
            if sum(frase(l) for l in ls[:-1]) >= min(1, n_frases - 1):
                return mida, ls
        if millor and mida <= millor[0] - 22:
            break
    return millor or (40, fixes if len(fixes) > 1 else [ws])


def ombra(im, forta=1.0):
    """Ombra difusa darrere del que hi ha dibuixat: es llegeix sobre fons clars sense cap contorn"""
    al = im.getchannel('A')
    k1 = al.filter(ImageFilter.GaussianBlur(20)).point(lambda v: min(int(165 * forta), int(v * 1.1 * forta)))
    k2 = ImageChops.offset(al.filter(ImageFilter.GaussianBlur(4)), 0, 3).point(lambda v: int(v * .8 * forta))
    om = Image.new('RGBA', (W, H))
    om.putalpha(ImageChops.lighter(k1, k2))
    return np.array(Image.alpha_composite(om, im))


def capa(items, gruix=0):
    """[(text, font, x, y, color, ancora)] -> RGBA amb ombra suau (sense caixa ni contorn)"""
    im = Image.new('RGBA', (W, H))
    d = ImageDraw.Draw(im)
    for t, f, x, y, c, a in items:
        d.text((x, y), t, font=f, fill=c + (255,), anchor=a, stroke_width=gruix, stroke_fill=c + (255,))
    return ombra(im)


def caixa(d, x, y, w, h, color):
    """Caixa inclinada: la marca visual de tota la serie"""
    q = h * .2
    d.polygon([(x + q, y - h / 2), (x + w + q, y - h / 2), (x + w - q, y + h / 2), (x - q, y + h / 2)], fill=color + (255,))


def fer_text(p, cy):
    """-> [(tipus, segon d'entrada, capa)]"""
    if not p['text']:
        return []
    mode = p['mode']
    w_max = 900 if cy < 900 or mode in ('impacte', 'dada') else 830
    gros = mode in ('impacte', 'dada')
    nom = 'Titol' if gros else 'Sub'                   # titols: Barlow Condensed en majuscules; la resta: Montserrat
    text = p['text'].upper() if gros else p['text']
    if mode == 'dada' and '\n' in text:                # xifra enorme + linia petita
        gran, petit = text.split('\n', 1)
        blocs_ = [maquetar(gran, 430, w_max, 1, nom), maquetar(petit, 100, w_max, 2, nom)]
    elif mode in ('impacte', 'dada'):
        curt = len(p['text'].replace('*', '')) <= 8
        blocs_ = [maquetar(text, int(1.35 * (p.get('lletra') or (300 if curt else 190))), w_max, 3, nom)]
    else:
        blocs_ = [maquetar(text, 74 if mode == 'cita' else 88, w_max, 3)]
    salt = .92 if gros else 1.16
    alt = sum(m * salt * len(ls) for m, ls in blocs_) + (56 if p.get('autor') else 0)
    y = min(cy, 1425 - alt / 2) - alt / 2
    items, k, t_ant = [], 0, 0.0
    for m, ls in blocs_:
        f = lletra(nom, m)
        for l in ls:
            x = W / 2 - ample(f, l) / 2
            for w in l:
                it = []
                for t, blau in w:
                    it.append((t, f, x, y + m * salt / 2, BLAU if blau else BLANC, 'lm'))
                    x += f.getlength(t)
                x += f.getlength(' ')
                items.append((0.06 + 0.06 * k, it))
                k += 1
            y += m * salt
    if p.get('autor'):
        items.append((0.06 + 0.06 * k, [(str(p['autor']).upper(), lletra('Etiqueta', 40), W / 2, y + 32, (225, 232, 238), 'mm')]))
    if mode in ('impacte', 'dada'):
        return [('cop', 0.0, capa([a for _, it in items for a in it]))]
    if p['n'] == 1:                                    # el primer fotograma ja s'ha de poder llegir
        return [('fix', 0.0, capa([a for _, it in items for a in it]))]
    return [('mot', t, capa(it)) for t, it in items]


FLUIXES = set('a an the to in on of and or his her its he she for with from by at is as that this just into dj'.split())


def fer_subtitols(p):
    """El que diu el narrador en trossos curts de 1 o 2 linies; cada paraula surt quan es pronuncia. -> [('sub', entra, capa, surt)]"""
    ws, blau, k = [], False, 0             # [paraula escrita amb els **, segon en que es diu]
    for t in re.findall(r'(?:[^\s\[]|\[[^\]]*\])+', p['sub']):
        es_blau = blau or t.startswith('**')
        blau ^= t.count('**') % 2 == 1
        vist = re.sub(r'\[([^|\]]*)\|[^\]]*\]', r'\1', t).replace('**', '')
        dit = re.sub(r'\[[^|\]]*\|([^\]]*)\]', r'\1', t).replace('**', '').replace('~', ' ')
        quan = p['bloc']['t0'] + p['quan'][min(k, len(p['quan']) - 1)] - p['t0'] - .05
        k += len(net_veu(dit).split())
        ws.append((f"**{vist}**" if es_blau else vist, max(0.0, quan)))
    llarg = [len(w.replace('*', '')) + 1 for w, _ in ws]
    millor = None
    for n in range(1, min(len(ws), 5) + 1):
        for tr in partir(list(range(len(ws))), n):
            mides = [sum(llarg[q] for q in t) for t in tr]
            if max(mides) > 34 and n < min(len(ws), 5):
                continue
            cost = 1.2 * n + (max(mides) - min(mides)) / 34
            for t in tr[:-1]:
                fi = ws[t[-1]][0].replace('*', '')
                cost += -.8 if fi[-1] in '.,;:!?' else .9 if fi.lower() in FLUIXES else 0
                cost += .7 if '**' in ws[t[-1]][0] and '**' in ws[t[-1] + 1][0] else 0      # no parteix un nom
            if millor is None or cost < millor[0]:
                millor = (cost, tr)
        if millor and n > 1:
            break
    out = []
    for q, t in enumerate(millor[1]):
        surt = ws[millor[1][q + 1][0]][1] if q + 1 < len(millor[1]) else 99.0
        m, ls = maquetar(' '.join(ws[i][0] for i in t), 78, 890, 2)
        f, y, i = lletra('Sub', m), 1265 - m * .6 * len(ls), t[0]
        for l in ls:
            x = W / 2 - ample(f, l) / 2
            for w in l:
                it = []
                for tx, bl_ in w:
                    tx = tx.replace('~', ' ')
                    it.append((tx, f, x, y + m * .6, BLAU if bl_ else BLANC, 'lm'))
                    x += f.getlength(tx)
                x += f.getlength(' ')
                out.append(('sub', ws[i][1], capa(it, 1), surt))
                i += 1
            y += m * 1.2
    return out


ultimes = []
for p in PLANS:                                        # lloc del text: lluny de la cara i sense repetir-se sempre
    if not p['text']:
        p['capes'] = []
        continue
    nom = p.get('pos') or ('baix' if 'targeta' in p else None)
    if nom not in POS:
        ordre = ['centre', 'baix', 'dalt'] if p['mode'] in ('impacte', 'dada') else ['baix', 'dalt', 'centre']
        if len(ultimes) >= 2 and ultimes[-1] == ultimes[-2] == ordre[0]:
            ordre = ordre[1:] + ordre[:1]
        if p.get('cara'):
            hh, yy0 = (H, 0) if p['ple'] else (AMPLE_H, AMPLE_Y)
            visible = min(1.0, (hh / W) * p['mida'][0] / p['mida'][1])
            y_cara = yy0 + hh * min(1, max(0, 0.5 + (p['cara'][1] - min(max(p['cy'], visible / 2), 1 - visible / 2)) / visible)) \
                if visible < 1 else yy0 + hh * p['cara'][1]
            lliures = [o for o in ordre if abs(POS[o] - y_cara) > 260]
            ordre = lliures or ordre
        nom = ordre[0]
    ultimes.append(nom)
    p['capes'] = fer_text(p, POS[nom])
    par = len(re.findall(r"\S*\w\S*", p['text'].replace('*', '')))
    if p['diu']:
        par = 0                            # la durada la marca la veu
    if par > 9:
        avis(f"pla {p['n']}: {par} paraules (millor 9 com a maxim)")
    if p['dur'] + 0.05 < par / 3 + 0.5 and par > 3:
        avis(f"pla {p['n']}: {p['dur']:.1f} s es just per llegir {par} paraules (caldrien {par / 3 + 0.5:.1f} s)")


# ----------------------------------------------------------------------------------------
#  IMATGE
# ----------------------------------------------------------------------------------------
def tres(a):
    return cv2.merge([a] * 3)


_y = np.arange(H, dtype=np.float32)
_d = np.clip(np.minimum(_y - AMPLE_Y, AMPLE_Y + AMPLE_H - _y) / 60, 0, 1)
MASCARA = tres(np.repeat(((_d * _d * (3 - 2 * _d)) * 255).astype(np.uint8)[:, None], W, 1))
_gx, _gy = np.meshgrid(np.linspace(-1, 1, W), np.linspace(-1, 1, H))
VINYETA = tres((255 * np.clip(1.12 - .38 * (_gx ** 2 * .7 + _gy ** 2 * .6), 0, 1)).astype(np.uint8))
GRA = {k: [cv2.resize(np.clip(rng.normal(128, g, (H // 2, W // 2)), 0, 255).astype(np.uint8), (W, H)) for _ in range(6)]
       for k, g in (('present', 0), ('passat', 2), ('arxiu', 5))}
SAT = {'present': 1.0, 'passat': 0.8, 'arxiu': 0.6}
_v = np.arange(256) / 255
LUT = {k: np.clip((((_v ** g) - .5) * c + .5) * 255, 0, 255).astype(np.uint8)
       for k, g, c in (('present', .95, 1.12), ('passat', .97, 1.10), ('arxiu', 1.0, 1.08))}


def cobrir(a, w, h, cx, cy, z):
    ih, iw = a.shape[:2]
    k = max(w / iw, h / ih) * z
    vw, vh = w / k, h / k
    x, y = np.clip(cx * iw - vw / 2, 0, iw - vw), np.clip(cy * ih - vh / 2, 0, ih - vh)
    return cv2.warpAffine(a, np.float32([[k, 0, -x * k], [0, k, -y * k]]), (w, h), flags=cv2.INTER_CUBIC,
                          borderMode=cv2.BORDER_REPLICATE)


def quadre_captura(p, a, f, nf):
    b = cv2.resize(cobrir(a, 108, 192, .5, .5, 1.2), (54, 96), interpolation=cv2.INTER_AREA)
    im = cv2.convertScaleAbs(cv2.resize(cv2.GaussianBlur(b, (0, 0), 6), (W, H), interpolation=cv2.INTER_CUBIC), alpha=.22)
    im = cv2.multiply(im, VINYETA, scale=1 / 255)
    L = p['targeta']
    if p.get('ratlla'):                    # el subratllat es dibuixa d'esquerra a dreta
        u = min(1.0, max(0.0, (f / FPS - .5) / .35))
        if u > 0:
            x0, y, x1 = p['ratlla']
            L = L.copy()
            L[y:y + 9, x0:int(x0 + (x1 - x0) * (1 - (1 - u) ** 2)) + 1] = BLAU + (255,)
    return posar_capa(im, L, min(1.0, .35 + f / 6), .97 + .05 * f / nf)


def quadre(p, a, f, nf):
    if 'targeta' in p:
        return quadre_captura(p, a, f, nf)
    u = f / nf
    z = 1.02 + (0.12 if p.get('drop') else 0.06) * u
    if p['epoca'] == 'present':
        z += 0.09 * max(0, 1 - f / 6) ** 2             # petit cop de zoom a cada tall
    cx, cy, ep = p['cx'] + (p['cx2'] - p['cx']) * u, p['cy'], p['epoca']
    if p['ple']:
        im = cobrir(a, W, H, cx, cy, z)
    else:
        im = np.zeros((H, W, 3), np.uint8)
        im[AMPLE_Y:AMPLE_Y + AMPLE_H] = cobrir(a, W, AMPLE_H, cx, cy, z)
        b = cv2.resize(cobrir(a, 108, 192, cx, .5, 1.1), (54, 96), interpolation=cv2.INTER_AREA)
        b = cv2.convertScaleAbs(cv2.resize(cv2.GaussianBlur(b, (0, 0), 5), (W, H), interpolation=cv2.INTER_CUBIC), alpha=.45)
        im = cv2.add(cv2.multiply(im, MASCARA, scale=1 / 255), cv2.multiply(b, 255 - MASCARA, scale=1 / 255))
    q = .3 if ep == 'arxiu' else .35               # una mica de nitidesa a tots els plans
    b = cv2.GaussianBlur(cv2.resize(im, (W // 2, H // 2)), (0, 0), 1.6)
    im = cv2.addWeighted(im, 1 + q, cv2.resize(b, (W, H)), -q, 0)
    if SAT[ep] < 1:
        g = cv2.cvtColor(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
        im = cv2.addWeighted(im, SAT[ep], g, 1 - SAT[ep], 0)
    if ep == 'arxiu':
        im = cv2.multiply(im, np.array([.9, 1.0, 1.06, 0]))
    return cv2.multiply(cv2.LUT(im, LUT[ep]), VINYETA, scale=1 / 255)


def amb_gra(a, i, ep):
    if ep == 'present':
        return a
    g = tres(np.roll(GRA[ep][(i // (2 if ep == 'arxiu' else 1)) % 6], (i * 137) % 500, 1))
    return cv2.subtract(cv2.add(a, cv2.subtract(g, 128)), cv2.subtract(128, g))


def posar_capa(im, L, op=1.0, z=1.0, dy=0.0):
    if z != 1 or dy:
        ys = np.where(L[..., 3].max(1) > 8)[0]
        cy = (ys[0] + ys[-1]) / 2
        L = cv2.warpAffine(L, np.float32([[z, 0, W / 2 * (1 - z)], [0, z, cy * (1 - z) + dy]]), (W, H))
    ys = np.where(L[..., 3].max(1) > 0)[0]
    if not len(ys) or op <= 0:
        return im
    q = slice(ys[0], ys[-1] + 1)
    al = tres(cv2.convertScaleAbs(L[q, :, 3], alpha=op))
    im[q] = cv2.add(cv2.multiply(im[q], 255 - al, scale=1 / 255),
                    cv2.multiply(np.ascontiguousarray(L[q][..., 2::-1]), al, scale=1 / 255))
    return im


def posar_vel(im, y0, y1, estat):
    """Si el fons de darrere del text es clar, l'enfosqueix nomes alla i amb les vores molt suaus. Amb fons fosc no fa res."""
    a, b = max(0, y0 - 240), min(H, y1 + 240)
    clar = float(cv2.resize(im[y0:y1, 110:W - 110], (32, 8), interpolation=cv2.INTER_AREA).mean())
    vol = min(.5, max(0.0, (clar - 70) / 170))
    estat[0] = vol if estat[0] is None else estat[0] + .15 * (vol - estat[0])       # sense batzegades entre fotogrames
    if estat[0] > .02:
        q = np.clip(np.minimum(np.arange(a, b) - (y0 - 240), (y1 + 240) - np.arange(a, b)) / 270, 0, 1)
        m = (255 * (1 - estat[0] * q * q * (3 - 2 * q))).astype(np.uint8)
        im[a:b] = cv2.multiply(im[a:b], tres(np.repeat(m[:, None], W, 1)), scale=1 / 255)
    return im


def fotogrames(p, nf):
    """Fotogrames del clip a 30 fps. Si se'n queda curt, repeteix l'ultim."""
    if 'imatge' in p:
        for _ in range(nf):
            yield p['imatge']
        return
    v = p['video']
    w, h = v['w'], int(v['h'] * v['estira']) // 2 * 2
    ritme = f"framerate=fps={FPS}" if v['v'] < 0.98 else f"fps={FPS}"
    neteja = ''
    if v['h'] < 600:                       # gravacions antigues: treu el soroll de compressio i amplia amb mes detall
        w, h, neteja = w * 2, h * 2, ',unsharp=5:5:0.6:5:5:0'
    pr = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-ss', f"{v['ss']:.3f}", '-i', v['fitxer'], '-an', '-vf',
                           f"setpts=(PTS-STARTPTS)/{v['v']:.4f},{ritme},crop={v['w']}:{v['h']}:{v['x']}:{v['y']},{'hqdn3d=1.5:1.5:4:4,' if neteja else ''}scale={w}:{h}:flags=lanczos{neteja}",
                           '-frames:v', str(nf), '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'], stdout=subprocess.PIPE)
    ultim = None
    for _ in range(nf):
        b = pr.stdout.read(w * h * 3) if pr else b''
        if len(b) == w * h * 3:
            ultim = np.frombuffer(b, np.uint8).reshape(h, w, 3)
        yield ultim if ultim is not None else np.zeros((h, w, 3), np.uint8)
    pr.stdout.close()
    pr.kill()
    pr.wait()


LOGO = None
if os.path.exists('logo.png'):
    lg = Image.open('logo.png').convert('RGBA')
    lg = lg.resize((LOGO_W, round(lg.height * LOGO_W / lg.width)), Image.LANCZOS)
    LOGO = Image.new('RGBA', (W, H))
    LOGO.alpha_composite(lg, ((W - LOGO_W) // 2, LOGO_CY - lg.height // 2))
    LOGO = np.array(LOGO)
else:
    avis("no hi ha logo.png a l'arrel: el video surt sense marca d'aigua")


def fer_titol(gran):
    """Capcalera de la serie: primera paraula en blanc, la resta dins la caixa inclinada, i l'artista a sota.
    gran = obertura: el nom de l'artista ocupa tota l'amplada."""
    im = Image.new('RGBA', (W, H))
    d = ImageDraw.Draw(im)
    a, _, b = CFG['titol'].upper().partition(' ')
    f, y, art = lletra('Marca', 78), 236, str(CFG.get('artista') or '').upper()
    wa, wb = f.getlength(a), f.getlength(b)
    lg, wl = None, 0                       # el logo forma part del titol: emblema + HARD + [STORIES]
    if os.path.exists('logo.png'):
        lg = Image.open('logo.png').convert('RGBA')
        lg = lg.crop(lg.getchannel('A').point(lambda v: 255 if v > 40 else 0).getbbox())
        lg = lg.resize((round(lg.width * 96 / lg.height), 96), Image.LANCZOS)
        wl = lg.width + 20
    x = W / 2 - (wl + wa + (34 + wb + 36 if b else 0)) / 2
    if lg:
        im.alpha_composite(lg, (round(x), y + 1 - 48))
        x += wl
    d.text((x, y), a, font=f, fill=BLANC + (255,), anchor='lm')
    if b:
        caixa(d, x + wa + 34, y + 2, wb + 32, 80, BLAU)
        d.text((x + wa + 48, y), b, font=f, fill=FOSC + (255,), anchor='lm')
    if art:
        m = 230 if gran else 96
        while m > 40 and lletra('Marca', m).getlength(art) > (900 if gran else 760):
            m -= 2
        d.text((W / 2, y + 52 + m * .5), art, font=lletra('Marca', m), fill=BLANC + (255,), anchor='mm')
    fons = Image.new('RGBA', (W, H))           # enfosquit suau de dalt: el nom es llegeix fins i tot sobre focus blancs
    q = np.clip(1 - np.maximum(0, np.arange(H) - 330) / 330, 0, 1)
    fons.putalpha(Image.fromarray(np.repeat((150 * q * q * (3 - 2 * q)).astype(np.uint8)[:, None], W, 1)))
    return np.array(Image.alpha_composite(fons, Image.fromarray(ombra(im))))


TITOL, TITOL_GRAN = (fer_titol(False), fer_titol(True)) if CFG.get('titol') else (None, None)
FOLLOW = None
if any(p.get('follow') for p in PLANS):
    fs = [x for x in os.listdir('.') if x.lower() == 'sticker_follow.png']
    if fs:
        st = Image.open(fs[0]).convert('RGBA')
        al = np.asarray(st.getchannel('A')) > 60
        mig = al[:, int(st.width * .45):int(st.width * .55)].any(1)       # columna central: emblema, buit i boto
        y0 = np.where(al.any(1))[0][0]
        while y0 < st.height - 1 and mig[y0:y0 + 6].any():                # salta l'emblema: el logo ja surt a sota
            y0 += 1
        st = st.crop((0, int(y0), st.width, int(np.where(al.any(1))[0][-1]) + 1))
        st = st.resize((980, round(st.height * 980 / st.width)), Image.LANCZOS)
        FOLLOW = Image.new('RGBA', (W, H))
        FOLLOW.alpha_composite(st, ((W - 980) // 2, 1275 - st.height // 2))
        FOLLOW = np.array(FOLLOW)
        FOLLOW[..., 3][FOLLOW[..., 3] < 24] = 0
    else:
        avis("no trobo sticker_follow.png a l'arrel: el final surt sense el boto")
fi_obertura = next((i for i, p in enumerate(PLANS) if p.get('negre')), 1)


def etiqueta(clau, text, y, x=None, fins=1000):
    """Etiqueta unica per a tot: caixa blava inclinada (any, lloc o nota musical) + text blanc. Sense x, centrada."""
    im = Image.new('RGBA', (W, H))
    d = ImageDraw.Draw(im)
    m = 44
    while x is not None and m > 28 and x + 86 + lletra('Etiqueta', m).getlength(text) > fins:      # que no toqui el logo
        m -= 1
    f, h = lletra('Etiqueta', m), 54
    wc = 28 if clau is None else f.getlength(clau)
    if x is None:
        x = W / 2 - (wc + 36 + (22 + f.getlength(text) if text else 0)) / 2
    caixa(d, x, y, wc + 36, h, BLAU)
    if clau is None:                       # nota musical
        nota = Image.new('RGBA', (96, 120))
        n = ImageDraw.Draw(nota)
        n.ellipse((6, 76, 46, 108), fill=FOSC + (255,))
        n.rectangle((38, 14, 46, 92), fill=FOSC + (255,))
        n.polygon([(46, 14), (84, 40), (84, 62), (46, 38)], fill=FOSC + (255,))
        im.alpha_composite(nota.resize((30, 38), Image.LANCZOS), (int(x + 18), int(y - 20)))
    else:
        d.text((x + 18, y), clau, font=f, fill=FOSC + (255,), anchor='lm')
    if text:
        d.text((x + wc + 36 + 22, y), text, font=f, fill=BLANC + (255,), anchor='lm')
    return ombra(im)


def etiqueta_lloc(p, y):
    """'2007 · Arnhem': l'any dins la caixa i el lloc al costat"""
    any_, _, lloc = (x.strip() for x in str(p['lloc']).upper().partition('·'))
    return etiqueta(any_, lloc, y)


def etiqueta_tema(tm):
    return etiqueta(None, (str(tm['titol']) + (f"  {tm['any']}" if tm.get('any') else '')).upper(), LOGO_CY, 70, W / 2 - LOGO_W / 2 - 24)


for k, tr in enumerate(TRAMS):
    continua = k and TRAMS[k - 1]['tema'] == tr['tema']
    tr['capa'] = etiqueta_tema(TEMES[tr['tema']]) if TEMES[tr['tema']].get('titol') and not continua else None
    fi = tr['t0'] + 8.0                    # 8 s, o fins passat el drop si arriba aviat: que es vegi quina canco esclata
    if tr['drop'] is not None and PLANS[tr['drop']]['t0'] - tr['t0'] < 20:
        fi = max(fi, PLANS[tr['drop']]['t0'] + 4.0)
    tr['visible'] = min(fi, tr['t1']) - tr['t0']

print("Renderitzant...", flush=True)
enc = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS),
                        '-i', '-', '-an', '-vf', 'scale=out_color_matrix=bt709:out_range=tv', '-c:v', 'libx264', '-preset', 'slow',
                        '-crf', '15', '-maxrate', '16M', '-bufsize', '32M', '-profile:v', 'high', '-colorspace', 'bt709', '-color_primaries', 'bt709',
                        '-color_trc', 'bt709', '-pix_fmt', 'yuv420p', f"{WORK}/video.mp4"], stdin=subprocess.PIPE)
anterior = None
for i, p in enumerate(PLANS):
    nf = p['f1'] - p['f0']
    print(f" - pla {p['n']}/{len(PLANS)} ({p['t0']:.1f} s)", flush=True)
    buit = p.get('negre') or 'mida' not in p
    font_ = None if buit else fotogrames(p, nf)
    with_titol = TITOL is not None and p.get('amb_titol', i < min(fi_obertura, 2) or i == len(PLANS) - 1)
    tram = next(tr for tr in TRAMS if tr['a'] <= i < tr['b'])
    y_lloc = 430 if with_titol else 300
    ultim_net = None
    if p['sub'] and not buit:
        p['capes'] = fer_subtitols(p)          # es dibuixen ara i s'obliden despres: ocupen molta memoria
    vel, zona = [None], None
    if p['capes'] and not buit:                # files que ocupa el text d'aquest pla
        fl = [np.where(c[2][..., 3].max(1) > 200)[0] for c in p['capes']]
        fl = [x for x in fl if len(x)]
        zona = (int(min(x[0] for x in fl)), int(max(x[-1] for x in fl)) + 1) if fl else None
    if zona and zona[1] > 1100 and tram['capa'] is not None and p['t0'] - tram['t0'] < tram['visible']:
        zona = (zona[0], LOGO_CY + 30)         # el vel tambe agafa el nom de la canco
    for f in range(nf):
        t = f / FPS
        if buit:
            im = np.zeros((H, W, 3), np.uint8)
        else:
            im = quadre(p, next(font_), f, nf)
            if p.get('trans') == 'fosa' and anterior is not None and f < 15:
                im = cv2.addWeighted(anterior, 1 - f / 15, im, f / 15, 0)
            if i in I_DROPS and f < 7:                 # flaix: nomes als drops
                im = cv2.addWeighted(im, f / 7, np.full_like(im, 255), 1 - f / 7, 0)
            ultim_net = im
            im = amb_gra(im, p['f0'] + f, p['epoca'])
            if zona:                                   # abans de les etiquetes, perque no les tapi
                im = posar_vel(im.copy(), *zona, vel)
            if p.get('illus') and not (i and PLANS[i - 1].get('illus')):       # nomes al primer d'una serie
                if 'ill' not in p:
                    p['ill'] = capa([('ILLUSTRATIVE FOOTAGE', lletra('Etiqueta', 28), W / 2, y_lloc + 56 if p.get('lloc') else y_lloc, (235, 240, 245), 'mm')])
                im = posar_capa(im, p['ill'])
            if p.get('lloc'):
                if 'llc' not in p:
                    p['llc'] = etiqueta_lloc(p, y_lloc)
                im = posar_vel(im, y_lloc - 27, y_lloc + 27, p.setdefault('vel_ll', [None]))      # llegible sobre cels blancs
                im = posar_capa(im, p['llc'], min(1.0, .3 + t / .3))
            if tram['capa'] is not None:
                q = p['t0'] - tram['t0'] + t               # el temps que diu tram['visible']
                if q < tram['visible']:
                    if not zona:
                        im = posar_vel(im, LOGO_CY - 27, LOGO_CY + 27, p.setdefault('vel_tm', [None]))
                    im = posar_capa(im, tram['capa'], .95 * min(1.0, q / .3, (tram['visible'] - q) / .4))
            if p.get('follow') and FOLLOW is not None and t >= .5:
                u = min(1.0, (t - .5) / .18)               # entra de cop i despres fa un batec cada 0,8 s
                im = posar_capa(im, FOLLOW, u, (.8 + .2 * u) if u < 1 else 1 + .045 * max(0.0, 1 - ((t - .5) % .8) / .25))
            if p.get('source') and CFG.get('fonts_pantalla'):
                if 'src' not in p:
                    p['src'] = capa([('Source: ' + p['source'], lletra('Etiqueta', 32), 64, LOGO_CY, (235, 240, 245), 'lm')])
                im = posar_capa(im, p['src'], .9)
        for tipus, t1, L, *surt in p['capes']:
            if tipus == 'fix':
                im = posar_capa(im, L)
            elif tipus == 'sub':
                if t1 <= t < surt[0]:
                    im = posar_capa(im, L, min(1.0, (t - t1) / .1 + .45))
            elif tipus == 'cop':
                u = 1.0 if i == 0 else min(1.0, (f + 1) / 5)
                im = posar_capa(im, L, min(1.0, .4 + u), 1 + .22 * (1 - u) ** 2)
            elif t >= t1:
                u = min(1.0, (t - t1) / .12 + .3)
                im = posar_capa(im, L, u, 1, 18 * (1 - u) ** 2)
        if with_titol:
            im = posar_capa(im, TITOL_GRAN if i == 0 else TITOL, 1.0 if i < 2 else min(1.0, t / .3))
        if LOGO is not None and not p.get('negre') and not with_titol:      # amb la capcalera el logo ja hi es
            im = posar_capa(im, LOGO, .85)
        enc.stdin.write(im.tobytes())
    anterior, p['capes'] = ultim_net, []
enc.stdin.close()
if enc.wait() != 0:
    fatal("error codificant el video")


def lufs(f):
    v = re.findall(r'I:\s+(-?[\d.]+) LUFS', run(['ffmpeg', '-hide_banner', '-nostats', '-i', f, '-af', 'ebur128', '-f', 'null', '-']))
    return float(v[-1]) if v else -70.0


def acabar(mescla, sortida):
    """Guany fix + limitador (el pas del silenci al drop conserva tota la forca) i ajunta l'audio amb el video"""
    son, guany = mescla, 0.0
    for _ in range(3):
        ll = lufs(son)
        if ll < -60:
            avis("l'audio ha quedat practicament en silenci")
            break
        if abs(-14.0 - ll) < 0.3:
            break
        guany += -14.0 - ll
        son = mescla.replace('.wav', '_n.wav')
        run(['ffmpeg', '-y', '-loglevel', 'error', '-i', mescla, '-af',
             f"volume={guany:.2f}dB,alimiter=limit=0.84:attack=3:release=60:level=0:latency=1", '-c:a', 'pcm_s24le', son])
    run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f"{WORK}/video.mp4", '-i', son, '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
         '-c:a', 'aac', '-b:a', '320k', '-ar', str(SR), '-t', f"{TOTAL:.3f}", '-movflags', '+faststart', sortida])


acabar(f"{WORK}/mix.wav", FINAL)
info = [f"{TOTAL:.1f} s, {len(PLANS)} plans, {W}x{H}, {os.path.getsize(FINAL) / 1048576:.0f} MB",
        *([f"Narrador {NAR.get('veu') or 'Charon'}: {sum(len(b['so']) for b in BLOCS_VEU) / SR:.0f} s de veu ({US_VEU[0]:.0f} s gravats ara, {PAUSES[0]:.1f} s de pauses tretes)"] if NARRAT else []),
        *(f"{TEMES[tr['tema']].get('titol') or (tr['tema'] if TEMES[tr['tema']].get('base') else 'Tema')}: del segon {tr['t0']:.1f} al {tr['t1']:.1f}, {TEMES[tr['tema']]['bpm_s']:g} BPM" +
          (f", drop al {PLANS[tr['drop']]['t0']:.2f} = {mmss(TEMES[tr['tema']]['drop_s'])} del tema (marcat {mmss(TEMES[tr['tema']]['marca'])})"
           if tr['drop'] is not None else f", comenca pel {mmss(tr['m0'])} del tema") for tr in TRAMS)]
SEGONS = {}                                # quant sona cada canco: TikTok pot silenciar el video si una passa d'1 minut
for tr in TRAMS:
    tm = TEMES[tr['tema']]
    if not tm.get('base'):
        q = tm.get('titol') or tr['tema']
        SEGONS[q] = SEGONS.get(q, 0) + sum(p['t1'] - p['t0'] for p in PLANS[tr['a']:tr['b']] if not p.get('negre'))
if SEGONS:
    info.append("Segons per canco: " + ', '.join(f"{q} {v:.0f}" for q, v in SEGONS.items()) + f" | total {sum(SEGONS.values()):.0f} de {TOTAL:.0f}")
for q, v in SEGONS.items():
    if v > 50:
        avis(f"DRETS: {q} sona {v:.0f} s. TikTok nomes en deixa 60: escurca-la abans de publicar")
    elif BASES and v > 20:
        avis(f"{q} sona {v:.0f} s: l'objectiu es de 8 a 15 per canco")
print("\nVIDEO FET:", ' | '.join(info))
for a in AVISOS:
    print(" - AVIS:", a)
    anotar('warning', a)
resum('Video fet', info)
resum('Avisos', AVISOS)
CREDITS = list(dict.fromkeys(p['source'] for p in PLANS if p.get('source'))) + [x for x in CFG.get('fonts') or []]
descripcio = (CFG.get('descripcio') or f"{CFG.get('titol', '')} | {CFG.get('artista', '')}").strip()
if CREDITS:
    descripcio += "\n\nSources: " + ', '.join(dict.fromkeys(CREDITS))
if CFG.get('etiquetes'):
    descripcio += "\n\n" + CFG['etiquetes']
with open(f"{OUTPUT}/studio_descripcio.txt", 'w', encoding='utf-8') as fh:
    fh.write(descripcio + "\n")
resum('Descripcio per a TikTok', [descripcio.replace("\n\n", ' / ')])
with open(f"{OUTPUT}/studio_estat{'_narrador' if NARRAT else ''}.json", 'w', encoding='utf-8') as fh:
    json.dump({'info': info, 'avisos': AVISOS}, fh, ensure_ascii=False)
