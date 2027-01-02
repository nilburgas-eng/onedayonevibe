/* global_comparatives.js — ODOV Global · família «Comparatives»
 * Onada 3: Evolució (pilot). Després s'hi afegiran Then vs Now i els especials.
 */
(function () {
    // «2015 - Lose Control https://youtu.be/xxxxxxxxxxx» -> any, nom i link opcional. L'ordre de l'any i el nom és indiferent.
    function parseLlistaAny(text) {
        const temes = [], avisos = [];
        String(text || '').split(/\r?\n/).forEach(brut => {
            let linia = brut.trim();
            if (!linia) return;
            let yt = null;
            const mu = linia.match(/https?:\/\/\S+/);
            if (mu) { yt = mu[0]; linia = linia.replace(mu[0], '').trim(); }
            const my = linia.match(/(?:^|[^0-9])((?:19|20)\d{2})(?![0-9])/);
            let any = '', nom = linia;
            if (my) { any = parseInt(my[1], 10); nom = linia.replace(my[1], ' '); }
            nom = nom.replace(/\(\s*\)|\[\s*\]/g, ' ')
                .replace(/^[\s\-–—:·|,.)\]]+|[\s\-–—:·|,.(\[]+$/g, '').replace(/\s{2,}/g, ' ').trim();
            if (!nom) { avisos.push(linia); return; }
            if (any === '') avisos.push('Sense any (posa\'l a la llista): ' + nom);
            temes.push({ nom, any, yt_url: yt });
        });
        return { temes, avisos };
    }

    G.registrar({
        id: 'evolucio',
        familia: 'Comparatives',
        nom: 'Evolució',
        subtitol: 'Evolution Generator · si canvies un any, la llista es reordena sola',
        workflow: 'evolucio.yml',
        config: [
            { id: 'artista', tipus: 'text', etiqueta: 'Artista', placeholder: 'Martin Garrix', requerit: true },
            { id: 'estil', tipus: 'select', etiqueta: 'Estil de detecció', opcions: [
                ['energetic', '⚡ Energètic (EDM, House, Techno)'],
                ['melodic', '🎵 Melòdic (Hardstyle, Trance)'],
                ['vocal', '🎤 Vocal (Pop, cançons amb veu)']
            ] },
            { id: 'fons_url', tipus: 'text', etiqueta: '🎞️ Vídeo genèric de fons (opcional — només visual)', placeholder: 'https://youtu.be/... (aftermovie, festival...)' },
            { id: 'genere', tipus: 'select', etiqueta: 'Gènere (només per a la cerca d\'imatges i la descripció)', opcions: [
                ['hard', '🔥 Hard (hardstyle, hardcore, hard techno...)'],
                ['electronic', '🎧 Electronic Dance']
            ] }
        ],
        cerca: {
            workflow: 'evolucio_buscar.yml',
            json: 'evolucio_data.json',
            artistaCfg: 'artista',
            entrades: cfg => ({ artista: String(cfg.artista || '').trim() }),
            nota: 'Busca les cançons més conegudes de l\'artista (Last.fm + MusicBrainz). També pots enganxar la teva llista més avall.'
        },
        temes: {
            titol: 'Les cançons (una per any)',
            min: 2,
            inicials: 0,
            afegir: true,
            camps: { artista: false, any: true, nomManual: true },
            artistaCfg: 'artista',
            ordenarPerAny: true,
            pegaEtiqueta: 'Any - Nom, i opcionalment un link de YouTube al final',
            pegaExemple: '2012 - Warriors Of Time\n2015 - Lose Control\n2018 - Sky https://youtu.be/xxxxxxxxxxx\n2021 - Another Track\n2025 - Latest Track',
            parseLlista: parseLlistaAny,
            checks: [{ id: 'visual_general', text: 'Usar imatge del vídeo genèric de fons (en lloc del videoclip)' }]
        },
        entrades: (cfg, tracks) => ({
            artista: String(cfg.artista || '').trim(),
            estil: cfg.estil || 'energetic',
            fons_url: String(cfg.fons_url || '').trim(),
            tracks: JSON.stringify(tracks)
        }),
        imatges: { workflow: 'evolucio_visuals.yml', json: 'evolucio_visuals.json' },
        descripcio: {
            workflow: 'descripcio.yml',
            json: 'descripcio_evolucio.json',
            descripcio_video: 'A vertical video that shows the evolution of an artist through the years, one track per year, from the oldest to the newest.',
            focus: 'Mention the artist and the span of years the video covers (first and last year). Do not rank the tracks or pick a favourite one.',
            nomTema: t => (t.any !== '' && t.any !== undefined ? t.any + ' - ' : '') + (t.nom_manual || t.nom).trim(),
            dades: (temes, cfg) => {
                const anys = temes.map(t => t.any).filter(a => a !== '' && a !== undefined && a !== null);
                return { artista: String(cfg.artista || '').trim(), any1: anys.length ? Math.min.apply(null, anys) : '', any2: anys.length ? Math.max.apply(null, anys) : '' };
            },
            frases: [
                'The evolution of {artista}: {any1} → {any2}. Which era is your favourite? 👇',
                '{total} tracks from {any1} to {any2}: how did {artista} change? Which era wins? 👇',
                '{artista} through the years, from {any1} to {any2}. Which track hits hardest? 👇'
            ],
            hashtags: { hard: ['#harddance'], electronic: ['#edm'], defecte: ['#harddance'] },
            extres: ['#evolution', '#hardstyle', '#music', '#rave']
        },
        sortida: {
            tag: cfg => 'evolucio_' + String(cfg.artista || '').trim().toLowerCase().replace(/ /g, '_'),
            video: 'evolucio_final.mp4',
            portada: 'evolucio_portada.png',
            portades: 'evolucio_portada'
        }
    });
})();
