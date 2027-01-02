/* global_pujades.js — ODOV Global · fitxers manuals compartits (vídeo propi, fons alternatiu, portada pròpia).
 * Es carrega just després de global_base.js. Els formats que ho necessiten el fan servir amb:
 *   temes.campsExtra = Object.assign({}, G.pujades.camps, {...})
 *   temes.htmlExtra  = (t, i) => G.pujades.html(t, i, { video: true, fons: true, portada: true })
 *   temes.sortidaTrack = (t, o) => G.pujades.sortida(t, o)
 */
(function () {
    const esc = G.esc;
    const P = G.pujades = {};

    P.camps = { video_manual: null, fons_alt: null, fons_alt_yt: null, fons_alt_ts: null, cover_manual: null, cover_none: false };

    // ---------------------------------------------------------------- fitxers manuals (vídeo propi, fons alternatiu, portada pròpia)
    let releaseManualId = null;

    async function obtenirReleaseManual() {
        if (releaseManualId) return releaseManualId;
        const cap = { 'Authorization': `token ${G.token()}` };
        let r = await fetch(`https://api.github.com/repos/${G.repo}/releases/tags/manual-media`, { headers: cap });
        const estatCerca = r.status;
        if (r.status === 200) { releaseManualId = (await r.json()).id; return releaseManualId; }
        r = await fetch(`https://api.github.com/repos/${G.repo}/releases`, {
            method: 'POST', headers: Object.assign({ 'Content-Type': 'application/json' }, cap),
            body: JSON.stringify({ tag_name: 'manual-media', name: 'Vídeos i portades pujats manualment',
                body: 'No esborris aquest release: aquí es guarden els vídeos/portades manuals del Chart.', prerelease: true })
        });
        if (r.status === 201) { releaseManualId = (await r.json()).id; return releaseManualId; }
        throw new Error(`No s'ha pogut crear/trobar el lloc on es guarden els fitxers manuals (GitHub ha respost ${estatCerca} i ${r.status}). Si és 401 o 403, el token de la pàgina ha caducat o no té permís per pujar fitxers: canvia'l amb el botó del token.`);
    }
    function estatLocal(id, html, color) {
        const el = document.getElementById(id);
        if (el) { el.style.color = color; el.innerHTML = html; }
    }
    const MAX_PUJADA_REPO = 50 * 1024 * 1024;      // la via de reserva (API del repositori) arriba fins a ~50 MB

    function pujarViaRelease(file, nomFitxer, alProgres) {
        return obtenirReleaseManual().catch(e => {
            if (e instanceof TypeError) e.xarxa = true;     // "Load failed" / "Failed to fetch"
            throw e;
        }).then(releaseId => new Promise((resolve, reject) => {
            const xhr = new XMLHttpRequest();
            xhr.open('POST', `https://uploads.github.com/repos/${G.repo}/releases/${releaseId}/assets?name=${encodeURIComponent(nomFitxer)}`);
            xhr.setRequestHeader('Authorization', `token ${G.token()}`);
            xhr.setRequestHeader('Content-Type', file.type || 'application/octet-stream');
            xhr.timeout = 30 * 60 * 1000;
            xhr.upload.onprogress = e => { if (alProgres && e.lengthComputable) alProgres(Math.round(100 * e.loaded / e.total), 1); };
            xhr.onload = () => {
                if (xhr.status === 201) {
                    try { resolve(JSON.parse(xhr.responseText).browser_download_url); }
                    catch (e) { reject(new Error('Resposta no vàlida de GitHub')); }
                } else {
                    let msg = '';
                    try { msg = JSON.parse(xhr.responseText).message || ''; } catch (e) {}
                    reject(new Error(`${xhr.status} ${msg}`.trim()));
                }
            };
            xhr.onerror = () => { const e = new Error('la connexió amb GitHub s\'ha tallat'); e.xarxa = true; reject(e); };
            xhr.ontimeout = () => { const e = new Error('temps esgotat (30 minuts)'); e.xarxa = true; reject(e); };
            xhr.send(file);
        }));
    }
    function llegirBase64(file) {
        return new Promise((res, rej) => {
            const reader = new FileReader();
            reader.onload = () => res(String(reader.result).split(',')[1]);
            reader.onerror = () => rej(new Error('no s\'ha pogut llegir el fitxer'));
            reader.readAsDataURL(file);
        });
    }
    // Via de reserva: es desa dins del repositori (carpeta manual_media) amb l'API de continguts. Retorna la ruta dins del repositori.
    async function pujarViaRepo(file, nomFitxer, alProgres) {
        const base64 = await llegirBase64(file);
        const cos = '{"message":"Fitxer manual del Chart","content":"' + base64 + '"}';
        const ruta = `manual_media/${nomFitxer}`;
        await new Promise((resolve, reject) => {
            const xhr = new XMLHttpRequest();
            xhr.open('PUT', `https://api.github.com/repos/${G.repo}/contents/${ruta}`);
            xhr.setRequestHeader('Authorization', `token ${G.token()}`);
            xhr.setRequestHeader('Content-Type', 'application/json');
            xhr.timeout = 30 * 60 * 1000;
            xhr.upload.onprogress = e => { if (alProgres && e.lengthComputable) alProgres(Math.round(100 * e.loaded / e.total), 2); };
            xhr.onload = () => {
                if (xhr.status === 201 || xhr.status === 200) resolve();
                else {
                    let msg = '';
                    try { msg = JSON.parse(xhr.responseText).message || ''; } catch (e) {}
                    reject(new Error(`${xhr.status} ${msg}`.trim()));
                }
            };
            xhr.onerror = () => reject(new Error('la connexió amb GitHub s\'ha tallat (també per la via de reserva)'));
            xhr.ontimeout = () => reject(new Error('temps esgotat (30 minuts)'));
            xhr.send(cos);
        });
        return ruta;
    }
    async function pujarAssetManual(file, nomFitxer, alProgres) {
        try {
            return await pujarViaRelease(file, nomFitxer, alProgres);
        } catch (e) {
            if (e && e.xarxa && file.size <= MAX_PUJADA_REPO) {
                if (alProgres) alProgres(0, 2);       // avisa que es reintenta per la via de reserva
                return await pujarViaRepo(file, nomFitxer, alProgres);
            }
            if (e && e.xarxa) e.message += ` (el fitxer pesa ${(file.size / 1024 / 1024).toFixed(0)} MB i la via de reserva arriba fins a 50 MB)`;
            throw e;
        }
    }
    const ext = (file, per) => (file.name.split('.').pop() || per).toLowerCase().replace(/[^a-z0-9]/g, '') || per;

    async function pujarVideoGeneric(i, inputEl, camp, prefix, idEstat, textPujant, textOk, textStatus) {
        const file = inputEl.files[0];
        if (!file) return;
        if (file.size > 500 * 1024 * 1024) { G.mostrarStatus('❌ Vídeo massa gran (màxim ~500MB)', 'error'); inputEl.value = ''; return; }
        const t = G.estat().tracks[i];
        const mb = (file.size / 1024 / 1024).toFixed(1);
        G.mostrarStatus(`⏳ Pujant ${textPujant} (${mb} MB)... pot trigar una estona, no tanquis la pestanya.`, 'info');
        estatLocal(idEstat + i, `⏳ Pujant ${textPujant} (${mb} MB)… 0%`, '#00BFFF');
        try {
            const nomFitxer = `${prefix}pos${t.pos}_${Date.now()}.${ext(file, 'mp4')}`;
            const url = await pujarAssetManual(file, nomFitxer, (p, via) => estatLocal(idEstat + i, `⏳ Pujant ${textPujant} (${mb} MB)… ${p}%${via === 2 ? ' (reintentant per una altra via)' : ''}`, '#00BFFF'));
            t[camp] = url;
            estatLocal(idEstat + i, `✅ ${textStatus}: ${esc(nomFitxer)}`, '#00ff88');
            G.mostrarStatus(textOk, 'ok');
        } catch (e) {
            G.mostrarStatus('❌ Error pujant: ' + esc(e.message), 'error');
            estatLocal(idEstat + i, '❌ No s\'ha pujat: ' + esc(e.message), '#ff4444');
            try { inputEl.value = ''; } catch (x) {}      // així es pot tornar a triar el mateix fitxer
        }
    }
    P.pujarVideo = (i, el) => pujarVideoGeneric(i, el, 'video_manual', '', 'video-status-', 'vídeo', '✅ Vídeo pujat correctament! Ja té prioritat sobre YouTube per aquesta pista.', 'Vídeo manual (té prioritat sobre YouTube)');
    P.pujarFons = (i, el) => pujarVideoGeneric(i, el, 'fons_alt', 'fons_', 'fons-status-', 'el fons alternatiu', '✅ Fons alternatiu pujat! En aquest clip es veurà aquest vídeo amb el so del tema.', 'Fons alternatiu (la imatge serà aquest vídeo; el so, el del tema)');

    P.fonsYt = function (i, v) { G.estat().tracks[i].fons_alt_yt = v.trim() || null; };
    P.fonsTs = function (i, v) {
        const p = G.parseTimestamp(v);
        G.estat().tracks[i].fons_alt_ts = (p === undefined) ? null : p;
    };
    P.treureFons = function (i) {
        const t = G.estat().tracks[i];
        t.fons_alt = null; t.fons_alt_yt = null; t.fons_alt_ts = null;
        G.refrescar();
        G.mostrarStatus('✅ Aquest clip tornarà a fer servir el vídeo del tema (o la imatge que hagis triat a «Buscar imatges»)', 'ok');
    };
    P.pujarPortada = async function (i, inputEl) {
        const file = inputEl.files[0];
        if (!file) return;
        if (file.size > 15 * 1024 * 1024) { G.mostrarStatus('❌ Imatge massa gran (màxim ~15MB)', 'error'); inputEl.value = ''; return; }
        const t = G.estat().tracks[i];
        G.mostrarStatus('⏳ Pujant portada...', 'info');
        try {
            const base64 = await llegirBase64(file);
            const nomFitxer = `pos${t.pos}_${Date.now()}.${ext(file, 'jpg')}`;
            const path = `manual_covers/${nomFitxer}`;
            const r = await fetch(`https://api.github.com/repos/${G.repo}/contents/${path}`, {
                method: 'PUT', headers: { 'Authorization': `token ${G.token()}`, 'Content-Type': 'application/json' },
                body: JSON.stringify({ message: `Portada manual pista #${t.pos}`, content: base64, branch: 'main' })
            });
            if (r.status === 201 || r.status === 200) {
                t.cover_manual = path; t.cover_none = false;
                estatLocal('cover-status-' + i, `✅ Portada manual: ${esc(nomFitxer)}`, '#00ff88');
                G.mostrarStatus('✅ Portada pujada correctament!', 'ok');
            } else {
                const err = await r.json().catch(() => ({}));
                G.mostrarStatus(`❌ Error pujant portada (${r.status}): ${esc(err.message || '')}`, 'error');
            }
        } catch (e) { G.mostrarStatus('❌ Error: ' + esc(e.message), 'error'); }
    };
    P.treurePortada = function (i) {
        const t = G.estat().tracks[i];
        t.cover_manual = null; t.cover_none = true;
        estatLocal('cover-status-' + i, '🚫 Sense portada (marcat manualment)', '#00ff88');
        G.mostrarStatus('✅ Aquesta pista sortirà sense portada superposada', 'ok');
    };


    // opc: { video, fons, portada }: quins blocs es mostren
    P.html = function (t, i, opc) {
        opc = opc || { video: true, fons: true, portada: true };
        const fitxer = v => esc(String(v || '').split('/').pop());
        let h = '<div class="track-extra">';
        if (opc.video) h += `
            <label>🎥 O puja un vídeo propi (no cal que sigui a YouTube)</label>
            <input type="file" accept="video/*" onchange="G.pujades.pujarVideo(${i}, this)" />
            <div class="extra-estat" id="video-status-${i}" style="color:${t.video_manual ? '#00ff88' : '#666'}">${t.video_manual ? '✅ Vídeo manual: ' + fitxer(t.video_manual) + ' (té prioritat sobre YouTube)' : ''}</div>`;
        if (opc.fons) h += `
            <label>🎞️ Vídeo de fons alternatiu (opcional, només per a aquest clip): canvia la imatge; el so continua sent el del tema</label>
            <input type="file" accept="video/*" onchange="G.pujades.pujarFons(${i}, this)" />
            <div class="extra-estat" id="fons-status-${i}" style="color:${t.fons_alt ? '#00ff88' : '#666'}">${t.fons_alt ? '✅ Fons alternatiu: ' + fitxer(t.fons_alt) + ' (la imatge serà aquest vídeo; el so, el del tema)' : ''}</div>
            <label>🔗 O bé, enllaç de YouTube per al fons alternatiu (si també hi puges un fitxer, el fitxer té prioritat)</label>
            <input type="text" placeholder="URL YouTube del fons alternatiu" value="${esc(t.fons_alt_yt || '')}" onchange="G.pujades.fonsYt(${i}, this.value)" />
            <input type="text" placeholder="Moment del fons (mm:ss, opcional; per defecte, des del principi)" value="${esc(G.segonsAStr(t.fons_alt_ts))}" onchange="G.pujades.fonsTs(${i}, this.value)" />
            <button type="button" class="btn-petit" onclick="G.pujades.treureFons(${i})">🗑️ Treure el fons alternatiu</button><br>`;
        if (opc.portada) h += `
            <label>🖼️ Portada pròpia (opcional, per exemple si canvies el tema)</label>
            <input type="file" accept="image/*" onchange="G.pujades.pujarPortada(${i}, this)" />
            <div class="extra-estat" id="cover-status-${i}" style="color:${(t.cover_manual || t.cover_none) ? '#00ff88' : '#666'}">${t.cover_manual ? '✅ Portada manual: ' + fitxer(t.cover_manual) : (t.cover_none ? '🚫 Sense portada (marcat manualment)' : '')}</div>
            <button type="button" class="btn-petit" onclick="G.pujades.treurePortada(${i})">🗑️ Treure portada d'aquesta pista</button>`;
        return h + '</div>';
    };

    // el que esperen els generadors de cada tema
    P.sortida = function (t, o) {
        if (t.video_manual) o.video_manual = t.video_manual;
        if (t.fons_alt) o.fons_alt = t.fons_alt;
        if (t.fons_alt_yt) {
            o.fons_alt_yt = t.fons_alt_yt;
            if (t.fons_alt_ts !== null && t.fons_alt_ts !== undefined) o.fons_alt_ts = t.fons_alt_ts;
        }
        if (t.cover_manual) o.cover_manual = t.cover_manual;
        if (t.cover_none) o.cover_none = true;
    };
})();
