/* global_setmanals.js — ODOV Global · família «Setmanals»
 * Onada 1 (pilot): Top 5 Releases. Després s'hi afegiran Chart i Top 5 Sets.
 */
G.registrar({
    id: 'top5releases',
    familia: 'Setmanals',
    nom: 'Top 5 Releases',
    subtitol: 'Generador setmanal',
    workflow: 'top5releases.yml',
    config: [
        { id: 'genere', tipus: 'select', etiqueta: 'Gènere', opcions: [
            ['electronic', '🎧 Electronic Dance'],
            ['hard', '🔥 Hard (hardcore, hard techno...)']
        ] },
        { id: 'setmana_text', tipus: 'text', etiqueta: 'Text de la setmana (opcional)', placeholder: 'Week of September 20' },
        { id: 'estil', tipus: 'select', etiqueta: 'Estil de detecció (només per temes sense timestamp)', opcions: [
            ['energetic', '⚡ Energètic'],
            ['melodic', '🎵 Melòdic'],
            ['vocal', '🎤 Vocal']
        ] },
        { id: 'fons_url', tipus: 'text', etiqueta: '🔗 Link general de reserva (opcional — per temes sense videoclip propi)', placeholder: 'https://youtu.be/...' }
    ],
    temes: {
        titol: 'Els 5 llançaments',
        min: 2,
        inicials: 5,
        afegir: false,
        checks: [{ id: 'visual_general', text: 'Usar imatge del link general (videoclip estàtic o no m\'agrada)' }]
    },
    imatges: { workflow: 'top5releases_visuals.yml', json: 'top5releases_visuals.json' },
    recomanacions: {
        workflow: 'recomanar_setmana.yml',
        json: 'recomanacions_setmana.json',
        actiu: cfg => cfg.genere === 'hard',
        avisInactiu: 'Les recomanacions només funcionen amb el gènere Hard (la font és HDRR, de hardstyle).'
    },
    descripcio: {
        workflow: 'descripcio.yml',
        json: 'descripcio_top5releases.json',
        descripcio_video: 'A weekly vertical video ranking the 5 most important new releases of the week, from number five to number one.',
        frases: [
            "This week's {genere} top 5 is out 🔥 number one is {n1} by {a1}. Which one is your favourite? 👇",
            "Top 5 new {genere} releases{setmana}. {n1} by {a1} takes the top spot. Agree? 👇",
            "5 new tracks, 1 winner: {n1} by {a1} 🏆 Drop your own number one in the comments!",
            "The best new {genere} releases of the week{setmana}. Would you put {n1} at number one? 👇"
        ],
        focus: 'Mention the top track (number one) and its artist(s) naturally.',
        hashtags: { hard: ['#harddance'], electronic: ['#edm'], defecte: ['#harddance'] },
        extres: ['#newreleases', '#hardstyle', '#rave', '#music']
    },
    sortida: { tag: 'top5releases_generat', video: 'top5releases_final.mp4', portada: 'top5releases_portada.png', portades: 'top5releases_portada' }
});


/* ======================================================================================================
 * CHART — Top 10 de la setmana (hardstyle o electrònica). Porta tot el que feia chart2.html:
 *   cerca de la llista, 10 temes + suplents, marques NEW/fletxes amb l'historial, intercanvi de posicions,
 *   vídeo propi, fons alternatiu (fitxer o YouTube + moment), portada pròpia o sense portada.
 * I afegeix el de Global: cerca d'imatges alternatives, descripció amb Gemini i portada de TikTok.
 * ====================================================================================================== */
(function () {
    const esc = G.esc;
    const CH = G.chart = {};
    const MAX_VIDEO = 10;
    const HIST_MIN_DIES = 4;

    const gChart = cfg => cfg.genere === 'hard' ? 'hardstyle' : 'electronica';   // els workflows del chart parlen «hardstyle / electronica»

    function dillunsText() {
        const avui = new Date();
        const diff = avui.getDay() === 0 ? 6 : avui.getDay() - 1;
        const dl = new Date(avui); dl.setDate(avui.getDate() - diff);
        const mesos = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
        return `Week of ${mesos[dl.getMonth()]} ${dl.getDate()}, ${dl.getFullYear()}`;
    }

    // ---------------------------------------------------------------- historial i marques NEW / fletxes
    // (mateixes regles que chart2.py: un tema es reconeix per títol + artista)
    let historial = { snapshots: [] };
    let histEstat = 'pendent';                     // pendent | carregant | llest

    function carregarHistorial(forcar) {
        if (histEstat === 'carregant' || (histEstat === 'llest' && !forcar)) return;
        histEstat = 'carregant';
        fetch(`https://api.github.com/repos/${G.repo}/contents/chart_historial.json?t=${Date.now()}`,
            { headers: { 'Authorization': `token ${G.token()}`, 'Accept': 'application/vnd.github.v3.raw' } })
            .then(r => r.status === 200 ? r.json() : null)
            .then(h => { historial = (h && Array.isArray(h.snapshots)) ? h : { snapshots: [] }; })
            .catch(() => { historial = { snapshots: [] }; })
            .then(() => { histEstat = 'llest'; G.refrescar(); });
    }

    const senseAccents = s => String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '');
    function normTitol(s) {
        s = senseAccents(s).toLowerCase();
        s = s.replace(/\([^)]*\)|\[[^\]]*\]/g, ' ');
        s = s.replace(/\s[-–—]\s.*$/, ' ');
        s = s.replace(/[^a-z0-9]+/g, ' ');
        return s.trim();
    }
    function artistesSet(s) {
        s = senseAccents(s).toLowerCase();
        const parts = s.split(/,|&|\+|\/|\bfeat\.?(?=\s|$)|\bft\.?(?=\s|$)|\bfeaturing\b|\bvs\.?(?=\s|$)|\bwith\b|\bx\b/);
        const out = new Set();
        parts.forEach(p => { p = (p || '').replace(/[^a-z0-9]+/g, ' ').trim(); if (p) out.add(p); });
        return out;
    }
    function mateixTema(a, b) {
        const ta = normTitol(a.nom);
        if (!ta || ta !== normTitol(b.nom)) return false;
        const sa = artistesSet(a.artista), sb = artistesSet(b.artista);
        if (sa.size === 0 || sb.size === 0) return true;
        for (const x of sa) if (sb.has(x)) return true;
        return false;
    }
    function referencia() {
        const genere = gChart(G.cfg());
        const ara = Date.now();
        const cands = (historial.snapshots || []).filter(s => {
            const d = Date.parse(s.data || '');
            return s.genere === genere && !isNaN(d) && (ara - d) / 86400000 >= HIST_MIN_DIES;
        });
        if (!cands.length) return null;
        cands.sort((a, b) => String(a.data).localeCompare(String(b.data)));
        return cands[cands.length - 1];
    }
    // Torna {m: ['new'] | ['up', n] | ['down', n] | ['same'] | null}
    function calcularMarca(t, pos, ref) {
        const manual = String(t.prev || '').trim().toLowerCase();
        if (manual === '-') return { m: null };
        if (manual === 'new') return { m: ['new'] };
        let prev = null;
        if (/^\d+$/.test(manual)) prev = parseInt(manual, 10);
        else {
            if (!ref) return { m: null };
            const r = (ref.tracks || []).find(x => mateixTema(t, x));
            if (!r) return { m: ['new'] };
            prev = parseInt(r.pos, 10) || null;
            if (prev === null) return { m: ['new'] };
        }
        const d = prev - pos;
        return { m: d > 0 ? ['up', d] : d < 0 ? ['down', -d] : ['same'] };
    }
    const textMarca = m => !m ? 'cap marca' : m[0] === 'new' ? 'NEW' : m[0] === 'up' ? `▲ ${m[1]}` : m[0] === 'down' ? `▼ ${m[1]}` : '=';
    const marquesOn = () => G.cfg().marques !== false && G.cfg().marques !== 'false';

    function htmlMarca(t, i) {
        if (!marquesOn()) return '';
        const cm = calcularMarca(t, i + 1, referencia());
        return cm.m ? `<span class="marca ${cm.m[0]}">${textMarca(cm.m)}</span>` : '';
    }
    function refrescarMarca(i) {
        const t = G.estat().tracks[i];
        if (!t || i >= MAX_VIDEO || !marquesOn()) return;
        const ref = referencia();
        const sp = document.getElementById('marca-' + i);
        if (sp) sp.innerHTML = htmlMarca(t, i);
        const op = document.getElementById('auto-opt-' + i);
        if (op) op.textContent = `Marca: automàtica (${textMarca(calcularMarca({ nom: t.nom, artista: t.artista }, i + 1, ref).m)})`;
    }
    function htmlAbans() {
        if (!G.estat().tracks.length) return '';
        carregarHistorial(false);
        const ref = referencia();
        let txt;
        if (!marquesOn()) txt = 'Les marques estan desactivades: el vídeo sortirà sense NEW ni fletxes.';
        else if (histEstat !== 'llest') txt = 'Carregant l\'historial de la setmana anterior…';
        else if (ref) {
            const quan = ref.setmana || (ref.data ? ref.data.slice(0, 10) : '');
            txt = `Comparant amb la setmana anterior (${quan}, ${(ref.tracks || []).length} temes guardats). Si un tema surt malament com a NEW, tria al seu desplegable «Abans era el #…».`;
        } else txt = 'Encara no hi ha historial anterior d\'aquest gènere: aquesta setmana no sortirà cap marca, però es guardarà i les marques començaran la setmana vinent. Si recordes les posicions, pots posar-les a mà a cada tema («Abans era el #…»).';
        return `<p class="nota">${esc(txt)}</p>`;
    }
    function htmlPrev(t, i) {
        if (!marquesOn()) return '';
        const v = String(t.prev || '').trim().toLowerCase();
        const sel = val => v === val ? 'selected' : '';
        const autoTxt = textMarca(calcularMarca({ nom: t.nom, artista: t.artista }, i + 1, referencia()).m);
        let opts = `<option value="" id="auto-opt-${i}" ${sel('')}>Marca: automàtica (${autoTxt})</option>`;
        opts += `<option value="new" ${sel('new')}>NEW (nou al chart)</option><option value="-" ${sel('-')}>Sense marca</option>`;
        for (let n = 1; n <= 25; n++) opts += `<option value="${n}" ${sel(String(n))}>Abans era el #${n}</option>`;
        return `<div class="track-full"><select onchange="G.chart.prev(${i}, this.value)">${opts}</select></div>`;
    }
    CH.prev = function (i, v) { G.estat().tracks[i].prev = v; G.refrescar(); };

    // Si una fila deixa de ser el tema que s'havia carregat, se'n descarten la portada, el vídeo i el moment que
    // portava (eren del tema anterior). El que hagis posat tu a mà (portada pujada, vídeo propi, un altre URL) es manté.
    function oblidarDadesDelTemaAnterior(t) {
        const a = t._auto;
        if (!a) return false;
        if (mateixTema({ nom: t.nom, artista: t.artista }, { nom: a.nom, artista: a.artista })) return false;
        if (t.cover_url === a.cover_url) t.cover_url = null;
        if (t.yt_url === a.yt_url) t.yt_url = null;
        if (t.timestamp_manual === a.ts) t.timestamp_manual = null;
        t._auto = null;
        return true;
    }
    function alCanviar(t, i, camp) {
        if (camp !== 'nom' && camp !== 'artista') return;
        if (oblidarDadesDelTemaAnterior(t)) { G.refrescar(); }
        else refrescarMarca(i);
    }

    // el que rep chart2.py de cada tema (mateix format que la pàgina antiga) + la imatge triada a «Buscar imatges»
    function sortidaTrack(t, o) {
        if (t.cover_url) o.cover_url = t.cover_url;
        G.pujades.sortida(t, o);
        if (t.prev) o.prev = String(t.prev);
        // imatge triada per la cerca: el generador la fa servir com a «fons alternatiu de YouTube» (només la imatge; el so continua sent del tema).
        // Si has posat tu un fons alternatiu, aquest té prioritat.
        if (t.visual_url && t.visual_inici !== null && t.visual_inici !== undefined && !t.fons_alt && !t.fons_alt_yt) {
            o.fons_alt_yt = t.visual_url;
            o.fons_alt_ts = t.visual_inici;
        }
        delete o.visual_url; delete o.visual_inici; delete o.visual_tipus; delete o.visual_general;
    }

    G.registrar({
        id: 'chart',
        familia: 'Setmanals',
        nom: 'Chart',
        subtitol: 'Top 10 de la setmana',
        workflow: 'chart2.yml',
        tarda: '15-20 min',
        config: [
            { id: 'genere', tipus: 'select', etiqueta: 'Gènere', opcions: [
                ['hard', '🔥 Hardstyle'],
                ['electronic', '🎧 Electrònica']
            ] },
            { id: 'estil', tipus: 'select', etiqueta: 'Estil de detecció (només per temes sense timestamp)', opcions: [
                ['energetic', '⚡ Energètic (EDM, House, Techno)'],
                ['melodic', '🎵 Melòdic (Hardstyle, Trance)'],
                ['vocal', '🎤 Vocal (Pop, cançons amb veu)']
            ] },
            { id: 'setmana_text', tipus: 'text', etiqueta: 'Text de la setmana (subtítol del vídeo)', placeholder: 'Week of December 28, 2026', valor: dillunsText },
            { id: 'marques', tipus: 'check', valor: true, etiqueta: 'Mostrar NEW i fletxes (puja/baixa) respecte a la setmana anterior' },
            { id: 'guardar_historial', tipus: 'check', valor: true, etiqueta: 'Guardar aquesta setmana a l\'historial (per a les marques de la setmana vinent)' }
        ],
        cerca: {
            workflow: 'chart2_buscar.yml',
            json: 'chart2_data.json',
            boto: '🔍 Buscar el chart de la setmana',
            missatge: 'Carregant chart de la setmana...',
            espera: 'Espera 30 seg',
            nota: 'Busca la llista de la setmana (hardstyle.com per a hardstyle; Tidal/electricfm per a electrònica).',
            entrades: cfg => ({ genere: gChart(cfg) }),
            valida: (data, cfg) => (data.genere && data.genere !== gChart(cfg))
                ? `La llista que hi ha és de «${data.genere}», no de «${gChart(cfg)}». Potser la cerca encara no ha acabat: torna-ho a provar d'aquí a un moment.` : null,
            alCarregar: (data, cfg) => ({ setmana_text: cfg.setmana_text || data.setmana_text || '' }),
            despres: () => { carregarHistorial(true); },
            resum: data => data.setmana_text ? `(${data.setmana_text})` : '',
            seguent: 'Els 10 primers surten al vídeo; la resta són suplents. Ordena, ajusta i genera!'
        },
        alCanviarCfg: (id) => { if (id === 'genere' || id === 'marques') G.refrescar(); },
        temes: {
            titol: 'Les cançons del chart',
            min: 2,
            inicials: 0,
            afegir: true,
            maxVideo: MAX_VIDEO,
            intercanviar: true,
            checks: [],
            campsExtra: Object.assign({ cover_url: null, prev: '', _auto: null }, G.pujades.camps),
            htmlAbans, htmlMarca, htmlExtraAlt: htmlPrev, htmlExtra: (t, i) => G.pujades.html(t, i, { video: true, fons: true, portada: true }), alCanviar, sortidaTrack
        },
        entrades: (cfg, tracks, suplents) => ({
            estil: cfg.estil || 'energetic',
            genere: gChart(cfg),
            setmana_text: String(cfg.setmana_text || '').trim(),
            tracks: JSON.stringify(tracks),
            suplents: JSON.stringify(suplents || []),
            marques: marquesOn() ? 'si' : 'no',
            guardar_historial: (cfg.guardar_historial === false || cfg.guardar_historial === 'false') ? 'no' : 'si'
        }),
        imatges: { workflow: 'chart_visuals.yml', json: 'chart_visuals.json' },
        descripcio: {
            workflow: 'descripcio.yml',
            json: 'descripcio_chart.json',
            descripcio_video: 'A weekly vertical video with the top 10 chart of the week, counting down from number ten to number one.',
            focus: 'Mention the top track (number one) and its artist(s) naturally.',
            frases: [
                "This week's {genere} top 10 is out 🔥 number one is {n1} by {a1}. Which one is your favourite? 👇",
                "The {genere} chart{setmana}. {n1} by {a1} takes the top spot. Agree? 👇",
                "10 tracks, 1 winner: {n1} by {a1} 🏆 What is your number one this week?",
                "Top 10 {genere} tracks of the week{setmana}. Would you put {n1} at number one? 👇"
            ],
            hashtags: { hard: ['#harddance'], electronic: ['#edm'], defecte: ['#harddance'] },
            extres: ['#chart', '#hardstyle', '#rave', '#music']
        },
        sortida: { tag: 'chart2_setmanal', video: 'chart_final.mp4', portada: 'chart_portada.png', portades: 'chart_portada' }
    });
})();
