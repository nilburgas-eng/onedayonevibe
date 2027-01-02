import os, json, re, subprocess, base64, shutil, random
try:
    from portada import genera_portada, genera_portades, separa_titol_event
except Exception as _e:      # si falta portada.py al repo, el video es fa igualment sense portada
    print(f"AVIS: no es pot carregar portada.py ({_e}); no es generara la portada")
    def genera_portada(*a, **k):
        return None
    def genera_portades(*a, **k):
        return []
    def separa_titol_event(t):
        return (t, "")
PORTADA_SRCS = {}            # pos -> (video, t_ini, t_fi): d'on es treu el fotograma de la portada
import librosa, numpy as np
from scipy.signal import find_peaks, butter, filtfilt
from PIL import ImageFont
import requests

import odov_comu as OC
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
TITOL_ENV         = os.environ.get('TITOL', '5 Tracks You Need to Know')
SUBTITOL_ENV      = os.environ.get('SUBTITOL', '')
COVER_FONT        = os.environ.get('COVER_FONT', 'spotify')   # 'spotify' o 'youtube'
FONS_URL          = os.environ.get('FONS_URL', '').strip()    # video generic de fons (nomes visual)
MARGE_FONS        = 15.0
PADDING_FONS      = 1.0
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

STICKER_FOLLOW_PATH = trobar_fitxer_sense_distingir_majuscules("sticker_follow.png") or "sticker_follow.png"
STICKER_THANKS_PATH = trobar_fitxer_sense_distingir_majuscules("sticker_thanks.png") or "sticker_thanks.png"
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


COVER_W  = 280
COVER_H  = 280
COVER_X  = 90
COVER_Y  = 500
X_INFO   = 410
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

AMPLE_MAX_TITOL    = 900   # marge de seguretat dins dels 1080px d'ample
AMPLE_MAX_SUBTITOL = 900
MIDES_TITOL        = [68, 62, 56, 50, 44, 38]
MIDES_SUBTITOL     = [32, 28, 25, 22]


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

def get_durada_video_remot(url):
    try:
        r = subprocess.run(
            ['yt-dlp', '--dump-json', '--no-download', '--cookies', 'cookies.txt',
             '--js-runtime', 'node', '--remote-components', 'ejs:github', url],
            capture_output=True, text=True, timeout=60
        )
        if r.returncode != 0 or not r.stdout:
            return None
        info = json.loads(r.stdout.splitlines()[0])
        durada = info.get('duration')
        return float(durada) if durada else None
    except Exception as e:
        print(f"   ERROR consultant durada del video de fons: {e}")
        return None

def baixar_tros_fons(url, inici, durada_tros, output_path):
    fi = inici + durada_tros
    cmd = (
        f'yt-dlp -f "bestvideo[height<=2160][vcodec!^=av01]/bestvideo[height<=1440]/best[height<=1440]/best" '
        f'--download-sections "*{inici:.2f}-{fi:.2f}" --force-keyframes-at-cuts '
        f'--merge-output-format mp4 --cookies cookies.txt --js-runtime node '
        f'--remote-components ejs:github -o "{output_path}" "{url}" -q'
    )
    ret = os.system(cmd)
    return ret == 0 and os.path.exists(output_path) and os.path.getsize(output_path) > 10000

FORMAT_TEMA = ('bestvideo[height<=2160][vcodec!^=av01]+bestaudio[ext=m4a][audio_channels<=?2]/'
               'bestvideo[height<=2160][vcodec!^=av01]+bestaudio[audio_channels<=?2]/'
               'bestvideo[height<=2160][vcodec!^=av01]+bestaudio[ext=m4a]/bestvideo[height<=2160][vcodec!^=av01]+bestaudio/'
               'bestvideo[height<=1440]+bestaudio/best[height<=1440]/best')
MAX_BAIXADA_SENCERA = 1200   # segons: per sobre (un set, per exemple) no es baixa mai el video sencer
PADDING_TEMA = 3.0           # segons de marge abans i despres del tros que es baixa

def baixar_video_tema(font, video_path, inici_manual, durada):
    """Baixa el video del tema. Si hi ha moment manual, baixa NOMES el tros necessari (rapid, i imprescindible
    per a videos llargs com un set). Retorna (ret, desplacament): desplacament = segon del video original on
    comença el fitxer baixat (0 si s'ha baixat sencer)."""
    base = (f'yt-dlp -f "{FORMAT_TEMA}" --merge-output-format mp4 --cookies cookies.txt --js-runtime node '
            f'--remote-components ejs:github -o "{video_path}" "{font}" --no-playlist -q')
    def netejar():
        for f in (video_path, video_path + '.part'):
            if os.path.exists(f):
                os.remove(f)
    def ok():
        return os.path.exists(video_path) and os.path.getsize(video_path) > 10000
    netejar()
    if inici_manual is not None:
        a = max(0.0, float(inici_manual) - PADDING_TEMA)
        b = float(inici_manual) + durada * SPEED_FACTOR + PADDING_TEMA + 1.0
        print(f"   Baixant nomes el tros {int(a//60):02d}:{int(a%60):02d} - {int(b//60):02d}:{int(b%60):02d}")
        ret = os.system(f'{base} --download-sections "*{a:.2f}-{b:.2f}" --force-keyframes-at-cuts')
        if ret == 0 and ok():
            return 0, a
        print("   AVIS: no s'ha pogut baixar nomes el tros")
        netejar()
        durada_remota = get_durada_video_remot(font)
        if durada_remota is not None and durada_remota > MAX_BAIXADA_SENCERA:
            print(f"   AVIS: el video dura {int(durada_remota//60)} min; no es baixa sencer. Es fara servir la portada")
            return 1, 0.0
    return os.system(base), 0.0

def partir_nom(nom, max_chars=22):
    if len(nom) <= max_chars:
        return nom, ""
    idx = nom.rfind(' ', 0, max_chars)
    if idx == -1:
        idx = max_chars
    return nom[:idx].strip(), nom[idx:].strip()

def amplada_text(text, font_path, mida):
    try:
        font = ImageFont.truetype(font_path, mida)
        bbox = font.getbbox(text)
        return bbox[2] - bbox[0]
    except Exception:
        return len(text) * mida * 0.55

def ajustar_text(text, font_path, ample_max, mides):
    """Retorna (mida_font, [linies]) ajustant la mida i partint en 2 linies si cal."""
    text = text.strip()
    for mida in mides:
        if amplada_text(text, font_path, mida) <= ample_max:
            return mida, [text]

    mida_min = mides[-1]
    paraules = text.split(' ')
    if len(paraules) < 2:
        return mida_min, [text]

    millor = None
    for idx in range(1, len(paraules)):
        l1 = ' '.join(paraules[:idx])
        l2 = ' '.join(paraules[idx:])
        ample1 = amplada_text(l1, font_path, mida_min)
        ample2 = amplada_text(l2, font_path, mida_min)
        diferencia = abs(ample1 - ample2)
        if millor is None or diferencia < millor[0]:
            millor = (diferencia, l1, l2, max(ample1, ample2))
    _, l1, l2, ample_pitjor = millor

    for mida in mides:
        if amplada_text(l1, font_path, mida) <= ample_max and amplada_text(l2, font_path, mida) <= ample_max:
            return mida, [l1, l2]
    return mida_min, [l1, l2]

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

TRACKS_RAW = os.environ.get('TRACKS', '')
print("Carregant tracks rebuts...")
tracks = json.loads(TRACKS_RAW)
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

print(f"\nFont de portades: {COVER_FONT}")
print("Obtenint token de Spotify...")
spotify_token = get_spotify_token()
print("Token OK" if spotify_token else "Sense token Spotify")

mida_titol, linies_titol = ajustar_text(TITOL_ENV, FONT_BEBAS, AMPLE_MAX_TITOL, MIDES_TITOL)
titol_l1 = linies_titol[0]
titol_l2 = linies_titol[1] if len(linies_titol) > 1 else None
mida_subtitol, linies_subtitol = ajustar_text(SUBTITOL_ENV, FONT_SEMIBOLD, AMPLE_MAX_SUBTITOL, MIDES_SUBTITOL) if SUBTITOL_ENV else (28, [''])
subtitol_disp = linies_subtitol[0]

print(f"Titol: '{titol_l1}'" + (f" / '{titol_l2}'" if titol_l2 else "") + f" (mida {mida_titol})")
print(f"Subtitol: '{subtitol_disp}' (mida {mida_subtitol})")

clips_paths = []

max_pos = max(t['pos'] for t in tracks)
if PROVA_FOLLOW_MIG:
    print("\nPROVA ACTIVA: logo a baix + Follow/Thanks a la meitat del video")
elif STICKER_ACTIU:
    print(f"\nStickers Follow/Thanks actius, apareixeran al primer clip (#{max_pos})")

offsets_fons = {}
if FONS_URL:
    print(f"\nVideo generic de fons (nomes visual): {FONS_URL}")
    durada_fons_total = get_durada_video_remot(FONS_URL)
    if durada_fons_total:
        print(f"   Durada total: {int(durada_fons_total//60):02d}:{int(durada_fons_total%60):02d}")
        n = len(tracks)
        usable_inici = MARGE_FONS
        usable_fi = max(MARGE_FONS, durada_fons_total - MARGE_FONS)
        usable = max(0, usable_fi - usable_inici)
        if usable <= 0:
            usable_inici = 0
            usable = durada_fons_total
        bucket = usable / n
        for i, track in enumerate(sorted(tracks, key=lambda t: t['pos'])):
            durada_track = (DURADA_TOP1 + DURADA_OUTRO) if track['pos'] == 1 else DURADA_CLIP
            marge_bucket = max(0, bucket - durada_track)
            inici_bucket = usable_inici + i * bucket
            offset = inici_bucket + random.uniform(0, marge_bucket)
            offsets_fons[track['pos']] = max(0, min(offset, durada_fons_total - durada_track - 0.5))
    else:
        print(f"   AVIS: no s'ha pogut consultar la durada, es descarta el video de fons")
        FONS_URL = ''

for track in tracks:
    pos              = track['pos']
    nom              = track['nom']
    artista          = track.get('artista', '')
    yt_url           = track.get('yt_url')
    video_manual     = track.get('video_manual')
    timestamp_manual = track.get('timestamp_manual')
    visual_general   = track.get('visual_general', False)

    es_ultim = (pos == 1)
    es_primer = (pos == max_pos)
    durada = DURADA_TOP1 if es_ultim else DURADA_CLIP
    if es_ultim:
        durada += DURADA_OUTRO

    video_path = os.path.expanduser(f"~/video_{pos:02d}.mp4")
    audio_path = os.path.expanduser(f"~/audio_{pos:02d}.wav")
    thumb_path = os.path.expanduser(f"~/thumb_{pos:02d}.jpg")
    fons_path  = os.path.expanduser(f"~/fons_{pos:02d}.mp4")

    print(f"\n--- #{pos}: {nom} - {artista} ---")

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
        if COVER_FONT == 'youtube':
            cover_data = get_youtube_thumbnail(yt_url)
            if cover_data:
                with open(thumb_path, 'wb') as f:
                    f.write(cover_data)
                print(f"   Portada YouTube OK")
            else:
                cover_data = get_spotify_cover(nom, artista, spotify_token)
                if cover_data:
                    with open(thumb_path, 'wb') as f:
                        f.write(cover_data)
                    print(f"   Portada Spotify OK (fallback)")
        else:
            cover_data = get_spotify_cover(nom, artista, spotify_token)
            if cover_data:
                with open(thumb_path, 'wb') as f:
                    f.write(cover_data)
                print(f"   Portada Spotify OK")
            else:
                cover_data = get_youtube_thumbnail(yt_url)
                if cover_data:
                    with open(thumb_path, 'wb') as f:
                        f.write(cover_data)
                    print(f"   Portada YouTube OK (fallback)")

        if not os.path.exists(thumb_path) or os.path.getsize(thumb_path) < 1000:
            if spotify_token:
                cover_data = get_spotify_artist_image(artista, spotify_token)
                if cover_data:
                    with open(thumb_path, 'wb') as f:
                        f.write(cover_data)
                    print(f"   Portada Spotify artista OK (fallback)")

        if not os.path.exists(thumb_path) or os.path.getsize(thumb_path) < 1000:
            print(f"   AVIS: cap portada trobada per aquest track")
    else:
        print(f"   Sense portada (marcat manualment)")

    desplacament_tema = 0.0   # segon del video original on comenca el fitxer baixat (si nomes s'ha baixat un tros)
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
        ret, desplacament_tema = baixar_video_tema(font, video_path, timestamp_manual, durada)
    else:
        font = f"ytsearch1:{artista} {nom} official video"
        print(f"   Cerca: {artista} {nom}")
        ret, desplacament_tema = baixar_video_tema(font, video_path, timestamp_manual, durada)

    if ret != 0 or not os.path.exists(video_path) or os.path.getsize(video_path) < 10000:
        print(f"   No s'ha trobat videoclip - usant portada")
        output_path = f"{OUTPUT}/clip_{pos:02d}.mp4"
        if os.path.exists(thumb_path):
            os.system(f'ffmpeg -loop 1 -i "{thumb_path}" -f lavfi -i anullsrc=r=48000:cl=stereo -t {durada} -vf "scale=1080:1920:flags=lanczos:force_original_aspect_ratio=increase,crop=1080:1920,fps=30" {VIDEO_OPTS_CLIP} -r 30 -c:a aac -b:a 320k -ar 48000 -shortest "{output_path}" -y -loglevel error')
        else:
            os.system(f'ffmpeg -f lavfi -i color=c=black:s=1080x1920:d={durada} -f lavfi -i anullsrc=r=48000:cl=stereo -t {durada} -r 30 {VIDEO_OPTS_CLIP} -c:a aac -b:a 320k -ar 48000 -shortest "{output_path}" -y -loglevel error')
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
        inici = max(0.0, inici - desplacament_tema)
    else:
        inici = trobar_moment_impactant(audio_path, duracio_total, ESTIL) if os.path.exists(audio_path) else 30.0

    usar_fons_visual = False
    # imatge triada a la cerca d'imatges (un moment d'un set, del mateix DJ o d'un festival): te prioritat sobre el video generic
    _v_url, _v_ini = track.get('visual_url'), track.get('visual_inici')
    if _v_url and _v_ini not in (None, ''):
        try:
            offsets_fons[pos] = max(0.0, float(_v_ini))
            print(f"   Imatge triada ({track.get('visual_tipus') or 'cerca'}): {_v_url} a {int(offsets_fons[pos]//60):02d}:{offsets_fons[pos]%60:04.1f}")
            if baixar_tros_fons(_v_url, max(0, offsets_fons[pos] - PADDING_FONS), durada + 2 * PADDING_FONS, fons_path):
                usar_fons_visual = True
            else:
                print("   AVIS: no s'ha pogut baixar la imatge triada; es prova el video generic o el videoclip propi")
        except Exception as _e:
            print(f"   AVIS: imatge triada no valida ({_e}); es prova el video generic o el videoclip propi")
    if not usar_fons_visual and visual_general and FONS_URL and pos in offsets_fons:
        offset_fons = offsets_fons[pos]
        inici_baixada = max(0, offset_fons - PADDING_FONS)
        durada_baixada = durada + 2 * PADDING_FONS
        print(f"   Imatge del video generic seleccionada ({int(offset_fons//60):02d}:{int(offset_fons%60):02d})")
        ok_fons = baixar_tros_fons(FONS_URL, inici_baixada, durada_baixada, fons_path)
        if ok_fons:
            usar_fons_visual = True
        else:
            print(f"   AVIS: no s'ha pogut baixar el tram generic, s'usa la imatge propia")

    print(f"   VISUAL #{pos}: " + ("imatge en moviment (triada o video generic)" if usar_fons_visual else "videoclip original del tema"))
    PORTADA_SRCS[pos] = ((fons_path, PADDING_FONS + 0.1 * durada, PADDING_FONS + 0.9 * durada) if usar_fons_visual
                         else (video_path, inici + 0.1 * durada, inici + 0.9 * durada))

    output_path = f"{OUTPUT}/clip_{pos:02d}.mp4"

    nom_net = nom.replace("'", "").replace('"', '').replace(':', '-')
    nom_linia1, nom_linia2 = partir_nom(nom_net, max_chars=22)
    artista_net = artista.replace("'", "").replace('"', '').replace(':', '-')[:34]

    n_total = len(tracks)
    bar_progress = int(BAR_W * (n_total - pos + 1) / n_total)

    titol_l1_net = titol_l1.replace("'", "").replace('"', '')
    titol_l2_net = titol_l2.replace("'", "").replace('"', '') if titol_l2 else None
    subtitol_net = subtitol_disp.replace("'", "").replace('"', '')

    _amb_portada = os.path.exists(thumb_path) and os.path.getsize(thumb_path) > 1000
    _x_info = X_INFO if _amb_portada else BAR_X
    txt = []
    txt += OC.degradat_dalt(560, 0.55) + OC.degradat_baix(1480, 0.5)
    _t_lin, _t_mida = OC.titol_en_linies(TITOL_ENV, FONT_BEBAS)
    _items = [dict(text=l, font=FONT_BEBAS, mida=_t_mida, color='white', gap=(0 if i == 0 else 8)) for i, l in enumerate(_t_lin)]
    if (SUBTITOL_ENV):
        _items.append(dict(text=OC.neteja(SUBTITOL_ENV), font=FONT_SEMIBOLD, mida=40, color=COLOR_ACCENT, gap=16, filets=True, vora=2, ombra=2))
    _hdr, _ = OC.capcalera(_items)
    txt += _hdr
    _fitxa, _y_fi, _ = OC.fitxa(pos, nom, artista, _x_info, Y_NUM, dict(extrabold=FONT_EXTRABOLD, semibold=FONT_SEMIBOLD, medium=FONT_MEDIUM), color_num='white')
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
    visual_idx = 0
    seguent_idx = 1

    if usar_fons_visual:
        offset_dins_tros = min(PADDING_FONS, offsets_fons[pos])
        input_parts.append(f'-ss {offset_dins_tros:.2f} -i "{fons_path}"')
        visual_idx = seguent_idx
        seguent_idx += 1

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

    fc_parts = [f"[{visual_idx}:v]scale=1080:1920:flags=lanczos:force_original_aspect_ratio=increase,crop=1080:1920:(iw-1080)/2:(ih-1920)/2,unsharp=5:5:0.4:5:5:0.0[bg]"]
    if has_thumb:
        fc_parts.append(
            f"[{thumb_idx}:v]scale={COVER_W}:{COVER_H}:flags=lanczos:force_original_aspect_ratio=decrease,"
            f"pad={COVER_W}:{COVER_H}:(ow-iw)/2:(oh-ih)/2:color=black@0,setsar=1[cover]"
        )
        fc_parts.append(f"[bg][cover]overlay={COVER_X}:{COVER_Y}[withcover]")
        fc_parts.append("[withcover]fps=30,colorchannelmixer=ra=0.90:ga=0.90:ba=0.90[colored]")
    else:
        fc_parts.append("[bg]fps=30,colorchannelmixer=ra=0.90:ga=0.90:ba=0.90[colored]")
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
    cmd = f'ffmpeg {inputs} -t {durada} -filter_complex "{fc}" -map "{mapa_final}" -map "[aout]" {VIDEO_OPTS_CLIP} -r 30 -ac 2 -c:a aac -b:a 320k -ar 48000 "{output_path}" -y -loglevel error'

    os.system(cmd)
    clips_paths.append((pos, output_path))
    print(f"   OK clip generat")

clips_paths.sort(key=lambda x: x[0], reverse=True)
clips_valids = []
for pos, path in clips_paths:
    if os.path.exists(path) and os.path.getsize(path) > 1000:
        clips_valids.append(path)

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
output_final = f"{OUTPUT}/manual5_final.mp4"
cmd = f'ffmpeg {inputs_str}{extra_inputs} -filter_complex "{filter_complex}" -map "{mapa_video}" -map "[afinal]" {VIDEO_OPTS} -c:a aac -b:a 256k -ar 48000 {limit_durada} "{output_final}" -y -loglevel error'
os.system(cmd)
print("Video final generat!")

# ---------------- portades de TikTok (extra; si falla, el video ja esta fet) ----------------
try:
    if PORTADA_SRCS and os.path.exists(output_final):
        print("\nGenerant les portades...")
        _fonts = [PORTADA_SRCS[k] for k in sorted(PORTADA_SRCS)]          # primer el #1
        _fets = genera_portades(_fonts, titol=TITOL_ENV.upper(), subtitol=SUBTITOL_ENV, kicker="",
                                sortida=f"{OUTPUT}/manual5_portada.png", etiqueta="TOP 5", marca="", n=4)
        print(f"   {len(_fets)} portades generades")
    else:
        print("\nPortada: no hi ha cap video d'on treure el fotograma")
except Exception as _e:
    print(f"AVIS: portada no generada ({type(_e).__name__}: {_e})")
