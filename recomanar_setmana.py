import os, re, json
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

# ODOV Global - recomanacions de la setmana (per al Top 5 Releases).
# Reutilitza, sense tocar-lo, el lector de HDRR de releases_candidats.py (llista de nous llancaments, Top 100,
# chart propi, memoria cau). Aqui nomes s'hi afegeix: finestra de 7 dies, puntuacio amb popularitat i diversitat d'artistes.
# No publica res. Escriu recomanacions_setmana.json.
#
# Variables: DIES (7), N (10), INCLOURE ('hardstyle' = hardstyle/euphoric/rawstyle, 'tot' = tot el que llista HDRR).

MARCA = '# ---------------------------------------------------------------- principal'
BASE_PY = os.environ.get('BASE_PY', 'releases_candidats.py')
OUT_PATH = os.environ.get('OUT_JSON', 'recomanacions_setmana.json')

try:
    src = open(BASE_PY, encoding='utf-8').read()
except OSError as e:
    raise SystemExit(f"No trobo {BASE_PY}: aquest script el necessita al costat ({e})")
if MARCA not in src:
    raise SystemExit(f"{BASE_PY} ha canviat: no hi trobo la marca '{MARCA}'. Cal revisar recomanar_setmana.py")

ns = {'__name__': 'releases_candidats_base', '__file__': BASE_PY}
exec(compile(src.split(MARCA)[0], BASE_PY, 'exec'), ns)     # nomes les definicions; no executa el proces diari

llegir_llista, llegir_top100, llegir_chart = ns['llegir_llista'], ns['llegir_top100'], ns['llegir_chart']
puntuar, info_tema, portada_gran = ns['puntuar'], ns['info_tema'], ns['portada_gran']
norm, base_titol, genere_valid = ns['norm'], ns['base_titol'], ns['genere_valid']
RE_VERSIO, BASE, AVISOS, CACHE, CACHE_PATH = ns['RE_VERSIO'], ns['BASE'], ns['AVISOS'], ns['CACHE'], ns['CACHE_PATH']
avis = ns['avis']

PES_POPULARITAT = 0.5      # cada punt de popularitat de HDRR (0-100) suma 0.5
MAX_ENRIQUIR = 20          # nomes es consulten les pagines dels millors segons la puntuacio previa


def entorn_int(nom, per_defecte):
    try:
        return max(1, int(os.environ.get(nom, '') or per_defecte))
    except ValueError:
        return per_defecte


DIES = entorn_int('DIES', 7)
N = entorn_int('N', 10)
INCLOURE = (os.environ.get('INCLOURE', 'hardstyle') or 'hardstyle').strip().lower()

data_env = os.environ.get('DATA', '').strip()
if data_env:
    avui = datetime.strptime(data_env, '%Y-%m-%d').date()
else:
    avui = datetime.now(ZoneInfo('Europe/Madrid')).date()
desde = avui - timedelta(days=DIES - 1)
print(f"Finestra: {desde} .. {avui} ({DIES} dies) | genere: {INCLOURE} | N={N}\n")

RANG_VERSIO = {'extended': 1, 'radio': 2}


def tipus_versio(t):
    m = RE_VERSIO.search(t)
    if not m:
        return 0
    return RANG_VERSIO.get(m.group(1).lower().split()[0], 3)


def nom_net(t):
    t = re.sub(r'(?i)\s*[\(\[][^)\]]*\b(extended|radio|edit|mix)\b[^)\]]*[\)\]]\s*$', '', t)
    t = re.sub(r'(?i)\s+-\s+[^-]*\b(extended|radio edit|edit)\b[^-]*$', '', t)
    return t.strip() or t


def artistes_text(llista):
    if not llista:
        return ''
    if len(llista) == 1:
        return llista[0]
    return ', '.join(llista[:-1]) + ' & ' + llista[-1]


totes = llegir_llista(desde)
rang = [e for e in totes if e['data'] and desde <= e['data'] <= avui]
print(f"Llegits: {len(totes)} | dins la finestra: {len(rang)}")
if not rang:
    avis("Cap llancament dins la finestra (potser HDRR encara no els ha afegit)")

ok = genere_valid if INCLOURE == 'hardstyle' else (lambda g: True)
filtrats = [e for e in rang if ok(e['genere'])]
print(f"Despres del filtre de genere: {len(filtrats)}")

# una sola versio per tema: la mes original
grups = {}
for e in filtrats:
    e['versio'] = bool(RE_VERSIO.search(e['titol']))
    clau = (base_titol(e['titol']), norm(e['artistes'][0]) if e['artistes'] else '')
    grups.setdefault(clau, []).append(e)
unics = []
for g in grups.values():
    g.sort(key=lambda e: (tipus_versio(e['titol']), e['data']))
    unics.append(g[0])
# extended i radio edit son la versio normal del tema; nomes es penalitzen remix, slowed, speed up, etc.
for e in unics:
    e['versio'] = tipus_versio(e['titol']) >= 3

# no repetir temes ja publicats (historial opcional)
ja_fets = set()
for p in ns['llegir_historial']():
    if p.get('titol') and p.get('artistes'):
        ja_fets.add((base_titol(p['titol']), norm(p['artistes'][0])))
abans = len(unics)
unics = [e for e in unics if (base_titol(e['titol']), norm(e['artistes'][0]) if e['artistes'] else '') not in ja_fets]
if abans != len(unics):
    print(f"Descartats per haver-se publicat ja: {abans - len(unics)}")

top100 = llegir_top100()
chart = llegir_chart()
print(f"Artistes al Top 100: {len(top100)} | temes al chart propi: {len(chart)}")

for e in unics:
    e['punts'], e['motius'] = puntuar(e, top100, chart)
unics.sort(key=lambda e: (-e['punts'], e['titol'].lower()))

# popularitat: nomes per als millors de la puntuacio previa
for e in unics[:MAX_ENRIQUIR]:
    info = info_tema(e)
    e['info'] = info
    pop = info.get('popularitat')
    if pop is not None:
        extra = PES_POPULARITAT * pop
        e['punts'] = round(e['punts'] + extra, 1)
        e['motius'].append(f"popularitat {pop}/100 (+{extra:.1f})")
for e in unics:
    e.setdefault('info', {'spotify_id': '', 'popularitat': None, 'isrc': ''})
unics.sort(key=lambda e: (-e['punts'], e['titol'].lower()))

# diversitat: un tema per artista principal; si no n'hi ha prou, es relaxa
triats, usats, sobrants = [], set(), []
for e in unics:
    a0 = norm(e['artistes'][0]) if e['artistes'] else ''
    if a0 and a0 in usats:
        sobrants.append(e)
        continue
    usats.add(a0)
    triats.append(e)
if len(triats) < N:
    triats += sobrants[:N - len(triats)]
triats = triats[:N]

print("\n--- Recomanacions ---")
for i, e in enumerate(triats, 1):
    print(f"{i:2d}. {e['punts']:5.1f}  {e['titol']} | {', '.join(e['artistes'])} | {e['genere']} | {e['data']}  {'; '.join(e['motius'])}")

temes = []
for i, e in enumerate(triats, 1):
    info = e['info']
    temes.append({
        'pos': i,
        'nom': nom_net(e['titol']),
        'titol_original': e['titol'],
        'artista': artistes_text(e['artistes']),
        'artistes': e['artistes'],
        'genere': e['genere'],
        'data': str(e['data']),
        'punts': e['punts'],
        'motius': e['motius'],
        'versio': bool(e.get('versio')),
        'popularitat': info.get('popularitat'),
        'spotify_url': f"https://open.spotify.com/track/{info['spotify_id']}" if info.get('spotify_id') else '',
        'hdrr_url': f"{BASE}{e['slug']}" if e.get('slug') else '',
        'portada': portada_gran(e['portada']),
    })

try:
    with open(CACHE_PATH, 'w', encoding='utf-8') as f:
        json.dump(CACHE, f, ensure_ascii=False, indent=0)
except Exception as ex:
    avis(f"No he pogut desar la memoria cau: {ex}")

res = {
    'versio': 1,
    'generat': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
    'desde': str(desde), 'fins': str(avui), 'dies': DIES, 'incloure': INCLOURE, 'font': 'hdrr.info',
    'temes': temes,
    'estadistiques': {'llegits': len(totes), 'dins_finestra': len(rang), 'despres_filtre': len(filtrats),
                      'unics': len(unics), 'artistes_top100': len(top100), 'temes_chart_propi': len(chart)},
    'avisos': AVISOS,
}
with open(OUT_PATH, 'w', encoding='utf-8') as f:
    json.dump(res, f, ensure_ascii=False, indent=1)
print(f"\nEscrit {OUT_PATH}: {len(temes)} recomanacions")
