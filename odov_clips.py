# odov_clips.py - v2.9 - EXPLORADOR DE CLIPS D'ODOV STUDIO
# Baixa els videos candidats en petit i en fa lamines de fotogrames amb el minut a sobre, per triar el clip de cada pla.
# Amb un tram, o si el video dura menys de 8 minuts, en lloc d'un fotograma cada tants segons, posa un fotograma per ESCENA amb l'inici i quant dura.
# Tambe escolta els temes candidats i diu on cauen els drops i quines parts sonen fluixes. No fa servir Gemini: no costa res.
#
#  VIDEOS   un per linia o separats per ;    nom | enllac | tram(opcional, 10:00-12:30)
#  CERQUES  separades per ;                  es queda els 2 primers resultats de YouTube de cada una
#  MUSICA   separats per ;                   enllac o nom del tema
#  Si es deixa tot buit, fa servir la llista del projecte de sota.
import urllib.parse
import os, re, sys, glob, json, math, wave, shutil, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont

PROJECTES = {'headhunterz': {
    'videos': [
        ('q2003_tanca_', 'https://www.youtube.com/watch?v=-LMT0B2hJNQ', '3:00-9:00'),
        ('dragonborn_', 'https://www.youtube.com/watch?v=VaiHTvifGt0', ''),
        ('p1_2026_', 'https://www.youtube.com/watch?v=0IIjOpc7S2Y', '')],
    'cerques': ['The Prophet Scantraxx interview 2006', 'Headhunterz The Prophet Qlimax 2006',
                'Headhunterz studio 2007 producing', 'Headhunterz Rock Civilization live 2007',
                'Headhunterz Wildstylez Noisecontrollers Tonight live', 'Headhunterz Dragonborn live 2012',
                'Headhunterz Hardwell Nothing Can Hold Us Down live', 'Headhunterz Steve Aoki The Power Of Now',
                'KSHMR Headhunterz Dharma', 'Art of Creation Headhunterz Wildstylez label launch 2018',
                'Q-dance Hardstyle Top 100 number 1 Headhunterz award', 'Headhunterz Up Close & Personal 013 Tilburg 2023',
                'VWAB Project One 2026 aftermovie'],
    'musica': ['https://www.youtube.com/watch?v=rZk5Uz96hwg', 'https://www.youtube.com/watch?v=F_JbkV4_URc',
               'https://www.youtube.com/watch?v=kjUTXkeTANc', 'https://www.youtube.com/watch?v=VaiHTvifGt0',
               'https://www.youtube.com/watch?v=EPf8u7ZpxRI', 'https://www.youtube.com/watch?v=dv2NtTtwVVY']},
    'straikerz': {
    'videos': [(n, 'https://www.youtube.com/watch?v=' + i, t) for n, i, t in (
        ('dancefloor', '15nnANILqrQ', ''), ('jackpot', 'W3kN6xCmXGM', ''), ('funky', '_rvV6TGTO08', ''), ('kickroll', 'CQJeWcSa-s4', ''),
        ('rise', 'ijlmmrsPzbg', ''), ('heist', 'kVWC7tdKGXY', ''), ('powerhour', 'QvAuzBkthLM', ''), ('incoming', 'n8A7nf93ANU', ''),
        ('intents26', 'tP2OHhRQb-4', '0:00-12:00'), ('rebirth25', 'W73cUGCmYtI', '0:00-10:00'), ('rebirth24', 'ugee6eMAAe0', '0:00-10:00'),
        ('gearbox20', 'VvoRPzNWLQg', '0:00-6:00'), ('dominator18', 'I9DTjeb_zY8', ''), ('tribute26', 'i_tQ7prJd68', ''),
        ('freaq14', '_6YkdrDGqVc', ''), ('pontaeri', 'IjA7-yH4D3o', ''), ('timmy_a', 'cXAwT0rNRGY', ''), ('timmy_b', 'OUJVeCA87GQ', ''))],
    'cerques': [],
    'musica': ['https://www.youtube.com/watch?v=' + i for i in ('15nnANILqrQ', 'JJXLwyjx5Xs', 'W3kN6xCmXGM', '_rvV6TGTO08', 'CQJeWcSa-s4', 'Fy6SrMj2XbE', 'ijlmmrsPzbg')]},
    'sefa': {
    'videos': [(n, 'https://www.youtube.com/watch?v=' + i, t) for n, i, t in (
        ('spotlight24', '4C9HDeHAruQ', ''), ('spotlight24b', 'sFzzN54XXos', ''), ('onetribe_dissabte', 'fqzxJVl5Y7o', ''),
        ('onetribe_drons', 'd6MtuSetuBI', ''), ('ritual19', 'hDEcZj0srGs', '0:00-6:00'), ('vlog19', 'l0hVHTbvyXA', '7:30-9:30'),
        ('vive18', 'xX19dnReZcw', '0:00-8:00'), ('levenlijden', 'l8JUM8jrflc', ''), ('esglesia_live', 'yunSMWPJ0tI', '0:00-8:00'),
        ('esglesia_nadal', 'XLQpRr1sRWo', ''), ('symphony_life', 'h9Y_YyAlrko', ''))],
    'cerques': ['This Is Sefa Defqon.1 2022', 'Defqon.1 Theatre presents Sefa 2023 4K', 'Q-dance Sefa Road to Defqon.1',
                'Sefa Dr. Peacock Everything is a Lie official video', 'Sefa Dr. Peacock Journey Through Time official videoclip',
                'D-Sturb Sefa Nothing Like The Oldschool video clip', 'Dr. Peacock Sefa live 2016', 'Dr. Peacock 2011 frenchcore live',
                'Als Alles Duister Is Sefa Jaarbeurs Utrecht 2026', 'Sefa piano live frenchcore', 'Defqon.1 2026 cancelled heat'],
    'musica': ['https://www.youtube.com/watch?v=J-aRN8kjE2k', 'https://www.youtube.com/watch?v=MnH03XLqeRs', 'Sefa One Tribe Defqon.1 2019 Anthem',
               'Sefa Leven Is Lijden', 'Sefa Klaagzang', 'D-Block & S-te-Fan Sefa Symphony Of Life', 'https://www.youtube.com/watch?v=BklJWftca_M',
               'Sefa Dr. Peacock Journey Through Time']},
    'thunderdome': {
    'videos': [(n, 'https://www.youtube.com/watch?v=' + i, t) for n, i, t in (
        ('td93_thialf', 'n6L_uBxmZy4', ''), ('td93_recull', 'E9pdUBwufIY', '0:00-30:00'), ('decada', 'MEk8E0qNcvw', '0:00-40:00'),
        ('tmf96', 'eg1tLhB2f9Q', ''), ('hakken96', 'ZWk0aDKSHqc', ''), ('at5_1997', 'n-dzVML2wdU', ''), ('hakken90', 'alaFZZkHoWA', ''),
        ('docu_trailer', 'ukM26d7tzHg', ''), ('docu_trailer2', '64bEhadPBAY', ''),
        ('tattoo_a', 'EJ77Ug6gEgc', ''), ('tattoo_b', 'xQBUU3-RJ0w', ''),
        ('final12_at5', 'MPqpuULpJNs', ''), ('final12_show', 'XV13C-qWKR4', ''), ('final12_trailer', 'xxyVawoD8zo', ''),
        ('after17', 'n-TpHGP_YCA', ''), ('after19', 'BGO6tIA_Qg0', ''), ('torna21', '6rHc92w0SX4', ''), ('after22', '9Poq2zhGt4A', ''),
        ('after23', 'dQp0i7lvUAw', ''), ('after24', '24KuEoo66yU', ''), ('after25', 'aFt575ahiJE', ''),
        ('order26', 'IGdKa6zArXs', '0:00-10:00'), ('obertura26', 'Q2owIXqwKcw', '0:00-8:00'))],
    'cerques': ['Thunderdome plane banner Dominator 2016 See you in 2017', 'Dominator 2016 aftermovie', 'Thunderdome 2026 aftermovie',
                'Thunderdome 1992 Heerenveen', 'Duncan Stutterheim Irfan van Ewijk ID&T 1992 interview', 'Jaarbeurs Utrecht drone'],
    'musica': ['DJ Dano Welcome To The Thunderdome', 'Bass-D King Matthew The Thunder Anthem 1996', 'DJ Delirium Dance Or Die Thunderdome 1996',
               'Neophyte Promo TD Is You Thunderdome 2012 anthem', 'Guerrillas Our Legacy Thunderdome 2017 anthem',
               'Dither To The Death Thunderdome 2019 anthem', 'N-Vitral Enter The Dome Thunderdome 2022 anthem',
               'Nosferatu Tha Playah Move As One Thunderdome 2025 anthem', 'https://www.youtube.com/watch?v=q1ApUfPRj8Q',
               'https://www.youtube.com/watch?v=c_UEoeV-cno']},
    'elstak': {
    'videos': [(n, 'https://www.youtube.com/watch?v=' + i, t) for n, i, t in (
        ('luvumore', 'kw7XgtHHWmw', ''), ('luvumore_b', 'laE6qR2F2ds', ''), ('rainbow', 'MolsOCIuYgc', ''), ('rainbow_b', 'Xn92EWsfzFc', ''),
        ('parkzicht1', '4Ixt8WorQKk', ''), ('rijnmond1', 'GhahZv5tEMs', ''), ('uitgelachen', '7x3Bitc6rSc', '0:00-20:00'),
        ('biografia', 'gUvIkiXOV2w', ''), ('partypeople', 'FlJdovSD6Xc', '0:00-15:00'), ('historia', 'dHufAVHaF64', '0:00-20:00'), ('interviu13', 'Am7X3VyjCkc', '0:00-10:00'),
        ('turbo', 'R9Xa_7oV9i4', ''), ('europapa_live', 'IiHFnmI8pxg', ''), ('europapa_afas', 'rUZCJhvysZs', ''),
        ('dekuip26', 'e29Fl_X58m8', ''), ('defqon25', 'hZGlaW0a8k8', '0:00-20:00'), ('defqon25_public', 'dynk6wncbBg', ''),
        ('dyen26', 'wCDNsyK7ptM', '0:00-15:00'), ('alldaylong26', 'wKWTBTBKqw4', '0:00-15:00'))],
    'cerques': ['Feyenoord Inter lichtshow Luv U More De Kuip', 'Feyenoord Ajax 4-2 Luv U More De Kuip 2012', 'Paul Elstak De Kuip Luv U More publiek',
                'Paul Elstak 1995 TMF happy hardcore', 'Joost Klein Europapa official video', 'De Kuip drone Rotterdam', 'Delft markt drone'],
    'musica': ['https://www.youtube.com/watch?v=kw7XgtHHWmw', 'https://www.youtube.com/watch?v=MolsOCIuYgc', 'https://www.youtube.com/watch?v=He1G8_O-rQY',
               'Joost Klein Europapa official audio', 'Paul Elstak The Promised Land', 'Euromasters Alles Naar De Klote', 'Rotterdam Termination Source Poing',
               'Paul Elstak Scooter Joost Klein Luv U More 2025', 'Paul Elstak Psycho 2026', 'Paul Elstak Right Now 2026']},
    'hippy': {
    'videos': [(n, 'https://www.youtube.com/watch?v=' + i, t) for n, i, t in (
        ('totp_feb96', 'A9Xn35HbM2M', ''), ('totp_live', 'Qk9Q7wPibRs', ''), ('totp_hq', 'X6Jk5wp5zBA', ''), ('viva_96', 'Tbv84Q4ec4I', ''))],
    'cerques': ['Technohead I Wanna Be A Hippy official video', 'Technohead 1995 TMF hippy', 'Technohead live 1995', 'GTO Lee Newman Michael Wells interview',
                'Greater Than One Michael Wells Lee Newman', 'Tricky Disco official video 1990', 'GTO Pure 1990 video', 'GTO Elevation 1992 video',
                'Michael Wells Technohead live hippy festival', 'Technohead I Wanna Be A Hippy Thunderdome crowd', 'hakken gabber 1995 party',
                'London 1985 street footage', 'Royal College of Art London', 'Amsterdam 1995 street footage', 'Vondelpark Amsterdam drone'],
    'musica': ['Technohead I Wanna Be A Hippy Flamman Abraxas Radio Mix', 'Technohead I Wanna Be A Hippy Original Mix Mokum Records',
               'Technohead I Wanna Be a Hippy Mokum Classixxx 2024 remaster', 'Tricky Disco Tricky Disco Warp 1990', 'GTO Pure 1990 Go Bang', 'GTO Listen To The Rhythm Flow',
               'Technohead Headsex', 'Technohead The Passion']},
    'hakken': {
    'videos': [(n, 'https://www.youtube.com/watch?v=' + i, t) for n, i, t in (
        ('hakke_show_sonar', 'S0vhKyf7ly8', ''), ('hakke_show_short', 'nKEl9Z8DOiQ', ''), ('tmf_thunderdome96', 'eg1tLhB2f9Q', ''),
        ('tmf_peppermill', 'IGBbbGpADD0', ''), ('gabbertje_clip', 'Qz4HfJHxMk4', ''), ('gabbertje_tmf_awards', 'VzuogpzOkCw', ''),
        ('oldschool_hakken', 'G4L1pUg8b_k', ''), ('defqon_hakken', '__SvOzydIEw', ''), ('defqon_hakken2', '2B2sRVB23Ac', ''),
        ('darkraver_doosch', '5W8Qx70je9g', ''))],
    'cerques': ['Thunderdome 1996 Leeuwarden hakken', 'hakken gabber 1993 1994 party', 'hakken voeten Air Max close up', 'Gabber Eleganza Hakke Show Hangar Bicocca Milano',
                'Gabber Eleganza Hakke Show Volksbuhne Berlin', 'Gabber Eleganza Alberto Guerrini interview', 'Darkraver 1994 Thunderdome', 'Darkraver interview hakkuh',
                'Pirelli HangarBicocca Milano drone', 'Den Haag 1993 beelden', 'Masters of Hardcore crowd hakken', 'hakken hardstyle festival crew', 'frenchcore hakken dance'],
    'musica': ['Ech Heftag De Haag Hakke', 'Gizmo Darkraver De Haag Hakke remix 1994', 'Hakkuhbar Gabbertje Hakkuh Mix', 'Hans Glock Darkraver Gizmo Den Haag Hakkuh 2023',
               'Rotterdam Termination Source Poing', 'Neophyte Braincracking', 'Dyewitness Observing The Earth', 'Darkraver DJ Vince Thunderground']},
    'zombie': {
    'videos': [(n, 'https://www.youtube.com/watch?v=' + i, t) for n, i, t in (
        ('rand_clip_2017', '8ga_tSyiRvQ', ''), ('rand_clip_armada', 'RcT5mrGnYrg', ''), ('qlimax16_a', 'kH_SEIBFTjo', ''), ('qlimax16_b', 'TmhibQ28GKE', ''),
        ('qlimax16_public', 'LEr-P5GyBZo', ''), ('qlimax16_public2', 'GRdhWNnEqf4', ''), ('defqon17_powerhour', 'fPOenPr7sHc', ''),
        ('defqon17_powerhour2', 'KwBSIlIQeO8', ''), ('defqon17', '1-qeUM22pm0', ''), ('defqon_au17', 'gy2efmxGulc', ''))],
    'cerques': ['Ran-D Qlimax 2016 official live set', 'Qlimax 2016 Rise of the Celestials official aftermovie', 'Ran-D studio interview hardstyle', 'Ran-D interview Zombie',
                'X-Qlusive Ran-D 2017 Zombie opening', 'Ran-D Zombie Tomorrowland crowd', 'Ran-D Zombie gold record gouden plaat', 'The Cranberries Zombie live Astoria London 1994',
                'The Cranberries live 1995 Dolores ORiordan', 'Dolores ORiordan interview Cranberries 2017', 'The Cranberries Something Else 2017 live', 'GelreDome Arnhem drone',
                'River of Life Warrington Bridge Street'],
    'musica': ['Ran-D Zombie extended Roughstate', 'The Cranberries Zombie official audio', 'The Cranberries Zombie acoustic version Something Else 2017', 'Ran-D Living For The Moment',
               'Ran-D We Rule The Night', 'Coone Rise of the Celestials Qlimax 2016 anthem']},
    'hardwell': {
    'videos': [(n, 'https://www.youtube.com/watch?v=' + i, t) for n, i, t in (
        ('endshow17_oficial', 'u0H_vB6J7lw', ''), ('endshow17_sencer', '5xi4IKvRUy8', ''), ('re4son_clip', 'aTnYehg_JPk', ''),
        ('re4son_library', 'E1u5xtq3MCY', ''), ('re4son_freedom', 'Mif1B0tfOls', ''))],
    'cerques': ['Hardwell Fabrik Madrid 150 septiembre 2026', 'Hardwell 150 by Fabrik The Opening 2026 hardstyle', '150 by Fabrik aftermovie 2026',
                'Hardwell NAC Breda promotie 2024 hardstyle set', 'Hardwell Ultra Miami 2026 live',
                'Hardwell DJ Mag number one 2013 2014', 'Hardwell interview hardstyle', 'Hardwell Sound Rush Iris', 'Defqon.1 2025 official aftermovie',
                'Defqon.1 2027 The Deepening'],
    'musica': ['Hardwell Make The World Ours extended', 'Hardwell 4444 OF A KIND RE4SON official audio', 'Hardwell Sound Rush Iris official audio', 'Hardwell Spaceman original mix',
               'Hardwell Spaceman Sub Zero Project remix', 'Hardwell Headhunterz Nothing Can Hold Us Down', 'Hardwell Sub Zero Project Judgement Day']},
    'cyber': {
    'videos': [(n, 'https://www.youtube.com/watch?v=' + i, t) for n, i, t in (
        ('highway_2025', 'QVioTvw45Zw', ''), ('in_time_2025', 'gti6AaatHpw', ''), ('paranoid_2025', '7GKzn4USUls', ''), ('different_world_2020', 'M0ejezZY1RU', ''),
        ('a_state_of_peace_2024', 'ljmseVjh7rM', ''), ('freakout_2016', '6JeHhTSWWD0', ''), ('cyber_special_2024', 'vKvRggyAY-A', ''))],
    'cerques': ['DJ Cyber hardstyle Defqon.1 2017 RED stage', 'Cyber Intents Festival 2016 mainstage hardstyle', 'Cyber Decibel Outdoor 2017 Euphoria hardstyle', 'Cyber Wasted Penguinz The Lights hardstyle live',
                'DJ Cyber hardstyle Seraja vlog tour Australia', 'Cyber hardstyle Melodic Madness November 2024 live', 'Melodic Madness 2026 We Are The Melody recap', 'Cyber Sylence hardstyle studio'],
    'musica': []},
    'rewind': {
    'videos': [(n, 'https://www.youtube.com/watch?v=' + i, t) for n, i, t in (
        ('endshow_a', 'fLWY-Sxb1bE', '0:00-4:45'), ('endshow_b', 'fLWY-Sxb1bE', '20:00-26:00'),
        ('projectone_vwab26', 'Ne6U91eXigg', '0:00-10:00'), ('reverze26', 'QQ7jMEq8t_I', '7:00-14:00'),
        ('bassd_tribut', 'zm0YRmzsHM8', '0:00-8:00'), ('moh26_after', 'ykqIqXWhDfA', ''),
        ('gathering26', 'eayiED-7e6E', '0:00-9:00'), ('coone_dq26', 'fsHgYLT_FCc', '0:00-5:00'), ('dq26_cancel', 'GRoS_eL6TtQ', '0:00-8:00'),
        ('hardbass26_blue', '5_2ugISgNbc', '0:00-9:00'), ('kick_obsession', 'zmNDaYmCSoY', ''), ('blow_it_up', 'gyD15OuNkMA', ''),
        ('four_tml26', 'oF5IkhVZkrU', ''), ('top100_qdance', 'WW0GBuYDlro', '0:00-6:00'))],
    'cerques': ['Galactixx Frontliner Discorecord live Decibel outdoor 2026 mainstage', 'Hard Bass 2026 GelreDome 4K', 'VWAB presents Project One 2026 4K Brabanthallen', 'Defqon.1 2026 cancelled campsite Weekend Warriors vlog',
                'Turbo Satirized Aalst Turbo Sate Remix', '4444 OF A KIND 4 THE SCENE Official Music Video', 'Masters of Hardcore Top 100 2026', 'Kruelty official videoclip 2026'],
    'musica': ['https://www.youtube.com/watch?v=zmNDaYmCSoY', 'https://www.youtube.com/watch?v=gyD15OuNkMA', 'New Kids Paul Elstak Turbo Satirized Aalst Turbo Sate Remix', '4444 OF A KIND 4 THE SCENE Official Music Video',
               'Project One Life Beyond Earth', 'Bass-D King Matthew Like A Dream', 'https://www.youtube.com/watch?v=eCq3EkVf2rk']},
    'euphoric': {
    'videos': [(n, 'https://www.youtube.com/watch?v=' + i, t) for n, i, t in (
        ('discorecord_remix', 'eCq3EkVf2rk', ''), ('vertile_decibel26', 'U9oShJ777sE', '0:00-8:00'),
        ('galactixx_decibel26', '4LTMXLjYmtU', ''), ('warface_rooler_dq25', 'q2vWP_ihcSw', '0:00-7:00'))],
    'cerques': ['The Endshow Defqon.1 2026', 'Frontliner The Melodyman Decibel outdoor 2026', 'D-Sturb Universe live Decibel outdoor 2026', 'Decibel outdoor 2026 aftermovie',
                'Defqon.1 2011 aftermovie', 'Frontliner Defqon.1 2011 live', 'Qlimax 2012 aftermovie', 'Defqon.1 2027 The Kick-Off', 'Melodic Madness 013 Tilburg aftermovie', 'Jay Reeve live Defqon.1'],
    'musica': ['https://www.youtube.com/watch?v=eCq3EkVf2rk', 'https://www.youtube.com/watch?v=YbEHrN768Gc', 'Dual Damage Get Wrecked 2024 Tool official', 'Rooler official videoclip rawstyle']},
    'unicorn': {
    'videos': [(n, 'https://www.youtube.com/watch?v=' + i, t) for n, i, t in (
        ('greazy_clip', 'A4NYSCvFeO8', ''), ('lucky_clip', 'GYOVd3fpfJs', ''), ('reallyhot_4k', 'GFKjSgGxlVI', ''), ('illusion26', 'Bk6JN6VVVY4', '0:00-8:00'),
        ('rainbow_live', 'Fy3Hq-uLuV8', '0:00-8:00'), ('gpf_defqon25', 'vmyleB2IaFA', '42:30-46:00'), ('defqon25_obertura', 'IMlSIpNju_8', ''),
        ('krach26', 'tq8lHxXQOsU', '0:00-8:00'), ('hoh22', 'nG1N6UiWi-4', '0:00-6:00'), ('tomorrowland23', 'dNEeCSw0DX8', ''))],
    'cerques': ['Unicorn On K ZAAG Maker tutorial kick', 'Gabber Piet Hakke Zage videoclip 1996', 'Unicorn On Ketamine PIPIPIPI live Defqon.1 2024 Yellow', 'Moby Thousand live 1993', 'Gabber Piet 1996 Thunderdome gabbers', 'uptempo hardcore festival crowd 2026'],
    'musica': ['https://www.youtube.com/watch?v=A4NYSCvFeO8', 'https://www.youtube.com/watch?v=9TahpXNJw3Y', 'https://www.youtube.com/watch?v=DhNhgxwWVZE',
               'Unicorn On K THE 1000 BPM TRACK', 'Gabber Piet Hakke Zage', 'Moby Thousand original 1993']},
    'project': {
    'videos': [(n, 'https://www.youtube.com/watch?v=' + i, t) for n, i, t in (
        ('vlog_a', 'RlrVxYvgnzc', '0:00-6:50'), ('vlog_b', 'RlrVxYvgnzc', '6:50-13:36'),
        ('ql16_a', 'R5sQx_UwYnk', '1:20-6:20'), ('ql16_b', 'R5sQx_UwYnk', '26:00-31:00'), ('ql16_c', 'R5sQx_UwYnk', '43:30-49:00'),
        ('dq18', 'UxOji-xpR1k', '1:00-5:00'), ('tilburg23', 'y0jyN4p8JjM', '0:00-5:00'))],
    'cerques': [], 'musica': []}}

ARTISTA = (os.environ.get('ARTISTA') or 'Headhunterz').strip()
OUT, WORK = os.path.expanduser('~/output'), os.path.expanduser('~/clips_tmp')
shutil.rmtree(OUT, ignore_errors=True)
os.makedirs(OUT)
os.makedirs(WORK, exist_ok=True)
CLIENTS = ['', 'youtube:player_client=default,web_safari', 'youtube:player_client=tv,web_safari,mweb']
MAX_DUR = 2 * 3600 + 900
COLS, FILES, CW, CH = 5, 8, 320, 180
AVISOS, INDEX, MUSICA, ESCENES = [], [], [], {}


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
    c = ['yt-dlp', '--js-runtime', 'node', '--remote-components', 'ejs:github', '--no-playlist', '-q', '--no-warnings', '--sleep-requests', '1']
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
        d = None
    if not isinstance(d, dict):                        # YouTube a vegades respon 'null': video no disponible
        return None, (r.stderr.strip().split('\n') or ['?'])[-1][:200] or 'YouTube no el deixa veure'
    d = (d.get('entries') or [d])[0] or {}
    mides = [min(f.get('width') or 0, f.get('height') or 0) for f in d.get('formats') or []]
    return {'id': d.get('id'), 'titol': d.get('title') or '', 'canal': d.get('channel') or d.get('uploader') or '', 'dur': float(d.get('duration') or 0),
            'data': d.get('upload_date') or '', 'qualitat': max(mides, default=0)}, ''


def buscar(q, n=2):
    """Un resultat en 4K (filtre de YouTube) i la resta per rellevancia: aixi sempre hi ha una opcio nitida per triar."""
    def llista(que):
        r = yt(['--flat-playlist', '--playlist-end', '6', '-J', que], 180)
        try:
            ee = json.loads(r.stdout).get('entries') or []
        except (ValueError, AttributeError):
            avis(f"la cerca '{q}' ha fallat: {r.stderr.strip()[-150:]}")
            return []
        ee = [e for e in ee if e and e.get('id') and 8 <= (e.get('duration') or 0) <= MAX_DUR]
        ee.sort(key=lambda e: e['duration'] > 900)     # primer els curts: aftermovies i videoclips, no sets sencers
        return ee
    normal = llista(f'ytsearch6:{q}')
    uhd = llista('https://www.youtube.com/results?search_query=' + urllib.parse.quote_plus(q) + '&sp=EgJwAQ%253D%253D')
    tria = []
    for e in uhd[:1] + normal + uhd[1:]:
        if e['id'] not in [x['id'] for x in tria]:
            tria.append(e)
    return [(f"https://www.youtube.com/watch?v={e['id']}", e.get('title') or '') for e in tria[:n]]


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


def escenes(nom, fitxer, a, b, titol):
    """Una imatge per escena (sense canvis de camera a dins), amb el segon exacte d'inici i la durada."""
    try:
        from scenedetect import detect, ContentDetector
    except ImportError:
        subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'opencv-python-headless==4.11.0.86', 'scenedetect-headless'], check=True)
        from scenedetect import detect, ContentDetector
    tros = f"{WORK}/{nom}_tros.mp4"
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-ss', f'{a:.2f}', '-t', f'{b - a:.2f}', '-i', fitxer, '-an', '-c:v', 'libx264',
                    '-preset', 'ultrafast', '-crf', '20', tros], check=True)
    ll = detect(tros, ContentDetector(threshold=16.0, min_scene_len=6))
    seg = lambda x: x.seconds if hasattr(x, 'seconds') else x.get_seconds()
    esc = [(seg(x), seg(y)) for x, y in ll] or [(0.0, b - a)]
    out = []
    for x, y in esc:                                   # les escenes llargues es parteixen perque es vegi com evolucionen
        n = max(1, math.ceil((y - x) / 6))
        out += [(x + (y - x) * i / n, x + (y - x) * (i + 1) / n, i, y - x) for i in range(n)]
    out = [e for e in out if e[1] - e[0] >= 0.7]
    font, gran, noms, per = ImageFont.load_default(18), ImageFont.load_default(24), [], COLS * FILES
    for k in range(0, len(out), per):
        grup = out[k:k + per]
        im = Image.new('RGB', (COLS * CW, 40 + math.ceil(len(grup) / COLS) * CH), 'black')
        dr = ImageDraw.Draw(im)
        dr.text((8, 5), f"{nom} | {titol[:70]} | ESCENES: inici +durada", font=gran, fill='white')
        for i, (x, y, part, tot) in enumerate(grup):
            f = f"{WORK}/e.jpg"
            subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-ss', f'{(x + y) / 2:.2f}', '-i', tros, '-frames:v', '1', '-vf',
                            f"scale={CW}:{CH}:force_original_aspect_ratio=decrease,pad={CW}:{CH}:(ow-iw)/2:(oh-ih)/2", '-q:v', '3', f])
            px, py = i % COLS * CW, 40 + i // COLS * CH
            if os.path.exists(f):
                im.paste(Image.open(f), (px, py))
                os.remove(f)
            for q, tt in ((0, x + .08), (1, y - .12)):
                subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-ss', f'{tt:.2f}', '-i', tros, '-frames:v', '1', '-vf', 'scale=100:56', '-q:v', '3', f])
                if os.path.exists(f):
                    im.paste(Image.open(f), (px + q * (CW - 100), py + CH - 56))
                    os.remove(f)
            s_ = a + x
            t = f"{int(s_ // 60)}:{s_ % 60:04.1f} +{y - x:.1f}" + (f" ({part + 1})" if tot > 6 else '')
            dr.rectangle((px, py, px + 12 + 10 * len(t), py + 23), fill='black')
            dr.text((px + 5, py + 1), t, font=font, fill='yellow')
        n = f"{nom}_{k // per + 1:02d}.jpg"
        im.save(f"{OUT}/{n}", quality=82)
        noms.append(n)
    ESCENES[nom] = [[round(a + x, 2), round(y - x, 2)] for x, y in esc]
    os.remove(tros)
    return noms, 0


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


def volum(fitxer):
    """dB de cada segon, sencer i nomes els greus: serveix per no entrar mai per una part gairebe muda."""
    out = []
    for filtre in ('anull', 'lowpass=f=150'):
        r = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', fitxer, '-vn', '-af', filtre, '-ac', '1', '-ar', '8000', '-f', 's16le', '-'], capture_output=True).stdout
        x = np.frombuffer(r[:len(r) // 2 * 2], '<i2').astype(np.float32) / 32768
        x = x[:len(x) // 8000 * 8000].reshape(-1, 8000)
        out.append([round(float(v)) for v in 20 * np.log10(np.sqrt((x ** 2).mean(1)) + 1e-5)])
    return out


# ------------------------------------------------------------------ llista de feina
videos = []
for l in trossos(os.environ.get('VIDEOS')):
    p = [y.strip() for y in l.split('|')]
    if len(p) == 1:
        p = [f"video{len(videos) + 1}", p[0]]
    videos.append((p[0], p[1], p[2] if len(p) > 2 else ''))
cerques, temes = trossos(os.environ.get('CERQUES')), trossos(os.environ.get('MUSICA'))
if not (videos or cerques or temes):
    pr = PROJECTES.get(re.sub(r'^the ', '', ARTISTA.lower())) or next((PROJECTES[k] for k in ('project', 'unicorn', 'euphoric', 'rewind') if ARTISTA.lower().startswith(k)), None)
    if not pr:
        sys.exit(f"ERROR: no tinc cap llista per a {ARTISTA}. Escriu videos o cerques.")
    videos, cerques, temes = list(pr['videos']), pr['cerques'], pr['musica']
for q in cerques:
    base = re.sub(r'[^a-z0-9]+', '_', q.lower().replace(ARTISTA.lower(), '')).strip('_')[:24] or 'cerca'
    for i, (u, t) in enumerate(buscar(q)):
        print(f"cerca '{q}': {t} {u}", flush=True)
        videos.append((f"c_{base}_{i + 1}", u, ''))

vistos, BAIXATS = set(), {}

def explorar(nom, url, tram):
    nom = re.sub(r'[^A-Za-z0-9_-]', '_', nom)
    print(f"{nom}: {url}", flush=True)
    d, err = info(url)
    if not d or not d['dur']:
        avis(f"{nom}: no es pot obrir ({err})")
        return
    if (d['id'], tram) in vistos:
        return
    vistos.add((d['id'], tram))
    a, b = 0.0, d['dur']
    if tram:
        a, b = (segons(x) for x in tram.split('-'))
        b = min(b, d['dur'])
    if b - a > MAX_DUR or b <= a:
        avis(f"{nom}: tram massa llarg o incorrecte")
        return
    f, err = (BAIXATS[url], '') if url in BAIXATS else baixar(url, f"{WORK}/{nom}.%(ext)s", 'bv*[height<=360]/bv*[width<=360]/b[height<=360]/wv*/w')
    if not f:
        avis(f"{nom}: no s'ha pogut baixar ({err})")
        return
    noms, pas = (escenes if tram or b - a <= 480 else lamines)(nom, f, a, b, f"[{d['qualitat']}p] {d['titol']}")
    BAIXATS[url] = f                                   # un altre tram del mateix video no el torna a baixar
    if not noms:
        avis(f"{nom}: s'ha baixat pero no se n'ha pogut treure cap fotograma")
        return
    INDEX.append({'nom': nom, 'url': f"https://www.youtube.com/watch?v={d['id']}", **d, 'tram': tram, 'pas': pas, 'lamines': noms})
    print(f"   {d['titol']} | {mmss(d['dur'])} | {d['qualitat']}p | {len(noms)} lamines", flush=True)


def escoltar(t):
    url = t if t.startswith('http') else next(iter(buscar(t, 1)), ('', ''))[0]
    d, err = info(url) if url else (None, 'cap resultat')
    f = baixar(url, f"{WORK}/tema_yt.%(ext)s", 'ba/b')[0] if d else None
    if not f:
        avis(f"musica '{t}': no s'ha pogut baixar ({err})")
        return
    (dd, dur), vol = drops(f), volum(f)
    os.remove(f)
    MUSICA.append({'tema': t, 'url': url, 'titol': d['titol'], 'canal': d['canal'], 'dur': dur, 'drops': dd, 'volum': vol[0], 'greus': vol[1]})


for feina, args in [(explorar, x) for x in videos] + [(escoltar, (t,)) for t in temes]:
    if not INDEX and not MUSICA and len(AVISOS) >= 5:  # YouTube ens frena: insistir nomes ho empitjora
        avis("cinc errors seguits i res baixat: m'aturo aqui")
        break
    try:
        feina(*args)
    except Exception as e:                             # un video que falla no atura la resta
        avis(f"{args[0]}: ha fallat i me'l salto ({type(e).__name__}: {str(e)[:150]})")

with open(f"{OUT}/clips.json", 'w', encoding='utf-8') as fh:
    json.dump({'versio': 1, 'artista': ARTISTA, 'videos': INDEX, 'escenes': ESCENES, 'musica': MUSICA, 'avisos': AVISOS}, fh, ensure_ascii=False, indent=1)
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
    motiu = ' || '.join(AVISOS[:5])                    # el motiu real surt a la portada de l'execucio
    print('::error::' + ('YouTube ens frena (massa peticions): torna-ho a provar d\'aqui a unes hores. ' if '429' in motiu or 'rate' in motiu.lower() else '') + motiu, flush=True)
    sys.exit("ERROR: no s'ha pogut baixar res. Segurament cal renovar cookies.txt al Drive.")
