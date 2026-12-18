import os, json, re, subprocess, shutil
from datetime import date
from PIL import ImageFont
import requests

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

TIPUS            = os.environ.get('TIPUS', 'tema')          # 'artista' o 'tema'
NOM              = os.environ.get('NOM', '')
ARTISTA          = os.environ.get('ARTISTA', '')
DATA_STR         = os.environ.get('DATA', '')                # YYYY-MM-DD
YT_URL           = os.environ.get('YT_URL', '')
VIDEO_MANUAL     = os.environ.get('VIDEO_MANUAL', '')
TIMESTAMP_MANUAL = os.environ.get('TIMESTAMP_MANUAL', '')
DURADA           = float(os.environ.get('DURADA', '10'))
COMPTE           = "@onedayonevibe"

# Qualitat: els clips intermedis es guarden gairebe sense perdua (crf 12) i el video final es codifica una sola vegada mes (crf 16)
VIDEO_OPTS = "-c:v libx264 -preset slow -crf 16 -profile:v high -maxrate 24M -bufsize 48M -pix_fmt yuv420p -colorspace bt709 -color_primaries bt709 -color_trc bt709 -movflags +faststart"
VIDEO_OPTS_CLIP = "-c:v libx264 -preset fast -crf 12 -pix_fmt yuv420p -colorspace bt709 -color_primaries bt709 -color_trc bt709"

COLOR_ACCENT = "0x00BFFF"

LOGO_PATH    = "logo.png"
LOGO_W       = 190
LOGO_OPACITY = 0.95
LOGO_ACTIU   = os.path.exists(LOGO_PATH)

BOX_X      = 60
BOX_W      = 800          # una mica mes estreta: no toca les icones de TikTok de la dreta
BOX_Y      = 1130         # abans 1380: ara tot el text queda per sobre de la descripcio de TikTok (que comenca cap a y=1575)
T_ENTRADA  = 0.3          # la targeta entra als 0.3 s...
D_ENTRADA  = 0.5          # ...amb un fade i un petit lliscament des de l'esquerra
LLISCA_PX  = 60
LOGO_Y     = 250          # abans 150: fora de la barra de cerca de TikTok (y 147-235)
BARRA_W    = 10

AMPLE_MAX_LINIA = BOX_W - 100
MIDES_LINIA3    = [58, 52, 46, 40, 34]

if not NOM or not DATA_STR:
    print("ERROR: falten NOM o DATA")
    exit(1)

any_d, mes_d, dia_d = map(int, DATA_STR.split('-'))
data_obj = date(any_d, mes_d, dia_d)
avui = date.today()
anys = avui.year - data_obj.year - ((avui.month, avui.day) < (data_obj.month, data_obj.day))

verb = "WAS BORN" if TIPUS == 'artista' else "WAS RELEASED"
mostrar_artista = (TIPUS == 'tema' and ARTISTA)

print(f"Tipus: {TIPUS} | Nom: {NOM} | Data: {DATA_STR} | Anys: {anys}")

def amplada_text(text, font_path, mida):
    try:
        font = ImageFont.truetype(font_path, mida)
        bbox = font.getbbox(text)
        return bbox[2] - bbox[0]
    except Exception:
        return len(text) * mida * 0.55

def ajustar_text(text, font_path, ample_max, mides):
    text = text.strip()
    for mida in mides:
        if amplada_text(text, font_path, mida) <= ample_max:
            return mida
    return mides[-1]

video_path = os.path.expanduser("~/video.mp4")
output_final = f"{OUTPUT}/noticia_final.mp4"

FORMAT_TEMA = ('bestvideo[height<=2160][vcodec!^=av01]+bestaudio[ext=m4a][audio_channels<=?2]/'
               'bestvideo[height<=2160][vcodec!^=av01]+bestaudio[audio_channels<=?2]/'
               'bestvideo[height<=2160][vcodec!^=av01]+bestaudio[ext=m4a]/bestvideo[height<=2160][vcodec!^=av01]+bestaudio/'
               'bestvideo[height<=1440]+bestaudio/best[height<=1440]/best')
MAX_BAIXADA_SENCERA = 1200   # segons: per sobre (un set, per exemple) no es baixa mai el video sencer
PADDING_TEMA = 3.0           # segons de marge abans i despres del tros que es baixa

def durada_video_remot(url):
    try:
        r = subprocess.run(['yt-dlp', '--dump-json', '--no-download', '--cookies', 'cookies.txt',
                            '--js-runtime', 'node', '--remote-components', 'ejs:github', url],
                           capture_output=True, text=True, timeout=60)
        if r.returncode != 0 or not r.stdout:
            return None
        d = json.loads(r.stdout.splitlines()[0]).get('duration')
        return float(d) if d else None
    except Exception as e:
        print(f"   (no s'ha pogut consultar la durada: {e})")
        return None

def baixar_video_yt(url, path, inici_s, durada_s):
    """Baixa NOMES el tros que cal (des de uns segons abans del moment, i la durada del clip), perque un set
    o un videoclip sencer en 4K pesa molt. Retorna (ret, desplacament): desplacament = segon del video original
    on comença el fitxer baixat (0 si s'ha baixat sencer)."""
    base = (f'yt-dlp -f "{FORMAT_TEMA}" --merge-output-format mp4 --cookies cookies.txt --js-runtime node '
            f'--remote-components ejs:github -o "{path}" "{url}" --no-playlist -q')
    def netejar():
        for f in (path, path + '.part'):
            if os.path.exists(f):
                os.remove(f)
    netejar()
    a = max(0.0, inici_s - PADDING_TEMA)
    b = inici_s + durada_s + PADDING_TEMA + 1.0
    print(f"Baixant nomes el tros {int(a//60):02d}:{int(a%60):02d} - {int(b//60):02d}:{int(b%60):02d}")
    ret = os.system(f'{base} --download-sections "*{a:.2f}-{b:.2f}" --force-keyframes-at-cuts')
    if ret == 0 and os.path.exists(path) and os.path.getsize(path) > 10000:
        return 0, a
    print("AVIS: no s'ha pogut baixar nomes el tros")
    netejar()
    durada_remota = durada_video_remot(url)
    if durada_remota is not None and durada_remota > MAX_BAIXADA_SENCERA:
        print(f"ERROR: el video dura {int(durada_remota//60)} min i no s'ha pogut baixar nomes el tros; no es baixa sencer")
        return 1, 0.0
    return os.system(base), 0.0

inici_demanat = float(TIMESTAMP_MANUAL) if TIMESTAMP_MANUAL not in ('', None) else 0.0
desplacament_tema = 0.0

if VIDEO_MANUAL:
    print(f"Video manual: {VIDEO_MANUAL}")
    ret = 1
    if VIDEO_MANUAL.startswith('http'):
        try:
            r = requests.get(VIDEO_MANUAL, timeout=180, stream=True)
            if r.status_code == 200:
                with open(video_path, 'wb') as f:
                    for chunk in r.iter_content(chunk_size=1024 * 1024):
                        if chunk:
                            f.write(chunk)
                if os.path.getsize(video_path) > 10000:
                    ret = 0
        except Exception as e:
            print(f"   ERROR descarregant video manual: {e}")
    elif os.path.exists(VIDEO_MANUAL) and os.path.getsize(VIDEO_MANUAL) > 10000:
        shutil.copy(VIDEO_MANUAL, video_path)
        ret = 0
elif YT_URL:
    print(f"URL YouTube: {YT_URL}")
    ret, desplacament_tema = baixar_video_yt(YT_URL, video_path, inici_demanat, DURADA)
else:
    print("ERROR: cal YT_URL o VIDEO_MANUAL")
    exit(1)

if ret != 0 or not os.path.exists(video_path) or os.path.getsize(video_path) < 10000:
    print("ERROR: no s'ha pogut obtenir el video de fons")
    exit(1)

inici = max(0.0, inici_demanat - desplacament_tema)   # moment dins del fitxer baixat

nom_net = NOM.replace("'", "").replace('"', '').upper()          # tot el text de la targeta en majuscules
artista_net = ARTISTA.replace("'", "").replace('"', '')           # l'artista es deixa tal com s'escriu (llegible i fa de linia secundaria)

def retallar_text(text, font_path, ample_max, mida):
    """Si el text no hi cap ni a la mida minima, el retalla i hi posa '...' (aixi mai surt de la targeta)."""
    text = text.strip()
    if amplada_text(text, font_path, mida) <= ample_max:
        return text
    while len(text) > 1 and amplada_text(text + "...", font_path, mida) > ample_max:
        text = text[:-1].rstrip()
    return text + "..."

def embolcallar(text, font_path, ample_max, mida, max_linies):
    """Parteix el text en linies per paraules (fins a max_linies); l'ultima es retalla amb '...' nomes si no hi cap."""
    linies, actual = [], ""
    for p in text.split():
        prova = (actual + " " + p).strip()
        if actual and amplada_text(prova, font_path, mida) > ample_max:
            linies.append(actual)
            actual = p
        else:
            actual = prova
    if actual:
        linies.append(actual)
    if len(linies) > max_linies:
        linies = linies[:max_linies - 1] + [" ".join(linies[max_linies - 1:])]
    return [retallar_text(l, font_path, ample_max, mida) for l in linies]

# El titol es separa en "nom" + "detall" ("Club Bizarre" + "(Headhunterz & Noisecontrollers Remix)").
# Linia gran:  "NOM WAS RELEASED" (si no hi cap en una linia, "WAS RELEASED" va a sota)
# Linia petita: el detall (remix, versio...), repartit en fins a 2 linies, aixi no es retalla gairebe mai.
m_sep = re.search(r"\s(?=[\(\[])|\s-\s", nom_net)
if m_sep and nom_net[:m_sep.start()].strip():
    nom_principal = nom_net[:m_sep.start()].strip()
    detall = nom_net[m_sep.end():].strip() if nom_net[m_sep.start():m_sep.end()].strip() == "-" else nom_net[m_sep.start():].strip()
else:
    nom_principal, detall = nom_net, ""

MIDA_MIN_UNA_LINIA = 40
una_linia = f"{nom_principal} {verb}"
mida_una = ajustar_text(una_linia, FONT_EXTRABOLD, AMPLE_MAX_LINIA, MIDES_LINIA3)
linies_tema = []      # (text, mida, font, color)
if amplada_text(una_linia, FONT_EXTRABOLD, mida_una) <= AMPLE_MAX_LINIA and mida_una >= MIDA_MIN_UNA_LINIA:
    linies_tema.append((una_linia, mida_una, FONT_EXTRABOLD, "white"))
else:
    mides_nom = [58, 52, 46, 40, 34, 30]
    mida_nom = ajustar_text(nom_principal, FONT_EXTRABOLD, AMPLE_MAX_LINIA, mides_nom)
    for l in embolcallar(nom_principal, FONT_EXTRABOLD, AMPLE_MAX_LINIA, mida_nom, 2):
        linies_tema.append((l, mida_nom, FONT_EXTRABOLD, "white"))
    linies_tema.append((verb, 44, FONT_EXTRABOLD, "white"))
if detall:
    # primer es prova d'ajustar el detall en una sola linia (34 -> 28); si no hi cap, es reparteix en 2 linies a 30
    mida_detall = ajustar_text(detall, FONT_SEMIBOLD, AMPLE_MAX_LINIA, [34, 31, 28])
    if amplada_text(detall, FONT_SEMIBOLD, mida_detall) > AMPLE_MAX_LINIA:
        mida_detall = 30
    for l in embolcallar(detall, FONT_SEMIBOLD, AMPLE_MAX_LINIA, mida_detall, 2):
        linies_tema.append((l, mida_detall, FONT_SEMIBOLD, "white@0.9"))

# la linia de l'artista tambe s'ajusta (abans podia sortir de la targeta si hi havia molts artistes)
mida_artista = 32
artista_txt = artista_net
if mostrar_artista:
    mida_artista = ajustar_text(artista_net, FONT_MEDIUM, AMPLE_MAX_LINIA, [32, 28, 24, 21])
    artista_txt = retallar_text(artista_net, FONT_MEDIUM, AMPLE_MAX_LINIA, mida_artista)

txt = []
tx = BOX_X + BARRA_W + 30
y_cursor = BOX_Y + 150
linies_dt = []
for text_l, mida_l, font_l, color_l in linies_tema:
    borde = 2 if font_l == FONT_EXTRABOLD else 1
    linies_dt.append(f"drawtext=fontfile='{font_l}':text='{text_l}':fontsize={mida_l}:fontcolor={color_l}:borderw={borde}:bordercolor=black@0.7:shadowx=0:shadowy=2:x={tx}:y={y_cursor}")
    y_cursor += int(mida_l * 1.22)
y_artista = y_cursor + 8
if mostrar_artista:
    box_h = (y_artista - BOX_Y) + mida_artista + 24
else:
    box_h = (y_cursor - BOX_Y) + 22
box_h = max(box_h, 210)

txt.append(f"drawbox=x={BOX_X}:y={BOX_Y}:w={BOX_W}:h={box_h}:color=black@0.78:t=fill:replace=1")
txt.append(f"drawbox=x={BOX_X}:y={BOX_Y}:w={BARRA_W}:h={box_h}:color={COLOR_ACCENT}:t=fill:replace=1")
txt.append(f"drawtext=fontfile='{FONT_SEMIBOLD}':text='ON THIS DAY':fontsize=34:fontcolor=white@0.85:borderw=1:bordercolor=black@0.5:x={tx}:y={BOX_Y+30}")
txt.append(f"drawtext=fontfile='{FONT_EXTRABOLD}':text='{anys} YEARS AGO':fontsize=64:fontcolor={COLOR_ACCENT}:borderw=2:bordercolor=black@0.7:shadowx=0:shadowy=2:x={tx}:y={BOX_Y+75}")
txt.extend(linies_dt)
if mostrar_artista:
    txt.append(f"drawtext=fontfile='{FONT_MEDIUM}':text='{artista_txt}':fontsize={mida_artista}:fontcolor=white@0.75:borderw=1:bordercolor=black@0.5:x={tx}:y={y_artista}")

txt_str = ",".join(txt)

# --- barres negres que ja venen dins del video font ---
# alguns videos de YouTube porten franges negres a dalt i a baix; escalar-los "a omplir" no les treu.
# Es detecten amb cropdetect (unio de 4 s de fotogrames, per no tallar mai contingut) i es retallen abans d'omplir 9:16.
def detectar_barres(path, inici_s):
    try:
        pr = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                             "-of", "csv=p=0:s=x", path], capture_output=True, text=True, timeout=60)
        W, H = map(int, pr.stdout.strip().split("x")[:2])
        r = subprocess.run(["ffmpeg", "-ss", str(inici_s), "-t", "4", "-i", path, "-vf", "cropdetect=limit=24:round=2:reset=0",
                            "-an", "-f", "null", "-"], capture_output=True, text=True, timeout=180)
        crops = re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", r.stderr)
        if not crops:
            return None
        w, h, x, y = map(int, crops[-1])
        tret = 1 - (w * h) / (W * H)
        if tret < 0.06 or w < 0.3 * W or h < 0.3 * H:
            return None
        print(f"Barres negres detectades al video font ({W}x{H}): es retalla a {w}x{h} (+{x},+{y}), {tret*100:.0f}% de la imatge")
        return f"crop={w}:{h}:{x}:{y},"
    except Exception as e:
        print(f"   (no s'han pogut detectar barres negres: {e})")
        return None

# la targeta es dibuixa en una capa transparent apart perque pugui entrar amb fade + lliscament
entrada = f"min(1,max(0,(t-{T_ENTRADA})/{D_ENTRADA}))"
retall = detectar_barres(video_path, inici) or ""
fc = (
    f"[0:v]{retall}scale=1080:1920:flags=lanczos:force_original_aspect_ratio=increase,"
    "crop=1080:1920:(iw-1080)/2:(ih-1920)/2,unsharp=5:5:0.4:5:5:0.0[bg];"
    "[bg]fps=30,format=yuv420p[colored];"
    f"color=c=black@0.0:s=1080x1920:r=30:d={DURADA + 1},format=rgba,{txt_str},"
    f"fade=t=in:st={T_ENTRADA}:d={D_ENTRADA}:alpha=1[card];"
    f"[colored][card]overlay=x='-{LLISCA_PX}*pow(1-{entrada},3)':y=0:format=auto:shortest=1[out]"
)

inputs = f'-ss {inici} -i "{video_path}"'
if LOGO_ACTIU:
    fc += f";[1:v]scale={LOGO_W}:-1:flags=lanczos,format=rgba,colorchannelmixer=aa={LOGO_OPACITY}[logo];[out][logo]overlay=(W-w)/2:{LOGO_Y}[final]"
    inputs += f' -i "{LOGO_PATH}"'
    mapa_final = "[final]"
else:
    mapa_final = "[out]"

cmd = f'ffmpeg {inputs} -t {DURADA} -filter_complex "{fc}" -map "{mapa_final}" -map 0:a {VIDEO_OPTS} -r 30 -ac 2 -c:a aac -b:a 256k -ar 48000 "{output_final}" -y -loglevel error'
os.system(cmd)

if os.path.exists(output_final) and os.path.getsize(output_final) > 10000:
    print("Video final generat!")
else:
    print("ERROR: el video final no s'ha generat correctament")
    exit(1)
