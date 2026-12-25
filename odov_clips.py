# odov_clips.py - v1 - EXPLORADOR DE CLIPS D'ODOV STUDIO
# Baixa els videos candidats en petit i en fa lamines de fotogrames amb el minut a sobre, per triar el clip de cada pla.
# Tambe escolta els temes candidats i diu on cauen els drops. No fa servir Gemini: no costa res.
#
#  VIDEOS   un per linia o separats per ;    nom | enllac | tram(opcional, 10:00-12:30)
#  CERQUES  separades per ;                  es queda els 2 primers resultats de YouTube de cada una
#  MUSICA   separats per ;                   enllac o nom del tema
#  Si es deixa tot buit, fa servir la llista del projecte de sota.
import os, re, sys, glob, json, math, wave, shutil, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont

PROJECTES = {'headhunterz': {
    'videos': [
        ('qlimax2019_recap', 'https://www.youtube.com/watch?v=4pSDhXUrIlQ', ''),
        ('qlimax2019_set', 'https://www.youtube.com/watch?v=TY9MVXs-3XI', ''),
        ('qlimax2003', 'https://youtu.be/-LMT0B2hJNQ', ''),
        ('defqon2016_legends', 'https://www.youtube.com/watch?v=Ic8NFI96f58', ''),
        ('defqon2016_cabina', 'https://www.youtube.com/watch?v=y4osVSIls8o', ''),
        ('defqon2017_anunci', 'https://www.youtube.com/watch?v=KxQJd8YTbMo', ''),
        ('ziggo2017', 'https://youtu.be/bZkK1DgipzQ', ''),
        ('tilburg2023', 'https://www.youtube.com/watch?v=bhFULuCQr_A', ''),
        ('sydney2025_a', 'https://youtube.com/shorts/QaN55A4yWYI', ''),
        ('sydney2025_b', 'https://www.youtube.com/shorts/PmoJg_qJCbc', ''),
        ('projectone2026', 'https://youtu.be/0IIjOpc7S2Y', '')],
    'cerques': ['Headhunterz Qlimax 2007 live', 'Headhunterz Vlogs From Within', 'Headhunterz old studio interview',
                'Headhunterz leaving hardstyle 2014', 'Headhunterz EPIK 2025 Sydney mystery guest'],
    'musica': ['Headhunterz Rock Civilization original mix']}}

ARTISTA = (os.environ.get('ARTISTA') or 'Headhunterz').strip()
OUT, WORK = os.path.expanduser('~/output'), os.path.expanduser('~/clips_tmp')
shutil.rmtree(OUT, ignore_errors=True)
os.makedirs(OUT)
os.makedirs(WORK, exist_ok=True)
CLIENTS = ['', 'youtube:player_client=default,web_safari', 'youtube:player_client=tv,web_safari,mweb']
MAX_DUR = 2 * 3600 + 900
COLS, FILES, CW, CH = 5, 8, 320, 180
AVISOS, INDEX, MUSICA = [], [], []


def segons(v):
    t = 0.0
    for p in str(v).strip().split(':'):
        t = t * 60 + float(p)
    return t


def mmss(s):
    s = int(round(s))
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def avis(t):
    print("AVIS:", t, flush=True)
    AVISOS.append(t)


def trossos(v):
    return [x.strip() for x in re.split(r'[;\n]', v or '') if x.strip()]


def yt(args, timeout=1500):
    c = ['yt-dlp', '--js-runtime', 'node', '--remote-components', 'ejs:github', '--no-playlist', '-q', '--no-warnings']
    if os.path.exists('cookies.txt'):
        c += ['--cookies', 'cookies.txt']
    try:
        return subprocess.run(c + args, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(args, 1, '', 'massa lent')


def info(url):
    r = yt(['-J', url], 180)
    try:
        d = json.loads(r.stdout)
    except ValueError:
        return None, (r.stderr.strip().split('\n') or ['?'])[-1][:200]
    d = (d.get('entries') or [d])[0] or {}
    mides = [min(f.get('width') or 0, f.get('height') or 0) for f in d.get('formats') or []]
    return {'id': d.get('id'), 'titol': d.get('title') or '', 'canal': d.get('channel') or d.get('uploader') or '', 'dur': float(d.get('duration') or 0),
            'data': d.get('upload_date') or '', 'qualitat': max(mides, default=0)}, ''


def buscar(q, n=2):
    r = yt(['--flat-playlist', '-J', f'ytsearch6:{q}'], 180)
    try:
        ee = json.loads(r.stdout).get('entries') or []
    except ValueError:
        avis(f"la cerca '{q}' ha fallat: {r.stderr.strip()[-150:]}")
        return []
    ee = [e for e in ee if e and 8 <= (e.get('duration') or 0) <= MAX_DUR]
    return [(f"https://www.youtube.com/watch?v={e['id']}", e.get('title') or '') for e in ee[:n]]


def baixar(url, f, fmt, extra=()):
    for client in CLIENTS:
        r = yt(['-f', fmt, *extra, '-o', f] + (['--extractor-args', client] if client else []) + [url])
        ff = [x for x in glob.glob(glob.escape(f.replace('.%(ext)s', '')) + '.*') if not x.endswith('.part') and os.path.getsize(x) > 10000]
        if ff:
            return ff[0], ''
    return None, (r.stderr.strip().split('\n') or ['?'])[-1][:200]


def lamines(nom, fitxer, a, b, titol):
    dur = b - a
    pas = next(p for lim, p in ((60, 1), (180, 2), (420, 4), (1200, 8), (4500, 15), (1e9, 25)) if dur <= lim)
    d = f"{WORK}/{nom}_f"
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-ss', f'{a:.2f}', '-t', f'{dur:.2f}', '-i', fitxer, '-vf',
                    f"fps=1/{pas}:round=up:start_time=0,scale={CW}:{CH}:force_original_aspect_ratio=decrease,pad={CW}:{CH}:(ow-iw)/2:(oh-ih)/2",
                    '-q:v', '3', f"{d}/%05d.jpg"], capture_output=True)
    ff, noms = sorted(glob.glob(f"{d}/*.jpg")), []
    font, gran = ImageFont.load_default(20), ImageFont.load_default(24)
    per = COLS * FILES
    for k in range(0, len(ff), per):
        grup = ff[k:k + per]
        im = Image.new('RGB', (COLS * CW, 40 + math.ceil(len(grup) / COLS) * CH), 'black')
        dr = ImageDraw.Draw(im)
        dr.text((8, 5), f"{nom} | {titol[:80]} | cada {pas} s", font=gran, fill='white')
        for i, x in enumerate(grup):
            px, py = i % COLS * CW, 40 + i // COLS * CH
            im.paste(Image.open(x), (px, py))
            t = mmss(a + (k + i) * pas)
            dr.rectangle((px, py, px + 12 + 11 * len(t), py + 26), fill='black')
            dr.text((px + 5, py + 1), t, font=font, fill='yellow')
        n = f"{nom}_{k // per + 1:02d}.jpg"
        im.save(f"{OUT}/{n}", quality=80)
        noms.append(n)
    return noms, pas


def drops(fitxer):
    """Moments on els greus tornen de cop despres d'una part tranquil·la, de mes a menys forts."""
    wav = f"{WORK}/tema.wav"
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', fitxer, '-af', 'lowpass=f=150', '-ac', '1', '-ar', '4000', '-c:a', 'pcm_s16le', wav], check=True)
    with wave.open(wav, 'rb') as w:
        x = np.frombuffer(w.readframes(w.getnframes()), dtype='<i2').astype(np.float32) / 32768
    e = np.sqrt((x[:len(x) // 400 * 400].reshape(-1, 400) ** 2).mean(1))      # un valor cada 0,1 s
    c = np.concatenate([[0], np.cumsum(e)])
    llocs = [(((c[i + 80] - c[i]) / 80 - (c[i] - c[i - 80]) / 80), i / 10) for i in range(80, len(e) - 80)]
    tria = []
    for v, t in sorted(llocs, reverse=True):
        if v > 0.15 * max(llocs)[0] and all(abs(t - u) > 12 for _, u in tria):
            tria.append((v, t))
        if len(tria) == 5:
            break
    m = tria[0][0] if tria else 1
    return [{'segon': round(t, 1), 'minut': mmss(t), 'forca': round(100 * float(v) / m)} for v, t in tria], len(e) / 10


# ------------------------------------------------------------------ llista de feina
videos = []
for l in trossos(os.environ.get('VIDEOS')):
    p = [y.strip() for y in l.split('|')]
    if len(p) == 1:
        p = [f"video{len(videos) + 1}", p[0]]
    videos.append((p[0], p[1], p[2] if len(p) > 2 else ''))
cerques, temes = trossos(os.environ.get('CERQUES')), trossos(os.environ.get('MUSICA'))
if not (videos or cerques or temes):
    pr = PROJECTES.get(ARTISTA.lower())
    if not pr:
        sys.exit(f"ERROR: no tinc cap llista per a {ARTISTA}. Escriu videos o cerques.")
    videos, cerques, temes = list(pr['videos']), pr['cerques'], pr['musica']
for q in cerques:
    base = re.sub(r'[^a-z0-9]+', '_', q.lower().replace(ARTISTA.lower(), '')).strip('_')[:24] or 'cerca'
    for i, (u, t) in enumerate(buscar(q)):
        print(f"cerca '{q}': {t} {u}", flush=True)
        videos.append((f"c_{base}_{i + 1}", u, ''))

vistos = set()
for nom, url, tram in videos:
    nom = re.sub(r'[^A-Za-z0-9_-]', '_', nom)
    print(f"{nom}: {url}", flush=True)
    d, err = info(url)
    if not d or not d['dur']:
        avis(f"{nom}: no es pot obrir ({err})")
        continue
    if (d['id'], tram) in vistos:
        continue
    vistos.add((d['id'], tram))
    a, b = 0.0, d['dur']
    if tram:
        a, b = (segons(x) for x in tram.split('-'))
        b = min(b, d['dur'])
    if b - a > MAX_DUR or b <= a:
        avis(f"{nom}: tram massa llarg o incorrecte")
        continue
    f, err = baixar(url, f"{WORK}/{nom}.%(ext)s", 'bv*[height<=360]/bv*[width<=360]/b[height<=360]/wv*/w')
    if not f:
        avis(f"{nom}: no s'ha pogut baixar ({err})")
        continue
    noms, pas = lamines(nom, f, a, b, d['titol'])
    os.remove(f)
    if not noms:
        avis(f"{nom}: s'ha baixat pero no se n'ha pogut treure cap fotograma")
        continue
    INDEX.append({'nom': nom, 'url': f"https://www.youtube.com/watch?v={d['id']}", **d, 'tram': tram, 'pas': pas, 'lamines': noms})
    print(f"   {d['titol']} | {mmss(d['dur'])} | {d['qualitat']}p | {len(noms)} lamines", flush=True)

for t in temes:
    url = t if t.startswith('http') else next(iter(buscar(t, 1)), ('', ''))[0]
    d, err = info(url) if url else (None, 'cap resultat')
    f = baixar(url, f"{WORK}/tema_yt.%(ext)s", 'ba/b')[0] if d else None
    if not f:
        avis(f"musica '{t}': no s'ha pogut baixar ({err})")
        continue
    dd, dur = drops(f)
    os.remove(f)
    MUSICA.append({'tema': t, 'url': url, 'titol': d['titol'], 'canal': d['canal'], 'dur': dur, 'drops': dd})

with open(f"{OUT}/clips.json", 'w', encoding='utf-8') as fh:
    json.dump({'versio': 1, 'artista': ARTISTA, 'videos': INDEX, 'musica': MUSICA, 'avisos': AVISOS}, fh, ensure_ascii=False, indent=1)
md = [f"# Clips candidats · {ARTISTA}", '', '| Nom | Video | Durada | Qualitat |', '| --- | --- | --- | --- |']
md += [f"| {v['nom']} | [{v['titol'].replace('|', '/')}]({v['url']}) | {mmss(v['dur'])} | {v['qualitat']}p |" for v in INDEX]
for m in MUSICA:
    md += ['', f"**{m['titol'].replace('|', '/')}**: " + ', '.join(f"{x['minut']} ({x['forca']}%)" for x in m['drops'])]
if AVISOS:
    md += ['', '## Avisos', ''] + [f"- {x}" for x in AVISOS]
if os.environ.get('GITHUB_STEP_SUMMARY'):
    with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as fh:
        fh.write('\n'.join(md) + '\n')
print('\n'.join(md))
if not INDEX and not MUSICA:
    sys.exit("ERROR: no s'ha pogut baixar res. Segurament cal renovar cookies.txt al Drive.")
