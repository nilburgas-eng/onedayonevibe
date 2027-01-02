/* global_base.js — ODOV Global · base comuna (v1)
 *
 * Tot el que comparteixen els formats es fa aquí una sola vegada:
 * token, quadre d'estat a baix, desat automàtic amb recuperació, còpia de seguretat,
 * validació de temps (mm:ss i h:mm:ss), omplir des d'una llista, cerca YouTube,
 * proposta de vídeo/imatge alternatiu (exacte → mateix DJ → festival), generar,
 * consultar estat, descarregar i esborrar la Release.
 *
 * Cada fitxer global_<familia>.js només registra els seus formats amb G.registrar({...}).
 */
(function () {
'use strict';

const REPO = 'nilburgas-eng/onedayonevibe';
const TRES_DIES = 3 * 24 * 3600 * 1000;
const G = window.G = {};

// estils dels elements que només fan servir alguns formats (suplents, marques NEW/fletxes): així global.html no ha de canviar
(function () {
    const st = document.createElement('style');
    st.textContent = `
    .track.suplent { border-left-color: #666; background: #1c1c1c; }
    .divisor { text-align: center; font-size: 12px; color: #00BFFF; letter-spacing: 1px; margin: 18px 0 14px; padding: 10px; border-top: 2px dashed #00BFFF; border-bottom: 2px dashed #00BFFF; }
    .marca { display: inline-block; font-size: 12px; font-weight: 800; padding: 2px 9px; border-radius: 999px; margin-left: 8px; vertical-align: middle; letter-spacing: .5px; }
    .marca.up { background: rgba(36,224,112,.18); color: #24e070; }
    .marca.down { background: rgba(255,72,72,.18); color: #ff6b6b; }
    .marca.new { background: #ffc21a; color: #000; }
    .marca.same { background: rgba(255,255,255,.12); color: #ddd; }
    .badge { font-size: 11px; font-weight: 700; padding: 3px 8px; border-radius: 5px; margin-left: 8px; }
    .badge-then { background: #00BFFF; color: #000; }
    .badge-now { background: #FF6B00; color: #000; }
    .track-extra { border-top: 1px solid #333; margin-top: 8px; padding-top: 6px; }
    .track-extra label { font-size: 12px; color: #aaa; }
    .extra-estat { font-size: 12px; color: #666; margin: -6px 0 8px; }
    .btn-petit { background: #2a2a2a; color: #999; border: 1px solid #444; border-radius: 6px; padding: 6px 10px; font-size: 12px; cursor: pointer; margin-bottom: 10px; }
    .resum-error { color: #ff6b6b; }
    `;
    document.head.appendChild(st);
})();

let TOKEN = localStorage.getItem('github_token') || '';
const formats = {};
const ordre = [];
let F = null;                              // format actual
let estat = { cfg: {}, tracks: [] };       // dades del format actual
let propostes = {};                        // pos -> proposta d'imatge
let desatsMostrats = [];
let recom = { temes: [], desde: '', fins: '', avisos: [] };   // recomanacions de la setmana
let recomIncloure = 'hardstyle';
let ultimAutodesat = '';
const SESSIO = Date.now() + '-' + Math.random().toString(36).slice(2, 8);

const ETIQUETES = {
    exacte:   '🎯 Moment exacte del tema',
    dj:       '🎤 El DJ en directe',
    festival: '🎆 Festival / aftermovie'
};

// ------------------------------------------------------------------ utilitats
function esc(s) {
    return String(s === null || s === undefined ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
}
G.esc = esc;

function $(id) { return document.getElementById(id); }

function normNom(s) { return String(s || '').toLowerCase().replace(/\s+/g, ' ').trim(); }

// Retorna els segons, null si el camp és buit i undefined si el format no és vàlid.
function parseTimestamp(ts) {
    if (ts === null || ts === undefined) return null;
    ts = String(ts).trim();
    if (ts === '') return null;
    let m = ts.match(/^(\d{1,3}):([0-5]?\d)$/);
    if (m) return parseInt(m[1], 10) * 60 + parseInt(m[2], 10);
    m = ts.match(/^(\d{1,2}):([0-5]?\d):([0-5]?\d)$/);
    if (m) return parseInt(m[1], 10) * 3600 + parseInt(m[2], 10) * 60 + parseInt(m[3], 10);
    return undefined;
}
G.parseTimestamp = parseTimestamp;

function segonsAStr(s) {
    if (s === null || s === undefined) return '';
    s = Math.floor(Number(s));
    const h = Math.floor(s / 3600);
    const m = Math.floor((s % 3600) / 60);
    const seg = s % 60;
    if (h > 0) return `${h}:${String(m).padStart(2, '0')}:${String(seg).padStart(2, '0')}`;
    return `${m}:${String(seg).padStart(2, '0')}`;
}
G.segonsAStr = segonsAStr;

function obrirEnllac(url) {
    const a = document.createElement('a');
    a.href = url;
    a.target = '_blank';
    a.rel = 'noopener noreferrer';
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
}

// ------------------------------------------------------------------ quadre d'estat (a baix de la pantalla)
function ajustarMargeStatus() {
    const el = $('status');
    document.body.style.paddingBottom = el.classList.contains('visible') ? (el.offsetHeight + 24) + 'px' : '20px';
}

function mostrarStatus(text, tipus) {
    const el = $('status');
    el.classList.add('visible');
    $('status-text').innerHTML = `<div class="status-${tipus}">${text}</div>`;
    ajustarMargeStatus();
}
G.mostrarStatus = mostrarStatus;

G.tancarStatus = function () {
    $('status').classList.remove('visible');
    ajustarMargeStatus();
};

// ------------------------------------------------------------------ GitHub
G.canviarToken = function () {
    const nou = prompt('Introdueix el nou GitHub Token:');
    if (nou) {
        TOKEN = nou;
        localStorage.setItem('github_token', nou);
        mostrarStatus('✅ Token actualitzat!', 'ok');
    }
};

async function dispararWorkflow(workflow, inputs) {
    const r = await fetch(
        `https://api.github.com/repos/${REPO}/actions/workflows/${workflow}/dispatches`,
        {
            method: 'POST',
            headers: { 'Authorization': `token ${TOKEN}`, 'Content-Type': 'application/json' },
            body: JSON.stringify({ ref: 'main', inputs })
        }
    );
    let detall = '';
    if (r.status !== 204) {
        try { detall = (await r.json()).message || ''; } catch (e) {}
    }
    return { status: r.status, detall };
}
G.dispararWorkflow = dispararWorkflow;

G.veureEstat = async function () {
    mostrarStatus('⏳ Consultant estat...', 'info');
    try {
        const r = await fetch(`https://api.github.com/repos/${REPO}/actions/runs?per_page=5`,
            { headers: { 'Authorization': `token ${TOKEN}` } });
        const data = await r.json();
        const runs = data.workflow_runs;
        if (!runs || runs.length === 0) { mostrarStatus('❌ No hi ha workflows recents', 'error'); return; }
        let html = '<b>Últims workflows:</b><br><br>';
        for (const run of runs) {
            const icon = run.status === 'completed' ? (run.conclusion === 'success' ? '✅' : '❌') : '⏳';
            html += `${icon} <b>${esc(run.name)}</b> — ${esc(run.conclusion || run.status)}<br>`;
            html += `&nbsp;&nbsp;&nbsp;${esc(new Date(run.created_at).toLocaleString())}<br><br>`;
        }
        mostrarStatus(html, 'info');
    } catch (e) {
        mostrarStatus('❌ No s\'ha pogut consultar: ' + esc(e.message), 'error');
    }
};

function tagSortida() {
    const t = F && F.sortida && F.sortida.tag;
    return typeof t === 'function' ? t(Object.assign({}, estat.cfg)) : t;
}

// artista d'un tema: el seu, o el de la configuració (formats d'un sol artista, com Evolució)
function art(t) {
    if (F && F.temes.artistaFn) return String(F.temes.artistaFn(estat.cfg, t) || '').trim();
    return F && F.temes.artistaCfg ? String(estat.cfg[F.temes.artistaCfg] || '').trim() : String((t && t.artista) || '').trim();
}

// Temes que surten al vídeo (els de després són suplents, només per a l'historial) i accés per als fitxers de família
function maxVideo() { return F && F.temes.maxVideo ? F.temes.maxVideo : Infinity; }
function videoTracks() { return estat.tracks.slice(0, maxVideo()); }
G.estat = () => estat;
G.cfg = () => estat.cfg;
G.refrescar = () => renderTracks();
G.repo = REPO;
G.token = () => TOKEN;
G.normNom = s => normNom(s);

async function releasePerTag(tag) {
    const r = await fetch(`https://api.github.com/repos/${REPO}/releases/tags/${tag}`,
        { headers: { 'Authorization': `token ${TOKEN}` } });
    if (r.status !== 200) return null;
    return r.json();
}

G.descarregar = async function (tipus) {
    const s = F && F.sortida;
    const nomAsset = s && s[tipus];
    if (!nomAsset) return;
    const release = await releasePerTag(tagSortida());
    if (!release) { mostrarStatus('❌ Release no trobat', 'error'); return; }
    const asset = (release.assets || []).find(a => a.name === nomAsset);
    if (asset) window.open(asset.browser_download_url, '_blank');
    else mostrarStatus(tipus === 'portada'
        ? '❌ Portada no trobada (potser no s\'ha pogut generar)'
        : '❌ Vídeo final no trobat encara', 'error');
};

// ------------------------------------------------------------------ portades: veure les opcions i triar-ne una
let portadesLlista = [], portadaTriada = 0;

G.veurePortades = async function () {
    const s = F && F.sortida;
    if (!s || !s.portades) return;
    mostrarStatus('⏳ Carregant les portades...', 'info');
    const release = await releasePerTag(tagSortida());
    if (!release) { mostrarStatus('❌ Release no trobat. Genera primer el vídeo.', 'error'); return; }
    const base = s.portades;
    const num = a => { const m = a.name.match(/_(\d+)\.png$/); return m ? parseInt(m[1], 10) : 1; };
    portadesLlista = (release.assets || []).filter(a => a.name.startsWith(base) && a.name.endsWith('.png')).sort((a, b) => num(a) - num(b));
    if (!portadesLlista.length) { mostrarStatus('❌ No hi ha portades (potser no s\'han pogut generar).', 'error'); return; }
    portadaTriada = 0;
    pintarPortades();
    mostrarStatus(`✅ ${portadesLlista.length} portades. Toca la que vulguis i descarrega-la.`, 'ok');
};

function pintarPortades() {
    const box = $('portades-box');
    if (!box) return;
    let h = '<div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:12px 0;">';
    portadesLlista.forEach((a, i) => {
        const sel = i === portadaTriada;
        h += `<div onclick="G.triarPortada(${i})" style="cursor:pointer;border-radius:10px;overflow:hidden;border:3px solid ${sel ? '#00b4ff' : '#333'};background:#111;">
            <img src="${esc(a.browser_download_url)}" alt="Portada ${i + 1}" loading="lazy" style="display:block;width:100%;aspect-ratio:9/16;object-fit:cover;" />
            <div style="padding:6px 8px;font-size:12px;color:${sel ? '#00b4ff' : '#aaa'};">${i === 0 ? '⭐ Recomanada' : 'Opció ' + (i + 1)}${sel ? ' · triada' : ''}</div></div>`;
    });
    h += '</div><button class="btn btn-accent" onclick="G.descarregarPortada()">⬇️ Descarregar la portada triada</button>';
    box.innerHTML = h;
}

G.triarPortada = function (i) { portadaTriada = i; pintarPortades(); };

G.descarregarPortada = function () {
    const a = portadesLlista[portadaTriada];
    if (!a) return;
    window.open(a.browser_download_url, '_blank');
    mostrarStatus('✅ Portada oberta. Mantén premuda la imatge i «Desa a Fotos».', 'ok');
};

G.esborrarRelease = async function () {
    if (!F || !F.sortida) return;
    mostrarStatus('⏳ Esborrant...', 'info');
    const tag = tagSortida();
    const release = await releasePerTag(tag);
    if (!release) { mostrarStatus('❌ Release no trobat', 'error'); return; }
    await fetch(`https://api.github.com/repos/${REPO}/releases/${release.id}`,
        { method: 'DELETE', headers: { 'Authorization': `token ${TOKEN}` } });
    await fetch(`https://api.github.com/repos/${REPO}/git/refs/tags/${tag}`,
        { method: 'DELETE', headers: { 'Authorization': `token ${TOKEN}` } });
    mostrarStatus('✅ Release esborrat!', 'ok');
};

// ------------------------------------------------------------------ registre de formats
G.registrar = function (def) {
    def.config = def.config || [];
    def.temes = Object.assign({ titol: 'Els temes', min: 2, inicials: 5, afegir: false, checks: [], pegaEtiqueta: 'Nom - Artista',
        camps: {}, artistaCfg: null, ordenarPerAny: false, parseLlista: null,
        maxVideo: null, max: null, tsRequerit: false, artistaFn: null, urlVideo: null, htmlGrid2: null, intercanviar: false, campsExtra: {}, htmlExtra: null, htmlAbans: null, alCanviar: null, sortidaTrack: null }, def.temes || {});
    def.temes.camps = Object.assign({ artista: true, any: false, nomManual: false, yt: true }, def.temes.camps);
    def.sortida = def.sortida || null;
    formats[def.id] = def;
    if (!ordre.includes(def.id)) ordre.push(def.id);
};

function clau(tipus) { return `global_${tipus}_${F.id}_v1`; }

function cfgPerDefecte() {
    const cfg = {};
    F.config.forEach(c => {
        if (c.valor !== undefined) cfg[c.id] = typeof c.valor === 'function' ? c.valor() : c.valor;
        else if (c.tipus === 'select' && c.opcions && c.opcions.length) cfg[c.id] = c.opcions[0][0];
        else cfg[c.id] = '';
    });
    return cfg;
}

function trackBuit(pos) {
    const o = { pos, nom: '', artista: '', any: '', nom_manual: null, timestamp_manual: null, yt_url: null, visual_general: false, buscar_imatge: false };
    const ex = F && F.temes.campsExtra || {};
    Object.keys(ex).forEach(k => { o[k] = ex[k]; });
    return o;
}

// ------------------------------------------------------------------ pintar la pàgina del format
function htmlCfg(c) {
    const v = estat.cfg[c.id] === undefined ? '' : estat.cfg[c.id];
    let inp;
    if (c.tipus === 'select') {
        inp = `<select id="cfg-${c.id}" onchange="G.canviCfg('${c.id}', this.value)">` +
            c.opcions.map(o => `<option value="${esc(o[0])}" ${String(o[0]) === String(v) ? 'selected' : ''}>${esc(o[1])}</option>`).join('') +
            `</select>`;
    } else if (c.tipus === 'check') {
        return `<div class="check-row"><input type="checkbox" id="cfg-${c.id}" ${v === true || v === 'true' ? 'checked' : ''} onchange="G.canviCfg('${c.id}', this.checked)" /><label for="cfg-${c.id}">${esc(c.etiqueta)}</label></div>` +
            (c.nota ? `<p class="nota" id="cfgnota-${c.id}">${esc(c.nota)}</p>` : '');
    } else {
        inp = `<input type="text" id="cfg-${c.id}" placeholder="${esc(c.placeholder || '')}" value="${esc(v)}" oninput="G.canviCfg('${c.id}', this.value)" />`;
    }
    return `<label>${esc(c.etiqueta)}</label>${inp}${c.nota ? `<p class="nota">${esc(c.nota)}</p>` : ''}`;
}

G.canviCfg = function (id, valor) {
    const abans = recomActiu();
    estat.cfg[id] = valor;
    if (F.recomanacions && recomActiu() !== abans) pintarRecom();
    if (F.alCanviarCfg) F.alCanviarCfg(id, valor);
    pintarResum();
};

function render() {
    const T = F.temes;
    let h = '';
    if (F.extern) {                       // format que encara viu a la seva pàgina pròpia: Global només l'obre (no es perd res)
        $('app').innerHTML = `<div class="card"><h2>🧰 ${esc(F.nom)}</h2><p class="nota">${esc(F.extern.nota || 'Aquest format té una eina pròpia amb el seu flux.')}</p>
            ${(F.extern.botons || [{ text: '▶ Obrir ' + F.nom, url: F.extern.url }]).map((b, k) => `<button class="btn btn-green" onclick="G.obrirExtern(${k})">${esc(b.text)}</button>`).join('')}</div>
            <div class="card"><button class="btn btn-secondary" onclick="G.canviarToken()">🔑 Canviar token</button></div>`;
        $('subtitol').textContent = `${F.nom}${F.subtitol ? ' — ' + F.subtitol : ''}`;
        return;
    }
    if (F.config.length) {
        h += `<div class="card"><h2>✏️ Pas 1 — Configuració</h2>${F.config.map(htmlCfg).join('')}
            ${F.cerca ? `<button class="btn btn-primary" onclick="G.cercarCancons()">${esc(F.cerca.boto || '🔍 Buscar cançons')}</button>
            <button class="btn btn-secondary" onclick="G.carregarCancons()">🔄 Carregar llista</button>
            <p class="nota">${esc(F.cerca.nota || '')}</p>` : ''}
            ${(F.enllacos || []).map((e, k) => `<button class="btn btn-secondary" onclick="G.obrirEnllacFormat(${k})">${esc(e.text)}</button>${e.nota ? `<p class="nota">${esc(e.nota)}</p>` : ''}`).join('')}</div>`;
    }
    if (F.resum) h = h.replace(/<\/div>$/, '') + '<div id="resum-fmt" class="nota"></div></div>';
    if (!F.senseTemes) h += `<div class="card"><h2>🎵 Pas 2 — ${esc(T.titol)}</h2>
        ${F.recomanacions ? '<div id="recom-box"></div>' : ''}
        <label>📋 O enganxa la llista sencera (una per línia, "${esc(T.pegaEtiqueta)}")</label>
        <textarea id="llista-paste" rows="5" placeholder="${esc(T.pegaExemple || 'Dragonborn - Headhunterz\nThe Vandal - Da Tweekaz')}"></textarea>
        <button class="btn btn-secondary" onclick="G.omplirDesDeLlista()">📋 Omplir des de la llista</button>
        <div id="abans-tracks"></div>
        <div id="tracks-list"></div>
        ${T.afegir ? '<button class="btn btn-secondary" onclick="G.afegirTrack()">➕ Afegir tema</button>' : ''}
    </div>`;
    if (F.imatges && !F.senseTemes) {
        h += `<div class="card"><h2>🔎 Pas 3 — Imatges alternatives</h2>
            <p class="nota">Marca «Buscar imatge» als temes que no tinguin un bon videoclip. El sistema busca, per ordre: un set on sona aquest mateix tema just en aquest tros, el mateix DJ punxant, o un festival/aftermovie, i alinea la imatge amb el drop. Triga uns 10-25 minuts. Quan acabi, carrega les propostes i tria.</p>
            <button class="btn btn-secondary" onclick="G.buscarImatges()">🔎 Buscar imatges</button>
            <button class="btn btn-secondary" onclick="G.carregarPropostes()">🔄 Carregar propostes</button>
            <div class="fila-botons">
                <button class="btn-mini btn-mini-gris" onclick="G.marcarBuscar(true)">Marcar tots</button>
                <button class="btn-mini btn-mini-gris" onclick="G.marcarBuscar(false)">Desmarcar tots</button>
            </div></div>`;
    }
    h += `<div class="card"><h2>💾 Còpia de seguretat de les dades</h2>
        <p class="nota">La pàgina desa sola el que escrius (3 dies). Aquí pots copiar-ho tot o enganxar dades d'abans, també el camp «tracks» d'un workflow de GitHub.</p>
        <button class="btn btn-secondary" onclick="G.copiarDades()">📋 Copiar les dades</button>
        <button class="btn btn-secondary" onclick="G.obrirEnganxar()">📥 Carregar dades copiades</button>
        <div id="enganxar-box" style="display:none;">
            <textarea id="dades-paste" rows="6" placeholder="Enganxa aquí les dades copiades"></textarea>
            <button class="btn btn-secondary" onclick="G.importarDades()">✅ Carregar</button>
        </div></div>`;
    if (F.descripcio) {
        h += `<div class="card"><h2>📝 Descripció i hashtags</h2>
            <p class="nota">Text per enganxar a TikTok: una frase i exactament 4 hashtags a partir dels temes. La pots editar abans de copiar-la.</p>
            ${F.descripcio.workflow ? `<button class="btn btn-accent" onclick="G.generarDescripcioIA()">✨ Generar amb Gemini</button>
            <button class="btn btn-secondary" onclick="G.carregarDescripcio()">🔄 Carregar descripció</button>` : ''}
            <button class="btn btn-secondary" onclick="G.generarDescripcio()">⚡ Versió ràpida (sense IA)</button>
            <textarea id="desc-box" rows="8" placeholder="Prem «Generar descripció»"></textarea>
            <button class="btn btn-secondary" onclick="G.copiarDescripcio()">📋 Copiar descripció</button></div>`;
    }
    h += `<button class="btn btn-green" onclick="G.generarVideo()">🎬 Generar vídeo</button>`;
    h += `<div class="card"><h2>⬇️ Descarregar / Esborrar</h2>
        <button class="btn btn-secondary" onclick="G.veureEstat()">📊 Consultar estat</button>
        ${F.sortida && F.sortida.video ? '<button class="btn btn-secondary" onclick="G.descarregar(\'video\')">⬇️ Descarregar vídeo final</button>' : ''}
        ${F.sortida && F.sortida.portades ? '<button class="btn btn-secondary" onclick="G.veurePortades()">🖼️ Veure i triar la portada</button><div id="portades-box"></div>' : ''}
        ${F.sortida && F.sortida.portada && !(F.sortida && F.sortida.portades) ? '<button class="btn btn-secondary" onclick="G.descarregar(\'portada\')">🖼️ Descarregar portada</button>' : ''}
        ${F.sortida ? '<button class="btn btn-danger" onclick="G.esborrarRelease()">🗑️ Esborrar Release</button>' : ''}
        <button class="btn btn-secondary" onclick="G.canviarToken()">🔑 Canviar token</button></div>`;
    $('app').innerHTML = h;
    $('subtitol').textContent = `${F.nom}${F.subtitol ? ' — ' + F.subtitol : ''}`;
    renderTracks();
    pintarRecom();
    pintarResum();
}

function pintarResum() {
    const el = $('resum-fmt');
    if (!el || !F.resum) return;
    const r = F.resum(Object.assign({}, estat.cfg)) || {};
    el.className = 'nota' + (r.error ? ' resum-error' : '');
    el.innerHTML = r.html || '';
}

function renderTracks() {
    const cont = $('tracks-list');
    if (!cont) return;
    const T = F.temes;
    const checks = T.checks.slice();
    if (F.imatges) checks.push({ id: 'buscar_imatge', text: '🔎 Buscar imatge (set, DJ o festival)' });
    cont.innerHTML = '';
    const C = T.camps;
    const ev = T.alCanviar ? 'onchange' : 'oninput';      // si el format reacciona al canviar nom/artista, es fa en sortir del camp (no a cada lletra)
    const abans = $('abans-tracks');
    if (abans) abans.innerHTML = T.htmlAbans ? T.htmlAbans(estat.cfg) : '';
    estat.tracks.forEach((t, i) => {
        const suplent = i >= maxVideo();
        if (i === maxVideo()) {
            const sep = document.createElement('div');
            sep.className = 'divisor';
            sep.textContent = '—— SUPLENTS · no surten al vídeo ——';
            cont.appendChild(sep);
        }
        const div = document.createElement('div');
        div.className = 'track' + (suplent ? ' suplent' : '');
        div.id = 'track-' + i;
        const fletxes = !T.ordenarPerAny;
        const etiqueta = suplent ? 'Suplent ' + (i - maxVideo() + 1) : '#' + t.pos;
        const intercanvi = T.intercanviar ? `<div class="track-full"><select onchange="G.intercanviar(${i}, this.value)"><option value="">⇄ Intercanviar amb…</option>` +
            estat.tracks.map((u, j) => j === i ? '' : `<option value="${j}">${j < maxVideo() ? '#' + (j + 1) : 'Suplent ' + (j - maxVideo() + 1)} — ${esc(u.nom || 'sense nom')}</option>`).join('') + `</select></div>` : '';
        const cap = `
            <div class="track-head">
                <span>${etiqueta}${C.any && t.any !== '' && t.any !== undefined ? ' · ' + esc(t.any) : ''}<span id="marca-${i}">${T.htmlMarca && !suplent ? T.htmlMarca(t, i) : ''}</span></span>
                <span>
                    ${fletxes ? `<button class="btn-icona btn-icona-gris" ${i === 0 ? 'disabled' : ''} onclick="G.moure(${i}, -1)" aria-label="Pujar">▲</button>
                    <button class="btn-icona btn-icona-gris" ${i === estat.tracks.length - 1 ? 'disabled' : ''} onclick="G.moure(${i}, 1)" aria-label="Baixar">▼</button>` : ''}
                    <button class="btn-icona" onclick="G.obrirYoutube(${i})">🎬</button>
                    ${T.afegir ? `<button class="btn-icona btn-icona-gris" onclick="G.eliminarTrack(${i})">✕</button>` : ''}
                </span>
            </div>`;
        const noms = `
            <div class="track-full"><input type="text" placeholder="Nom cançó" value="${esc(t.nom)}" ${ev}="G.actualitzar(${i}, 'nom', this.value)" /></div>
            ${C.artista ? `<div class="track-full"><input type="text" placeholder="Artista" value="${esc(t.artista)}" ${ev}="G.actualitzar(${i}, 'artista', this.value)" /></div>` : ''}`;
        if (suplent) {                       // els suplents només necessiten nom i artista
            div.innerHTML = cap + intercanvi + noms;
            cont.appendChild(div);
            return;
        }
        div.innerHTML = cap + intercanvi + (T.htmlExtraAlt ? T.htmlExtraAlt(t, i) : '') + noms + `
            ${C.any ? `<div class="track-full"><input type="number" inputmode="numeric" id="any-${i}" placeholder="Any (ordena la llista)" value="${esc(t.any)}" onchange="G.actualitzar(${i}, 'any', this.value)" /></div>` : ''}
            ${C.nomManual ? `<div class="track-full"><input type="text" placeholder="Nom que es mostra (opcional)" value="${esc(t.nom_manual || '')}" oninput="G.actualitzar(${i}, 'nom_manual', this.value)" /></div>` : ''}
            <div class="track-grid">
                <input type="text" id="ts-${i}" placeholder="Timestamp (mm:ss, opcional)" value="${esc(t.ts_invalid ? t.ts_text : segonsAStr(t.timestamp_manual))}" oninput="G.actualitzar(${i}, 'ts', this.value, false)" onchange="G.actualitzar(${i}, 'ts', this.value, true)" />
                ${C.yt === false ? (T.htmlGrid2 ? T.htmlGrid2(t, i) : '') : `<input type="text" placeholder="URL YouTube (opcional)" value="${esc(t.yt_url)}" oninput="G.actualitzar(${i}, 'yt', this.value)" />`}
            </div>
            <div class="ts-hint" id="tsh-${i}"></div>
            ${T.htmlExtra ? T.htmlExtra(t, i) : ''}
            ${checks.map(c => `<div class="check-row"><input type="checkbox" id="ck-${c.id}-${i}" ${t[c.id] ? 'checked' : ''} onchange="G.actualitzar(${i}, '${c.id}', this.checked)" /><label for="ck-${c.id}-${i}">${esc(c.text)}</label></div>`).join('')}
            ${F.imatges ? `<div id="prop-${i}">${htmlPropostes(i)}</div>` : ''}
        `;
        cont.appendChild(div);
        pintarHintTs(i, true);
    });
}

function pintarHintTs(i, final) {
    const el = $('tsh-' + i);
    const inp = $('ts-' + i);
    if (!el || !inp) return;
    const t = estat.tracks[i];
    if (t.ts_invalid) {
        el.textContent = final ? '⚠️ Format no vàlid: escriu mm:ss, per exemple 1:25. Si el deixes així, no es farà servir.' : '';
        el.className = 'ts-hint ts-hint-bad';
        inp.classList.toggle('ts-bad', !!final);
    } else if (t.timestamp_manual !== null && t.timestamp_manual !== undefined) {
        el.textContent = `✓ Començarà al segon ${t.timestamp_manual} (${segonsAStr(t.timestamp_manual)})`;
        el.className = 'ts-hint ts-hint-ok';
        inp.classList.remove('ts-bad');
    } else {
        el.textContent = '';
        el.className = 'ts-hint';
        inp.classList.remove('ts-bad');
    }
}

G.actualitzar = function (i, camp, valor, final) {
    const t = estat.tracks[i];
    if (camp === 'ts') {
        const p = parseTimestamp(valor);
        if (p === undefined) { t.ts_invalid = true; t.ts_text = valor; t.timestamp_manual = null; }
        else { t.ts_invalid = false; t.ts_text = ''; t.timestamp_manual = p; }
        pintarHintTs(i, final !== false);
    }
    else if (camp === 'nom') t.nom = valor.trim();
    else if (camp === 'artista') t.artista = valor.trim();
    else if (camp === 'nom_manual') t.nom_manual = valor.trim() || null;
    else if (camp === 'any') { t.any = String(valor).trim() === '' ? '' : parseInt(valor, 10); if (F.temes.ordenarPerAny) ordenarPerAny(); }
    else if (camp === 'yt') t.yt_url = valor.trim() || null;
    else t[camp] = valor;
    if (F.temes.alCanviar) F.temes.alCanviar(t, i, camp, valor);
};

G.obrirEnllacFormat = function (k) { const e = (F.enllacos || [])[k]; if (e) obrirEnllac(typeof e.url === 'function' ? e.url(Object.assign({}, estat.cfg)) : e.url); };
G.obrirExtern = function (k) {
    const b = (F.extern.botons || [{ url: F.extern.url }])[k];
    if (!b) return;
    const u = b.url;
    if (/^https?:/i.test(u)) { obrirEnllac(u); return; }
    const a = document.createElement('a'); a.href = u; a.target = '_self'; document.body.appendChild(a); a.click(); document.body.removeChild(a);
};

G.obrirYoutube = function (i) {
    const t = estat.tracks[i];
    const directa = F.temes.urlVideo ? F.temes.urlVideo(t, Object.assign({}, estat.cfg)) : null;
    if (directa) { obrirEnllac(directa); return; }
    obrirEnllac(t.yt_url
        ? t.yt_url
        : `https://www.youtube.com/results?search_query=${encodeURIComponent(`${art(t)} ${t.nom_manual || t.nom} official video`.replace(/\s+/g, ' ').trim())}`);
};

// Puja (-1) o baixa (+1) un tema. Les propostes d'imatge van per posició: s'intercanvien amb el tema.
// Formats que van d'abans a després (Evolució): la llista s'ordena per any i es renumera. Les propostes d'imatge segueixen el seu tema.
function ordenarPerAny() {
    const antigues = estat.tracks.map(t => t.pos);
    estat.tracks.forEach((t, k) => { t._ant = antigues[k]; });
    estat.tracks.sort((a, b) => ((a.any === '' || a.any === undefined) ? 1 : 0) - ((b.any === '' || b.any === undefined) ? 1 : 0) || (a.any || 0) - (b.any || 0) || a._ant - b._ant);
    const nous = {};
    estat.tracks.forEach((t, k) => {
        if (propostes[t._ant]) nous[k + 1] = propostes[t._ant];
        t.pos = k + 1;
        delete t._ant;
    });
    propostes = nous;
    desarPropostes();
    renderTracks();
}

G.moure = function (i, d) {
    if (F.temes.ordenarPerAny) return;
    const j = i + d;
    if (j < 0 || j >= estat.tracks.length) return;
    intercanvia(i, j);
    if (F.temes.maxVideo) setTimeout(() => { const el = $('track-' + j); if (el) { el.scrollIntoView({ block: 'center', behavior: 'smooth' }); } }, 50);
};

G.intercanviar = function (i, j) {
    j = parseInt(j, 10);
    if (isNaN(j) || j === i || j < 0 || j >= estat.tracks.length) return;
    intercanvia(i, j);
    setTimeout(() => {
        const el = $('track-' + j);
        if (el) { el.scrollIntoView({ block: 'center', behavior: 'smooth' }); el.style.outline = '2px solid #00BFFF'; setTimeout(() => { el.style.outline = ''; }, 1400); }
    }, 50);
};

function intercanvia(i, j) {
    const a = estat.tracks[i], b = estat.tracks[j];
    const pa = a.pos, pb = b.pos;
    estat.tracks[i] = b; estat.tracks[j] = a;
    a.pos = pb; b.pos = pa;
    const xa = propostes[pa], xb = propostes[pb];
    delete propostes[pa]; delete propostes[pb];
    if (xa) propostes[pb] = xa;
    if (xb) propostes[pa] = xb;
    desarPropostes();
    renderTracks();
}

G.afegirTrack = function () {
    estat.tracks.push(trackBuit(estat.tracks.length + 1));
    renderTracks();
};

G.eliminarTrack = function (i) {
    const nous = {};
    const treu = estat.tracks[i].pos;
    Object.keys(propostes).forEach(p => { p = Number(p); if (p < treu) nous[p] = propostes[p]; else if (p > treu) nous[p - 1] = propostes[p]; });
    propostes = nous;
    desarPropostes();
    estat.tracks.splice(i, 1);
    estat.tracks.forEach((t, k) => { t.pos = k + 1; });
    renderTracks();
};

G.omplirDesDeLlista = function () {
    const raw = $('llista-paste').value;
    if (F.temes.parseLlista) {                        // formats amb llista pròpia (p. ex. «2015 - Nom https://youtu.be/…» a Evolució): substitueix tota la llista
        const { temes, avisos } = F.temes.parseLlista(raw, Object.assign({}, estat.cfg));
        if (temes.length < F.temes.min) { mostrarStatus(`❌ Escriu almenys ${F.temes.min} temes (un per línia).`, 'error'); return; }
        estat.tracks = temes.map((x, k) => Object.assign(trackBuit(k + 1), x));
        propostes = {}; desarPropostes();
        if (F.temes.ordenarPerAny) ordenarPerAny(); else renderTracks();
        let msg = `✅ ${estat.tracks.length} temes carregats des de la llista.`;
        if (avisos.length) msg += `<br>⚠️ ${avisos.map(esc).join(' · ')}`;
        mostrarStatus(msg, avisos.length ? 'info' : 'ok');
        return;
    }
    const linies = raw.split('\n').map(l => l.trim()).filter(l => l.length > 0);
    if (linies.length === 0) { mostrarStatus('❌ La llista és buida', 'error'); return; }
    let comptador = 0;
    linies.forEach((linia, i) => {
        const neta = linia.replace(/^\s*\d+\s*[\.\)\:]\s*/, '').trim();
        let nom = neta, artista = '';
        const idx = neta.indexOf(' - ');
        if (idx !== -1 && F.temes.camps.artista !== false) { nom = neta.slice(0, idx).trim(); artista = neta.slice(idx + 3).trim(); }
        if (!nom) return;
        if (F.temes.max && i >= F.temes.max) return;
        if (estat.tracks[i]) {
            estat.tracks[i].nom = nom;
            estat.tracks[i].artista = artista;
        } else {
            const t = trackBuit(estat.tracks.length + 1);
            t.nom = nom; t.artista = artista;
            estat.tracks.push(t);
        }
        comptador++;
    });
    renderTracks();
    mostrarStatus(`✅ ${comptador} temes omplerts des de la llista.`, 'ok');
};

// ------------------------------------------------------------------ generar
function netejarTracks() {
    return videoTracks().map(t => {
        const o = { pos: t.pos, nom: t.nom };
        if (F.temes.camps.artista) o.artista = t.artista;
        if (F.temes.camps.any) o.any = (t.any === '' || t.any === undefined) ? '' : t.any;
        if (t.nom_manual) o.nom_manual = t.nom_manual;
        if (t.timestamp_manual !== null && t.timestamp_manual !== undefined) o.timestamp_manual = t.timestamp_manual;
        if (t.yt_url) o.yt_url = t.yt_url;
        if (t.visual_general) o.visual_general = true;
        if (t.visual_url && t.visual_inici !== null && t.visual_inici !== undefined) {
            o.visual_url = t.visual_url; o.visual_inici = t.visual_inici; o.visual_tipus = t.visual_tipus || 'cerca';
        }
        if (F.temes.sortidaTrack) F.temes.sortidaTrack(t, o);
        return o;
    });
}

function suplentsSortida() {
    return estat.tracks.slice(maxVideo()).filter(t => t.nom && t.nom.trim()).map(t => ({ pos: t.pos, nom: t.nom.trim(), artista: (t.artista || '').trim() }));
}

G.generarVideo = async function () {
    if (F.senseTemes) {                   // formats d'un sol clip (Hook): només configuració
        for (const c of F.config.filter(c => c.requerit)) {
            if (!String(estat.cfg[c.id] || '').trim()) { mostrarStatus(`❌ Omple «${esc(c.etiqueta)}».`, 'error'); return; }
        }
        const err = F.valida ? F.valida(Object.assign({}, estat.cfg)) : '';
        if (err) { mostrarStatus('❌ ' + esc(err), 'error'); return; }
        mostrarStatus('⏳ Generant vídeo...', 'info');
        const res = await dispararWorkflow(F.workflow, F.entrades(Object.assign({}, estat.cfg), [], []));
        if (res.status === 204) mostrarStatus(`✅ Generació iniciada!<br>⏳ Tarda ${F.tarda || 'uns minuts'}. Després "Descarregar vídeo final".`, 'ok');
        else mostrarStatus(`❌ Error ${res.status}: ${esc(res.detall)}`, 'error');
        return;
    }
    const valids = videoTracks().filter(t => t.nom && t.nom.trim());
    if (valids.length < F.temes.min) {
        mostrarStatus(`❌ Omple com a mínim ${F.temes.min} temes ${F.temes.camps.artista === false ? "(amb nom)" : "(nom i artista)"}`, "error");
        return;
    }
    if (F.temes.tsRequerit) {
        const sense = valids.filter(t => !t.ts_invalid && (t.timestamp_manual === null || t.timestamp_manual === undefined));
        if (sense.length) {
            mostrarStatus('❌ Aquests moments tenen nom però no timestamp i no sortirien al vídeo: ' + sense.map(t => '#' + t.pos).join(', ') + '. Posa\'ls el temps o esborra el nom.', 'error');
            return;
        }
    }
    for (const c of F.config.filter(c => c.requerit)) {
        if (!String(estat.cfg[c.id] || '').trim()) { mostrarStatus(`❌ Omple «${esc(c.etiqueta)}».`, 'error'); return; }
    }
    if (F.config.some(c => c.id === 'fons_url') && !String(estat.cfg.fons_url || '').trim() && valids.some(t => t.visual_general)) {
        mostrarStatus('❌ Has marcat «imatge del link general» en algun tema però no has posat el link general (a dalt).', 'error');
        return;
    }
    const dolents = videoTracks().filter(t => t.ts_invalid && t.nom && t.nom.trim());
    if (dolents.length) {
        mostrarStatus('❌ El temps d\'aquests temes no té un format vàlid: ' +
            dolents.map(t => '#' + t.pos + ' (' + esc(t.ts_text) + ')').join(', ') +
            '. Escriu-lo com mm:ss, per exemple 1:25, o buida el camp.', 'error');
        return;
    }
    // temes marcats «Buscar imatge» que encara no en tenen cap de triada (els que no es marquen conserven el seu videoclip original)
    if (F.imatges) {
        const quiets = valids.filter(t => t.buscar_imatge && !(t.visual_url && t.visual_inici !== null && t.visual_inici !== undefined) && !t.visual_general);
        if (quiets.length) {
            const llista = quiets.map(t => '#' + t.pos + ' ' + (t.nom || '')).join('\n');
            if (!confirm('Has marcat «Buscar imatge» en aquests temes però encara no n\'has triat cap, i quedaran amb la portada QUIETA:\n\n' + llista +
                '\n\nVols generar-lo igualment?\n(Cancel·la per triar-hi una imatge o marcar el link general.)')) {
                mostrarStatus('⏸️ Generació cancel·lada: ' + quiets.length + ' tema(es) sense imatge en moviment (' +
                    quiets.map(t => '#' + t.pos).join(', ') + ').', 'info');
                return;
            }
        }
    }
    const tracks = netejarTracks();
    const entrades = F.entrades
        ? F.entrades(Object.assign({}, estat.cfg), tracks, suplentsSortida())
        : Object.assign({}, estat.cfg, { tracks: JSON.stringify(tracks) });
    mostrarStatus('⏳ Generant vídeo...', 'info');
    const res = await dispararWorkflow(F.workflow, entrades);
    if (res.status === 204) {
        mostrarStatus(`✅ Generació iniciada${F.temes.maxVideo ? ' amb els ' + tracks.length + ' primers temes' : ''}!<br>⏳ Tarda ${F.tarda || 'uns minuts'}. Després "Descarregar vídeo final".`, 'ok');
    } else {
        mostrarStatus(`❌ Error ${res.status}: ${esc(res.detall)}`, 'error');
    }
};

// ------------------------------------------------------------------ imatges alternatives
function opcioValida(o) {
    return o && typeof o.url === 'string' && /^https:\/\/www\.youtube\.com\/watch\?v=[\w-]{11}$/.test(o.url) &&
        isFinite(Number(o.inici)) && ETIQUETES[o.tipus];
}

function htmlPropostes(i) {
    const t = estat.tracks[i];
    if (!t) return '';
    let h = '';
    if (t.visual_url && t.visual_inici !== null && t.visual_inici !== undefined) {
        h += `<div class="triada-linia">✅ Imatge triada: ${esc(ETIQUETES[t.visual_tipus] || 'cerca')} · minut ${esc(segonsAStr(t.visual_inici))}` +
             `${t.visual_titol ? ' · ' + esc(String(t.visual_titol).slice(0, 60)) : ''} ` +
             `<button class="btn-mini btn-mini-gris" onclick="G.treureImatge(${i})">Treure</button></div>`;
    }
    const p = propostes[t.pos];
    if (!p || normNom(p.nom) !== normNom(t.nom) || normNom(p.artista) !== normNom(art(t))) return h;
    const opcions = (p.opcions || []).filter(opcioValida);
    if (!opcions.length) {
        return h + `<div class="prop-buit">Cap proposta per a aquest tema${(p.avisos || []).length ? ': ' + esc(p.avisos[0]) : ''}. Pots posar un link general o una URL a mà.</div>`;
    }
    h += `<div class="prop-cap">Propostes d'imatge</div>`;
    opcions.forEach((o, k) => {
        const triada = t.visual_url === o.url && Number(t.visual_inici) === Number(o.inici);
        const mini = (typeof o.miniatura === 'string' && o.miniatura.startsWith('data:image/jpeg;base64,')) ? o.miniatura : '';
        h += `<div class="opc ${triada ? 'triada' : ''}">` +
             `${mini ? `<img src="${mini}" alt="" />` : '<img alt="" />'}` +
             `<div class="opc-info">` +
             `<div class="opc-tipus ${esc(o.confianca || '')}">${esc(ETIQUETES[o.tipus])} · ${esc(o.confianca || '')}</div>` +
             `<div class="opc-titol">${esc(o.titol || '')}</div>` +
             `<div class="opc-nota">${esc(o.nota || '')}</div>` +
             `<div class="fila-botons"><button class="btn-mini" onclick="G.triarImatge(${i}, ${k})">${triada ? '✔ Triada' : 'Triar'}</button>` +
             `<button class="btn-mini btn-mini-gris" onclick="G.veureImatge(${i}, ${k})">▶ Veure</button></div>` +
             `</div></div>`;
    });
    return h;
}

function opcionsDe(i) {
    const t = estat.tracks[i];
    const p = t && propostes[t.pos];
    return p ? (p.opcions || []).filter(opcioValida) : [];
}

G.triarImatge = function (i, k) {
    const o = opcionsDe(i)[k];
    if (!o) return;
    const t = estat.tracks[i];
    t.visual_url = o.url;
    t.visual_inici = Number(o.inici);
    t.visual_tipus = o.tipus;
    t.visual_titol = o.titol || '';
    t.visual_general = false;
    renderTracks();
    mostrarStatus(`✅ Imatge triada per al #${t.pos}: ${esc(ETIQUETES[o.tipus])}.`, 'ok');
};

G.treureImatge = function (i) {
    const t = estat.tracks[i];
    delete t.visual_url; delete t.visual_inici; delete t.visual_tipus; delete t.visual_titol;
    renderTracks();
};

G.veureImatge = function (i, k) {
    const o = opcionsDe(i)[k];
    if (!o) return;
    obrirEnllac(`${o.url}&t=${Math.max(0, Math.floor(Number(o.inici)))}s`);
};

G.marcarBuscar = function (v) {
    videoTracks().forEach(t => { t.buscar_imatge = !!v; });
    renderTracks();
};

G.buscarImatges = async function () {
    const sel = videoTracks().filter(t => t.buscar_imatge && t.nom && t.nom.trim() && art(t));
    if (!sel.length) {
        mostrarStatus(F.temes.artistaCfg ? '❌ Marca «🔎 Buscar imatge» en algun tema i omple l\'artista de dalt' : '❌ Marca «🔎 Buscar imatge» en algun tema (amb nom i artista)', 'error');
        return;
    }
    const dolents = sel.filter(t => t.ts_invalid);
    if (dolents.length) {
        mostrarStatus('❌ Corregeix el temps d\'aquests temes abans de buscar: ' + dolents.map(t => '#' + t.pos).join(', '), 'error');
        return;
    }
    const carrega = sel.map(t => {
        const o = { pos: t.pos, nom: t.nom, artista: art(t) };
        if (t.timestamp_manual !== null && t.timestamp_manual !== undefined) o.timestamp_manual = t.timestamp_manual;
        if (t.yt_url) o.yt_url = t.yt_url;
        return o;
    });
    mostrarStatus('⏳ Iniciant la cerca d\'imatges...', 'info');
    const entrades = F.imatges.entrades
        ? F.imatges.entrades(Object.assign({}, estat.cfg), carrega)
        : { genere: estat.cfg.genere || '', tracks: JSON.stringify(carrega) };
    const res = await dispararWorkflow(F.imatges.workflow, entrades);
    if (res.status === 204) {
        try { localStorage.setItem(clau('cerca'), JSON.stringify({ ts: Date.now(), pos: carrega.map(x => x.pos) })); } catch (e) {}
        mostrarStatus(`✅ Cerca iniciada per a ${carrega.length} temes.<br>⏳ Triga uns 10-25 min. Pots tancar la pàgina: les dades queden desades. Quan acabi (mira «Consultar estat»), toca «Carregar propostes».`, 'ok');
    } else {
        mostrarStatus(`❌ Error ${res.status}: ${esc(res.detall)}`, 'error');
    }
};

G.carregarPropostes = async function () {
    mostrarStatus('⏳ Carregant propostes...', 'info');
    try {
        const r = await fetch(
            `https://api.github.com/repos/${REPO}/contents/${F.imatges.json}?t=${Date.now()}`,
            { headers: { 'Authorization': `token ${TOKEN}`, 'Accept': 'application/vnd.github.v3.raw' } }
        );
        if (r.status !== 200) { mostrarStatus('❌ Encara no hi ha propostes. Espera que acabi la cerca.', 'error'); return; }
        const data = await r.json();
        let cerca = null;
        try { cerca = JSON.parse(localStorage.getItem(clau('cerca'))); } catch (e) {}
        const generat = Date.parse(data.generat || '');
        if (cerca && isFinite(generat) && generat < cerca.ts - 120000) {
            mostrarStatus('⏳ Aquestes propostes són d\'una cerca anterior: la nova encara no ha acabat. Mira «Consultar estat» i torna-ho a provar.', 'info');
            return;
        }
        let n = 0, opcionsTotal = 0;
        const descartats = [];
        (data.temes || []).forEach(x => {
            const t = estat.tracks.find(y => y.pos === x.pos);
            if (!t || normNom(t.nom) !== normNom(x.nom) || normNom(art(t)) !== normNom(x.artista)) {
                descartats.push('#' + x.pos);
                return;
            }
            propostes[x.pos] = { nom: x.nom, artista: x.artista, opcions: x.opcions || [], avisos: x.avisos || [] };
            n++; opcionsTotal += (x.opcions || []).filter(opcioValida).length;
        });
        desarPropostes();
        renderTracks();
        let msg = `✅ ${opcionsTotal} propostes per a ${n} temes. Mira-les i tria la que vulguis.`;
        if (descartats.length) msg += `<br>⚠️ He ignorat ${descartats.join(', ')}: el nom o l'artista ha canviat des de la cerca.`;
        if ((data.avisos || []).length) msg += `<br>⚠️ ${esc(data.avisos[0])}`;
        mostrarStatus(msg, descartats.length ? 'info' : 'ok');
    } catch (e) {
        mostrarStatus('❌ Error carregant: ' + esc(e.message), 'error');
    }
};

function desarPropostes() {
    try { localStorage.setItem(clau('propostes'), JSON.stringify({ ts: Date.now(), propostes })); } catch (e) { /* massa gran */ }
}

function llegirPropostesDesades() {
    propostes = {};
    try {
        const d = JSON.parse(localStorage.getItem(clau('propostes')));
        if (d && d.propostes && (Date.now() - d.ts) < TRES_DIES) propostes = d.propostes;
    } catch (e) {}
}

// ------------------------------------------------------------------ desat automàtic (3 versions, 3 dies)
function trackOmplert(t) {
    return !!(t && ((t.nom && t.nom.trim()) || (t.artista && t.artista.trim()) ||
        (t.timestamp_manual !== null && t.timestamp_manual !== undefined) || t.ts_text || t.yt_url || (t.any !== '' && t.any !== undefined && t.any !== null) || t.nom_manual));
}

function llegirDesats() {
    try {
        const a = JSON.parse(localStorage.getItem(clau('autodesat')));
        return Array.isArray(a) ? a : [];
    } catch (e) { return []; }
}

function desarAra() {
    try {
        if (!F || !estat.tracks.some(trackOmplert)) return;      // mai no es trepitja el desat amb una pàgina buida
        const cos = JSON.stringify(estat);
        if (cos === ultimAutodesat) return;
        const arr = llegirDesats();
        const entrada = { ts: Date.now(), sessio: SESSIO, estat: JSON.parse(cos) };
        if (arr.length && arr[0].sessio === SESSIO) arr[0] = entrada; else arr.unshift(entrada);
        localStorage.setItem(clau('autodesat'), JSON.stringify(arr.slice(0, 3)));
        ultimAutodesat = cos;
    } catch (e) { /* sense espai o sense permís */ }
}
setInterval(desarAra, 3000);
document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'hidden') desarAra(); });
window.addEventListener('pagehide', desarAra);

function mostrarAutodesat() {
    try {
        if (estat.tracks.some(trackOmplert)) return;
        desatsMostrats = llegirDesats().filter(d => d && d.estat && Array.isArray(d.estat.tracks) &&
            (Date.now() - d.ts) < TRES_DIES && d.estat.tracks.some(trackOmplert));
        if (!desatsMostrats.length) return;
        const files = desatsMostrats.map((d, i) => {
            const min = Math.round((Date.now() - d.ts) / 60000);
            const fa = min < 90 ? `${min} min` : `${Math.round(min / 60)} h`;
            const plens = d.estat.tracks.filter(trackOmplert);
            const noms = plens.filter(t => t.nom).slice(0, 2).map(t => esc(t.nom)).join(', ');
            return `<div class="recup"><span>Fa ${fa} · ${plens.length} temes${noms ? ' · ' + noms + '…' : ''}</span>` +
                `<button class="btn-mini" onclick="G.recuperarAutodesat(${i})">Recuperar</button></div>`;
        }).join('');
        mostrarStatus(`↩️ <b>Tens dades desades d'abans.</b>${files}` +
            `<button class="btn-mini btn-mini-gris" onclick="G.descartarAutodesat()">Descartar-ho tot</button>`, 'info');
    } catch (e) { /* res */ }
}

function normalitzaTrack(t, k) {
    const o = {
        pos: k + 1,
        nom: (t.nom || '').toString(),
        artista: (t.artista || '').toString(),
        any: (t.any === '' || t.any === undefined || t.any === null || !isFinite(Number(t.any))) ? '' : Number(t.any),
        nom_manual: t.nom_manual || null,
        timestamp_manual: (typeof t.timestamp_manual === 'number' && isFinite(t.timestamp_manual)) ? t.timestamp_manual : null,
        yt_url: t.yt_url || null,
        visual_general: !!t.visual_general,
        buscar_imatge: !!t.buscar_imatge
    };
    if (t.visual_url && t.visual_inici !== null && t.visual_inici !== undefined && isFinite(Number(t.visual_inici))) {
        o.visual_url = String(t.visual_url); o.visual_inici = Number(t.visual_inici);
        o.visual_tipus = t.visual_tipus || 'cerca'; o.visual_titol = t.visual_titol || '';
        o.visual_general = false;
    }
    if (t.ts_invalid && t.ts_text) { o.ts_invalid = true; o.ts_text = String(t.ts_text); }
    const ex = F && F.temes.campsExtra || {};
    Object.keys(ex).forEach(k => { o[k] = (t[k] === undefined) ? ex[k] : t[k]; });
    return o;
}

// obj = { <camps de configuració>, tracks: [...] }
function aplicarDades(obj) {
    const cfg = cfgPerDefecte();
    F.config.forEach(c => { if (obj[c.id] !== undefined && obj[c.id] !== null) cfg[c.id] = obj[c.id]; });
    estat = { cfg, tracks: obj.tracks.map(normalitzaTrack) };
    render();
    if (F.temes.ordenarPerAny) ordenarPerAny();
}

G.recuperarAutodesat = function (i) {
    try {
        const d = desatsMostrats[i];
        aplicarDades(Object.assign({}, d.estat.cfg, { tracks: d.estat.tracks }));
        mostrarStatus(`✅ Dades recuperades (${estat.tracks.filter(trackOmplert).length} temes). Revisa-les, sobretot els temps, i continua.`, 'ok');
    } catch (err) {
        mostrarStatus('❌ No s\'han pogut recuperar les dades: ' + esc(err.message), 'error');
    }
};

G.descartarAutodesat = function () {
    try { localStorage.removeItem(clau('autodesat')); } catch (e) {}
    mostrarStatus('Dades desades descartades.', 'info');
};


// ------------------------------------------------------------------ cerca de cançons d'un artista (Evolució)
G.cercarCancons = async function () {
    const C = F.cerca;
    const cid = C.artistaCfg;
    if (cid && !String(estat.cfg[cid] || '').trim()) { mostrarStatus('❌ Omple el nom de l\'artista', 'error'); return; }
    mostrarStatus('⏳ ' + (C.missatge || 'Buscant cançons...'), 'info');
    const res = await dispararWorkflow(C.workflow, C.entrades ? C.entrades(Object.assign({}, estat.cfg)) : {});
    if (res.status === 204) {
        try { localStorage.setItem(clau('cerca_llista'), JSON.stringify({ ts: Date.now() })); } catch (e) {}
        mostrarStatus(`✅ Cerca iniciada!<br>⏳ ${esc(C.espera || 'Espera 1-2 min')} i toca «🔄 Carregar llista».`, 'ok');
    } else {
        mostrarStatus(`❌ Error ${res.status}: ${esc(res.detall)}`, 'error');
    }
};

const CAMPS_CERCA = ['nom', 'any', 'yt_url', 'nom_manual', 'timestamp_manual'];

G.carregarCancons = async function () {
    const C = F.cerca;
    const cid = C.artistaCfg;
    mostrarStatus('⏳ Carregant llista...', 'info');
    try {
        const r = await fetch(`https://api.github.com/repos/${REPO}/contents/${C.json}?t=${Date.now()}`,
            { headers: { 'Authorization': `token ${TOKEN}`, 'Accept': 'application/vnd.github.v3.raw' } });
        if (r.status !== 200) { mostrarStatus('❌ Encara no hi ha llista. Espera que acabi la cerca.', 'error'); return; }
        const data = await r.json();
        const actual = cid ? String(estat.cfg[cid] || '').trim() : '';
        if (actual && data.artista && normNom(data.artista) !== normNom(actual)) {
            mostrarStatus(`⏳ La llista que hi ha és de «${esc(data.artista)}», no de «${esc(actual)}». Potser la cerca encara no ha acabat: torna-ho a provar d'aquí a un moment.`, 'info');
            return;
        }
        const avis = C.valida ? C.valida(data, Object.assign({}, estat.cfg)) : null;
        if (avis) { mostrarStatus('⏳ ' + esc(avis), 'info'); return; }
        let cercaTs = 0;
        try { cercaTs = (JSON.parse(localStorage.getItem(clau('cerca_llista'))) || {}).ts || 0; } catch (e) {}
        const generat = (data.generat && String(data.generat).includes('T')) ? Date.parse(data.generat) : NaN;     // només si porta hora (data sola no serveix per comparar)
        if (cercaTs && isFinite(generat) && generat < cercaTs - 120000) {
            mostrarStatus('⏳ Aquesta llista és anterior a la cerca que has llançat: encara no ha acabat. Espera una mica i torna a tocar «Carregar llista».', 'info');
            return;
        }
        const llista = (Array.isArray(data.tracks) ? data.tracks : []).filter(x => x && typeof x.nom === 'string' && x.nom.trim());
        if (!llista.length) { mostrarStatus('❌ La cerca no ha trobat cap cançó.', 'error'); return; }
        if (cid) estat.cfg[cid] = data.artista || actual;
        const extres = Object.keys(F.temes.campsExtra || {}).filter(k => k !== '_auto' && k !== 'prev');
        estat.tracks = llista.map((x, k) => {
            const t = trackBuit(k + 1);
            CAMPS_CERCA.forEach(c => { if (x[c] !== undefined && x[c] !== null && x[c] !== '') t[c] = x[c]; });
            if (F.temes.camps.artista && typeof x.artista === 'string') t.artista = x.artista;
            t.any = isFinite(Number(t.any)) && t.any !== '' ? Number(t.any) : '';
            extres.forEach(c => { if (x[c] !== undefined) t[c] = x[c]; });
            if ('_auto' in (F.temes.campsExtra || {})) {       // què portava el tema en carregar-lo: si després el canvies, es descarta
                t._auto = { nom: t.nom, artista: t.artista, cover_url: t.cover_url || null, yt_url: t.yt_url || null,
                    ts: t.timestamp_manual === undefined ? null : t.timestamp_manual };
            }
            return t;
        });
        if (C.alCarregar) Object.assign(estat.cfg, C.alCarregar(data, Object.assign({}, estat.cfg)) || {});
        propostes = {}; desarPropostes();
        render();
        if (F.temes.ordenarPerAny) ordenarPerAny();
        if (C.despres) C.despres(data);
        mostrarStatus(`✅ ${estat.tracks.length} cançons carregades${C.resum ? ' ' + esc(C.resum(data)) : ''}. ${esc(C.seguent || 'Ajusta-les i genera!')}`, 'ok');
    } catch (e) {
        mostrarStatus('❌ Error carregant: ' + esc(e.message), 'error');
    }
};

// ------------------------------------------------------------------ descripció i 4 hashtags
function netejaTag(s) {
    const t = String(s || '').normalize('NFKD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '');
    return t.length >= 3 ? '#' + t.slice(0, 24) : '';
}

function primerArtista(a) {
    return String(a || '').split(/\s*(?:&|,|\bx\b|\bfeat\.?|\bft\.?|\bvs\.?|\band\b|\bwith\b)\s*/i)[0].trim();
}

function llistaArtistes(a) {
    return String(a || '').split(/\s*(?:&|,|\bx\b|\bfeat\.?|\bft\.?|\bvs\.?|\band\b|\bwith\b)\s*/i).map(x => x.trim()).filter(Boolean);
}

let darreraFrase = -1;

G.generarDescripcio = function () {
    try {
        const D = F.descripcio || {};
        const temes = videoTracks().filter(t => t.nom && t.nom.trim()).sort((a, b) => a.pos - b.pos);
        if (!temes.length) { mostrarStatus('❌ Omple primer els temes (nom i artista).', 'error'); return; }
        const t1 = temes[0];
        const setmana = (estat.cfg.setmana_text || '').trim();
        const dades = {
            n1: t1.nom.trim(), a1: llistaArtistes(art(t1)).slice(0, 2).join(' & '), total: temes.length,
            genere: estat.cfg.genere === 'hard' ? 'hard dance' : 'electronic dance',
            setmana: setmana ? ' (' + setmana + ')' : ''
        };
        if (D.dades) Object.assign(dades, D.dades(temes, Object.assign({}, estat.cfg)));
        const frases = D.frases && D.frases.length ? D.frases : ['{n1} by {a1}: which one is your #1? 👇'];
        let k = Math.floor(Math.random() * frases.length);
        if (frases.length > 1 && k === darreraFrase) k = (k + 1) % frases.length;
        darreraFrase = k;
        let frase = frases[k].replace(/\{(\w+)\}/g, (m, c) => dades[c] !== undefined ? dades[c] : m);
        if (!dades.a1) frase = frase.replace(/\s+by\s+(?=[:,.!?\s]|$)/i, ' ').replace(/\s+/g, ' ');
        const base = (D.hashtags && (D.hashtags[estat.cfg.genere] || D.hashtags.defecte)) || ['#harddance'];
        const tags = [];
        const posa = x => { const n = netejaTag(x); if (n && !tags.includes(n) && tags.length < 4) tags.push(n); };
        base.slice(0, 1).forEach(posa);                          // 1 hashtag fix i la resta dinàmics
        temes.forEach(t => posa(primerArtista(art(t))));         // artistes dels primers temes
        (D.extres || ['#music', '#edm', '#newmusic', '#rave']).forEach(posa);
        $('desc-box').value = frase.trim() + '\n\n' + tags.join(' ');
        mostrarStatus('✅ Descripció generada. Edita-la si vols i copia-la.', 'ok');
    } catch (err) {
        mostrarStatus('❌ No s\'ha pogut generar la descripció: ' + esc(err.message), 'error');
    }
};

let sondeigDesc = 0;

G.generarDescripcioIA = async function () {
    const D = F.descripcio;
    const temes = videoTracks().filter(t => t.nom && t.nom.trim()).sort((a, b) => a.pos - b.pos)
        .map(t => ({ pos: t.pos, nom: D.nomTema ? D.nomTema(t) : t.nom.trim(), artista: art(t) }));
    if (!temes.length) { mostrarStatus('❌ Omple primer els temes (nom i artista).', 'error'); return; }
    mostrarStatus('⏳ Demanant la descripció a Gemini...', 'info');
    const res = await dispararWorkflow(D.workflow, {
        format_id: F.id, format_nom: F.nom, format_desc: D.descripcio_video || '',
        genere: String(estat.cfg.genere || 'hard'), setmana: String(estat.cfg.setmana_text || ''), focus: D.focus || '',
        temes: JSON.stringify(temes)
    });
    if (res.status !== 204) { mostrarStatus(`❌ Error ${res.status}: ${esc(res.detall)}`, 'error'); return; }
    try { localStorage.setItem(clau('desc_cerca'), JSON.stringify({ ts: Date.now() })); } catch (e) {}
    mostrarStatus('✅ Gemini hi està treballant.<br>⏳ Triga uns 40-60 segons: la descripció apareixerà sola al quadre.', 'ok');
    const meu = ++sondeigDesc;
    let intents = 0;
    const bucle = async () => {
        if (meu !== sondeigDesc) return;
        intents++;
        const fet = await G.carregarDescripcio(true);
        if (!fet && intents < 20 && meu === sondeigDesc) setTimeout(bucle, 10000);
        else if (!fet && meu === sondeigDesc) mostrarStatus('⏱️ Encara no està. Mira «Consultar estat» i toca «Carregar descripció» quan acabi.', 'info');
    };
    setTimeout(bucle, 25000);
};

// silenci=true: no diu res si encara no hi és (ho fa servir el sondeig). Torna true si s'ha carregat.
G.carregarDescripcio = async function (silenci) {
    const D = F.descripcio;
    try {
        const r = await fetch(`https://api.github.com/repos/${REPO}/contents/${D.json}?t=${Date.now()}`,
            { headers: { 'Authorization': `token ${TOKEN}`, 'Accept': 'application/vnd.github.v3.raw' } });
        if (r.status !== 200) {
            if (!silenci) mostrarStatus('❌ Encara no hi ha cap descripció generada amb Gemini.', 'error');
            return false;
        }
        const data = await r.json();
        let cerca = null;
        try { cerca = JSON.parse(localStorage.getItem(clau('desc_cerca'))); } catch (e) {}
        const generat = Date.parse(data.generat || '');
        if (cerca && isFinite(generat) && generat < cerca.ts - 120000) {
            if (!silenci) mostrarStatus('⏳ Aquesta descripció és d\'una petició anterior: la nova encara no ha acabat. Torna-ho a provar d\'aquí a un moment.', 'info');
            return false;
        }
        const caption = String(data.caption || '').replace(/#/g, '').trim();
        const tags = (Array.isArray(data.hashtags) ? data.hashtags : []).map(netejaTag).filter(Boolean).slice(0, 4);
        if (!caption || tags.length < 4) {
            if (!silenci) mostrarStatus('⚠️ La descripció que hi ha no és vàlida. Torna a generar-la.', 'error');
            return false;
        }
        $('desc-box').value = caption + '\n\n' + tags.join(' ');
        mostrarStatus('✅ Descripció de Gemini carregada. Edita-la si vols i copia-la.', 'ok');
        return true;
    } catch (e) {
        if (!silenci) mostrarStatus('❌ Error carregant: ' + esc(e.message), 'error');
        return false;
    }
};

G.copiarDescripcio = async function () {
    const box = $('desc-box');
    if (!box || !box.value.trim()) { mostrarStatus('❌ Genera primer la descripció.', 'error'); return; }
    try {
        await navigator.clipboard.writeText(box.value);
        mostrarStatus('✅ Descripció copiada al porta-retalls.', 'ok');
    } catch (e) {
        box.focus(); box.select();
        mostrarStatus('Selecciona el text del quadre i copia\'l manualment.', 'info');
    }
};

// ------------------------------------------------------------------ còpia de seguretat manual
function dadesComText() {
    return JSON.stringify(Object.assign({}, estat.cfg, { tracks: netejarTracks() }));
}

G.copiarDades = async function () {
    const text = dadesComText();
    try {
        await navigator.clipboard.writeText(text);
        mostrarStatus('✅ Dades copiades al porta-retalls. Les pots enganxar amb «Carregar dades copiades».', 'ok');
    } catch (e) {
        G.obrirEnganxar();
        const ta = $('dades-paste');
        ta.value = text;
        ta.focus(); ta.select();
        mostrarStatus('Selecciona el text del requadre i copia\'l manualment (el navegador no deixa copiar sol).', 'info');
    }
};

G.obrirEnganxar = function () { $('enganxar-box').style.display = 'block'; };

G.importarDades = function () {
    const raw = $('dades-paste').value.trim();
    if (!raw) { mostrarStatus('❌ No hi ha res per carregar', 'error'); return; }
    try {
        let obj = JSON.parse(raw);
        if (typeof obj === 'string') obj = JSON.parse(obj);
        if (Array.isArray(obj)) obj = { tracks: obj };
        if (!obj || !Array.isArray(obj.tracks) || !obj.tracks.length) throw new Error('no hi ha cap tema');
        aplicarDades(obj);
        $('enganxar-box').style.display = 'none';
        mostrarStatus(`✅ ${obj.tracks.length} temes carregats. Revisa els temps abans de generar.`, 'ok');
    } catch (err) {
        mostrarStatus('❌ Aquestes dades no es poden llegir: ' + esc(err.message), 'error');
    }
};

// ------------------------------------------------------------------ recomanacions de la setmana
// El workflow busca els llançaments dels últims dies, els puntua i en deixa una llista al repositori.
// Aquí es carrega, es veu i es posa als temes amb un toc.
function recomActiu() {
    const R = F && F.recomanacions;
    return !!R && (!R.actiu || !!R.actiu(estat.cfg));
}

function urlSegura(u, dominis) {
    return typeof u === 'string' && dominis.some(d => u.startsWith('https://' + d + '/'));
}

function recomJaAfegit(r) {
    return estat.tracks.some(t => normNom(t.nom) === normNom(r.nom) && normNom(t.artista) === normNom(r.artista));
}

function pintarRecom() {
    const box = $('recom-box');
    if (!box || !F.recomanacions) return;
    const R = F.recomanacions;
    if (!recomActiu()) {
        box.innerHTML = `<div class="recom"><p class="nota">${esc(R.avisInactiu || 'Les recomanacions no estan disponibles per a aquesta opció.')}</p></div>`;
        return;
    }
    let h = `<div class="recom"><div class="prop-cap" style="margin-top:0">✨ Recomanacions de la setmana</div>
        <p class="nota">Mira els llançaments dels últims 7 dies a HDRR, els puntua (Top 100, el teu chart i popularitat) i et proposa els millors, un per artista. Triga un parell de minuts.</p>
        <label>Què ha d'incloure</label>
        <select id="recom-incloure" onchange="G.canviRecomIncloure(this.value)">
            <option value="hardstyle" ${recomIncloure === 'hardstyle' ? 'selected' : ''}>Hardstyle, euphoric i rawstyle</option>
            <option value="tot" ${recomIncloure === 'tot' ? 'selected' : ''}>Tot el que llista HDRR</option>
        </select>
        <button class="btn btn-accent" onclick="G.recomanar()">✨ Recomana'm els millors de la setmana</button>
        <button class="btn btn-secondary" onclick="G.carregarRecomanacions()">🔄 Carregar recomanacions</button>`;
    if (recom.temes.length) {
        const n = Math.min(5, recom.temes.length);
        h += `<div class="prop-cap">Del ${esc(recom.desde)} al ${esc(recom.fins)} · ${recom.temes.length} temes</div>
            <button class="btn btn-secondary" onclick="G.omplirAmbRecom()">⬇️ Omplir els ${n} primers amb les recomanacions</button>`;
        recom.temes.forEach((r, k) => {
            const jaHi = recomJaAfegit(r);
            const img = urlSegura(r.portada, ['www.hdrr.info', 'hdrr.info']) ? `<img class="quadrada" src="${esc(r.portada)}" alt="" referrerpolicy="no-referrer" onerror="this.style.visibility='hidden'" />` : '';
            const punts = !r.senyal ? 'sense dades per valorar-lo' : (r.punts !== null && r.punts !== undefined ? r.punts + ' punts' : '');
            const meta = [r.genere, r.data, punts].filter(Boolean).map(esc).join(' · ');
            const motius = r.senyal ? (r.motius || []).slice(0, 2).map(esc).join(' · ') : '';
            h += `<div class="opc ${jaHi ? 'triada' : ''}">${img}<div class="opc-info">
                <div class="opc-tipus">#${k + 1} ${esc(r.nom)}</div>
                <div class="opc-titol">${esc(r.artista)}</div>
                <div class="opc-nota">${meta}${motius ? '<br>' + motius : ''}</div>
                <div class="fila-botons">
                    <button class="btn-mini" onclick="G.afegirRecom(${k})">${jaHi ? '✔ Afegit' : '➕ Afegir'}</button>
                    ${r.spotify_url ? `<button class="btn-mini btn-mini-gris" onclick="G.veureRecom(${k}, 'spotify_url')">🎧 Spotify</button>` : ''}
                </div></div></div>`;
        });
        if ((recom.avisos || []).length) h += `<p class="nota">⚠️ ${esc(recom.avisos[0])}</p>`;
    }
    h += `</div>`;
    box.innerHTML = h;
}

G.canviRecomIncloure = function (v) { recomIncloure = v === 'tot' ? 'tot' : 'hardstyle'; };

G.recomanar = async function () {
    const R = F.recomanacions;
    mostrarStatus('⏳ Iniciant la recerca de recomanacions...', 'info');
    const opcions = { incloure: recomIncloure };
    const entrades = R.entrades ? R.entrades(Object.assign({}, estat.cfg), opcions)
        : { dies: '7', n: '10', incloure: recomIncloure };
    const res = await dispararWorkflow(R.workflow, entrades);
    if (res.status === 204) {
        try { localStorage.setItem(clau('recom_cerca'), JSON.stringify({ ts: Date.now() })); } catch (e) {}
        mostrarStatus('✅ Recerca iniciada.<br>⏳ Triga un parell de minuts. Quan acabi (mira «Consultar estat»), toca «Carregar recomanacions».', 'ok');
    } else {
        mostrarStatus(`❌ Error ${res.status}: ${esc(res.detall)}`, 'error');
    }
};

G.carregarRecomanacions = async function () {
    const R = F.recomanacions;
    mostrarStatus('⏳ Carregant recomanacions...', 'info');
    try {
        const r = await fetch(`https://api.github.com/repos/${REPO}/contents/${R.json}?t=${Date.now()}`,
            { headers: { 'Authorization': `token ${TOKEN}`, 'Accept': 'application/vnd.github.v3.raw' } });
        if (r.status !== 200) { mostrarStatus('❌ Encara no hi ha recomanacions. Espera que acabi la recerca.', 'error'); return; }
        const data = await r.json();
        let cerca = null;
        try { cerca = JSON.parse(localStorage.getItem(clau('recom_cerca'))); } catch (e) {}
        const generat = Date.parse(data.generat || '');
        if (cerca && isFinite(generat) && generat < cerca.ts - 120000) {
            mostrarStatus('⏳ Aquestes recomanacions són d\'una recerca anterior: la nova encara no ha acabat. Mira «Consultar estat» i torna-ho a provar.', 'info');
            return;
        }
        const temes = (Array.isArray(data.temes) ? data.temes : []).filter(x => x && typeof x.nom === 'string' && x.nom.trim()).map(x => ({
            nom: x.nom, artista: String(x.artista || ''), genere: String(x.genere || ''), data: String(x.data || ''),
            punts: (typeof x.punts === 'number') ? x.punts : null,
            senyal: x.senyal !== false,
            motius: Array.isArray(x.motius) ? x.motius.map(String) : [],
            spotify_url: urlSegura(x.spotify_url, ['open.spotify.com']) ? x.spotify_url : '',
            portada: urlSegura(x.portada, ['www.hdrr.info', 'hdrr.info']) ? x.portada : ''
        }));
        recom = { temes, desde: String(data.desde || ''), fins: String(data.fins || ''), avisos: Array.isArray(data.avisos) ? data.avisos.map(String) : [] };
        desarRecom();
        pintarRecom();
        mostrarStatus(temes.length
            ? `✅ ${temes.length} recomanacions carregades. Afegeix-les una a una o omple els 5 primers.`
            : '⚠️ La recerca no ha trobat cap llançament dins d\'aquests dies.', temes.length ? 'ok' : 'info');
    } catch (e) {
        mostrarStatus('❌ Error carregant: ' + esc(e.message), 'error');
    }
};

function posarTema(t, r) {
    t.nom = r.nom; t.artista = r.artista;
    t.timestamp_manual = null; t.ts_invalid = false; t.ts_text = ''; t.yt_url = null;
    t.buscar_imatge = false;
    delete t.visual_url; delete t.visual_inici; delete t.visual_tipus; delete t.visual_titol;
}

G.afegirRecom = function (k) {
    const r = recom.temes[k];
    if (!r) return;
    if (recomJaAfegit(r)) { mostrarStatus('Aquest tema ja és a la llista.', 'info'); return; }
    let t = estat.tracks.find(x => !(x.nom && x.nom.trim()));
    if (!t) {
        if (!F.temes.afegir) { mostrarStatus('❌ No hi ha cap lloc lliure. Buida un tema o fes servir «Omplir els primers».', 'error'); return; }
        t = trackBuit(estat.tracks.length + 1);
        estat.tracks.push(t);
    }
    posarTema(t, r);
    renderTracks();
    pintarRecom();
    mostrarStatus(`✅ «${esc(r.nom)}» afegit al #${t.pos}.`, 'ok');
};

G.omplirAmbRecom = function () {
    const n = Math.min(F.temes.inicials || 5, recom.temes.length);
    if (!n) return;
    const hiHaDades = estat.tracks.slice(0, n).some(t => t.nom && t.nom.trim());
    if (hiHaDades && !confirm(`Això canvia els ${n} primers temes per les recomanacions. Continuar?`)) return;
    for (let i = 0; i < n; i++) {
        if (!estat.tracks[i]) estat.tracks.push(trackBuit(i + 1));
        posarTema(estat.tracks[i], recom.temes[i]);
    }
    renderTracks();
    pintarRecom();
    const senseDades = recom.temes.slice(0, n).filter(r => !r.senyal).length;
    mostrarStatus(`✅ ${n} temes omplerts. Revisa l'ordre, que el #1 és el millor, i els temps.` +
        (senseDades ? `<br>⚠️ ${senseDades} no tenen dades per valorar-los: van ordenats per data, així que decideix tu.` : ''), senseDades ? 'info' : 'ok');
};

G.veureRecom = function (k, camp) {
    const r = recom.temes[k];
    if (r && r[camp]) obrirEnllac(r[camp]);
};

function desarRecom() {
    try { localStorage.setItem(clau('recom'), JSON.stringify({ ts: Date.now(), recom })); } catch (e) {}
}

function llegirRecomDesades() {
    recom = { temes: [], desde: '', fins: '', avisos: [] };
    try {
        const d = JSON.parse(localStorage.getItem(clau('recom')));
        if (d && d.recom && Array.isArray(d.recom.temes) && (Date.now() - d.ts) < TRES_DIES) recom = d.recom;
    } catch (e) {}
}

// ------------------------------------------------------------------ canvi de format i arrencada
function pintarSelector() {
    const grups = {};
    ordre.forEach(id => { const f = formats[id]; (grups[f.familia || 'Formats'] = grups[f.familia || 'Formats'] || []).push(f); });
    $('format-sel').innerHTML = Object.keys(grups).map(g =>
        `<optgroup label="${esc(g)}">${grups[g].map(f => `<option value="${esc(f.id)}" ${F && F.id === f.id ? 'selected' : ''}>${esc(f.nom)}</option>`).join('')}</optgroup>`
    ).join('');
}

G.triarFormat = function (id) {
    if (!formats[id]) return;
    desarAra();
    F = formats[id];
    try { localStorage.setItem('global_format', id); } catch (e) {}
    ultimAutodesat = '';
    estat = { cfg: cfgPerDefecte(), tracks: [] };
    for (let i = 0; i < F.temes.inicials; i++) estat.tracks.push(trackBuit(i + 1));
    llegirPropostesDesades();
    llegirRecomDesades();
    pintarSelector();
    render();
    G.tancarStatus();
    mostrarAutodesat();
};

G.iniciar = function () {
    if (!TOKEN) {
        TOKEN = prompt('Introdueix el teu GitHub Token:') || '';
        if (TOKEN) localStorage.setItem('github_token', TOKEN);
    }
    if (!ordre.length) {
        $('app').innerHTML = '<div class="card"><p class="nota">No s\'ha carregat cap format. Comprova que global_setmanals.js és al repositori.</p></div>';
        return;
    }
    let id = null;
    try { id = localStorage.getItem('global_format'); } catch (e) {}
    G.triarFormat(formats[id] ? id : ordre[0]);
};

window.addEventListener('error', e => {
    if (e && e.filename && /global_/.test(e.filename)) {
        try { mostrarStatus('❌ Error de codi a ' + esc(e.filename.split('/').pop()) + ': ' + esc(e.message), 'error'); } catch (x) {}
    }
});

})();
