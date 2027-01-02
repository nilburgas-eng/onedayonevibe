/* global_llistes.js — ODOV Global · família «Llistes»
 * Top 5 de Sets: els 5 millors moments d'un set o festival (un sol vídeo de YouTube, 5 temps de tall).
 */
(function () {
    const esc = G.esc;

    // «Sub Zero Project @ Defqon.1 2025» -> artista i esdeveniment (mateixa regla que portada.py)
    function separaDj(t) {
        const m = String(t || '').split(/\s+(?:@|at|a|-|–|—|\|)\s+/);
        return m.length >= 2 ? [m[0].trim(), m.slice(1).join(' ').trim()] : [String(t || '').trim(), ''];
    }

    G.setsExtra = function (i, v) {
        const t = G.estat().tracks[i];
        const n = parseFloat(String(v).replace(',', '.'));
        t.durada_extra = (String(v).trim() === '' || isNaN(n)) ? '' : n;
    };

    G.registrar({
        id: 'top5sets',
        familia: 'Llistes',
        nom: 'Top 5 de Sets',
        subtitol: 'Els 5 millors moments d\'un set',
        workflow: 'generar.yml',
        config: [
            { id: 'set_url', tipus: 'text', etiqueta: '🔗 URL del vídeo del set o festival', placeholder: 'https://www.youtube.com/watch?v=...', requerit: true },
            { id: 'dj', tipus: 'text', etiqueta: '🎧 DJ / Festival (es veu al vídeo i a la portada)', placeholder: 'Sub Zero Project @ Defqon.1 2025', requerit: true }
        ],
        temes: {
            titol: 'Els 5 moments',
            min: 2,
            inicials: 5,
            max: 5,
            afegir: false,
            tsRequerit: true,
            pegaEtiqueta: 'un nom de moment per línia, del #1 al #5',
            pegaExemple: 'Dragonborn\nThe Vandal\nReload\nBring the Madness\nThunder',
            camps: { artista: false, yt: false },
            artistaFn: cfg => separaDj(cfg.dj)[0],
            campsExtra: { durada_extra: '' },
            htmlGrid2: (t, i) => `<input type="text" inputmode="decimal" placeholder="+seg extra (opc.)" value="${esc(t.durada_extra === '' || t.durada_extra === undefined ? '' : t.durada_extra)}" onchange="G.setsExtra(${i}, this.value)" />`,
            urlVideo: (t, cfg) => {
                const u = String(cfg.set_url || '').trim();
                if (!u) return null;
                if (t.timestamp_manual === null || t.timestamp_manual === undefined) return u;
                return u + (u.includes('?') ? '&' : '?') + 't=' + Math.floor(t.timestamp_manual) + 's';
            },
            sortidaTrack: (t, o) => {
                // el que espera generar.py: numero, nom, timestamp (segons) i durada_extra opcional
                o.numero = t.pos;
                o.timestamp = t.timestamp_manual;
                if (t.durada_extra !== '' && t.durada_extra !== undefined && t.durada_extra !== null) o.durada_extra = t.durada_extra;
                delete o.pos; delete o.timestamp_manual; delete o.visual_general;
            }
        },
        // com abans, només surten els moments que tenen nom i timestamp
        entrades: (cfg, tracks) => ({
            set_url: String(cfg.set_url || '').trim(),
            dj: String(cfg.dj || '').trim(),
            tracks: JSON.stringify(tracks.filter(t => t.nom && t.nom.trim() && t.timestamp !== null && t.timestamp !== undefined))
        }),
        descripcio: {
            workflow: 'descripcio.yml',
            json: 'descripcio_top5sets.json',
            descripcio_video: 'A vertical video with the 5 best moments of a DJ set or festival performance, counting down from number five to number one.',
            focus: 'Mention the DJ or festival and that these are the top 5 moments of the set. Do not invent track names.',
            dades: (temes, cfg) => ({ dj: separaDj(cfg.dj)[0], event: separaDj(cfg.dj)[1] }),
            frases: [
                'The top 5 moments of {dj} 🔥 Which one hits hardest? 👇',
                '5 moments you cannot miss from {dj}. Which one is your number one? 👇',
                'Top 5 moments from {dj}: number one is pure madness 🤯 Agree? 👇'
            ],
            hashtags: { hard: ['#harddance'], electronic: ['#harddance'], defecte: ['#harddance'] },
            extres: ['#festival', '#liveset', '#hardstyle', '#rave']
        },
        sortida: { tag: 'top5_generat', video: 'top5_final.mp4', portada: 'top5_portada.png', portades: 'top5_portada' }
    });
})();


/* ======================================================================================================
 * 5 Temes Manual · Iconic 5 · Top 10 Drops · Top 10 Artista
 * ====================================================================================================== */
(function () {
    const esc = G.esc;
    const ESTILS = { id: 'estil', tipus: 'select', etiqueta: 'Estil de detecció (només si algun tema no porta timestamp)', opcions: [
        ['energetic', '⚡ Energètic (EDM, House, Techno)'],
        ['melodic', '🎵 Melòdic (Hardstyle, Trance)'],
        ['vocal', '🎤 Vocal (Pop, cançons amb veu)']
    ] };
    const COVER_FONT = { id: 'cover_font', tipus: 'select', etiqueta: 'Portades dels temes d\'aquesta tanda', opcions: [
        ['spotify', '🎧 Spotify (per defecte)'],
        ['youtube', '🎬 Miniatura de YouTube']
    ] };
    const GENERE = { id: 'genere', tipus: 'select', etiqueta: 'Gènere (només per a la cerca d\'imatges i la descripció)', opcions: [
        ['hard', '🔥 Hard (hardstyle, hardcore, hard techno...)'],
        ['electronic', '🎧 Electronic Dance']
    ] };
    const gen = cfg => cfg.genere === 'hard' ? 'hard dance' : 'electronic dance';
    const DESC_HASHTAGS = { hard: ['#harddance'], electronic: ['#edm'], defecte: ['#harddance'] };
    const unitat = (k, tag, vid) => ({ tag, video: vid, portada: k + '_portada.png', portades: k + '_portada' });

    // ------------------------------------------------------------------ 5 Temes Manual
    G.registrar({
        id: 'manual5',
        familia: 'Llistes',
        nom: '5 Temes',
        subtitol: 'Generador manual',
        workflow: 'manual5.yml',
        tarda: '15-20 min',
        config: [
            { id: 'titol', tipus: 'text', etiqueta: 'Títol (s\'ajusta sol i es parteix en 2 línies si cal)', placeholder: '5 Forgotten Big Room Anthems', requerit: true },
            { id: 'subtitol', tipus: 'text', etiqueta: 'Subtítol (de quina llista/part es tracta)', placeholder: 'EDM Icons · 2013' },
            ESTILS, COVER_FONT,
            { id: 'fons_url', tipus: 'text', etiqueta: '🎞️ Vídeo genèric de fons (opcional — només visual)', placeholder: 'https://youtu.be/... (buit = el vídeo de cada tema)' },
            GENERE
        ],
        temes: {
            titol: 'Els 5 temes',
            min: 2, inicials: 5, afegir: true,
            checks: [{ id: 'visual_general', text: 'Usar imatge del vídeo genèric de fons (en lloc del videoclip propi)' }],
            campsExtra: Object.assign({}, G.pujades.camps),
            htmlExtra: (t, i) => G.pujades.html(t, i, { video: true, portada: true }),
            sortidaTrack: (t, o) => G.pujades.sortida(t, o)
        },
        entrades: (cfg, tracks) => ({
            titol: String(cfg.titol || '').trim(), subtitol: String(cfg.subtitol || '').trim(),
            estil: cfg.estil || 'energetic', cover_font: cfg.cover_font || 'spotify',
            fons_url: String(cfg.fons_url || '').trim(), tracks: JSON.stringify(tracks)
        }),
        imatges: { workflow: 'manual5_visuals.yml', json: 'manual5_visuals.json' },
        descripcio: {
            workflow: 'descripcio.yml', json: 'descripcio_manual5.json',
            descripcio_video: 'A vertical video with 5 tracks picked around a theme, counting down from number five to number one.',
            focus: 'Use the video title and subtitle as the theme; mention the number one track and its artist.',
            dades: (temes, cfg) => ({ titol: String(cfg.titol || '').trim(), subtitol: String(cfg.subtitol || '').trim() }),
            frases: [
                '{titol} 🔥 number one is {n1} by {a1}. Which one is your favourite? 👇',
                '5 tracks, 1 winner: {n1} by {a1} 🏆 What would be your number one?',
                '{titol}. Would you put {n1} at number one? 👇'
            ],
            hashtags: DESC_HASHTAGS, extres: ['#hardstyle', '#rave', '#music', '#edm']
        },
        sortida: unitat('manual5', 'manual5_generat', 'manual5_final.mp4')
    });

    // ------------------------------------------------------------------ Iconic 5
    const NIVELLS = ['VERY EASY', 'EASY', 'MEDIUM', 'HARD', 'EXTREME'];
    const NIVELL_DEFAULT = { 5: 'VERY EASY', 4: 'EASY', 3: 'MEDIUM', 2: 'HARD', 1: 'EXTREME' };
    const nivellDe = t => t.nivell || NIVELL_DEFAULT[t.pos] || 'MEDIUM';

    G.iconicNivell = function (i, v) { G.estat().tracks[i].nivell = v; };

    function parseIconic(raw, cfg) {
        const linies = String(raw || '').split('\n').map(l => l.trim()).filter(Boolean);
        let temes = linies.map(l => {
            const neta = l.replace(/^\s*\d+\s*[\.\)\:]\s*/, '').trim();
            const idx = neta.indexOf(' - ');
            return idx === -1 ? { nom: neta, artista: '' } : { nom: neta.slice(0, idx).trim(), artista: neta.slice(idx + 3).trim() };
        }).filter(t => t.nom);
        if (String(cfg.ordre_llista) === '5') temes = temes.reverse();       // la primera línia és el #5: s'inverteix perquè la 1a fila de baix sigui el #1
        return { temes: temes.slice(0, 10), avisos: temes.length > 10 ? ['Només es carreguen els 10 primers'] : [] };
    }

    G.registrar({
        id: 'iconic',
        familia: 'Llistes',
        nom: 'Iconic 5',
        subtitol: 'You\'re a Real ___ Fan',
        workflow: 'iconic.yml',
        tarda: '15-20 min',
        config: [
            { id: 'fanof', tipus: 'text', etiqueta: 'Gènere / Artista (per «You\'re a Real ___ Fan»)', placeholder: 'HARDSTYLE', valor: 'HARDSTYLE' },
            { id: 'part', tipus: 'text', etiqueta: 'Part (número d\'episodi)', placeholder: '1', valor: '1' },
            { id: 'estil', tipus: 'select', etiqueta: 'Estil de detecció', opcions: ESTILS.opcions },
            COVER_FONT,
            { id: 'fons_url', tipus: 'text', etiqueta: 'Vídeo genèric de fons (opcional)', placeholder: 'https://youtu.be/... (buit = el vídeo de cada tema)',
              nota: 'En omplir-lo, tots els temes passen a usar-lo; després pots triar a cada tema si vols el seu propi videoclip.' },
            { id: 'ordre_llista', tipus: 'select', etiqueta: 'Quan enganxes una llista, la primera línia és...', opcions: [['1', 'el #1 (la primera fila de baix)'], ['5', 'el #5 (el primer que surt al vídeo)']] },
            GENERE
        ],
        alCanviarCfg: (id, v) => {
            if (id !== 'fons_url') return;
            G.estat().tracks.forEach(t => { t.visual_general = !!String(v || '').trim(); });
            G.refrescar();
        },
        temes: {
            titol: 'Els 5 temes (ordre #5 → #1)',
            min: 2, inicials: 5, afegir: true,
            pegaEtiqueta: 'Nom - Artista',
            parseLlista: parseIconic,
            checks: [{ id: 'visual_general', text: 'Usar imatge del vídeo genèric de fons (en lloc del videoclip propi)' }],
            campsExtra: Object.assign({ nivell: '' }, { cover_manual: null, cover_none: false }),
            htmlExtraAlt: (t, i) => `<div class="track-full"><select onchange="G.iconicNivell(${i}, this.value)">` +
                NIVELLS.map(n => `<option value="${n}" ${nivellDe(t) === n ? 'selected' : ''}>Nivell: ${n}</option>`).join('') + '</select></div>',
            htmlExtra: (t, i) => G.pujades.html(t, i, { portada: true }),
            sortidaTrack: (t, o) => {
                o.nivell = nivellDe(t);
                if (t.cover_manual) o.cover_manual = t.cover_manual;
                if (t.cover_none) o.cover_none = true;
            }
        },
        entrades: (cfg, tracks) => {
            const e = { fanof: String(cfg.fanof || '').trim() || 'HARDSTYLE', part: String(cfg.part || '').trim() || '1', estil: cfg.estil || 'energetic',
                cover_font: cfg.cover_font || 'spotify', tracks: JSON.stringify(tracks) };
            if (String(cfg.fons_url || '').trim()) e.fons_url = String(cfg.fons_url).trim();     // opcional: buit = no s'envia
            return e;
        },
        imatges: { workflow: 'iconic_visuals.yml', json: 'iconic_visuals.json' },
        descripcio: {
            workflow: 'descripcio.yml', json: 'descripcio_iconic.json',
            descripcio_video: 'A vertical quiz-style video: 5 iconic tracks from easy to extreme, so viewers can test if they are a real fan.',
            focus: 'Challenge viewers to say how many of the 5 tracks they recognise (they go from very easy to extreme). Mention the genre or artist the fan quiz is about.',
            dades: (temes, cfg) => ({ fanof: String(cfg.fanof || '').trim() || 'hardstyle' }),
            frases: [
                'Are you a real {fanof} fan? 5 tracks, from very easy to extreme. How many do you know? 👇',
                'Only real {fanof} fans get all 5 🔥 Tell me your score in the comments! 👇',
                '{fanof} quiz: can you name all 5 tracks? Drop your score below 👇'
            ],
            hashtags: DESC_HASHTAGS, extres: ['#quiz', '#hardstyle', '#rave', '#music']
        },
        sortida: unitat('iconic', 'iconic_final', 'iconic_final.mp4')
    });

    // ------------------------------------------------------------------ Top 10 Drops
    G.registrar({
        id: 'top10drops',
        familia: 'Llistes',
        nom: 'Top 10 Drops',
        subtitol: 'Els 10 millors drops d\'un tema',
        workflow: 'top10drops.yml',
        tarda: '15-20 min',
        config: [
            { id: 'tema', tipus: 'text', etiqueta: 'Tema (el títol surt com «TOP 10 {TEMA} DROPS»)', placeholder: 'Headhunterz / Golden Era EDM / 2013 EDM', requerit: true },
            { id: 'part', tipus: 'text', etiqueta: 'Part (opcional — buit si no n\'hi ha)', placeholder: '3' },
            ESTILS, COVER_FONT,
            { id: 'fons_url', tipus: 'text', etiqueta: '🎞️ Vídeo de fons compartit (opcional — aftermovie/drops de festival)', placeholder: 'https://youtu.be/... (buit = el videoclip de cada tema)',
              nota: 'Si l\'omples, tots els clips (excepte els que tinguin vídeo manual propi) agafaran un tram d\'aquest vídeo en lloc del videoclip.' },
            GENERE
        ],
        temes: {
            titol: 'Els 10 drops',
            min: 2, inicials: 10, afegir: true,
            pegaEtiqueta: 'Nom - Artista, amb o sense numeració',
            campsExtra: Object.assign({}, G.pujades.camps),
            htmlExtra: (t, i) => G.pujades.html(t, i, { video: true, portada: true }),
            sortidaTrack: (t, o) => G.pujades.sortida(t, o)
        },
        entrades: (cfg, tracks) => ({
            tema: String(cfg.tema || '').trim(), part: String(cfg.part || '').trim(), estil: cfg.estil || 'energetic',
            cover_font: cfg.cover_font || 'spotify', fons_url: String(cfg.fons_url || '').trim(), tracks: JSON.stringify(tracks)
        }),
        imatges: { workflow: 'top10drops_visuals.yml', json: 'top10drops_visuals.json' },
        descripcio: {
            workflow: 'descripcio.yml', json: 'descripcio_top10drops.json',
            descripcio_video: 'A vertical video with the 10 best drops around a theme, counting down from number ten to number one.',
            focus: 'Use the theme as the subject; mention the number one drop and its artist.',
            dades: (temes, cfg) => ({ tema: String(cfg.tema || '').trim() }),
            frases: [
                'Top 10 {tema} drops 🔥 number one is {n1} by {a1}. Which drop hits hardest? 👇',
                '10 drops, 1 winner: {n1} by {a1} 🏆 What is your number one?',
                'The best {tema} drops. Would you put {n1} at number one? 👇'
            ],
            hashtags: DESC_HASHTAGS, extres: ['#drop', '#hardstyle', '#rave', '#music']
        },
        sortida: unitat('top10drops', 'top10drops_generat', 'top10drops_final.mp4')
    });

    // ------------------------------------------------------------------ Top 10 Artista (streams de Kworb)
    const formatNum = txt => { const d = String(txt || '').replace(/[^\d]/g, ''); return d ? Number(d).toLocaleString('en-US') : ''; };
    function parseLinia(linia) {
        const neta = linia.replace(/^\s*\d+\s*[\.\)\:]\s*/, '').trim();
        if (!neta) return null;
        let nom = neta, streams = '', daily = '';
        if (neta.includes('\t')) {
            const p = neta.split('\t').map(x => x.trim()).filter(Boolean);
            nom = p[0] || ''; streams = p[1] || ''; daily = p[2] || '';
        } else {
            const m = neta.match(/^(.*?)[\s\-–|;]+([\d][\d.,\s]{3,})[\s\-–|;]+([\d][\d.,]*)\s*$/);
            if (m) { nom = m[1].trim(); streams = m[2]; daily = m[3]; }
            else {
                const m2 = neta.match(/^(.*?)[\s\-–|;]+([\d][\d.,]{3,})\s*$/);
                if (m2) { nom = m2[1].trim(); streams = m2[2]; }
            }
        }
        nom = nom.replace(/^\*+\s*|\*+$/g, '').trim();
        return nom ? { nom, streams: formatNum(streams), daily: formatNum(daily) } : null;
    }
    // Acceptat: «Nom<TAB>Total<TAB>Diari» (Kworb), «Nom - Total - Diari», o cada cel·la en una línia (el que fa el mòbil de vegades)
    function parseKworb(raw) {
        const linies = String(raw || '').split('\n').map(l => l.replace(/\r/g, '').trim()).filter(Boolean);
        const esNumero = l => /^[\d][\d.,\s]*$/.test(l);
        const res = []; let actual = null;
        for (const l of linies) {
            if (esNumero(l) && actual && !actual.daily) {
                for (const n of l.split(/\s+/).filter(Boolean)) {
                    if (!actual.streams) actual.streams = formatNum(n);
                    else if (!actual.daily) actual.daily = formatNum(n);
                }
                continue;
            }
            const d = parseLinia(l);
            if (!d) continue;
            actual = d; res.push(d);
        }
        const sense = res.filter(t => !t.streams).length;
        return { temes: res, avisos: sense ? [`${sense} sense streams: revisa'ls`] : [] };
    }
    G.top10Camp = function (i, camp, v) { G.estat().tracks[i][camp] = formatNum(v); };

    G.registrar({
        id: 'top10',
        familia: 'Llistes',
        nom: 'Top 10 Artista',
        subtitol: 'Les 10 cançons més escoltades',
        workflow: 'top10.yml',
        tarda: '15-20 min',
        config: [
            { id: 'artista', tipus: 'text', etiqueta: 'Artista (el títol surt com «TOP 10 {ARTISTA} SONGS»)', placeholder: 'Showtek', requerit: true },
            ESTILS, GENERE
        ],
        enllacos: [{ text: '🔗 Obrir Kworb (streams per artista)', url: 'https://kworb.net/spotify/',
            nota: 'A Kworb busca l\'artista, obre la pàgina de cançons (ordenades per streams) i copia les files del top 10 (Cançó, Total, Diari).' }],
        temes: {
            titol: 'Els temes',
            min: 2, inicials: 10, afegir: true,
            camps: { artista: false },
            artistaCfg: 'artista',
            pegaEtiqueta: 'el que copies de Kworb (Cançó · Total · Diari) o «Nom - 1.234.567 - 2.100»',
            pegaExemple: 'Booyah\t163.001.202\t22.310\nHow Ya Doin\'\t98.004.113\t14.120',
            parseLlista: parseKworb,
            campsExtra: Object.assign({ streams: '', daily: '' }, G.pujades.camps),
            htmlExtraAlt: (t, i) => `<div class="track-grid"><input type="text" inputmode="numeric" placeholder="Streams totals" value="${esc(t.streams || '')}" onchange="G.top10Camp(${i}, 'streams', this.value)" />` +
                `<input type="text" inputmode="numeric" placeholder="Streams diaris" value="${esc(t.daily || '')}" onchange="G.top10Camp(${i}, 'daily', this.value)" /></div>`,
            htmlExtra: (t, i) => G.pujades.html(t, i, { video: true, portada: true }),
            sortidaTrack: (t, o) => { o.streams = t.streams || ''; o.daily = t.daily || ''; G.pujades.sortida(t, o); }
        },
        // com abans: només els temes amb nom, renumerats
        entrades: (cfg, tracks) => ({
            artista: String(cfg.artista || '').trim(), estil: cfg.estil || 'energetic',
            tracks: JSON.stringify(tracks.filter(t => t.nom && t.nom.trim()).map((t, k) => Object.assign({}, t, { pos: k + 1 })))
        }),
        descripcio: {
            workflow: 'descripcio.yml', json: 'descripcio_top10.json',
            descripcio_video: 'A vertical video with the 10 most streamed songs of an artist, counting down from number ten to number one.',
            focus: 'Mention the artist and the number one most streamed song. Invite viewers to say which is their favourite.',
            dades: (temes, cfg) => ({ artista: String(cfg.artista || '').trim() }),
            frases: [
                'Top 10 most streamed {artista} songs 🔥 number one is {n1}. Which is your favourite? 👇',
                '{artista}\'s 10 biggest songs, ranked. Did {n1} deserve number one? 👇',
                'The top 10 {artista} songs of all time. Which one would you add? 👇'
            ],
            hashtags: DESC_HASHTAGS, extres: ['#top10', '#hardstyle', '#rave', '#music']
        },
        sortida: { tag: cfg => 'top10_' + String(cfg.artista || '').trim().toLowerCase().replace(/ /g, '_'), video: 'top10_final.mp4', portada: 'top10_portada.png', portades: 'top10_portada' }
    });
})();
