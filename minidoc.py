# minidoc.py - mini-documental vertical (1080x1920) a partir d'un fitxer minidoc_<episodi>.json
#   - baixa nomes els trams necessaris de YouTube (clips i musica)
#   - plantilla: imatge a dalt, copia difuminada de fons, etiqueta d'any, text curt amb barra cian, barra de progres
#   - mescla d'audio: musica amb fades, so dels clips, veu en off opcional i reduccio de musica sota la veu
import os, sys, json, subprocess, shutil, glob, re, math
from PIL import Image, ImageDraw, ImageFont

EPISODI = (os.environ.get('EPISODI', 'headhunterz') or 'headhunterz').strip()
OUTPUT  = os.path.expanduser('~/output')
FONTS   = os.path.expanduser('~/fonts')
WORK    = os.path.expanduser('~/minidoc_work')
os.makedirs(OUTPUT, exist_ok=True)
shutil.rmtree(WORK, ignore_errors=True)
os.makedirs(WORK, exist_ok=True)

W, H, FPS = 1080, 1920, 30
CYAN = (0, 191, 255)
BOX_Y0, BOX_H = 320, 760          # zona on va la imatge (16:9 queda centrada, vertical s'ajusta a l'alcada)
BAR_Y = 1096                      # barra de progres
TEXT_Y = 1150                     # inici del bloc de text
TEXT_X = 100
TEXT_W = 800                      # TikTok tapa icones a la dreta (x>905) entre y 940 i 1640
TEXT_Y_MAX = 1560

FONT_XB = f"{FONTS}/Montserrat-ExtraBold.ttf"
FONT_MD = f"{FONTS}/Montserrat-Medium.ttf"
FONT_BD = f"{FONTS}/Montserrat-Bold.ttf"
for p in (FONT_XB, FONT_MD, FONT_BD):
    if not os.path.exists(p):
        print(f"ERROR: falta la font {p}")
        sys.exit(1)

FORMAT_VIDEO = ('bestvideo[height<=1080][vcodec!^=av01]+bestaudio[ext=m4a][audio_channels<=?2]/'
                'bestvideo[height<=1080][vcodec!^=av01]+bestaudio[audio_channels<=?2]/'
                'bestvideo[height<=1080]+bestaudio/best[height<=1080]/best')
FORMAT_AUDIO = 'bestaudio[audio_channels<=?2]/bestaudio'


def run(cmd, check=True):
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if check and r.returncode != 0:
        print("ORDRE:", ' '.join(str(c) for c in cmd)[:400])
        print(r.stdout[-3000:])
        raise RuntimeError("error d'ffmpeg/ordre")
    return r


# ----------------------------------------------------------------------------------------
#  JSON
# ----------------------------------------------------------------------------------------
JSON_PATH = f"minidoc_{EPISODI}.json"
if not os.path.exists(JSON_PATH):
    print(f"ERROR: no trobo {JSON_PATH} a l'arrel del repo")
    sys.exit(1)
CFG = json.load(open(JSON_PATH, encoding='utf-8'))
BEATS = CFG['beats']
HANDLE = CFG.get('handle', '@onedayonevibe')

t_acc = 0.0
for b in BEATS:
    b['t0'] = t_acc
    t_acc += float(b['dur'])
TOTAL = t_acc
print(f"Episodi '{EPISODI}': {len(BEATS)} plans, {TOTAL:.1f} s")


# ----------------------------------------------------------------------------------------
#  BAIXADES (nomes el tros necessari)
# ----------------------------------------------------------------------------------------
def yt_base():
    c = ['yt-dlp', '--js-runtime', 'node', '--remote-components', 'ejs:github', '--no-playlist', '-q']
    if os.path.exists('cookies.txt'):
        c += ['--cookies', 'cookies.txt']
    return c


def durada_remota(url):
    try:
        r = subprocess.run(yt_base() + ['--print', 'duration', url], capture_output=True, text=True, timeout=120)
        return float(r.stdout.strip().splitlines()[-1])
    except Exception:
        return None


def baixar_tram(url, a, b, base, audio):
    """Baixa nomes [a,b] segons. Retorna (fitxer, desplacament) o None."""
    for intent in (1, 2):
        for f in glob.glob(base + '*'):
            os.remove(f)
        if audio:
            cmd = yt_base() + ['-f', FORMAT_AUDIO, '-x', '--audio-format', 'wav',
                               '--download-sections', f'*{a:.2f}-{b:.2f}', '-o', base + '.%(ext)s', url]
            ext = '.wav'
        else:
            cmd = yt_base() + ['-f', FORMAT_VIDEO, '--merge-output-format', 'mp4',
                               '--download-sections', f'*{a:.2f}-{b:.2f}', '--force-keyframes-at-cuts',
                               '-o', base + '.mp4', url]
            ext = '.mp4'
        r = subprocess.run(cmd, capture_output=True, text=True)
        fitxer = base + ext
        if r.returncode == 0 and os.path.exists(fitxer) and os.path.getsize(fitxer) > 5000:
            return fitxer, a
        print(f"   intent {intent} fallit: {(r.stderr or r.stdout).strip()[-200:]}")
    # tram impossible: nomes si el video es curt (un short, per exemple) es baixa sencer
    d = durada_remota(url)
    if d is not None and d <= 900:
        print(f"   baixant el video sencer ({d:.0f} s)")
        for f in glob.glob(base + '*'):
            os.remove(f)
        full = base + '_full'
        if audio:
            cmd = yt_base() + ['-f', FORMAT_AUDIO, '-x', '--audio-format', 'wav', '-o', full + '.%(ext)s', url]
            ext = '.wav'
        else:
            cmd = yt_base() + ['-f', FORMAT_VIDEO, '--merge-output-format', 'mp4', '-o', full + '.mp4', url]
            ext = '.mp4'
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode == 0 and os.path.exists(full + ext) and os.path.getsize(full + ext) > 5000:
            return full + ext, 0.0
    return None


def fusionar(reqs, pad0, pad1, gap):
    """reqs: [(clau, url, t0, t1)] -> grups per URL amb trams que es toquen fusionats."""
    per_url = {}
    for clau, url, t0, t1 in reqs:
        per_url.setdefault(url, []).append((max(0.0, t0 - pad0), t1 + pad1, clau))
    grups = []
    for url, llista in per_url.items():
        llista.sort()
        cur = None
        for a, b, clau in llista:
            if cur and a <= cur['b'] + gap:
                cur['b'] = max(cur['b'], b)
                cur['claus'].append(clau)
            else:
                cur = {'url': url, 'a': a, 'b': b, 'claus': [clau]}
                grups.append(cur)
    return grups


def baixar_tot(reqs, prefix, audio, pad0, pad1, gap):
    res = {}
    for n, g in enumerate(fusionar(reqs, pad0, pad1, gap)):
        print(f" - {prefix} {n+1}: {g['url']}  {int(g['a']//60):02d}:{g['a']%60:05.2f} -> {int(g['b']//60):02d}:{g['b']%60:05.2f}")
        r = baixar_tram(g['url'], g['a'], g['b'], f"{WORK}/{prefix}{n}", audio)
        if r is None:
            print("   FALLA la baixada d'aquest tram")
        for clau in g['claus']:
            res[clau] = r
    return res


def sonda(fitxer):
    r = run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height',
             '-of', 'csv=p=0', fitxer])
    w, h = [int(x) for x in r.stdout.strip().splitlines()[0].split(',')[:2]]
    return w, h


# ----------------------------------------------------------------------------------------
#  Peces de cada pla (un pla pot tenir mes d'un clip: 'srcs')
# ----------------------------------------------------------------------------------------
def peces_del_pla(b):
    if 'srcs' in b:
        return [dict(s) for s in b['srcs']]
    if 'src' in b:
        return [dict(b['src'])]
    return [{}]


reqs_video = []
for b in BEATS:
    b['peces'] = peces_del_pla(b)
    t_loc = 0.0
    for k, p in enumerate(b['peces']):
        p['dur'] = float(p.get('dur', float(b['dur']) - t_loc if len(b['peces']) == 1 else b['dur'] / len(b['peces'])))
        p['src_len'] = float(p.get('src_len', p['dur']))
        p['sat'] = float(p.get('sat', b.get('sat', 1.0)))
        p['t_loc'] = t_loc
        t_loc += p['dur']
        if p.get('url'):
            reqs_video.append(((b['id'], k), p['url'], float(p['t']), float(p['t']) + p['src_len']))

print("Baixant clips de video...")
VID = baixar_tot(reqs_video, 'v', False, 2.0, 3.0, 8.0)

reqs_audio = []
for m in CFG.get('music', []):
    reqs_audio.append((m['id'], m['url'], float(m['start']), float(m['start']) + float(m['dur'])))
print("Baixant musica...")
AUD = baixar_tot(reqs_audio, 'a', True, 1.0, 1.5, 6.0)


# ----------------------------------------------------------------------------------------
#  Imatges (targetes i fotos) i capes de text
# ----------------------------------------------------------------------------------------
def font(path, mida):
    return ImageFont.truetype(path, mida)


def targeta(path, gran, etiqueta='', petit=''):
    img = Image.new('RGB', (1200, 676), (8, 14, 24))
    d = ImageDraw.Draw(img)
    for y in range(676):                        # degradat vertical suau
        c = int(10 + 26 * (1 - y / 676))
        d.line([(0, y), (1200, y)], fill=(c // 2, c, c + 14))
    d.rectangle([0, 0, 1200, 8], fill=CYAN)
    if etiqueta:
        f = font(FONT_BD, 30)
        d.text((600, 150), etiqueta, font=f, fill=(210, 225, 235), anchor='mm')
    f = font(FONT_XB, 300 if len(gran) <= 5 else 190)
    d.text((600, 340), gran, font=f, fill=CYAN, anchor='mm')
    if petit:
        f = font(FONT_MD, 30)
        d.text((600, 560), petit, font=f, fill=(210, 225, 235), anchor='mm')
    img.save(path)


def foto_a_1200(origen, path):
    im = Image.open(origen)
    try:
        from PIL import ImageOps
        im = ImageOps.exif_transpose(im)
    except Exception:
        pass
    im = im.convert('RGB')
    r = max(1200 / im.width, 676 / im.height)
    im = im.resize((int(im.width * r) + 1, int(im.height * r) + 1), Image.LANCZOS)
    x = (im.width - 1200) // 2
    y = (im.height - 676) // 2
    im.crop((x, y, x + 1200, y + 676)).save(path, quality=95)


def paraules(par):
    """Text amb **cian** -> llista de paraules; cada paraula es una llista de trams (text, cian).
    Aixi la puntuacio enganxada a una paraula ressaltada no se separa ('**Qlimax**.' = una sola paraula)."""
    words, cur = [], []
    for i, part in enumerate(par.split('**')):
        cian = (i % 2 == 1)
        buf = ''
        for ch in part:
            if ch.isspace():
                if buf:
                    cur.append((buf, cian))
                    buf = ''
                if cur:
                    words.append(cur)
                    cur = []
            else:
                buf += ch
        if buf:
            cur.append((buf, cian))
    if cur:
        words.append(cur)
    return words


def ample_paraula(f, w):
    return sum(f.getlength(t) for t, _ in w)


def maquetar(text, mida, ample):
    f = font(FONT_XB, mida)
    esp = f.getlength(' ')
    linies = []
    for par in text.split('\n'):
        cur, cur_w = [], 0.0
        for w in paraules(par):
            wl = ample_paraula(f, w)
            nou = wl if not cur else cur_w + esp + wl
            if cur and nou > ample:
                linies.append(cur)
                cur, cur_w = [w], wl
            else:
                cur.append(w)
                cur_w = nou
        if cur:
            linies.append(cur)
    return f, linies


def ample_linia(f, l):
    return sum(ample_paraula(f, w) for w in l) + f.getlength(' ') * (len(l) - 1)


def triar_mida(text, mida_max, max_linies):
    for mida in range(int(mida_max), 35, -2):
        f, linies = maquetar(text, mida, TEXT_W)
        ok_ample = all(ample_linia(f, l) <= TEXT_W for l in linies)
        if len(linies) <= max_linies and ok_ample and TEXT_Y + len(linies) * mida * 1.22 <= TEXT_Y_MAX:
            return mida, f, linies
    f, linies = maquetar(text, 36, TEXT_W)
    return 36, f, linies


def capa_text(b, path, box):
    """Imatge RGBA 1080x1920 amb etiqueta, text, barra i pista de progres. box=(x,y,w,h) de la imatge."""
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # pista de progres
    d.rectangle([0, BAR_Y, W, BAR_Y + 6], fill=(255, 255, 255, 60))
    # etiqueta d'any
    tag = b.get('tag', '')
    if tag:
        f = font(FONT_XB, 40)
        tw = f.getlength(tag)
        d.rounded_rectangle([64, 256, 64 + tw + 56, 256 + 66], radius=33, fill=CYAN + (255,))
        d.text((64 + 28, 256 + 33), tag, font=f, fill=(6, 12, 20), anchor='lm')
    # logo
    if os.path.exists('logo.png'):
        try:
            lg = Image.open('logo.png').convert('RGBA')
            r = 90 / lg.width
            lg = lg.resize((90, max(1, int(lg.height * r))), Image.LANCZOS)
            a = lg.getchannel('A').point(lambda v: int(v * 0.85))
            lg.putalpha(a)
            im.alpha_composite(lg, (W - 64 - 90, 256 + 33 - lg.height // 2))
        except Exception as e:
            print("   avis logo:", e)
    # etiqueta d'imatge il·lustrativa
    if b.get('illus'):
        f = font(FONT_MD, 24)
        txt = 'ILLUSTRATIVE FOOTAGE'
        tw = f.getlength(txt)
        x0, y0 = box[0] + 18, box[1] + box[3] - 56
        d.rounded_rectangle([x0, y0, x0 + tw + 32, y0 + 40], radius=8, fill=(0, 0, 0, 150))
        d.text((x0 + 16, y0 + 20), txt, font=f, fill=(255, 255, 255, 235), anchor='lm')
    # text
    mida, f, linies = triar_mida(b['text'], b.get('size', 60), 6)
    lh = int(mida * 1.22)
    alt = len(linies) * lh
    d.rounded_rectangle([64, TEXT_Y + 6, 74, TEXT_Y + alt - 6], radius=5, fill=CYAN + (255,))
    esp = f.getlength(' ')
    y = TEXT_Y
    for l in linies:
        x = TEXT_X
        for w in l:
            for tros, cian in w:
                d.text((x + 2, y + 3), tros, font=f, fill=(0, 0, 0, 120))
                d.text((x, y), tros, font=f, fill=(CYAN if cian else (255, 255, 255)) + (255,))
                x += f.getlength(tros)
            x += esp
        y += lh
    # pastilla final (ex: FOLLOW)
    if b.get('sub'):
        fs = font(FONT_XB, 34)
        tw = fs.getlength(b['sub'])
        y0 = TEXT_Y + alt + 34
        d.rounded_rectangle([TEXT_X, y0, TEXT_X + tw + 56, y0 + 66], radius=33, fill=CYAN + (255,))
        d.text((TEXT_X + 28, y0 + 33), b['sub'], font=fs, fill=(6, 12, 20), anchor='lm')
    im.save(path)


# ----------------------------------------------------------------------------------------
#  Render dels plans
# ----------------------------------------------------------------------------------------
os.makedirs(f"{WORK}/b", exist_ok=True)
Image.new('RGB', (W, 6), CYAN).save(f"{WORK}/bar.png")
FALLITS = []
CLIPS_AUDIO = []     # (fitxer, ss, len, t_inici, volum)


def preparar_peca(b, k, p):
    """Resol el fitxer d'origen de la peca. Retorna dict amb 'still' o 'file'."""
    clau = (b['id'], k)
    if p.get('foto') and os.path.exists(p['foto']):
        dest = f"{WORK}/foto_{b['id']}_{k}.png"
        foto_a_1200(p['foto'], dest)
        return {'still': dest}
    if p.get('url'):
        r = VID.get(clau)
        if r:
            fitxer, desp = r
            return {'file': fitxer, 'ss': max(0.0, float(p['t']) - desp)}
        FALLITS.append(b['id'])
    c = p.get('card') or b.get('card') or {}
    dest = f"{WORK}/card_{b['id']}_{k}.png"
    targeta(dest, c.get('big', b.get('tag', '') or CFG.get('titol', '')), c.get('label', ''), c.get('small', ''))
    return {'still': dest, 'card': True}


def ffmpeg_pla(b, idx):
    dur = float(b['dur'])
    peces = b['peces']
    entrades, cadenes, etiquetes = [], [], []
    box_final = None
    for k, p in enumerate(peces):
        src = preparar_peca(b, k, p)
        rate = p['src_len'] / p['dur'] if p['dur'] > 0 else 1.0
        if 'still' in src:
            entrades += ['-loop', '1', '-framerate', str(FPS), '-t', f"{p['dur']:.3f}", '-i', src['still']]
            pre = (f"[{k}:v]scale=1200:676,crop=1080:608:x='(in_w-out_w)*t/{max(p['dur'], 0.1):.3f}':y='(in_h-out_h)/2',"
                   f"fps={FPS},setpts=PTS-STARTPTS")
            ar = 1080 / 608
        else:
            entrades += ['-ss', f"{src['ss']:.3f}", '-t', f"{p['src_len']:.3f}", '-i', src['file']]
            w0, h0 = sonda(src['file'])
            ar = w0 / h0
            pre = f"[{k}:v]fps={FPS},setpts=PTS-STARTPTS"
            if rate < 0.98:
                pre += f",setpts=PTS/{rate:.5f},framerate=fps={FPS}"
            if p.get('audio', b.get('audio', 0)) and p.get('audio', b.get('audio', 0)) > 0:
                CLIPS_AUDIO.append((src['file'], src['ss'], p['src_len'], b['t0'] + p['t_loc'], float(p.get('audio', b.get('audio'))), rate))
        fosc = -0.95 if src.get('card') else -0.30
        sat = p['sat']
        eq = f",eq=saturation={sat:.2f}:brightness=-0.04" if abs(sat - 1.0) > 0.01 else ''
        # mides de la imatge dins la zona
        if ar >= 1.3:
            fw = 1080
            fh = int(round(1080 / ar / 2) * 2)
            if fh > BOX_H:
                fh = BOX_H
                fw = int(round(BOX_H * ar / 2) * 2)
        else:
            fh = BOX_H
            fw = int(round(BOX_H * ar / 2) * 2)
        fx, fy = (W - fw) // 2, BOX_Y0 + (BOX_H - fh) // 2
        if box_final is None:
            box_final = (fx, fy, fw, fh)
        cadenes.append(
            f"{pre},tpad=stop_mode=clone:stop_duration=30,trim=duration={p['dur']:.3f},setpts=PTS-STARTPTS{eq},split=2[a{k}][b{k}];"
            f"[a{k}]scale=270:480:force_original_aspect_ratio=increase,crop=270:480,boxblur=10:2,scale={W}:{H}:flags=bicubic,"
            f"eq=brightness={fosc}:saturation=0.85[bg{k}];"
            f"[b{k}]scale={fw}:{fh}:flags=lanczos[fg{k}];"
            f"[bg{k}][fg{k}]overlay={fx}:{fy}:shortest=1,format=yuv420p[v{k}]")
        etiquetes.append(f"[v{k}]")
    K = len(peces)
    ov = f"{WORK}/b/ov_{b['id']}.png"
    capa_text(b, ov, box_final)
    entrades += ['-loop', '1', '-framerate', str(FPS), '-t', f"{dur:.3f}", '-i', ov,
                 '-loop', '1', '-framerate', str(FPS), '-t', f"{dur:.3f}", '-i', f"{WORK}/bar.png"]
    graf = ';'.join(cadenes) + ';'
    if K > 1:
        graf += ''.join(etiquetes) + f"concat=n={K}:v=1:a=0[vb];"
    else:
        graf += f"{etiquetes[0]}null[vb];"
    fade_text = '' if b.get('continu') else f",fade=in:st=0.10:d=0.40:alpha=1"
    graf += f"[{K}:v]format=rgba{fade_text}[ov];[vb][ov]overlay=0:0:format=auto[vt];"
    graf += f"[vt][{K+1}:v]overlay=x='(t+{b['t0']:.3f})/{TOTAL:.3f}*w-w':y={BAR_Y}:eval=frame:format=auto[vo];"
    ultim = (idx == len(BEATS) - 1)
    graf += (f"[vo]fade=out:st={dur-0.6:.3f}:d=0.6,format=yuv420p[vf]" if ultim else "[vo]format=yuv420p[vf]")
    script = f"{WORK}/b/graf_{b['id']}.txt"
    open(script, 'w').write(graf)
    out = f"{WORK}/b/{idx:02d}_{b['id']}.mp4"
    cmd = (['ffmpeg', '-y', '-loglevel', 'error'] + entrades +
           ['-filter_complex_script', script, '-map', '[vf]', '-an', '-r', str(FPS), '-t', f"{dur:.3f}",
            '-c:v', 'libx264', '-preset', 'medium', '-crf', '16', '-maxrate', '24M', '-bufsize', '48M',
            '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
            '-video_track_timescale', '15360', out])
    run(cmd)
    return out


print("Renderitzant plans...")
FITXERS = []
for i, b in enumerate(BEATS):
    print(f" - pla {b['id']} ({b['dur']} s)")
    FITXERS.append(ffmpeg_pla(b, i))

llista = f"{WORK}/llista.txt"
with open(llista, 'w') as f:
    for x in FITXERS:
        f.write(f"file '{x}'\n")
VIDEO_SENSE_AUDIO = f"{WORK}/video.mp4"
run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', llista, '-c', 'copy', VIDEO_SENSE_AUDIO])


# ----------------------------------------------------------------------------------------
#  Audio
# ----------------------------------------------------------------------------------------
def expr_vol(pts):
    """pts relatius a l'inici de l'element: [[t,v],...] interpolacio lineal."""
    e = f"{pts[-1][1]}"
    for (t0, v0), (t1, v1) in reversed(list(zip(pts, pts[1:]))):
        e = f"if(lt(t,{t1}),{v0}+({v1}-{v0})*(t-{t0})/({t1}-{t0}),{e})"
    return f"if(lt(t,{pts[0][0]}),{pts[0][1]},{e})"


ENT, FILT = [], []
bus_musica, bus_clips, bus_veu = [], [], []
FMT = "aformat=sample_rates=44100:channel_layouts=stereo"


def afegir(fitxer, ss, longitud, at, vol, fi, fo, bus, lowpass=None, pts=None, rate=1.0):
    n = len(ENT) // 2
    ENT.extend(['-i', fitxer])
    cad = f"[{n}:a]atrim=start={ss:.3f}:duration={longitud:.3f},asetpts=PTS-STARTPTS"
    if abs(rate - 1.0) > 0.01:
        cad += f",atempo={max(0.5, rate):.4f}"
    cad += f",{FMT}"
    if lowpass:
        cad += f",lowpass=f={lowpass}"
    dur_sortida = longitud / rate if abs(rate - 1.0) > 0.01 else longitud
    if fi > 0:
        cad += f",afade=t=in:st=0:d={fi}"
    if fo > 0:
        cad += f",afade=t=out:st={max(0.0, dur_sortida - fo):.3f}:d={fo}"
    if pts:
        cad += f",volume='{expr_vol(pts)}':eval=frame"
    elif abs(vol - 1.0) > 0.001:
        cad += f",volume={vol}"
    ms = int(round(at * 1000))
    cad += f",adelay={ms}|{ms}[x{n}]"
    FILT.append(cad)
    bus.append(f"[x{n}]")


for m in CFG.get('music', []):
    r = AUD.get(m['id'])
    if not r:
        print(f"AVIS: no s'ha pogut baixar la musica '{m['id']}'; es deixa en silenci")
        continue
    fitxer, desp = r
    afegir(fitxer, float(m['start']) - desp, float(m['dur']), float(m['at']), float(m.get('vol', 1.0)),
           float(m.get('fade_in', 0.3)), float(m.get('fade_out', 0.5)), bus_musica,
           lowpass=m.get('lowpass'), pts=m.get('vol_pts'))

for fitxer, ss, longitud, at, vol, rate in CLIPS_AUDIO:
    afegir(fitxer, ss, longitud, at, vol, 0.15, 0.25, bus_clips, rate=rate)

for v in CFG.get('voice', []):
    if os.path.exists(v['file']):
        n = len(ENT) // 2
        ENT.extend(['-i', v['file']])
        ms = int(round(float(v['at']) * 1000))
        FILT.append(f"[{n}:a]{FMT},volume={v.get('vol', 1.0)},adelay={ms}|{ms}[x{n}]")
        bus_veu.append(f"[x{n}]")
    else:
        print(f"Nota: no hi ha {v['file']}; el pla queda sense veu (la musica ja baixa en aquest tram)")

buses = []
if bus_musica:
    FILT.append(''.join(bus_musica) + f"amix=inputs={len(bus_musica)}:duration=longest:normalize=0[mus0]")
    ult = 'mus0'
    for j, dk in enumerate(CFG.get('duck', [])):
        a, bb, g = float(dk['from']), float(dk['to']), float(dk['gain'])
        FILT.append(f"[{ult}]volume='1-(1-{g})*min(1,max(0,(t-{a})/0.35))*min(1,max(0,({bb}-t)/0.6))':eval=frame[mus{j+1}]")
        ult = f"mus{j+1}"
    buses.append(f"[{ult}]")
if bus_clips:
    FILT.append(''.join(bus_clips) + f"amix=inputs={len(bus_clips)}:duration=longest:normalize=0[clp]")
    buses.append('[clp]')
if bus_veu:
    FILT.append(''.join(bus_veu) + f"amix=inputs={len(bus_veu)}:duration=longest:normalize=0[veu]")
    buses.append('[veu]')

AUDIO_FINAL = f"{WORK}/mix.wav"
if buses:
    FILT.append(''.join(buses) + f"amix=inputs={len(buses)}:duration=longest:normalize=0,"
                f"loudnorm=I=-14:TP=-1.5:LRA=11,aresample=44100,atrim=0:{TOTAL:.3f},asetpts=PTS-STARTPTS[aout]")
    open(f"{WORK}/audio.txt", 'w').write(';\n'.join(FILT))
    run(['ffmpeg', '-y', '-loglevel', 'error'] + ENT + ['-filter_complex_script', f"{WORK}/audio.txt",
         '-map', '[aout]', '-t', f"{TOTAL:.3f}", AUDIO_FINAL])
else:
    print("AVIS: no hi ha cap font d'audio; el video quedara mut")
    AUDIO_FINAL = None

FINAL = f"{OUTPUT}/minidoc_final.mp4"
if AUDIO_FINAL:
    run(['ffmpeg', '-y', '-loglevel', 'error', '-i', VIDEO_SENSE_AUDIO, '-i', AUDIO_FINAL, '-c:v', 'copy',
         '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', FINAL])
else:
    shutil.copy(VIDEO_SENSE_AUDIO, FINAL)

if not os.path.exists(FINAL) or os.path.getsize(FINAL) < 100000:
    print("ERROR: el video final no s'ha generat correctament")
    sys.exit(1)
print(f"\nVideo final: {FINAL}  ({os.path.getsize(FINAL)/1024/1024:.1f} MB, {TOTAL:.0f} s)")
if FALLITS:
    print("AVIS: plans amb targeta perque no s'ha pogut baixar el clip: " + ', '.join(sorted(set(FALLITS))))
