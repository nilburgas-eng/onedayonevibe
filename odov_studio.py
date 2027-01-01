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
#      {"diu": "...", "mapa": {"de": ["Barcelona", 41.39, 2.17], "a": ["Amsterdam", 52.37, 4.90]}},   <- ruta animada (latitud, longitud)
#      {"diu": "...", "pancarta": "25 YEARS OF THUNDERDOME - SEE YOU IN 2017 !"},   <- avioneta animada amb pancarta
#      {"diu": "...", "clip": {...}, "ous": 4},   <- quatre ous s'esclafen contra la camera, damunt del clip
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
#    "tema": "base_silenci" -> cap musica: per a una frase que ha d'anar sola.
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
if CFG.get('color'):                       # "color": "#FF8A00" = color d'accent d'una altra serie (HARD TALK); sense res, el blau de sempre
    BLAU = tuple(int(str(CFG['color']).lstrip('#')[k:k + 2], 16) for k in (0, 2, 4))
MUS = CFG.get('musica') or {}
NOMES_VEUS = bool(CFG.get('nomes_veus'))   # "nomes_veus": true = nomes l'audicio de veus (studio_veus.mp3), sense musica ni video
if NOMES_VEUS:
    PLANS, MUS = [{'negre': True, 'tema': '-'}], {'temes': {}}
if not PLANS:
    fatal("el projecte no te cap pla")
TEMES = {} if NOMES_VEUS else MUS.get('temes') or {'tema': {k: v for k, v in MUS.items() if k not in ('titol', 'any')}}
BASES = {}                                 # musica propia de la serie: nomes omple forats sota el narrador
for nom in sorted({str(p.get('tema')) for p in PLANS if str(p.get('tema') or '').startswith('base_')} - set(TEMES)) if not NOMES_VEUS else []:
    # "base_silenci": la musica s'atura de debo. No te mp3: nomes agafa la durada de base_calma
    fb = os.path.join(os.path.dirname(os.path.abspath(__file__)), ('base_calma' if nom == 'base_silenci' else nom) + '.mp3')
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
    if p.get('mapa') and not all(isinstance(p['mapa'].get(q), list) and len(p['mapa'][q]) == 3 for q in ('de', 'a')):
        fatal(f"pla {n + 1}: el mapa vol  \"de\": [\"Barcelona\", 41.39, 2.17], \"a\": [\"Amsterdam\", 52.37, 4.90]")
    if not p.get('negre') and not p.get('foto') and not p.get('mapa') and not p.get('pancarta'):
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


# Clips bons ja baixats: es guarden entre execucions i no es tornen a demanar a YouTube
CLIPS = os.path.expanduser('~/clips_guardats')
os.makedirs(CLIPS, exist_ok=True)


def lloc_guardat(*q):
    import hashlib
    return f"{CLIPS}/{hashlib.md5('|'.join(map(str, q)).encode()).hexdigest()[:16]}.mkv"


def comprovar_youtube():
    """Abans de res: si YouTube nomes dona 360p, s'atura en un minut en lloc de muntar mitja hora un video borros."""
    if CFG.get('permet_baixa') or NOMES_VEUS:
        return
    urls = list(dict.fromkeys(p['clip']['url'] for p in PLANS if p.get('clip') and not p.get('negre') and p['epoca'] != 'arxiu'
                              and str(p['clip']['url']).startswith('http')))[:3]
    if not urls or len(os.listdir(CLIPS)) > 5:      # amb clips guardats, la comprovacio es fa despres de baixar
        return
    for volta in range(2):
        baixes, motiu = 0, ''
        for u in urls:
            r = subprocess.run([x for x in yt_base() if x != '-q'] + ['--no-progress', '--simulate', '-f', FORMAT_VIDEO, '--print', 'MIDA %(width)s %(height)s', u],
                               capture_output=True, text=True, errors='replace')
            m = re.search(r'MIDA (\d+) (\d+)', r.stdout)
            print(f"   qualitat de {u}: {m.group(1) + 'x' + m.group(2) if m else 'cap'}", flush=True)
            baixes += not m or max(int(m.group(1)), int(m.group(2))) <= 640
            motiu = next((l for l in r.stderr.splitlines() if 'WARNING' in l or 'ERROR' in l), motiu)
        if baixes < len(urls):
            return
        if not volta:
            print("   YouTube nomes dona baixa qualitat: espero 60 s i ho torno a provar", flush=True)
            time.sleep(float(os.environ.get('ESPERA_YT') or 60))
    fatal("ara mateix YouTube nomes dona els videos a 360p i sortiria borros: NO el munto. Torna-ho a provar d'aqui a unes hores. "
          "Si dema passa igual, renova cookies.txt al Drive. Motiu: " + (motiu[:220] or 'desconegut'))


def baixar_musica(url, k='tema'):
    """Sempre sencera: si es demana un tram, YouTube el pot tornar desplacat i el drop no cauria al lloc."""
    out, cru_ = f"{WORK}/{k}.wav", f"{WORK}/{k}_yt.wav"
    desat = lloc_guardat('musica', url)
    if os.path.exists(url):
        cru_ = url
    elif os.path.exists(desat):
        cru_ = desat
    else:
        for n, client in enumerate(CLIENTS + CLIENTS[:1]):     # YouTube a vegades falla un moment: canvia de client i espera
            if n:
                time.sleep(8 * n)
            if provar(yt_base() + ['-f', FORMAT_AUDIO, '-x', '--audio-format', 'wav'] + (['--extractor-args', client] if client else []) +
                      ['-o', f"{WORK}/{k}_yt.%(ext)s", url], cru_, 1):
                run(['ffmpeg', '-y', '-loglevel', 'error', '-i', cru_, '-vn', '-c:a', 'flac', '-f', 'matroska', desat + '.tmp'])
                os.replace(desat + '.tmp', desat)
                break
        else:
            return None
    run(['ffmpeg', '-y', '-loglevel', 'error', '-i', cru_, '-vn', '-ar', str(SR), '-ac', '2', '-c:a', 'pcm_s16le', out])
    return out


def baixar_tram(url, a, b, base):
    """-> (fitxer, segon del video on comenca el fitxer) o None"""
    if os.path.exists(url):
        return url, 0.0
    a, b = max(0.0, math.floor(a * 2) / 2), math.ceil(b * 2) / 2       # arrodonit: un canvi de decimes no obliga a tornar-lo a baixar
    desat = lloc_guardat(url, a, b)
    if os.path.exists(desat):
        print("   (ja el tenia guardat)", flush=True)
        return desat, a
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
    if max(sonda(millor[1])[:2]) > 640:    # nomes es guarden els bons
        shutil.copy(millor[1], desat + '.tmp')
        os.replace(desat + '.tmp', desat)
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
    """Afina el BPM (+-3%, o dins de "ample" = (minim, maxim)) amb els bombos dels 16 s de despres del drop."""
    e, _ = greus(drop - 0.2, drop + 16.0)
    dt = HOP / SR
    if len(e) * dt < 6:
        return bpm, False
    k = int(0.020 / dt)
    o = np.zeros_like(e)
    o[k:] = np.maximum(0, e[k:] - e[:-k])
    o = np.convolve(o, np.hanning(15) / np.hanning(15).sum(), 'same')
    prova, punts = np.arange(ample[0], ample[1], 0.02) if ample else np.arange(bpm * 0.97, bpm * 1.03, 0.02), []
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


comprovar_youtube()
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
    bp = tm.get('bpm')                      # 160 | "auto" (de 145 a 176) | [150, 215] (frenchcore, uptempo...)
    auto_bpm = (float(bp[0]), float(bp[1])) if isinstance(bp, list) else (145.0, 176.0) if str(bp or '').strip().lower() == 'auto' else None
    bpm_dit, dur = (190.0 if auto_bpm[1] > 180 else 160.0) if auto_bpm else float(bp or 150), len(TEMA) / SR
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
        if tr['tema'] == 'base_silenci':
            continue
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
            elif PLANS[b].get('tema') == 'base_silenci':      # s'apaga amb una cua neta, sense eco de DJ
                posar(cua(so, m0 + t1 - t0, 2.0, 0.3), t1)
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
    p['original'] = max(w, h)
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


# ----------------------------------------------------------------------------------------
#  MAPA:  {"diu": "...", "mapa": {"de": ["Barcelona", 41.39, 2.17], "a": ["Amsterdam", 52.37, 4.90]}}
#  Ruta animada entre dues ciutats, amb els colors de la serie. No cal cap clip. Contorns: Natural Earth (domini public).
# ----------------------------------------------------------------------------------------
GEO = (
    'c-l352au#^dFI#g@0@#ja@eHJEA46(0Lda*LPiE1u_P>PNjAnfl`*F5yRv-+2HQFg>dXNa7-SbVh*-!RC0LM<kZlQt)h6v~)9lRb<j_4mozr*E^ZYGsji#sj`@it!_j%v1jd9Fa{k_4UY1^LNvKzKz'
    'o7QjqCTG&7XN`Hr^Y_i$g2s%QkeM*M%m+=tY%?wUE2d(vH8XaHN#dQLiI^=sn=+G_alcuydri#-P1ja!%lgcMJ%|;2rfD0tZI|&A!2G{!5@y&$@h^oLQg|ISgC>r(JJvCK&0CGdxD8vhA&j0d1+&}i'
    '!FmqHq)p7c#f+GvSiOMf!gw-m2JqQVGlX&X;@x5Mn|Nox$(TcU=k;bgPBDom-iBuevA2j>wj+2QH(qly{y%1>aKebW*4&A?^H||dtnenhd!xDA>@&Y@#zC0@jELds7S3xxg)mOO$4uKiPB)HI-iA-d'
    '@j7FC+Ed(IwZDNA-Hf^R;uP1JELQ2-9Cnz(TyHX?qVC_|XBYN*BX%>4_wP3bdtJ15VJBI9780HOIBDH(Hw`<1op)^v`{{xcYxZ7Ha}pzO1cj2?Uk%i2f(w4o(ZOdOYr)}!DPrdhJlO`nlAv|~tH!aS'
    '2Wza^66Bz07xBAkH}QWjs1!0~oN)n?F^AVRd&WL%pRy+~-=>Y4RhtAI5?E^(XZC<&8JvMK5!d?b7}K)+cZ(_6LzwRn{yqviy&unR$C_`(^BKHvFg5|H%H#DO?DI|7<A*`N9cB|}ya;Y>VY~r-W1!_V'
    'IPoY(3}AP|IPow}n!$+%%we+we9u7^y!d|tG&7Kap1sG+;yiO$t74Df$tleHYj`q=Gv&-B{O;lXDE7tm>UIo!7{hxByuJbBZ-Qj+z_|`%2V*#E2D4v}@fSgd{a8JOwf18-JMn4==UT**6}xT+K?ll7'
    '6wf&LjDPt-sqHxDQOp;_{MUjHM<6epIR`n}XZ{T9d{7dX1Ya{)r*3y+)Cf44!zxM4Gzv;2v0LiqcJMigRU+n9tXaXoP207{?2tKUSL`J_YZvg|55fB~cyShcy9jDNh7<mWB&7)(Fb|Dgz^7es-Z8(#'
    '3@0EZ4RL)8V|-YvW2YfK8`dLfspBaJyLir0yUBmQxdA&X;1u70gw!qNE`ohiQ+?QD7+j#V<S{Sx-T`-pKz&MI0_(KxoQ-327_%5qJ&QRV(8z<6Hn3_L>+#7D<g0B*@q1bODqxlj=5Vls6gZd0dIhZK'
    'Ge5x29B?X*_4k2NBbYae6;hZpfVq;8$059q;jaqzn!vai_}&6FxZ@8)j{JspEDGI>nRjAu$1&rQrG#_6w4t8eg}?S;j)RzGKgRRa)Y^B$Zv8&^`gd9<f_J*0N*Qukg4EU^Q#?x-vn}EjCG5ajN^Kl_'
    '%J-@NtN2Oa^&zbBVVrXpIGr{8Z>3%VRp#+z1-h_;-y3!t_LIj<l-47%Hf^j%34}2R1=EnFA*@C%%b5$%tQzL1f;UC{z6hxd8_Mn!XuBQrM6vQ1eh0D6b&w}&M;7a(@!mM-Fkw#O*&1ZP;K>y9FAMv='
    'Y_CG%UW7e42d-X*^;y7=1C1UqFWT!d{~mJ|npLs~4CTa&Rkk3jgRlWXNbw+cHV(<yj=v4`Hi^}f+RgK@C6B-heG2@a!I%}h1Uc-2rXF({Cp`}7TD6lnQ5L(~gJ&aHamu`md79vA5EQ2Eeg&(Z#*U^T'
    'qpR4}53!R4%^3ne$1v|U^K(f1Wl-xM?BNyC8$Pr4)gY}#0n~LcQxN-Jhpv<{ivcgY&ACVs^VhMP61Zw)3+drJkcv6c=zlkBkrJq~gk5cu=Sx9jyps48S>7ue_n{WY`6YJ+cn``ZrM(7v&Rf!}YPqLi'
    'b23`S&K=1TZ8<$M$JMo`ueRPAZGgfKI5UjD9qh>uOVYy5XR#W`JkUHH8^l>QG3PX>LOVt8PCbijZxOS%_H4ppUD}9soOcd;t6^*pR0zu6Hb8F=#s*BJ>PfzenQP!!61(08$>Uz%TOCf;@tz;!2MkZy'
    'maeTq+l+aCpw#(T;)nQr5htk2b9k`p-55O%IVoU<ZP;5965h46cV{7Y9dNv0XjcQ+OGN&M7P5$^Hz0>A7(s0gKyw^Wv5T`6WNBZA)w%N!wCXzSaumBfDmz7+Md~pgi9*MzBi52nDMOtjrD=%_K3f4V'
    'ji{P{)X_H5CS);x3K4_{vJ}BQ5zOy5H{typb})#QsG0Z6HU{u+)BXu0=3b1w89Yv7g*StbH-q;H{0x}~wL;kVWOwSIP5^t3D(cyUeVCK4s$=h)b{FU}DCx{#Ek-15dkwU~5B*I;lg99F)X;WsK*GbA'
    'H>7<sLJOPo;O{2r)wS-570k0D9rMW=Gp@TT`%ZoKLjU7fuLr45f^QDI5v^Gaobq5Vu7-8w_ri*24&gU_`5<N=#CZx>cLGlg>NKYBCAqIAY^m2UnrVQ3J@~+7?7d|fv4qVVFxH2-f!61Koc(p+x)=Xu'
    'aLyi{p-<ii9^8uGX^hX{b;r`0ACQfsq`U=ty&n<M0i1RlK3T<c>p1B$#+5Pi7{=_zE9%ue{-43`WpFNp{T+ZjjhSCjOqd1_$F)uxv0K8t9djii4LsYXWHN*GphKX-E=kfRq?70DXx0?YU@)Gak{_dZ'
    'e*$OO1)G%B9079$9%EV_(7`T-AsqqyFjkLZZAZTHDy&rx`>R`?&xhA($@_80fP>i@mXYKkL{M#TsAU;ZC-Hnn(J*Cd0;lzX=RN4nEdI5in_=uE0$CnLG#teF_9!0Sj+1YK>lS0e*n1ClbQxC7+Vjvz'
    '`Zn^ifm4=Yi&}j>3>n&ww!9$iSXUnA3|@sGWt^cPE_E$EWkB&I{UbH24r^6~$D%Ex@Ag4nDzJP(?4Hp>4SRKC-y5*XZt0*8ryU2cS~%|(`~@u~rH9mGe$j?6DPiv!^OSr;466iX>-R#F<9O#@SgLzK'
    'rJXqc6js^^O8qy`Y!IXN8(QeLy=ZBpuYlSu=&To`{aDqN6CY$^pR7v~Ix!AP4q%OWcpv&W<_=!WdK9|29Vb74-R)95JBsJY*%4^?yYMVE@j7rg2?^YxbNg|wLGbt*tV-_?R}MwVV@%SMEc*=o0OjN|'
    'xJ0UL*rcL#=2IK;ig9Hb9ofhbo?~<wGTc|!x;`a`)qhW)GN%ZcKT<AIvmd}yX~=t98W6-@86BidL6NFg+2n7D)?w_$fi$PglUVZ%Ms4DCT-jkvk=-<S`#AWwfY(36j%`2Equp7DWEAnvf(?pyS0Po*'
    'Ghc!fJ!|Q=>h_-?F<0e3d-59v?2A#}8um+{)4_Wcd^(45Jsa2g8`v4G+!ffdvl!FH*mXQzl%DOxm<ez>r`V|}U*Lz7PGJZ1wqx>rv~ev+JkK!+&*YImVN8`a)PcR2zk&6lc-_^REdB~h#uyjh2~CP<'
    'r(sx=Ye4%^NI(eh_M}+}6O;}&EG_6Z%<GtEA#XMLDdw^boXUr2sSEiJm=n;O3bf%8R#}zy1@TN(F+mA5paowB1$>4UsBLFJ*Easqj;>kye0odj<Q4gpD5Qkmu8nn0VZ;KScn<uS#XF3BR<NeQIIdFx'
    '-`23!ie=o~Mjq6~Qx*K(0>`bq`W!xIHc3y_w3OVIeHHU8;d$n#%!zW?Lj|90VHHZwyk*4DvUNpP>lj17-^IJr%2A0oFxSi}QmH|w0^r&PY(NR0)nGZBSjVMA533%-*=8)QVaL+q(gv+zMj|24<0Oya'
    '^M40j7$Gn-xoT-YRzxoYPg)brYOw4xkd-BA+6Jt^8tAf#(M9Z&wEVX1Dqf-%u7f6*KnZIZ&%62d1$=VclGe0g4y0iOGJONIx-F~AOd)5;Ge<E5t<9#qM;QKS60_2l^e_XX09sA{=4#Ah20#HHW+7#+'
    'kp-j#<-iAW|Cf^WJm%f0EZqm%6fN`ivS_vls@JgRCA_z$T+oUZ<Q45EdB^u2hb6m&)BG45JE@p2AYar4ry8;^4bUbak4uitD^ialZeVsyjT*$+{fK6m&BtLQ+Mpt}g?V)t=ZM0F51DU4^44rcv8NlC'
    'O&Mxa8fy`MVMM+i<6p(;XdAW(6-o-vNy|sj>#RZ!N1$P0*dg+$3GS^)N;l-|)^Qf1Va#V!iX_|0^Ze5GEM_?;Zx@m0K7xInRmSbeK6GFk?#G_?;nfaBf%Mi@NpA=AzX^L;!};5ie`;DwT2#fEUc{&t'
    '-mgObD5bOb`~S&rhUAmzqqbrFv+$6NJ8!_8H)8Yw;YLC844!!c`&z?XRqK^^_Y2>lW$IW)85v~(e&JL*@eH%V=deZ(YY~;Y1#=yh{sjyXAWGhihA5#Q{*iXkk8G+7sma4uG1jq`=)@jK-AP3(JXZjA'
    'FCd$>inG$@O^63RtlPq@l-H)E$4OxayD<MGq>OyLS(YRsdA|+2<r%i{#3)X|7-(60XbMHBVwP`0CYbqc+KlK*`5soxoKlW93EBDxZ0fX-$0Xi&5Lf5$if5#chzhAYF24|wZ==NQz;i)a+n}P6N8kVw'
    'I1OX83zo7*TSP0sER1t?MDcaJ$8^b21Waq!*6x@!?8ce{puu5i-2i?*f}f+(iV!{>!|WkglP>hm5Bt7NbYO-QGh91>CxeIs4E9#UTs<KW*F(OJKyR{&X`=G{#(b;(*Y^F;?>NpqD%@sGb|Wl0J!ezm'
    '$s|@@(RqW0nf^XJ@7fAa-!~OxEkg3_t~L|Fm;jZ|!on6U?GrPpo@HJ+qMR~`Jr)$9)v*ra3)<`j`6OZ*^d>!^0ww!%P;U*kWDcJ#fUC>k&{fdy6#hOVtz4B(4ueBH9c7`2ajUkWEGvbaXApGGK|*%Q'
    '=XUX42=O}ezAN?x$jLf(>~gJw`5KBEF5u}!?1>ip0@f$Gxdv_#yP%gUflh09W*)Q6$d)*e_3hw+7m}1w3{}D&m+{Qw+An3#D;>!zvvtgDpWg4p=m9*rB0oz@kWf6a0lFn|+75ihW$TfKmavy+gwb7v'
    'MLmaqW!bu}tV;_VTf^yJf}J4R<`)L+2WLvMhi%#KD(FV+jJDg0sHTZCc40|smR7~D+=g@|_EE<F=P{n>(Fk_zkvEu?&%Z-HZbg>x7s|)$_7!<fV#J&FICgd#asHO{Y7i%iga1)s5I+^oQi_XyA(;z;'
    'j$1f?7`Ag6oMB!<9p=+bS-liwDx)ZA!)^!-3mNX5CmWI%t1CvSC~D6c=4Tz-5dtw}O3Eje6tfjzA2afvjO*rvLY~B!C9Jn(iOoi|Mnhhi_OU42-BX2vSwG{6i1NKMcH6aYfdnykppHlJ*_finEv$V('
    'xesSLgJ}4;5Q&;97g>4h3b2$dc~)jZB^wfs#=TCNW6GCeiW`W34ucAmQ=(I=sxMTPhh)K#DIq#7ScXkYIU#ZqQ~kusUnGS`a>XJ(&kFZW!wxe0OQPzrf;}_BrYwb}ok1bbjK_VT7qhhn{9XXD2je*A'
    'jPz+eai@a4RV=eZpD+cF{DueKwIjdA4DK?<&Vaf_$#@>8O3QX_LPIa&HF*}3jpTeoc+D(s0`G9Qd5lfMZ>JOwEaSZep-w@=EZ`Wl`v*8PW9q}8?e`ELy@)fP!<vlFPGi0qMR>#&JmA9=I22Wm+{W)2'
    'JWK3@x-bvvBWlL_Pt`J`OA0+Hfx65sHo&iEAmNl`TJ9BFQ#6uRF4&X=QckMEM@adXK-*>eKH!OiI6)q(A2p|tQ_k3T2*c%>>(b99p@dcYM(F*GpvX?lejO-v7}<~)RH5E4fPbs7{jXyF6~+AYdmd%C'
    '3)nlySY^>woT`Pj8D*Xq0>6n_riJh~#Ek{m*cJS~tQah;8bMGQsbAKzrz|8Q{K<pAYl<_bFvo4G;jv<J*|Hkw^yAMk=##^4o7iRCFbZ6-#6?-@85YL;GGu5KtFxN3Vi{W;f*!H*l*e3gMdOUELjBql'
    '@#ngtVV}Hl6YFisyKfWDa}s+#jgvkvJKjXzal-xxeEcOeYZH7rsSLpf>E>Rjy)oDhujaml@yD^JqO`VapM<qv75$nRxrkY3ZCSZsO_XMRVG(m4!;H&V<BPIYOO}*j&a#aEPlKKpFl!t;qf`^Oqy1tG'
    'Or0U0SV1X+@<u0U=)D)kks>}RiHG!K4f#Y`8^*&`WDkBwMjLiN0N>rgE>^)qiyaVSzACRrE5$0_S?CI@OU%Bjiu=Q=6cI&gU<~PS&JtZCYS6HZ*)9p|b<9V4r*c=UYiB6~!$J%y(img@)O@KsoZpn?'
    'Wu@k#@bQ>AEpOC@_n>E{k62P{>c#r)K9bcy?$ng8p@&()=`LAHPEGRp4ZO=d^}Hpf91|8ue|J4>!ExmqKH;s5^<S1xWG%^oS0=ij6n^p^6IYx>J$)5xU&Qmfp=F$pTulk5VP(>_&a7)JSdU`TSy>-9'
    'PG>c3UAD|o<(l?++7dCL3^KQi;#~9)tohNySyfJmE3=~A5U$PIvm=CmT3(h2TVB~c_2YWUIHO39p#;_}qpy&VkpbgYXoIQ+Zh<m2`8U66l8mBRjb;wR*lO0g_+U#?LsZ(uj5_i)>*8Ed(Q8{?oA~^?'
    'Vm{`{<oS`_cz#24U_~({Oox_uUcM$|R=eNHGZXg;`KDJS3RICFT9N;9%)fM>&NB}1;`!A+GBK)p!m{T0diTXV@gl}xjPiY|M6p&jqv{ZG%D?M&^B&d4yh0p{!rz0+Ns_ABupeO)a>P6vm}>X#0p_$('
    'RTUP%b&qnNhr1sdaFoMXNzE0>W(xXa<g1p1V1$(KbQGbuaall~rlG8scI)-sPYl#mQE_zgVMStGJ7YfGJvKo5pH#lwLbS6E`6ZeW1plJKl^h|D0m)BLc~w`ka|0qGBFK!E=&N7s#S0UL++hSo8|mh-'
    'b=e<MJStfzn3lAOD8`4nZyYRI)-;$omPPqB%v}PN7-vo?^JiV<FU?z9&kPlz(FY{aRaJk+mAh5svlwY56=Ad`X=!=4rmTuFTgt1a#iN!YrT~6h<qZ|+S;dlC|ApV*2c;iUm8dD)vnh<Gi&L^T)j}N9'
    'vcHX$=KB7de5O<{$rdLiTg)$JvF_jEIiiJr@xP9}hlGCRh3b1@zg&GI20@A0A(X}oTS1&6EFD<^4Zn%^PFUhMF=6_5C<pBV9SH%qWfbDpcowjS6P9(AA@c?7?<<()zd+9cjJU=$g=!EHx)v+aCcJEk'
    'l=+1rGn@OUYOY(*Vaie%T_Hv`BCiU1N%ow1KvuhK%i}Uj%?X>>#7W1Mf5z~1!LU-3#0;abMFwlE^|La+P=*iUy#ZwlM10s|lUBWh)`PyY05$NKj`Z#`=3sK&`h}HJhV!a~b+rdZ@Ra4(c^*nmD2H?9'
    's|1d2SfbEG{gOC=7i+Ml7#8lb2O6_Wk%ARk?-LeTlg@m{^V#HC`Hl!|ExT#9<SPv9_-WtCWC@;<`R}IvHr{1yOsr(hQX8(yVzEXsBCAT<=vqhW57B(qu8Hgqn}kqRb_hhUAND!W<J46Ph#A&M2hERt'
    'UrTurdu`e^Ws_^r<nyY}MEkZSEh|Qps45I4C>dd_lK`h8s=pF>brcbi+Y!<AiXvH__iybpS;pneNw}9G!yJv(!PDj^y<Co&(=?>w610&%VHV?PRcD2RhWcFwUUe?rZrJ_9E~dO{r^GARk;D4Rf7+_J'
    'I4JKCho4EQ65z(#bxWK+B0EWG@JKRBHf7vuB#}A4kb=0d0!BBCCFntjA>`E$Q!vDD3}XJGEE6-!d7OnPE2}HZiv3-zdY3sO$z@jpckdUim^(+ct1a-eq&g0(qZzE2f^T2#=c3G2&#Q)8u|A<PX^deN'
    '$0M(qgWo%XC~8^$rKZ@>2VID(S}>wI2C=}ra+QqitXC0L9A`P895;)3(y)WxJ`EGn^|Z0VX9o0S%YIB5Mo-ZSYax#z(qbiwCtbnrX%XLL7zcIiZ(`NFbh8W%S;fye{7{Rw(D$@y_X@3SC^K?116I3A'
    '!f!LsqMOv+5>jpG08Vlkl2Jf3m&Na!K$F)S=FBxj*=J!_<H9PbLwjM#m=80unYHW%sfp?t?EQ9CZ&|A<s#BvRgpx>gPkHDD_E83Hh>Iju#p$Te>x5<X-K*LnYtBcpryfRM!n1YZsI=+q&<LUrsD<+-'
    'B#o4ZGuFyGF}GzsmA35?W?R7yXqPweE^|ie1!K|YEirOpVHIJQtQoE-e|L3@ImQ9lx(R4c(75pr`(w6)p1+D+-3}!2yUJ9u=9Bi30wW0SeG@yW^>b)Py?cID>v(dWnSYO~lZQPkJ|VVI*_5(SXhsdU'
    '_+|zVsq3eS6^IRam9yOH-xKF3R_ii~P8eI$S|HyJJe}AAW#XnR{5~dIP`9ji5<!{999PxZl}7XvR|NDUR1y~P-c`lKAw`Q(oII-zkWG0%=ImL;ENx+?#BC2^pX}zE0v&cqe~FJBSN!wI;JMU{JcSpv'
    '>KZUDtM}Ie??^Ag<}j~149n9{Pa=F_;1AP9V18~C6IZWU0^ZbvF?{Z4fzPGcn@0OW?5v{tam?HsxHV7YepwZgx*~qBQ1b|A6I7*)wM}L-aiRJl^9BEh^FBjdrwwc<q47DLrDAjHAqCI<59FJcwc`oH'
    '`ba}@9q^#Q|Hxmk5#ftFOi74%T{bmpUg!TxzN5-gLo#~GMuol@P;nog7|_YsyU2c;3A5mTB0t+lE7J14HAE>jP=pa%M|}wm_?ru=|HWk|n(`uk)i+u9PndYWCh8U1ZB+9j-*d_rw&N3`v18H+KFO$O'
    '3*+MEkAsc;Yc=@+`46u;K4YpGb`)oAfU+Is=FID!l~4Yt^QD1BMNdQ$>3ci<S{eNd<9bHqDWOSzbsG)9K8~1-GNZ1jmliJ^bD#g+Lzg6>tTRVtzoVw99s|Z04~A#ran+Yv!laX`4p$+A4tf=c$S|f^'
    'Rp-Q@I$4bJn<g?)+JKMCl2hLj(9@Jz5?<ygV)e^25S>k6%}T#FEohE}jwKpGKUhD?3L9j<7G>w>;U6cKY+n92tlr3m@)w^n^`>NUBD9d`3d8mFqt%#j5F@Xd5DomQ;;v#x<VDW>UU(!K5o*+c)-0*p'
    'fVJqhC`wG07}*HyZa}!z1)Q8QWKDHCAL{uj*#8yP*9RoS=!bFcPtuPsqrQ<<4ZJPu9~ElcQJlpy{d4$yvMieT)$0*a*2EaSE~`PFH$w9Rly~B~=b&X5RSj&(8gHs!(ouC{2D9^Yapmt(v!`DJq}|-3'
    'eE~BG)dm=aS7mi6{q&DX^;7N!O|zgOqmPUboTf0;qUaYlPdHyJ><68i>h-ni=9!ZgvQvik(dDjJGX&JT#4{cXeZD{}nsF~Za!r~NQ^#h;SlREp;@^%l7MfG<X;WxfS=f;kI=v;z#ucNp-dB*c<Pn#5'
    '><6JgPXl3LX5iLa9P@DGOuPyCA;J-q1hbQX75}E}#o36HV8%l0%6KJ*olFXEofSnY>Ts{9UzIDB!+(%q1(tO|)@CSUb=l9L`CR0w1fOB0cR{&q7&6<D9PExPCCH1YA!d`(u2aHJTB-?`l#8Xz{gK;~'
    'q+eb6cSHRM%ffw$Pq4qls%EsTie(rw7dCDmzFU1@?za^FOw#Q+bEL%;`K+WWApvoTlC`2ecjJFH<TD$p;;l$-f`%S|wVW?^9*ua+U)jfc)JY%sv5DxS4WB)aIceiQVn5d7ZeOs(W53*aDY7N1pHNKy'
    'G^jIemsRIoRUcRzR3!%ELp`vp>Kr@2W-+Rv=(~#fzlnFQBAz&d*RKGhTNg66skr4IvGyr>NTO}*3;4g7_Yq4=5jUU3odZ_xbMP34K=(JAsBi>Y=e@E`4a83Kib{8=SGKI|aIVYeM%CN)h`rPI1IaG>'
    'eY>AZusRvkje}A3(erg#vdGS%VR>lQ28+Vta*BUxulCAQP=^L^N_Lm0g|U0#F>0_XcL3q339t64=ZY5ad7**yTTM`u^~$EOF=iXA4qQ>)iPc%JXl-DD+}DprKH(X`>)mFX{ZX8e#Wq9gl$HB4_hPl4'
    'R)ba5wqnHRF=k2KaT`KLmhGq1$I@0;B)#}6%HP|vK|#aVyacPeC7ry2|4(Dgli)AAIfw;4hk0IB=3kP=yr2$?75UMxf}>sg1<R=P|8%GFXJpgdx@<!g67H}n3J^CquDma(_{ivfMpPZVI~27K>+T1m'
    ')A8Oj;rDp|qUS;6bim9j&L#SO5VK}6;~m(yBOO~-w+$<HNzfz#s=rGfJ7w;&)s(M)KZ5o2urw!V=vVhDc46IyS!G$M=stBfrf@fe^HhZl{x8pM!2$Gy2Elo2UlBs}E%R{7uj;2?-m$4(WuN)1`8x8>'
    'k{!|+9F3b&-=>2&w;`Dv5VpuX9C53uWgYM{B`S5`frtZC6h}<TY87>dVnDTmYQIXvnz2>36;NCoP(I#N#i$6WW`Cg@?GaIUpZ8RDNf|;&5di&hPq#3bC9q$FcE^z)-H^?rZ()BByX@Th^@hAzL!BR2'
    'Fwdr9lDN9yzv1}{=bs__UpEh#r#xW~Bc(Tc@5!?6ys12tJ#j<o2IKhu?!7x(RK1QkL|A)#+52+N!Zt96xgxo2s+VU#KB}ea{(|Bv;v7wN08<M}!Zc}r*y(Z!lv!4vAFWu{R5XIV>Ot@4vqAMUhUH_*'
    '^78@Vbc;e(9gVR%eHAiMQPfnGM`HyAsDt;5nY#Kjt^+@=h5a8=o$UoY!P@Xy+Yxrh8c<2nHYggC&rf(a)6~p>iK!=VT9xXWGN`6HuG@N+u^4lHw+|#Ks?qK-cbr0$No>GTF6+it2_Z!(Lv(4~JCtUR'
    'a!wVv5Nt{hdQSV3Hd$4iqRK;9oieK3GsCg!ucb^}gyke1@<O7<Oy2*F3^Q4ua!app^r~uW6~$0>_4LGKS8A$y7|gbA-5PUIeuwt~h+VK!%bP~TxTo!g=G=mWtqI=`Vh&aZ0_xM9_2$z-y$XrucN?R7'
    '8oYnPC}aY>8HZGDGvrIbJnlOlJz*b5&HWHQxki}5dEFSg33Ci#L|QixSSN@pciABvsHxmxNPXk%u4XMEC0fLF2c>6SH2MMGpX3>fY==DT#A(<;MS1v3e=SBN#R#RUsMqXgc3QpqWg+d9+7-<Dg6!rr'
    'EbawSvS7aJzczf*zSDdUGBJm7n?lRjpUZnoqo|MFsmeE_%AMe+SDn}cI2$X-V>rb@yuJ(X?=c-=V+TRkYt={Lg?0IzKs?)3mjvsJj0IO<ze~cWvhvnNA$2Y$upu8#A66Ga(^c0kd%aHL(^v4^g5qG0'
    '5VkYAx5qrBF5TMd*MHe1?8d_`%Ky0UbD4<pw>AC!W8cR!?6V@0_}bqgRsPz#h46&${>-pY;U;vsuKox|U7lPgDtWv?Rl$_{EsugCyOkyM<V~3k6d;$MFtk=v=A-^pA*4*)s~!$Y4WFbe5ZjxCrbHk`'
    'SJ6#w6-!gE#=ws(&PasiCd|aHmMO({td{4ETkXG9HxHR3wbVbwit8EB=3VgqZnqh&U0zcBVEEagsE}*F`2Iyy_1=a~p1Tl-uoL!AgL^Y;s!OzGiA$0w#@&3UCB%T0(+hS>s9{64u?nBeIy8GsHjvR$'
    'qZ-2NXg|&eI-#ujyil2aKyz4U3+Nu&d05C(;OCj%x9q=SPcid>!0|LKNJ-u^pvZMgT~TSpbBv+sWpc^@T+IBQ!2Zm8K+$cW$c>V?knS&d)qlV-km11PY)4*;a+5NyW$q|j`@SN9nj~dSXJ+2mke^vq'
    '|H-O4H(A?cXWY2q_!6i*Eu4XQ>`u(cyfP`&cwP0UuLV09;tH4LIa|OWJdlVeuub}+o^D6fWW!d~`^@O`=c=HE73Yy(p9w_s%xQ>Q@C<oW0oc2+p}JsHu^=t8i+(3m-*$u}M?u{|MdAfnX!gM$QPzL2'
    '^S*3Pwd$n${n%f@djsrrUDSJS#!9=*o>G1`Z<)EU@30KMj)*6Dlhpl#d7R)X##~U2n$%c!h!kyCx^`dqtIn0qL!PfFrcRl+1%Ex05)b{tXh|dYUQApVDzk0+AJ*p6;$>6uLq|2swER5h$f}Qar5|61'
    '%>xeoT2BZc{rPkKo+--VX-LN<o07bcFBxbZZzPVYua6baEOMNJ`cAm#e-A#DnN!zoUI^#EhL$sDMT;Eh>h`Lg$67?A&tSEA`Q0i|la~6L-P=4J>CD$Kj{N~eMbQQG2hOL{L`m7F@H6#uFfwrCm<y`A'
    'MOEimPz7)mwmN5uvP@^;6&KYlLL~gxQJK!FDpJP#v$8v+&0_HB6r<Tm-7#ZlV#HkUJd%nkPfiG<NhxE=3GdG+8yFNG%pJbL`G=GnPvs;lQDGi6n-RT<4KmAJmj|^t`?#ts33Z_J4%v{9E3f+XZ^E<g'
    '-&?4myLk}#l+heLShF<x)>`smq>GW4VLxVG)yiSTl8hhR_?#IuJsfvm)qRn$Eb3o5o^({$SXZ}d=mQqvzb14aEdV-Z)!Wa!lXo2w^1T_wN6U&U(Z}N)OIbyF0r>9`X!oG7H~NEDoUf(k6&<-f#uwm?'
    'LekzfarJ8G4f$t!%)8>|W#<#gxbCia72P|+*fP3}H>7UgDXj1B-_J^^8cM!#{gQAsV#BMVRXB8Sis)z^^jK6(oL79c<oGfpLOwgtxEL&)Rn5&&%;42uj(8guik9y8{7=F6c<|I1<Zu$>iPZ6y8|RA&'
    '^{9$hLE+N#>RUTx*v(qe4cv_SuZcBuK_TAn=;-F=9?{h8C0V!b{qDRv4pZj$L;o|?Q4ASWHU6RvX)h&J5;E$QXbXF3saLL}c)uaMry?5?GS`Nx$*z35Pq!XB%4!12t{ugkj%bw>;*nD?Zb6pC?dc_t'
    '_J;m3&)YM!6_wDgR9QU~o5D1IA?#p7{g=exPFq(dZw@Wy-vG_nhxy*AJ5l6Vz<dC7*p4}Q&nBq83)W3)_EuP#N##~y^J}3m<jGz3<{j3)*n?Zc*=DRO)myTUKM8$0#rphDm2-nGp<|hzJZ(sxq@_$M'
    'Alu4JfU-h+#NKaWHG}fq33EAgN4lxro~qptrnRh^&R(;iOq*4#CEZ9^)yy?@C-)?0+{2(c{3<x#BHllz9QviuzU+wNAa)8co@2H;B%E&&QuG$&9&SHEOjT@FtcXTbbysGmYS4{7PQNcYkmg+iH{VJN'
    'MdeM}%Q)Ag>TPCExr>XBfl@R5DxG_0m;Ea##lX}x#^BfL?tVoP3i*3qnBN6)pND(=oyhsjjAGeU`xBhzWkrZaxA)nT_hP><j1k}!yQPXaWnxf0C64OdJ7sSi-HYNnX?1J(bUTxDx<TFXJy|NB>N~@#'
    'M!PY2%<K<m^1PcnjBWs)l9>D%^=tAw1{Q_5HPoL?+@q!({K3eR`7$j2q@vm~{H+z<K4aaEsg^neOX@_<sc)vHz6Y-=M<L`cCA*<sJa)jchk^I1f`+m4qV8Etn47|rIgh&Pc$1?IFE@&Bq~Hzop8Yg9'
    '!#dD4s>9dS`=0FI9o#F+*ibai$Z804@Rs)7x`EJ8R+d*6A3ID3p?_og&Ik8yTo5s;m49M9U{DcyP#FBPl99g-e|g{?80%J{1E?piBHCTDjAoDYZv|4vpALU1^haK+x>-U|U|U?C^cs1bQ{mr;&4OCI'
    '{TWfG_7&ah9yJexN{73gV}E2hIi{PvW9kQXyOeTfL2?>0cSPQvqIFJ+?+L`$F~jd#*sg4>Cmpqsjr@YTU5nz$^YV~A)lFCAPZE;Bw7O$!vJY8E8he-zs@wFkzE6Uj?OApKTv5#<p*#|uU(u)1W2&bl'
    'Ar%?*mgg1C#?^mHeJUunEvv>d(Z3BH7v+6IVHo>(<lPxD#PK_>Z-qDuE6;mj4cT6POGa9~NKI9Kf~wYd`gdq)!P#RzuN_tq+w&VYwj|%*kNo)nZ_FfAr*qW1P!xjY-mIKbe?&oY@|x`+-H1Ez`x+Sk'
    '5}jIAC1tGN`4rJD;ja3Ssnt{FV&vZnx4>_`8?o=B=0k|vhOpkG(3ojF|3l?F1z}k^RfL@WZ4%@j{qI0%s~a?=s@$CN|8yT;h{`{%DZXW=hud$;-qM}g4`b}Sklo*n-IJsLWp%wSOArS)hjn9R$gpx!'
    '*Y|OZ8Mo)Xp!=>N^*!@`j!!o(!l)Jcgx8+2%xQ*%un~K`q@I$5kb$0h(i6H_;Q_CI3dv#Z<0NEdOW#)!Q7m&6`(U5avSp`!S6Lb5^UKlirOWCoWxw>6uz6-Rr&T3poN`d-*`e=QVaF{|2Hxy#!Mlcm'
    'FdFqcWrbF+3HM*ncj#P@XSordjq5uk%F20&PsNqXS7Zk=%3yfAi@n@k#RxfdgtMnUgzuG!>6Us-H%iyFBcCcXUaiafU(7Ow)aO@G@BO5@%DvLpN0LXfZVkAttYb*_A%*ud*;QH8rhI!=6^#vbrbpFF'
    'amIdK^`IhbD`!{|*4a>I*pP1D5q~UB9DzLqRuN55)oFg8!K&yRGvA3{O0VfIZbWw+msBGQtK)uMxv<+4Z51=NCCR@Pzb@969{BWn)J*p8_Iu60#6KB*(tcO@@;BlikNz>9-lKc9JCVi5b)#iFDD$v='
    '02cFzz7vPh<)iV3qG=$+MBc_>H9L}xA${gcB;)f!`PqfFr3{{ZKwSUT_}gPq=$u6tIBnHj{F||L$%{|DxE0;(T2w6dT5WDo)$TR*)MfG1cH^Ff&(e1d^mFod{JB_6xL-n+$i4UL;+i{?;rK1+T0W)f'
    'SXBKqMRhNGg#dETjB4ur7(b?a<{sG!uOdD7yDA#WfgR-|<nTGgiHOV+p~SF8yZ4NILh*yDh48ljsItha>N0P~CqudoS48Y)(NUfdFCIzW9{(FumB@>HGUU7pt$9V*U>W}wgtB$<yDo%)(aNlS?QCP{'
    '^kYoL8!vg~w^el_a^5?WpNYL!F(21xrh3|Qz+Cj-m$K?>^eE~!@{<8G<KLBT>26Ix-_=5?{{M2tPq+'
)


def mercator(lat, lon):
    return np.radians(lon), np.log(np.tan(np.pi / 4 + np.radians(lat) / 2))


def preparar_mapa(p, k):
    p['imatge'], p['mida'] = np.zeros((16, 9, 3), np.uint8), (W, H)        # el mapa es dibuixa al primer fotograma
    p['cara'], p['cx'], p['cx2'], p['cy'], p['enquadrament'] = None, .5, .5, .5, 'ple'


def dibuixar_mapa(p):
    """Dibuixa el mapa fosc (un cop) i calcula la ruta en pixels de pantalla."""
    import base64, zlib
    (na, la, lo), (nb, lb, lob) = p['mapa']['de'], p['mapa']['a']
    (xa, ya), (xb, yb) = mercator(float(la), float(lo)), mercator(float(lb), float(lob))
    e = min(540 / max(abs(yb - ya), 1e-6), 620 / max(abs(xb - xa), 1e-6), 5200)        # pixels per radian
    mx, my, M = (xa + xb) / 2, (ya + yb) / 2, 90            # M: marge per al moviment de camera
    pan = lambda x, y: (W / 2 + (x - mx) * e, 755 - (y - my) * e)
    g = np.frombuffer(zlib.decompress(base64.b85decode(GEO)), '<i2').astype(np.int64)
    terra, mar, ratlles, i = [], [], [], 0
    while i < len(g):
        t, n = int(g[i]), int(g[i + 1])
        c = np.cumsum(g[i + 2:i + 2 + 2 * n].reshape(-1, 2), 0) / 100
        x, y = pan(*mercator(c[:, 1], c[:, 0]))
        (terra, mar, ratlles)[t].append(np.round((np.stack([x, y], 1) + M) * 16).astype(np.int32))
        i += 2 + 2 * n
    h, w = H + 2 * M, W + 2 * M
    im = np.empty((h, w, 3), np.uint8)
    im[:] = (20, 13, 8)
    for v in range(-180, 181, 5):          # quadricula molt suau
        x = int(pan(np.radians(v), 0)[0] + M)
        cv2.line(im, (x, 0), (x, h), (30, 21, 14), 1, cv2.LINE_AA)
        if abs(v) < 80:
            y = int(pan(0, mercator(v, 0)[1])[1] + M)
            cv2.line(im, (0, y), (w, y), (30, 21, 14), 1, cv2.LINE_AA)
    costa = np.zeros((h // 4, w // 4), np.uint8)
    cv2.polylines(costa, [c // 4 for c in terra], True, 255, 2, cv2.LINE_AA, 4)
    costa = cv2.resize(cv2.GaussianBlur(costa, (0, 0), 5), (w, h), interpolation=cv2.INTER_LINEAR)
    im = cv2.add(im, cv2.multiply(tres(costa), np.array(BLAU[::-1] + (0,), float) * .55 / 255))
    for c in terra:
        cv2.fillPoly(im, [c], (58, 41, 28), cv2.LINE_AA, 4)
    for c in mar:
        cv2.fillPoly(im, [c], (20, 13, 8), cv2.LINE_AA, 4)
    cv2.polylines(im, ratlles, False, (92, 70, 52), 2, cv2.LINE_AA, 4)
    cv2.polylines(im, terra, True, (150, 112, 62), 2, cv2.LINE_AA, 4)
    A, B = np.array(pan(xa, ya)), np.array(pan(xb, yb))
    d = B - A
    C = (A + B) / 2 + np.array([d[1], -d[0]]) * (-.2 if d[1] < 0 else .2)              # corba cap a l'esquerra
    t = np.linspace(0, 1, 121)[:, None]
    p['ruta'] = (1 - t) ** 2 * A + 2 * t * (1 - t) * C + t ** 2 * B
    p['noms'] = []
    for nom, q in ((na, A), (nb, B)):
        L, fo = Image.new('RGBA', (W, H)), lletra('Titol', 88)
        ll = fo.getlength(nom.upper())
        dreta = q[0] + 44 + ll < W - 60
        ImageDraw.Draw(L).text((q[0] + (44 if dreta else -44), q[1]), nom.upper(), font=fo, fill=BLANC + (255,), anchor='lm' if dreta else 'rm')
        p['noms'].append(np.array(ombra(L)))
    p['imatge'], p['marge'] = im, M


def quadre_mapa(p, a, f, nf):
    """La ruta avanca fins al 62% del pla; en arribar, salta el nom de la ciutat i una ona."""
    if 'ruta' not in p:
        dibuixar_mapa(p)
    a = p['imatge']
    M, u, s = p['marge'], f / nf, f / FPS
    z = 1.0 + .07 * u                       # la camera s'hi acosta a poc a poc
    P = p['ruta']
    v = min(1.0, max(0.0, (u - .10) / .52))
    v = v * v * (3 - 2 * v)
    cap = np.array([np.interp(v, np.linspace(0, 1, len(P)), P[:, j]) for j in (0, 1)])
    centre = P[0] * (1 - v) + P[-1] * v     # el punt fix del zoom viatja amb la ruta
    im = cv2.warpAffine(a, np.float32([[z, 0, centre[0] * (1 - z) - M * z], [0, z, centre[1] * (1 - z) - M * z]]), (W, H), flags=cv2.INTER_CUBIC)
    T = lambda q: (np.asarray(q) - centre) * z + centre
    px = lambda q: tuple(int(round(c * 16)) for c in T(q))
    fet = np.vstack([P[:int(v * (len(P) - 1)) + 1], cap])
    linia = np.round(T(fet) * 16).astype(np.int32)
    blau = BLAU[::-1]
    llum = np.zeros((H // 4, W // 4, 3), np.uint8)
    cv2.polylines(llum, [linia // 4], False, blau, 4, cv2.LINE_AA, 4)
    cv2.circle(llum, tuple(c // 4 for c in px(cap)), 9 * 16, blau, -1, cv2.LINE_AA, 4)
    llum = cv2.GaussianBlur(llum, (0, 0), 7)
    im = cv2.add(im, cv2.resize(llum, (W, H), interpolation=cv2.INTER_LINEAR))
    cv2.polylines(im, [np.round(T(P[::4]) * 16).astype(np.int32)], False, (120, 92, 60), 2, cv2.LINE_AA, 4)
    cv2.polylines(im, [linia], False, blau, 9, cv2.LINE_AA, 4)
    arriba = s - .62 * nf / FPS
    for q, t0 in ((P[0], s), (P[-1], arriba)):
        if t0 < 0:
            cv2.circle(im, px(q), 9 * 16, (150, 112, 62), -1, cv2.LINE_AA, 4)
            continue
        r = min(1.0, t0 / .7)
        if r < 1:                            # ona
            capa_ = im.copy()
            cv2.circle(capa_, px(q), int((20 + 90 * (1 - (1 - r) ** 2)) * 16), blau, 5, cv2.LINE_AA, 4)
            im = cv2.addWeighted(capa_, 1 - r, im, r, 0)
        cv2.circle(im, px(q), 19 * 16, blau, -1, cv2.LINE_AA, 4)
        cv2.circle(im, px(q), 9 * 16, (255, 255, 255), -1, cv2.LINE_AA, 4)
    if v < 1:
        cv2.circle(im, px(cap), 13 * 16, (255, 255, 255), -1, cv2.LINE_AA, 4)
    im = cv2.multiply(im, VINYETA, scale=1 / 255)
    for L, q, t0 in ((p['noms'][0], P[0], s), (p['noms'][1], P[-1], arriba)):
        if t0 >= 0:
            g, c = 1 + .12 * max(0.0, 1 - t0 / .16) ** 2, T(q)                         # el nom creix des del punt
            L = cv2.warpAffine(L, np.float32([[g, 0, c[0] - g * q[0]], [0, g, c[1] - g * q[1]]]), (W, H))
            im = posar_capa(im, L, min(1.0, .3 + t0 / .15))
    return im


# ----------------------------------------------------------------------------------------
#  AVIONETA:  {"diu": "...", "pancarta": "25 YEARS OF THUNDERDOME - SEE YOU IN 2017 !"}
#  Una avioneta creua el cel damunt del public arrossegant la pancarta. L'ultima part (despres del guio) queda llegible al mig.
# ----------------------------------------------------------------------------------------
def preparar_pancarta(p, k):
    p['imatge'], p['mida'] = np.zeros((16, 9, 3), np.uint8), (W, H)        # es dibuixa al primer fotograma
    p['cara'], p['cx'], p['cx2'], p['cy'], p['enquadrament'] = None, .5, .5, .5, 'ple'


def dibuixar_avio(ample_):
    """Avioneta d'ala alta mirant a l'esquerra, dibuixada al triple i reduida. Torna BGRA."""
    e = 3 * ample_ / 400
    im = np.zeros((int(200 * e), int(400 * e), 4), np.uint8)
    pt = lambda q: np.round(np.array(q, float) * e * 16).astype(np.int32)
    pol = lambda q, c: cv2.fillPoly(im, [pt(q)], c + (255,), cv2.LINE_AA, 4)
    lin = lambda a, b, c, g: cv2.line(im, tuple(int(v) for v in pt(a)), tuple(int(v) for v in pt(b)), c + (255,), max(1, int(g * e)), cv2.LINE_AA, 4)
    blanc, ombra_, blau, fosc, vidre = (246, 240, 234), (176, 160, 146), BLAU[::-1], (52, 38, 28), (112, 84, 56)
    pol([(316, 92), (352, 34), (376, 34), (380, 96)], blau)                                  # timo
    pol([(306, 98), (330, 90), (392, 92), (392, 100), (330, 104)], ombra_)                   # estabilitzador
    lin((128, 124), (106, 162), ombra_, 6)
    lin((150, 124), (150, 160), ombra_, 5)
    lin((344, 108), (354, 124), ombra_, 4)
    pol([(34, 92), (48, 80), (92, 76), (122, 50), (196, 50), (232, 76), (384, 90), (384, 100), (240, 124), (150, 130), (72, 126), (40, 116)], blanc)
    pol([(36, 108), (60, 104), (240, 104), (384, 95), (384, 100), (240, 124), (150, 130), (72, 126), (40, 116)], ombra_)
    pol([(38, 101), (70, 97), (240, 97), (384, 92), (384, 96), (240, 105), (70, 105), (38, 108)], blau)
    pol([(98, 78), (125, 55), (142, 55), (142, 80)], vidre)
    pol([(148, 55), (178, 55), (186, 80), (148, 80)], vidre)
    pol([(184, 56), (196, 56), (222, 80), (193, 80)], vidre)
    lin((160, 112), (178, 50), ombra_, 4)                                                    # puntal
    pol([(100, 42), (112, 34), (222, 38), (232, 46), (222, 52), (108, 52)], blanc)           # ala
    pol([(100, 44), (232, 46), (222, 52), (108, 52)], ombra_)
    for x, y, r in ((104, 164, 15), (150, 162, 13), (356, 127, 6)):
        cv2.circle(im, tuple(int(v) for v in pt((x, y))), int(r * e * 16), fosc + (255,), -1, cv2.LINE_AA, 4)
        cv2.circle(im, tuple(int(v) for v in pt((x, y))), int(r * .4 * e * 16), ombra_ + (255,), -1, cv2.LINE_AA, 4)
    pol([(24, 96), (36, 88), (36, 112), (24, 104)], fosc)
    return cv2.resize(im, (ample_, ample_ // 2), interpolation=cv2.INTER_AREA)


def dibuixar_pancarta(p):
    r = np.random.default_rng(7)
    # cel de capvespre amb nuvols (gran, per poder-lo moure)
    w = W + 500
    y = np.linspace(0, 1, H)
    cel = np.stack([np.interp(y, (0, .32, .62, .78, 1), v) for v in ((44, 92, 176, 196, 60), (24, 54, 112, 132, 34), (12, 28, 62, 92, 20))], 1)
    n = np.zeros((H // 4, w // 4), np.float32)
    for m, f in ((5, .5), (10, .28), (22, .14), (46, .08)):
        n += f * cv2.resize(r.random((m * 3, m), np.float32), (w // 4, H // 4), interpolation=cv2.INTER_CUBIC)
    n = cv2.GaussianBlur(n, (0, 0), 2)
    n = np.clip((n - np.percentile(n, 45)) / (np.percentile(n, 98) - np.percentile(n, 45)), 0, 1)
    n = cv2.resize(n * n * (3 - 2 * n), (w, H), interpolation=cv2.INTER_CUBIC)[..., None] * np.interp(y, (0, .15, .6, .75), (.5, .8, .55, 0))[:, None, None]
    im = cel[:, None, :] * (1 - n * .55) + np.array([226, 178, 142]) * n * .55
    im += r.normal(0, 1.2, (H, w, 1))                         # trenca les franges del degradat
    p['cel'] = np.clip(im, 0, 255).astype(np.uint8)
    # public: tres files de siluetes amb bracos amunt
    p['gent'] = []
    for base, mida, color, dens in ((1395, 30, (112, 70, 34), 34), (1470, 46, (62, 36, 18), 24), (1600, 78, (22, 13, 8), 15)):
        L = np.zeros((H - 1100, W + 120, 4), np.uint8)
        c = color + (255,)
        for x in np.linspace(-20, W + 140, dens) + r.normal(0, mida * .3, dens):
            h = base - 1100 + r.normal(0, mida * .35)
            q = lambda a, b: (int((x + a * mida) * 16), int((h + b * mida) * 16))
            cv2.circle(L, q(0, 0), int(mida * .5 * 16), c, -1, cv2.LINE_AA, 4)
            cv2.ellipse(L, (int(x), int(h + mida * 1.75)), (int(mida * 1.08), int(mida * 1.15)), 0, 180, 360, c, -1, cv2.LINE_AA)
            cv2.rectangle(L, (int(x - mida * 1.08), int(h + mida * 1.74)), (int(x + mida * 1.08), H), c, -1)
            for s in (-1, 1):
                if r.random() < .42:                           # brac: espatlla, colze, ma
                    ox, my = s * (1.15 + r.random() * .3), -1.5 - r.random() * .8
                    g = max(2, int(mida * .34))
                    cv2.line(L, q(s * .85, 1.15), q(ox, .1), c, g, cv2.LINE_AA, 4)
                    cv2.line(L, q(ox, .1), q(ox - s * .25, my), c, max(2, int(g * .82)), cv2.LINE_AA, 4)
                    cv2.circle(L, q(ox - s * .25, my), int(mida * .23 * 16), c, -1, cv2.LINE_AA, 4)
        cv2.rectangle(L, (0, int(base - 1100 + mida * 2.9)), (W + 120, H), c, -1)
        p['gent'].append(L)
    # tira: avio + corda + lletres + manega de la cua
    text = p['pancarta'].upper()
    tros = text.split(' - ')[-1]
    mida = 150
    while lletra('Titol', mida).getlength(tros) + 7 * len(tros) > 900:
        mida -= 2
    fo, h, x = lletra('Titol', mida), 420, 640
    pos = []
    for i, ch in enumerate(text):
        if i == len(text) - len(tros):
            ini = x
        pos.append((x, ch))
        x += fo.getlength(ch) + 7
    fi = x
    L = Image.new('RGBA', (int(fi) + 260, h))
    d = ImageDraw.Draw(L)
    a0, a1 = h // 2 - int(mida * .40), h // 2 + int(mida * .40)
    d.line((350, h // 2, 560, h // 2), fill=(214, 226, 240, 255), width=3)
    d.line((560, h // 2, 625, a0), fill=(214, 226, 240, 255), width=3)
    d.line((560, h // 2, 625, a1), fill=(214, 226, 240, 255), width=3)
    d.line((625, a0 - 4, 625, a1 + 4), fill=(214, 226, 240, 255), width=7)
    for yy in (a0 + 10, h // 2, a1 - 10):                      # cintes que uneixen les lletres
        d.line((625, yy, fi + 6, yy), fill=(190, 206, 226, 120), width=3)
    for xx, ch in pos:
        d.text((xx, h // 2), ch, font=fo, fill=BLANC + (255,), anchor='lm')
    d.line((fi + 6, a0 - 4, fi + 6, a1 + 4), fill=(214, 226, 240, 255), width=7)
    d.polygon([(fi + 10, a0), (fi + 150, h // 2 - 34), (fi + 205, h // 2 - 30), (fi + 205, h // 2 + 22), (fi + 150, h // 2 + 30), (fi + 10, a1)], fill=BLAU + (255,))
    d.polygon([(fi + 62, a0 + 9), (fi + 96, a0 + 17), (fi + 96, a1 - 13), (fi + 62, a1 - 8)], fill=BLANC + (255,))
    t = np.array(L)[..., [2, 1, 0, 3]]
    av = dibuixar_avio(360)
    y0 = h // 2 - 88
    zona = t[y0:y0 + 180, 0:360]
    m = av[..., 3:] / 255
    zona[:] = np.where(av[..., 3:] > 0, np.concatenate([av[..., :3] * m + zona[..., :3] * (1 - m), np.maximum(av[..., 3:], zona[..., 3:])], 2), zona).astype(np.uint8)
    t[..., :3] = (t[..., :3] * (t[..., 3:] / 255)).astype(np.uint8)        # premultiplicat: vores netes en deformar
    p['tira'], p['final'] = t, (ini + fi) / 2


def barrejar(im, L):
    """Posa una capa BGRA premultiplicada damunt la imatge."""
    return cv2.add(cv2.multiply(im, 255 - tres(np.ascontiguousarray(L[..., 3])), scale=1 / 255), np.ascontiguousarray(L[..., :3]))


def quadre_pancarta(p, a, f, nf):
    if 'tira' not in p:
        dibuixar_pancarta(p)
    s, u = f / FPS, f / nf
    dx = 60 + 330 * u                                          # el cel es mou poc: dona profunditat
    im = p['cel'][:, int(dx):int(dx) + W + 1]
    im = cv2.warpAffine(im, np.float32([[1, 0, -(dx % 1)], [0, 1, 0]]), (W, H))
    T, t0 = p['tira'], .70                                      # al 70% del pla ja es llegeix sencera l'ultima part
    v = min(1.0, u / t0)
    v = 1.16 * v if v < .7 else 1.16 * .7 + .188 * (1 - ((1 - v) / .3) ** 1.85)     # velocitat constant i frenada suau
    ini, fi = -430.0, p['final'] - W / 2
    cam = ini + (fi - ini) * v + 26 * max(0.0, u - t0) / (1 - t0)
    y0, h = 440, 520
    X, Y = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(h, dtype=np.float32))
    q = X[0] + cam
    ona = np.clip((q - 380) / 900, 0, 1) * (15 * np.sin(q / 118 - s * 7.5) + 6 * np.sin(q / 53 - s * 11)) + 5 * np.sin(s * 2.1)
    pend = -.045 * (X[0] - W / 2)
    capa_ = cv2.remap(T, X + cam, (Y - h / 2 - ona - pend + T.shape[0] / 2).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    llum = 1 + .10 * np.clip((q - 600) / 300, 0, 1) * (np.cos(q / 118 - s * 7.5) - 1)          # plecs de la tela
    capa_[..., :3] = (capa_[..., :3] * llum[None, :, None]).astype(np.uint8)
    om = cv2.GaussianBlur(cv2.resize(capa_[..., 3], (W // 4, h // 4)), (0, 0), 5)              # ombra suau per separar-la del cel
    om = cv2.convertScaleAbs(cv2.resize(om, (W, h)), alpha=.5)
    zona = cv2.multiply(im[y0:y0 + h], 255 - tres(om), scale=1 / 255)
    im[y0:y0 + h] = barrejar(zona, capa_)
    px = 23 - cam                                              # helice
    if -60 < px < W + 60:
        c = im.copy()
        cv2.ellipse(c, (int(px), int(y0 + h / 2 + 2 + 5 * np.sin(s * 2.1) - .045 * (px - W / 2))), (6, 46), 0, 0, 360, (236, 226, 214), -1, cv2.LINE_AA)
        im = cv2.addWeighted(c, .38 + .14 * (f % 2), im, .62 - .14 * (f % 2), 0)
    for j, L in enumerate(p['gent']):                          # el public salta, cada fila al seu ritme
        b = abs(np.sin(s * np.pi * 2.6 + j * 1.1)) * (5, 8, 13)[j]
        M = np.float32([[1, 0, -30 - (6, 14, 28)[j] * u], [0, 1, -b]])
        im[1100:] = barrejar(im[1100:], cv2.warpAffine(L, M, (W, H - 1100), borderMode=cv2.BORDER_REPLICATE))
    return cv2.multiply(im, VINYETA, scale=1 / 255)


# ----------------------------------------------------------------------------------------
#  OUS:  {"diu": "...", "clip": {...}, "ous": 4}      -> uns quants ous volen cap a la camera i s'hi esclafen, damunt del clip
# ----------------------------------------------------------------------------------------
def dibuixar_ous(p):
    r = np.random.default_rng(11 + p['n'])
    N, S = max(1, min(8, int(p['ous']))), 900
    # ou sencer, amb volum
    e = np.zeros((420, 420, 4), np.uint8)
    y, x = np.mgrid[0:420, 0:420].astype(np.float32)
    ry = np.where(y < 230, 175, 140)
    d = ((x - 210) / 128) ** 2 + ((y - 230) / ry) ** 2
    llum = np.clip(1.06 - .5 * (((x - 160) / 260) ** 2 + ((y - 150) / 300) ** 2), .45, 1.03)[..., None]
    e[..., :3] = np.clip(np.array([196, 222, 240]) * llum, 0, 255)
    e[..., 3] = np.clip((1 - d) * 60, 0, 1) * 255
    p['ou'] = e
    llocs = [(300, 520), (790, 760), (520, 1010), (820, 380), (230, 900), (600, 640), (900, 1060), (420, 330)]
    p['taques'] = []
    for k in range(N):
        def forma(R, puntes, lluny, fi=.17):
            t = np.linspace(0, 2 * np.pi, 720, endpoint=False)
            q = R * (1 + sum(fi / j * np.sin(j * t + r.uniform(0, 6.3)) for j in (2, 3, 5, 7)))
            for c in r.uniform(0, 2 * np.pi, puntes):
                a = np.abs((t - c + np.pi) % (2 * np.pi) - np.pi)
                q += R * r.uniform(.25, lluny) * np.exp(-(a / r.uniform(.05, .13)) ** 2)
            q = np.minimum(q, 425 + 12 * np.sin(t * 9))
            return np.stack([S / 2 + q * np.cos(t), S / 2 + q * np.sin(t)], 1)
        clara, rovell, closca = (np.zeros((S, S), np.uint8) for _ in range(3))
        cv2.fillPoly(clara, [np.int32(forma(215, 9, .6) * 16)], 255, cv2.LINE_AA, 4)
        for _ in range(26):
            a, l = r.uniform(0, 6.3), r.uniform(270, 430)
            cv2.circle(clara, (int(S / 2 + l * np.cos(a)), int(S / 2 + l * np.sin(a))), int(r.uniform(4, 17)), 255, -1, cv2.LINE_AA)
        cv2.fillPoly(rovell, [np.int32((forma(98, 5, .6, .3) + r.uniform(-35, 35, 2)) * 16)], 255, cv2.LINE_AA, 4)
        L = np.zeros((S, S, 4), np.float32)
        gruix = cv2.GaussianBlur(clara, (0, 0), 16).astype(np.float32) / 255                      # relleu: la vora fa ombra i la carena brilla
        rel = np.clip((np.roll(gruix, 7, 0) - np.roll(gruix, -7, 0) + np.roll(gruix, 7, 1) - np.roll(gruix, -7, 1)) * 1.5, -1, 1)
        L[..., :3] = np.clip(np.array([226, 240, 244]) - 95 * np.clip(rel, 0, 1)[..., None] + 40 * np.clip(-rel, 0, 1)[..., None], 0, 255)
        L[..., 3] = clara * (.50 + .40 * np.clip(np.abs(rel) * 1.6, 0, 1))
        g2 = cv2.GaussianBlur(rovell, (0, 0), 12).astype(np.float32) / 255
        re2 = np.clip((np.roll(g2, 6, 0) - np.roll(g2, -6, 0) + np.roll(g2, 6, 1) - np.roll(g2, -6, 1)) * 1.6, -1, 1)
        col = np.clip(np.array([10, 158, 252]) + np.array([40, 60, 20]) * np.clip(-re2, 0, 1)[..., None] - np.array([5, 70, 60]) * np.clip(re2, 0, 1)[..., None], 0, 255)
        m = (rovell / 255.)[..., None]
        L[..., :3], L[..., 3] = L[..., :3] * (1 - m) + col * m, np.maximum(L[..., 3], rovell * .97)
        for _ in range(9):                                       # trossos de closca
            a, l, s = r.uniform(0, 6.3), r.uniform(90, 330), r.uniform(18, 46)
            c = np.array([S / 2 + l * np.cos(a), S / 2 + l * np.sin(a)])
            q = c + np.stack([np.cos(np.linspace(0, 5.2, 5)), np.sin(np.linspace(0, 5.2, 5))], 1) * s * r.uniform(.5, 1.1, (5, 1))
            closca[:] = 0
            cv2.fillPoly(closca, [np.int32(q * 16)], 255, cv2.LINE_AA, 4)
            m = (closca / 255.)[..., None]
            L[..., :3], L[..., 3] = L[..., :3] * (1 - m) + np.array([178, 206, 226]) * r.uniform(.82, 1.05) * m, np.maximum(L[..., 3], closca)
        L[..., :3] = np.clip(L[..., :3], 0, 255) * L[..., 3:] / 255
        x0, y0 = llocs[k]
        regalims = [(r.uniform(-120, 120), r.uniform(9, 17), r.uniform(150, 330)) for _ in range(4)]
        p['taques'].append(dict(im=L.astype(np.uint8), x=x0, y=y0, mida=r.uniform(.74, 1.0), gir=r.uniform(0, 360), de=r.uniform(-260, 260), t=(k + .55) / (N + .35), reg=regalims))


def enganxar(im, L, M):
    """Enganxa una capa premultiplicada, transformada per M, nomes a la zona on cau."""
    h, w = L.shape[:2]
    q = np.array([[0, 0, 1], [w, 0, 1], [0, h, 1], [w, h, 1]]) @ np.float64(M).T
    x0, y0 = np.maximum(np.floor(q.min(0)).astype(int), 0)
    x1, y1 = np.minimum(np.ceil(q.max(0)).astype(int) + 1, (W, H))
    if x1 <= x0 or y1 <= y0:
        return
    M = np.float64(M).copy()
    M[:, 2] -= (x0, y0)
    c = cv2.warpAffine(L, M, (int(x1 - x0), int(y1 - y0)), flags=cv2.INTER_LINEAR)
    im[y0:y1, x0:x1] = barrejar(np.ascontiguousarray(im[y0:y1, x0:x1]), c)


def tirar_ous(p, im, f, nf):
    if 'taques' not in p:
        dibuixar_ous(p)
    im = np.ascontiguousarray(im)
    vol, cops = 9, [int(t['t'] * nf) for t in p['taques']]
    for t, c in zip(p['taques'], cops):                          # cop: la camera tremola
        if 0 <= f - c < 7:
            a = 20 * (1 - (f - c) / 7)
            im = cv2.warpAffine(im, np.float32([[1.02, 0, -W * .01 + a * np.sin(f * 2.4)], [0, 1.02, -H * .01 + a * np.cos(f * 3.1)]]), (W, H), borderMode=cv2.BORDER_REPLICATE)
    for t, c in zip(p['taques'], cops):
        if f >= c:
            s = f - c
            z = t['mida'] * (.62 + .38 * min(1, (s + 1) / 3)) * (1 + .03 * min(1, s / 40))
            cau = 46 * (1 - np.exp(-s / 45))
            for dx, g, l in t['reg']:                             # regalims que baixen a poc a poc
                ll = l * (1 - np.exp(-max(0, s - 4) / 38))
                if ll > 12:
                    X, Y0 = int(t['x'] + dx), int(t['y'] + 120 * z)
                    a, b, q0, q1 = max(0, X - 40), min(W, X + 40), Y0, min(H, int(Y0 + ll + cau + 40))
                    zona = im[q0:q1, a:b]
                    m = np.zeros(zona.shape[:2], np.uint8)
                    cv2.line(m, (X - a, 0), (X - a, int(ll + cau)), 150, int(g), cv2.LINE_AA)
                    cv2.circle(m, (X - a, int(ll + cau)), int(g * .95), 205, -1, cv2.LINE_AA)
                    zona[:] = cv2.add(cv2.multiply(zona, 255 - tres(m), scale=1 / 255), cv2.multiply(np.full_like(zona, (222, 238, 242)), tres(m), scale=1 / 255))
            M = cv2.getRotationMatrix2D((450, 450), t['gir'], z)
            M[:, 2] += (t['x'] - 450, t['y'] + cau - 450)
            enganxar(im, t['im'], M)
        elif f >= c - vol:                                       # l'ou ve volant
            u = (f - (c - vol)) / vol
            z = .10 + .95 * u ** 2.2
            M = cv2.getRotationMatrix2D((210, 210), 40 * f, z)
            X = t['x'] + t['de'] * (1 - u)
            Y = t['y'] + 420 * (1 - u) - 330 * np.sin(np.pi * u) * (1 - u * .4)
            M[:, 2] += (X - 210, Y - 210)
            e = p['ou'].copy()
            e[..., :3] = (e[..., :3] * (e[..., 3:] / 255)).astype(np.uint8)
            enganxar(im, cv2.GaussianBlur(e, (0, 0), 3 + 5 * u), M)
    return im


print("Preparant clips...", flush=True)
for k, p in enumerate(PLANS):
    if p.get('negre'):
        continue
    print(f" - pla {p['n']}", flush=True)
    (preparar_mapa if p.get('mapa') else preparar_pancarta if p.get('pancarta') else preparar_foto if p.get('foto') else preparar_clip)(p, k)
    if 'mida' not in p:
        continue
    vertical = p['mida'][0] / p['mida'][1] < 0.7
    p['ple'] = (p.get('enquadrament') == 'ple') if p.get('enquadrament') else (vertical or k in I_DROPS)
    if 'targeta' in p:
        continue
    amp = max(W / p['mida'][0], (H if p['ple'] else AMPLE_H) / p['mida'][1])
    if amp > 2.2 and p['epoca'] != 'arxiu':
        avis(f"pla {p['n']}: l'original es petit ({p['mida'][0]:.0f}x{p['mida'][1]:.0f}) i es veura tou; busca'l en mes qualitat o posa-hi epoca arxiu")
bons = [p for p in PLANS if 'mida' in p and not p.get('mapa') and not p.get('pancarta')]
fluixos = [p['n'] for p in bons if p['epoca'] != 'arxiu' and p.get('original', 9999) <= 640 and p['clip']['url'].startswith('http')]
if len(fluixos) > max(3, .15 * len(PLANS)) and not CFG.get('permet_baixa'):
    fatal(f"YouTube ha donat {len(fluixos)} plans a 360p i sortiria borros: NO el munto. Els clips bons ja estan guardats; "
          "torna-ho a executar d'aqui a unes hores i nomes baixara els que falten")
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


# emojis que es poden posar al text gran (Noto Color Emoji): la lletra del titol no en porta
EMOJIS = {
    '🔄': 'iVBORw0KGgoAAAANSUhEUgAAAHkAAAB5CAMAAAAqJH57AAABgFBMVEWLrr75+flCdoekyNUAAADf5+tUg5SgvcuVtsXL2uHo7/E0W2kKERNqlqYZLDMsNzxGWGAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAC4dZP9AAAAgHRSTlP+////AP///////8ci/2BQgAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAJeGP90AAAM5SURBVHjaxdvrcuwgCABgXNeCdrun7/+0J8neEzDYiDDTP512vuKqQVLhPMcvjImf0xzf19mE6esfjIu7fVnkkfCDPl1mGcbG1y3rSf4dLN+TvsLolAFu8vdWJoxLkO1wn+CycuMraKD87k7x/H4sISTsLJ9l+Jl0DEuQmbyGH0nf4ZDN5MjLDzgkK3mbMn7AdvI2ZfqAB8r4CZvJtAebyVgf6mHyanKZyts9ZAWPyBmBgwfkTDxsL0uwuYwSbC3LsLUsw8ZyBQ7FUq7BIUQ7uQ6roqS8U8AxTwzqAN/5TG11WC94KZ2oUe4FV2xe7giLM5KV+8JCtcrKpbMcEinl0D0KeclM1qycDOiskjEMoPlVZUJH1U5iQa9mmbR7ovl4S7IJTSq5RidF7CYtyzKt61dgriddkSVaXYdRqiVdkwW6oQLMlRKuKvN0S+2Z5DVdl1m6RSZ5uHmZanRTvb0e7x2ZClboJhnF2S3VJBW67YwhftCsnD9+BA/JSfqg5eezSLfJWfrlSh2WBfqQXFTVkEDvyTgNWXmOGBZhclfrsFeRjnqZVlOJyh/kt4c5quUcqnRVRq5kRK2ctgsocwt6t+rFDa2VeVovb+msXsCROS+1VPrxky6k3zoYuumM8aJzSplaNq0t3XSiywe2y/VOWJpON4c26je67O+e+UgbSi5D5oWd207udER+r4DK3lOSjjTAUu1AlXcqg/UUS8dk/i/n5Xwg6aTs0ShPsXRM5mih6i37fY4mmaHVnTj1gBdlU0yq9LkmpuoduLpDLMnZq1th0I1b06IcgzEtn+iSMS3LZNyZqpxioy1dOz9b0EV3cjdYWkHZM8hucv8BT1q5O41qmWlq9YH35dv/KfWHNXI/G6FVnk8XpTOslZcXljnnv/V42UatXv5jA0zsEHeXpWccgpOM4CQjOMkITjKCk4zgJCM4yQhOMoKTjOAkIzjJCE4ygpOM4CQjDJaj8o1tf/l+8kYYL1NUdIQfdxMm+QfA4z7GJJ/A4zrGIn/B+MsvN3ko/YQX+XT6GfwZv2SPgPO3Dzzd+Ln6yNMtJ5+k55td54uHvNxmO1+GZ32/wTfFdaj9urXoE/8BNX0xj67qrBEAAAAASUVORK5CYII=',
    '💭': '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',
    '🦄': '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',
    '🤡': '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',
}


def emoji(c, mida):
    import base64
    import io
    im = Image.open(io.BytesIO(base64.b64decode(EMOJIS[c]))).convert('RGBA')
    return im.resize((int(mida * .82), int(mida * .82)), Image.LANCZOS)


def llarg_de(f, t):
    return f.size * .88 if t in EMOJIS else f.getlength(t)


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
    return sum(llarg_de(f, t.replace('~', ' ')) for w in l for t, _ in w) + f.getlength(' ') * (len(l) - 1)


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
        if t in EMOJIS:
            e = emoji(t, f.size)
            im.alpha_composite(e, (int(x), int(y - e.height / 2)))
            continue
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
                    x += llarg_de(f, t)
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
    if p.get('mapa'):
        return quadre_mapa(p, a, f, nf)
    if p.get('pancarta'):
        return quadre_pancarta(p, a, f, nf)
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
    im = cv2.LUT(im, LUT[ep])
    if p.get('ous'):
        im = tirar_ous(p, im, f, nf)
    return cv2.multiply(im, VINYETA, scale=1 / 255)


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
        amp = 640 if any(p.get('follow') == 'petit' for p in PLANS) else 980          # "follow": "petit" = el protagonista es la pregunta
        st = st.resize((amp, round(st.height * amp / st.width)), Image.LANCZOS)
        FOLLOW = Image.new('RGBA', (W, H))
        FOLLOW.alpha_composite(st, ((W - amp) // 2, 1275 - st.height // 2))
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
