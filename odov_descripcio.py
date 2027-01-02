# odov_descripcio.py - v1.0 - DESCRIPCIO I 4 HASHTAGS PER A TIKTOK, AMB GEMINI
# Generic: serveix per a qualsevol format. La web app l'executa amb el workflow descripcio.yml i despres llegeix el JSON.
#
#  FORMAT_ID    id del format (nom del fitxer de sortida)        p. ex. top5releases
#  FORMAT_NOM   nom del format                                   p. ex. Top 5 Releases
#  FORMAT_DESC  que es el video (frase en angles, opcional)
#  GENERE       hard | electronic
#  SETMANA      text de la setmana (opcional)
#  FOCUS        que ha de destacar la frase (opcional). Per defecte: el tema numero 1 i el seu artista
#  TEMES        JSON  [{pos, nom, artista}]   (pos 1 = el primer de la llista)
#  OUT_JSON     fitxer de sortida (per defecte descripcio_<FORMAT_ID>.json)
#  GEMINI_API_KEY  (secret del repo)
import os, re, sys, json, time, datetime, unicodedata
import requests

CLAU = (os.environ.get('GEMINI_API_KEY') or '').strip()
BASE = os.environ.get('GEMINI_BASE') or 'https://generativelanguage.googleapis.com/v1beta'
MODELS = [m.strip() for m in (os.environ.get('GEMINI_MODELS') or 'gemini-3.8-flash,gemini-3.6-flash').split(',') if m.strip()]
FORMAT_ID = re.sub(r'[^a-z0-9_]+', '', (os.environ.get('FORMAT_ID') or 'format').lower()) or 'format'
FORMAT_NOM = (os.environ.get('FORMAT_NOM') or 'Top 5').strip()
FORMAT_DESC = (os.environ.get('FORMAT_DESC') or '').strip()
GENERE = (os.environ.get('GENERE') or 'hard').strip()
SETMANA = (os.environ.get('SETMANA') or '').strip()
FOCUS = (os.environ.get('FOCUS') or '').strip() or 'Mention the top track (number one) and its artist(s) naturally.'
FIX = '#harddance' if (os.environ.get('GENERE') or 'hard').strip() == 'hard' else '#edm'      # l'unic hashtag fix; els altres 3 son dinamics
OUT_JSON = os.environ.get('OUT_JSON') or f'descripcio_{FORMAT_ID}.json'
MAX_CAPTION = 180
NUMS = {1: 'one', 2: 'two', 3: 'three', 4: 'four', 5: 'five', 6: 'six', 7: 'seven', 8: 'eight', 9: 'nine', 10: 'ten'}


def guardar(d):
    d['generat'] = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    with open(OUT_JSON, 'w', encoding='utf-8') as fh:
        json.dump(d, fh, ensure_ascii=False)


def artistes(a):
    return [p.strip() for p in re.split(r'\s*(?:&|,|\bx\b|\bfeat\.?|\bft\.?|\bvs\.?|\band\b|\bwith\b)\s*', a or '', flags=re.I) if p.strip()]


def tag(s):
    t = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    t = re.sub(r'[^a-z0-9]+', '', t)
    return '#' + t[:24] if len(t) >= 3 else ''


def neteja_caption(c):
    """El # es hashtag a TikTok: el text no en pot portar cap (ni '#1'). '#1' passa a 'number one'."""
    c = re.sub(r'#\s*(\d{1,2})\b', lambda m: 'number ' + NUMS.get(int(m.group(1)), m.group(1)), c or '')
    c = c.replace('#', '')
    c = re.sub(r'\s+', ' ', c).strip()
    c = c[:1].upper() + c[1:]
    if len(c) > MAX_CAPTION:
        tall = c[:MAX_CAPTION]
        c = (tall[:max(tall.rfind('. '), tall.rfind('? '), tall.rfind('! '), tall.rfind(' '))] or tall).rstrip(' ,;:-') + '…'
    return c


def hashtags_valids(llista, temes):
    """Exactament 4: el fix (#harddance / #edm) primer i 3 de dinamics (els que proposa Gemini; si en falten, artistes i generics)."""
    tags = [FIX]
    for h in llista or []:
        t = tag(str(h))
        if t and t not in tags and len(tags) < 4:
            tags.append(t)
    extra = [tag(a) for t in temes for a in artistes(t.get('artista'))[:1]] + ['#newreleases', '#hardstyle', '#rave', '#music']
    for t in extra:
        if t and t not in tags and len(tags) < 4:
            tags.append(t)
    return tags[:4]


ESQUEMA = {'type': 'object', 'properties': {
    'caption': {'type': 'string'},
    'hashtags': {'type': 'array', 'items': {'type': 'string'}, 'minItems': 4, 'maxItems': 4}},
    'required': ['caption', 'hashtags']}


def prompt(temes):
    llista = '\n'.join(f"{t['pos']}. {t['nom']} - {t.get('artista', '')}" for t in temes)
    return (
        "You write the TikTok description for the channel 'ODOV | Hard Dance' (@onedayonevibe), a hard dance / hardstyle channel "
        "with a passionate, energetic audience. The audience is international, so write in English.\n\n"
        f"VIDEO FORMAT: {FORMAT_NOM}. {FORMAT_DESC}\n"
        f"GENRE: {'hard dance (hardstyle, rawstyle, hardcore, hard techno...)' if GENERE == 'hard' else 'electronic dance music'}\n"
        + (f"PERIOD: {SETMANA}\n" if SETMANA else '') +
        f"TRACKS, in the order of the list:\n{llista}\n\n"
        "Write:\n"
        f"- caption: ONE or TWO short sentences, maximum 150 characters in total. {FOCUS} "
        "End with a hook or question that makes people comment (e.g. which one is their favourite). At most two emojis.\n"
        f"- hashtags: exactly 4 lowercase hashtags, each starting with # and with no spaces. The FIRST must be {FIX}. The other 3 are chosen by you "
        "from the content: artist names, the subgenre, the topic.\n\n"
        "STRICT RULES: the character # must NEVER appear in the caption (TikTok turns it into a hashtag), so never write '#1', write 'number one' "
        "or 'the top spot'. Do not invent facts about the tracks or the artists (only use the information above). Do not use quotation marks "
        "around the caption. Vary the wording: avoid the cliché 'This week's'.\n\nReturn JSON with caption and hashtags.")


def gemini(text):
    cos = {'contents': [{'role': 'user', 'parts': [{'text': text}]}],
           'generationConfig': {'responseMimeType': 'application/json', 'responseJsonSchema': ESQUEMA, 'maxOutputTokens': 2000,
                                'temperature': 1.0}}
    i, error, sense_esquema = 0, '', False
    for intent in range(6):
        print(f"   Gemini ({MODELS[i]}, intent {intent + 1})...", flush=True)
        try:
            r = requests.post(f"{BASE}/models/{MODELS[i]}:generateContent", json=cos, timeout=120, headers={'x-goog-api-key': CLAU})
        except requests.RequestException as e:
            error = type(e).__name__
            time.sleep(8)
            continue
        if r.status_code != 200:
            try:
                error = f"{r.status_code}: {r.json()['error']['message'][:300]}"
            except Exception:
                error = f"{r.status_code}: {r.text[:200]}"
            print('     ', error, flush=True)
            if r.status_code in (401, 403):
                raise SystemExit(f"Google no accepta la clau GEMINI_API_KEY ({error})")
            if r.status_code == 404 and i + 1 < len(MODELS):
                i += 1
                continue
            if r.status_code == 400 and not sense_esquema:
                sense_esquema = True
                cos['generationConfig'] = {'maxOutputTokens': 2000}
                cos['contents'][0]['parts'][0]['text'] = text + "\n\nReturn ONLY a JSON object that follows this JSON schema:\n" + json.dumps(ESQUEMA)
                continue
            if intent >= 2 and i + 1 < len(MODELS):
                i += 1
            time.sleep(min(60, 8 * 2 ** intent))
            continue
        try:
            c = (r.json().get('candidates') or [{}])[0]
            t = ''.join(p.get('text', '') for p in (c.get('content') or {}).get('parts', []) if not p.get('thought'))
            t = re.sub(r'^\s*```(?:json)?|```\s*$', '', t.strip())
            d = json.loads(t[t.find('{'):t.rfind('}') + 1])
            if isinstance(d.get('caption'), str) and d['caption'].strip():
                return d, MODELS[i]
            error = 'resposta sense caption'
        except (ValueError, KeyError, TypeError):
            error = 'resposta que no es JSON'
    raise SystemExit(f"Gemini no ha respost be. {error}")


def main():
    temes = [t for t in json.loads(os.environ.get('TEMES') or '[]') if isinstance(t, dict) and str(t.get('nom', '')).strip()]
    if not temes:
        raise SystemExit('ERROR: no hi ha cap tema')
    temes.sort(key=lambda t: t.get('pos', 99))
    if not CLAU:
        raise SystemExit("ERROR: falta el secret GEMINI_API_KEY (Settings > Secrets and variables > Actions)")
    d, model = gemini(prompt(temes))
    caption = neteja_caption(d['caption'])
    tags = hashtags_valids(d.get('hashtags'), temes)
    print(f"Caption: {caption}\nHashtags: {' '.join(tags)}", flush=True)
    guardar({'versio': 1, 'format': FORMAT_ID, 'model': model, 'caption': caption, 'hashtags': tags})


if __name__ == '__main__':
    main()
