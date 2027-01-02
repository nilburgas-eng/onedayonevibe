import os, json, re, subprocess, shutil, time
import requests
try:
    from portada import genera_portades, separa_titol_event
except Exception as _e:      # si falta portada.py al repo, el video es fa igualment sense portada
    print(f"AVIS: no es pot carregar portada.py ({_e}); no es generara la portada")
    def genera_portades(*a, **k):
        return []
    def separa_titol_event(t):
        return (t, "")
PORTADA_SRCS = {}            # numero -> (video, t_ini, t_fi): d'on es treu el fotograma de la portada

OUTPUT = os.path.expanduser("~/output")
FONTS  = os.path.expanduser("~/fonts")
os.makedirs(OUTPUT, exist_ok=True)
os.makedirs(FONTS, exist_ok=True)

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

SET_URL      = os.environ.get('SET_URL', '').strip()
DJ           = os.environ.get('DJ', '')
COMPTE       = "@onedayonevibe"
SUBTITOL          = "Hard Dance"   # subtitol sota l'@ al final del video (abans: "Electronic Vibes Daily")
TOP_N        = 5
DURADA_CLIP  = 10
DURADA_OUTRO = 2.0
FADE_DURADA  = 0.3
PADDING      = 2.0   # marge de seguretat al baixar cada tram exacte

# Limits de temps (segons): cada clip dura uns 10 s, aixi que tot el que passi d'aqui vol dir que alguna cosa s'ha encallat
TIMEOUT_BAIXADA = 480    # baixar un tram de YouTube (per intent)
TIMEOUT_CLIP    = 600    # codificar un clip
TIMEOUT_FINAL   = 1200   # muntatge final

# Qualitat: els clips intermedis es guarden gairebe sense perdua (crf 12) i el video final es codifica una sola vegada mes (crf 16)
# Qualitat maxima (el temps no importa): els clips intermedis es guarden gairebe sense perdua (crf 10, preset slow, audio PCM sense comprimir)
# i el video final es codifica una sola vegada mes (crf 14, preset slow, audio AAC 320k).
VIDEO_OPTS = "-c:v libx264 -preset slow -crf 14 -profile:v high -maxrate 40M -bufsize 80M -pix_fmt yuv420p -colorspace bt709 -color_primaries bt709 -color_trc bt709 -movflags +faststart"
VIDEO_OPTS_CLIP = "-c:v libx264 -preset slow -crf 10 -pix_fmt yuv420p -colorspace bt709 -color_primaries bt709 -color_trc bt709"
# El tram que baixa yt-dlp es talla amb ffmpeg i, si no se li diu res, es recodifica amb qualitat estandard (crf 23, audio a 128k).
# Aixi es talla amb una qualitat quasi sense perdua i l'audio en PCM; el contenidor es .mkv per poder guardar-lo aixi.
DL_ARGS = "-c:v libx264 -preset veryfast -crf 8 -pix_fmt yuv420p -c:a pcm_s16le"
MIN_ALTURA_BONA = 1080     # si el tram baixat te menys alcada, es proven altres clients de YouTube i es queda el millor
NIVELL_AGUDITZAR = 1500    # si el video font es mes petit (es ampliara per fer-lo vertical), s'hi aplica una agudització lleu

LOGO_PATH    = "logo.png"
LOGO_W       = 90
LOGO_OPACITY = 0.85
LOGO_MARGIN  = 30
LOGO_ACTIU   = os.path.exists(LOGO_PATH)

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


def trobar_fitxer_sense_distingir_majuscules(nom_base):
    for f in os.listdir('.'):
        if f.lower() == nom_base.lower():
            return f
    return None

STICKER_FOLLOW_PATH = trobar_fitxer_sense_distingir_majuscules("sticker_follow.png") or "sticker_follow.png"
STICKER_THANKS_PATH = trobar_fitxer_sense_distingir_majuscules("sticker_thanks.png") or "sticker_thanks.png"
STICKER_ACTIU = os.path.exists(STICKER_FOLLOW_PATH) and os.path.exists(STICKER_THANKS_PATH)
print(f"DEBUG - directori actual: {os.getcwd()}")
print(f"DEBUG - fitxers .png/.PNG trobats: {[f for f in os.listdir('.') if f.lower().endswith('.png')]}")
print(f"DEBUG - STICKER_FOLLOW_PATH: {STICKER_FOLLOW_PATH} (existeix: {os.path.exists(STICKER_FOLLOW_PATH)})")
print(f"DEBUG - STICKER_THANKS_PATH: {STICKER_THANKS_PATH} (existeix: {os.path.exists(STICKER_THANKS_PATH)})")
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
FOLLOW_DURADA    = 2.1
THANKS_DURADA    = 1.8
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


PADDING_X = 100
# Colors del podi: el 3, 2 i 1 pugen de to (bronze, plata, or). El 5 i el 4 es queden en blanc.
COLORS_PODI = {3: '0xDE9250', 2: '0xD6DEE8', 1: '0xFFC82E'}
Y_TITOL1  = 260
Y_TITOL2  = 340
Y_BASE    = 490
Y_SEP     = 78

# ---------- Llegibilitat i marges de seguretat (retocs subtils, sense canviar l'estructura) ----------
NOM_X          = PADDING_X + 90   # inici dels noms de les canco (x)
NOM_MAXW       = 740              # amplada maxima dels noms: acaba a x=930, abans de la columna de botons de TikTok
SUB_MAXW       = 920              # amplada maxima del subtitol (artista / festival), centrat
ALFA_NOM_ANT   = 0.70             # noms dels moments ja vistos: una mica mes apagats
ALFA_NUM_ANT   = 0.85             # numeros dels moments ja vistos
ALFA_NUM_PEND  = 0.70             # numeros dels moments que encara no han sortit


def amplada_text(text, fontfile, size):
    """Amplada en pixels d'un text amb una font i una mida (si no hi ha Pillow, una estimacio)."""
    try:
        from PIL import ImageFont
        return ImageFont.truetype(fontfile, size).getlength(text)
    except Exception:
        return 0.62 * size * len(text)


def disposa_text(text, fontfile, size_max, size_min, maxw, size_dues):
    """Torna (mida, linies). Primer una sola linia, baixant la mida fins a size_min; si no hi cap,
    dues linies equilibrades (mida size_dues o menys); com a ultim recurs, una linia mes petita."""
    text = " ".join(text.split())
    for s in range(size_max, size_min - 1, -2):
        if amplada_text(text, fontfile, s) <= maxw:
            return s, [text]
    paraules = text.split()
    for s in range(size_dues, size_min - 7, -2):
        millor = None
        for k in range(1, len(paraules)):
            a, b = " ".join(paraules[:k]), " ".join(paraules[k:])
            m = max(amplada_text(a, fontfile, s), amplada_text(b, fontfile, s))
            if m <= maxw and (millor is None or m < millor[0]):
                millor = (m, [a, b])
        if millor:
            return s, millor[1]
    for s in range(size_min, 19, -2):
        if amplada_text(text, fontfile, s) <= maxw:
            return s, [text]
    return 20, [text]


def dt(fontfile, text, size, color, alfa, x, y, vora=1, ombra=(2, 3), enable=None):
    """drawtext amb vora negra i ombra negra subtils; la vora i l'ombra segueixen l'opacitat del text."""
    cc = color if alfa >= 0.999 else f"{color}@{alfa:.2f}"
    e = f":enable='{enable}'" if enable else ""
    return (f"drawtext=fontfile='{fontfile}':text='{text}':fontsize={size}:fontcolor={cc}"
            f":borderw={vora}:bordercolor=black@{0.8 * alfa:.2f}"
            f":shadowcolor=black@{0.55 * alfa:.2f}:shadowx={ombra[0]}:shadowy={ombra[1]}:x={x}:y={y}{e}")



def nombre_canals_audio(path):
    """Nombre de canals del primer stream d'audio (0 si no se sap)."""
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=channels",
                            "-of", "csv=p=0", path], capture_output=True, text=True)
        return int(r.stdout.strip().split(",")[0])
    except Exception:
        return 0


def audio_estereo(path):
    """Retorna (filtre_complex_audio, mapa_audio). Els sets amb so 5.1 (6 canals) fan petar l'encoder AAC
    ('Unsupported channel layout 6 channels'), aixi que es baixen a estereo abans de codificar."""
    canals = nombre_canals_audio(path)
    if canals == 6:
        return (";[0:a]pan=stereo|c0=0.4*c0+0.3*c2+0.3*c4|c1=0.4*c1+0.3*c2+0.3*c5[aout]", '"[aout]"', "-ac 2")
    if canals > 2:
        return (";[0:a]aformat=channel_layouts=stereo[aout]", '"[aout]"', "-ac 2")
    return ("", "0:a", "-ac 2")


def info_video(path):
    """(amplada, alcada, codec) del primer video del fitxer; (0, 0, '') si no es pot llegir."""
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                            "stream=width,height,codec_name", "-of", "json", path], capture_output=True, text=True)
        st = json.loads(r.stdout)['streams'][0]
        return int(st.get('width', 0)), int(st.get('height', 0)), st.get('codec_name', '')
    except Exception:
        return 0, 0, ''


_ESTAT_BAIXADA = {'min_bona': MIN_ALTURA_BONA, 'preferit': None}


def baixar_tram(url, inici, durada_tram, output_path):
    """Baixa nomes el tram [inici, inici+durada_tram] del video font, sense baixar-lo sencer, amb la maxima qualitat.
    Comprova l'alcada del que ha baixat: si es baixa (p. ex. 360p perque YouTube no ha donat els formats bons), prova
    altres clients de YouTube i es queda el millor. Reintenta si YouTube dona errors temporals."""
    fi = inici + durada_tram
    format_principal = "bestvideo[height<=2160][vcodec!^=av01]+bestaudio/bestvideo[height<=2160][vcodec!^=av01]+bestaudio[ext=m4a]/bestvideo[height<=1440]+bestaudio/best[height<=1440]/best"
    format_av1 = "bestvideo[height<=2160]+bestaudio/best[height<=2160]/best"
    format_reserva = "best[height<=1080][ext=mp4]/best[ext=mp4]/best"
    intents = [
        (format_principal, "", 0),
        (format_principal, "youtube:player_client=default,web_safari", 8),
        (format_principal, "youtube:player_client=tv,web_safari,mweb", 8),
        (format_av1, "youtube:player_client=default,web_safari", 8),
        (format_reserva, "", 15),
    ]
    if _ESTAT_BAIXADA['preferit'] in intents:          # el que ha funcionat millor en el clip anterior va primer
        intents.remove(_ESTAT_BAIXADA['preferit'])
        intents.insert(0, _ESTAT_BAIXADA['preferit'])
    base, _ext = os.path.splitext(output_path)
    millor_path = base + "_millor.mkv"
    millor = None                                      # (alcada, intent)
    r = None
    for n, intent in enumerate(intents, 1):
        fmt, ex_args, pausa = intent
        if pausa:
            print(f"   Reintent {n}/{len(intents)} en {pausa}s" + (" (format alternatiu)" if fmt == format_reserva else ""))
            time.sleep(pausa)
        if os.path.exists(output_path):
            os.remove(output_path)
        cmd = (
            f'yt-dlp -f "{fmt}" '
            f'--download-sections "*{inici:.2f}-{fi:.2f}" --force-keyframes-at-cuts '
            f'--downloader-args "ffmpeg_o:{DL_ARGS}" '
            f'--merge-output-format mkv --cookies cookies.txt --js-runtime node '
            f'--remote-components ejs:github '
            + (f'--extractor-args "{ex_args}" ' if ex_args else '')
            + f'-o "{output_path}" "{url}"'
        )
        t0 = time.time()
        print(f"   Baixant tram (intent {n}/{len(intents)}, maxim {TIMEOUT_BAIXADA//60} min)...", flush=True)
        try:
            r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=TIMEOUT_BAIXADA)
        except subprocess.TimeoutExpired as e:
            # abans, una baixada encallada deixava el proces penjat durant hores sense escriure res al log
            print(f"   AVIS: la baixada porta mes de {TIMEOUT_BAIXADA//60} min i s'ha tallat (intent {n}/{len(intents)})", flush=True)
            sortida = (e.stderr.decode(errors='ignore') if isinstance(e.stderr, bytes) else (e.stderr or ""))
            r = subprocess.CompletedProcess(cmd, 124, "", "TIMEOUT. " + sortida)
            continue
        ok = r.returncode == 0 and os.path.exists(output_path) and os.path.getsize(output_path) > 10000
        if not ok:
            continue
        w, h, codec = info_video(output_path)
        print(f"   Tram baixat en {time.time() - t0:.0f}s: {w}x{h} ({codec}), {os.path.getsize(output_path)/1024/1024:.0f} MB", flush=True)
        if h >= _ESTAT_BAIXADA['min_bona']:
            if os.path.exists(millor_path):
                os.remove(millor_path)
            _ESTAT_BAIXADA['preferit'] = intent
            return True
        print(f"   AVIS: el tram nomes te {h}p (es volen {_ESTAT_BAIXADA['min_bona']}p o mes); provo un altre client de YouTube", flush=True)
        if millor is None or h > millor[0]:
            os.replace(output_path, millor_path)
            millor = (h, intent)
        else:
            os.remove(output_path)
    if millor:
        # cap intent ha arribat a la qualitat desitjada: ens quedem amb el millor (potser el video font no n'te mes)
        os.replace(millor_path, output_path)
        _ESTAT_BAIXADA['min_bona'] = millor[0]           # els clips seguents ja no insisteixen mes enlla d'aixo
        _ESTAT_BAIXADA['preferit'] = millor[1]
        print(f"   AVIS: QUALITAT LIMITADA - el millor que s'ha aconseguit es {millor[0]}p. Si el set es mes gran a YouTube, "
              f"renova cookies.txt o prova una altra pujada del set.", flush=True)
        return True
    print(f"   YT-DLP STDERR: {r.stderr[-1500:] if r else ''}")
    print(f"   YT-DLP STDOUT: {r.stdout[-500:] if r else ''}")
    return False


if not SET_URL:
    print("ERROR: falta SET_URL")
    exit(1)

TRACKS_RAW = os.environ.get('TRACKS', '[]')
print("Carregant tracks rebuts...")
tracks = json.loads(TRACKS_RAW)

if len(tracks) < 2:
    print("ERROR: calen com a minim 2 temes")
    exit(1)

print(f"\nSet: {SET_URL}")
print(f"Tracks ({len(tracks)}):")
for t in tracks:
    print(f"  #{t['numero']}: {t['nom']} @ {t['timestamp']}")

noms_nets = {}
for t in tracks:
    numero = int(t['numero'])
    nom_net = str(t['nom']).replace("'", "").replace('"', '').replace(':', '-').strip()
    noms_nets[numero] = nom_net

compte_text = COMPTE.replace("'", "").replace('"', '')
os.makedirs(os.path.expanduser("~/videos"), exist_ok=True)

clips_paths = []
tracks_ordenats = sorted(tracks, key=lambda t: -int(t['numero']))

if PROVA_FOLLOW_MIG:
    print("\nPROVA ACTIVA: logo a baix + Follow/Thanks a la meitat del video")
elif STICKER_ACTIU:
    print(f"\nStickers Follow/Thanks actius, apareixeran al primer clip del video")

for i, track in enumerate(tracks_ordenats):
    numero       = int(track['numero'])
    nom          = noms_nets[numero]
    timestamp    = float(track['timestamp'])
    durada_extra = float(track.get('durada_extra') or 0)
    durada_base  = DURADA_CLIP + durada_extra
    durada       = durada_base + DURADA_OUTRO if numero == 1 else durada_base
    posicio      = i + 1
    es_primer    = (posicio == 1)

    print(f"\nGenerant clip {posicio} (#{numero}): {nom} @ {int(timestamp//60):02d}:{int(timestamp%60):02d}")

    tram_path = os.path.expanduser(f"~/videos/tram_{numero:02d}.mkv")
    output_path = f"{OUTPUT}/clip_{numero:02d}.mkv"

    inici_baixada = max(0, timestamp - PADDING)
    durada_baixada = durada + 2 * PADDING
    ok = baixar_tram(SET_URL, inici_baixada, durada_baixada, tram_path)

    if not ok:
        print(f"   ERROR: no s'ha pogut baixar el tram per #{numero} - clip descartat")
        clips_paths.append((numero, output_path))
        continue

    offset_dins_tram = min(PADDING, timestamp)
    PORTADA_SRCS[numero] = (tram_path, offset_dins_tram + 0.1 * durada, offset_dins_tram + 0.9 * durada)

    titol1 = "TOP 5 MOMENTS"
    titol2 = DJ.upper().replace("'", "").replace('"', '')

    filtres = []
    filtres.append(dt(FONT_BEBAS, titol1, 98, 'white', 1.0, '(w-text_w)/2', Y_TITOL1))
    # subtitol (artista / festival): una mica mes gran, en blau corporatiu i ajustat a l'amplada segura
    if titol2.strip():
        s_sub, l_sub = disposa_text(titol2, FONT_SEMIBOLD, 50, 38, SUB_MAXW, 40)
        lh_sub = round(s_sub * 1.2)
        for i, l in enumerate(l_sub):
            filtres.append(dt(FONT_SEMIBOLD, l, s_sub, '0x00BFFF', 1.0, '(w-text_w)/2', Y_TITOL2 + i * lh_sub))

    # jerarquia: el moment que sona = ple; els ja vistos = una mica apagats; els que falten = numero apagat
    for n in range(5, 0, -1):
        pos_visual = 5 - n
        y_pos = Y_BASE + pos_visual * Y_SEP
        color_num = COLORS_PODI.get(n, 'white')
        vora = 2 if n in COLORS_PODI else 1     # una mica mes de vora negra als numeros de color perque es llegeixin be
        alfa_num = 1.0 if n == numero else (ALFA_NUM_ANT if n > numero else ALFA_NUM_PEND)
        filtres.append(dt(FONT_EXTRABOLD, f"{n}.", 76, color_num, alfa_num, PADDING_X, y_pos, vora=vora))

    for n in range(5, 0, -1):
        pos_visual = 5 - n
        y_pos = Y_BASE + pos_visual * Y_SEP
        canco_net = noms_nets.get(n, '')
        # el nom del moment #n surt quan arriba el seu clip i es queda (els clips van del #5 al #1);
        # aixi, encara que falti algun moment, els noms dels seguents surten igualment
        if numero <= n and canco_net:
            actual = (n == numero)
            alfa_nom = 1.0 if actual else ALFA_NOM_ANT
            # mida automatica: els noms llargs s'encongeixen (o es parteixen en 2 linies) per no arribar als botons de TikTok
            s_nom, l_nom = disposa_text(canco_net, FONT_SEMIBOLD, 44 if actual else 42, 30, NOM_MAXW, 34)
            lh_nom = round(s_nom * 1.15)
            total = lh_nom * (len(l_nom) - 1) + s_nom
            y_top = round(y_pos + 33 - total / 2)       # centrat en la mateixa fila que el numero
            for i, l in enumerate(l_nom):
                filtres.append(dt(FONT_SEMIBOLD, l, s_nom, 'white', alfa_nom, NOM_X, y_top + i * lh_nom))

    if numero == 1:
        t_aparicio = durada_base - 0.3
        filtres.append(dt(FONT_SEMIBOLD, compte_text, 54, 'white', 0.85, '(w-text_w)/2', '(h/2)+180', vora=0, enable=f"gte(t,{t_aparicio})"))
        filtres.append(dt(FONT_MEDIUM, SUBTITOL, 30, '0x00BFFF', 0.75, '(w-text_w)/2', '(h/2)+248', vora=0, ombra=(1, 2), enable=f"gte(t,{t_aparicio})"))

    vf = ",".join(filtres)
    _w, alt_font, _c = info_video(tram_path)
    agudiza = ",unsharp=5:5:0.5:5:5:0.0" if 0 < alt_font < NIVELL_AGUDITZAR else ""   # el video es retalla en vertical i s'amplia: agudització lleu
    print(f"   Video font: {_w}x{alt_font}" + (" (s'amplia, agudització lleu)" if agudiza else " (no cal agudir)"))
    fc_base = f'[0:v]crop=ih*9/16:ih:(iw-ih*9/16)/2:0,scale=1080:1920:flags=lanczos,setsar=1{agudiza},colorchannelmixer=ra=0.85:ga=0.85:ba=0.85,{vf}[txted]'
    input_parts = [f'-ss {offset_dins_tram:.2f} -i "{tram_path}"']
    seguent_idx = 1

    logo_idx = None
    if LOGO_PER_CLIP:
        input_parts.append(f'-i "{LOGO_PATH}"')
        logo_idx = seguent_idx
        seguent_idx += 1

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

    fc_parts = [fc_base]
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
    fc_audio, mapa_audio, opts_audio = audio_estereo(tram_path)
    fc = fc + fc_audio
    cmd = f'ffmpeg {inputs} -t {durada} -filter_complex "{fc}" -map "{mapa_final}" -map {mapa_audio} {VIDEO_OPTS_CLIP} -c:a pcm_s16le {opts_audio} -ar 48000 "{output_path}" -y -loglevel error'
    t_clip = time.time()
    try:
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=TIMEOUT_CLIP)
    except subprocess.TimeoutExpired:
        print(f"   ERROR: el clip #{numero} porta mes de {TIMEOUT_CLIP//60} min codificant-se i s'ha tallat", flush=True)
        result = subprocess.CompletedProcess(cmd, 124, "", "TIMEOUT codificant el clip")
        if os.path.exists(output_path):
            os.remove(output_path)
    print(f"   Clip #{numero} processat en {time.time() - t_clip:.0f}s", flush=True)

    mida = os.path.getsize(output_path) if os.path.exists(output_path) else 0
    if mida > 1000:
        r_check = subprocess.run(["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", output_path], capture_output=True, text=True)
        info_check = json.loads(r_check.stdout) if r_check.stdout else {}
        durada_real = float(info_check.get('format', {}).get('duration', 0))
        if durada_real > 0.5:
            print(f"   OK clip generat ({mida//1024} KB, {durada_real:.1f}s)")
        else:
            print(f"   ERROR: clip #{numero} sense durada valida")
            print(f"   FFMPEG STDERR: {result.stderr[-1500:]}")
    else:
        print(f"   ERROR: clip #{numero} no generat correctament (mida={mida})")
        print(f"   FFMPEG STDERR: {result.stderr[-1500:]}")

    clips_paths.append((numero, output_path))

clips_paths.sort(key=lambda x: x[0], reverse=True)
clips_valids = []
durades = []
for numero, path in clips_paths:
    if os.path.exists(path) and os.path.getsize(path) > 1000:
        r = subprocess.run(["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", path], capture_output=True, text=True)
        info_dur = json.loads(r.stdout) if r.stdout else {}
        dur = float(info_dur.get('format', {}).get('duration', 0)) if 'format' in info_dur else 0
        if dur > 0.5:
            clips_valids.append(path)
            durades.append(dur)
        else:
            print(f"   Clip #{numero} descartat (durada invalida): {path}")
    else:
        print(f"   Clip #{numero} descartat: {path}")

if len(clips_valids) < 2:
    print("ERROR: no hi ha prou clips valids per muntar el video final")
    exit(1)

print(f"\nMuntant video final amb {len(clips_valids)} clips...")

n_clips = len(clips_valids)
inputs_str = " ".join([f"-i '{p}'" for p in clips_valids])
video_filters = []
audio_filters = []
offset = durades[0] - FADE_DURADA

if n_clips == 2:
    video_filters.append(f"[0:v][1:v]xfade=transition=fade:duration={FADE_DURADA}:offset={offset}[vfinal]")
    audio_filters.append(f"[0:a][1:a]acrossfade=d={FADE_DURADA}[afinal]")
else:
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
output_final = f"{OUTPUT}/top5_final.mp4"
cmd = f'ffmpeg {inputs_str}{extra_inputs} -filter_complex "{filter_complex}" -map "{mapa_video}" -map "[afinal]" {VIDEO_OPTS} -c:a aac -b:a 320k -ar 48000 {limit_durada} "{output_final}" -y -loglevel error'
try:
    ret_final = subprocess.run(cmd, shell=True, timeout=TIMEOUT_FINAL).returncode
except subprocess.TimeoutExpired:
    print(f"ERROR: el muntatge final porta mes de {TIMEOUT_FINAL//60} min i s'ha tallat", flush=True)
    ret_final = 124
if ret_final != 0 or not os.path.exists(output_final) or os.path.getsize(output_final) < 10000:
    print(f"ERROR: muntatge final ha fallat (codi {ret_final})")
else:
    r = subprocess.run(["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", output_final], capture_output=True, text=True)
    durada_total = float(json.loads(r.stdout)['format']['duration'])
    print(f"Video final generat! Durada: {durada_total:.1f}s amb {n_clips} clips")

    # ---------------- portades de TikTok (extra; si falla, el video ja esta fet) ----------------
    try:
        if PORTADA_SRCS:
            print("\nGenerant les portades...")
            _t, _ev = separa_titol_event(DJ)                 # 'Sub Zero Project @ Defqon.1 2025' -> artista gran, esdeveniment petit
            _sub, _kick = (_ev, "TOP 5 MOMENTS") if _ev else ("TOP 5 MOMENTS", "")
            _fonts = [PORTADA_SRCS[k] for k in sorted(PORTADA_SRCS)]          # primer el #1, el millor moment
            _fets = genera_portades(_fonts, titol=_t.upper(), subtitol=_sub, kicker=_kick,
                                    sortida=f"{OUTPUT}/top5_portada.png", etiqueta="SETS", marca="", n=4)
            print(f"   {len(_fets)} portades generades")
        else:
            print("\nPortada: no hi ha cap video d'on treure el fotograma")
    except Exception as _e:
        print(f"AVIS: portada no generada ({type(_e).__name__}: {_e})")
