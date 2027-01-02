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
