# -*- coding: utf-8 -*-
"""DEFINICIJA GRADA — „Demograd” (IZMIŠLJENI PRIMJER za isprobavanje alata).

Sve brojke i nazivi u ovom primjeru su izmišljeni i ne opisuju nijedan stvarni grad. Reference vrijede za
MasterSheet_Demo.xlsx koji stvara demo/izradi_demo_master.py. Primjer namjerno ima drukčiju strukturu mjera od
bilo kojeg stvarnog plana: tri izvora centraliziranog sustava (jedan uvjetovan prekidačem), spremnik bez
električnog kotla, dva decentralizirana izvora sa zajedničkim resursom biomase, hlađenje, fotonapon na zgradama
i izravno električno grijanje — bez industrije i bez sunčane elektrane.

Za svoj grad NE uređujte ovu datoteku: kopirajte predlozak/definicija_grada.py u mapu podataka svojega grada.
"""

GRAD = {'naziv': 'Demograd', 'puni_naziv': 'Demograd (izmišljeni primjer)', 'oznaka': 'demograd'}
MASTER = {'list_evidencije': 'LOG_IZMJENA'}

P, MJ, SC = 'Pretpostavke_demo!', 'Mjere_demo!', 'Scenarij_demo!'

ULAZI = {
    'naziv': ('Ciljni scenarij (demo)', 'Zadani ulazi = ciljni scenarij izmišljenog plana'),
    'r': (f'={SC}C11', 'Stopa obnove ciljnog scenarija (Scenarij_demo!C11)'),
    'isporuka': (f'={SC}H7', 'Isporuka u 2050. po referentnoj putanji (Scenarij_demo!H7)'),
    'resurs': ('srednja', 'Pretpostavke_demo!C20:C22'),
    'plin_do': (2035, 'Pretpostavka primjera'),
    'el_obracun': ('konzervativno', 'Izravno električno grijanje ne računa se kao pokriveno'),
    'prekidac': ('ne', 'Ugovor o preuzimanju otpadne topline još nije potpisan'),
    'dinamika': ('ravnomjerno', 'ravnomjerno = ista stopa svake godine; profil = sporiji početak, brži kraj'),
}

PREKIDAC = {
    'naziv': 'Ugovor o preuzimanju otpadne topline potpisan',
    'godina': (f'={P}C23', 'Pretpostavke_demo!C23', 'P'),
    'opis_da': 'Otpadna toplina industrije (C3) dostupna je od godine iz ugovora.',
    'opis_ne': 'Bez ugovora otpadna toplina industrije (C3) nije dostupna.',
}

RESURS = {
    'naziv': 'Resursna granica biomase', 'jedinica': 'GWh', 'cts': 'C2', 'dec': 'D2',
    'donja': (f'={P}C20', 'Pretpostavke_demo!C20', 'P'), 'srednja': (f'={P}C21', 'Pretpostavke_demo!C21', 'P'),
    'gornja': (f'={P}C22', 'Pretpostavke_demo!C22', 'P'),
}

PROFIL_OBNOVE = {'naziv': 'Profil stope obnove (sporiji početak, brži kraj)', 'kratko': 'Rastući',
                 'koraci': [(2030, 1.5), (2040, 2.5), (None, 3.0)]}

SKALARI = {
    'q0': (f'={P}C5', 'Pretpostavke_demo!C5', 'P'),
    'usteda100': (f'={P}C6', 'Pretpostavke_demo!C6', 'P'),
    'd0': (f'={P}C7', 'Pretpostavke_demo!C7', 'P'),
    'gubici': (f'={P}C8', 'Pretpostavke_demo!C8', 'P'),
    'disk': (f'={P}C9', 'Pretpostavke_demo!C9', 'P'),
    'capex_obnove': (f'={P}C10', 'Pretpostavke_demo!C10', 'P'),
    'udio_obnove_ref': (f'={P}C11', 'Pretpostavke_demo!C11', 'P'),
    'udio_javnih': (f'={P}C12', 'Pretpostavke_demo!C12', 'P'),
    'trosak_plina': (f'={P}C13', 'Pretpostavke_demo!C13', 'P'),
    'snaga_rezerve': (f'={P}C14', 'Pretpostavke_demo!C14', 'P'),
    'trosak_rezerve_kw': (f'={P}C15', 'Pretpostavke_demo!C15', 'P'),
    'mreza_capex': (f'={P}C16', 'Pretpostavke_demo!C16', 'P'),
    'd_ref0': (f'={SC}C7', 'Scenarij_demo!C7', 'P'),
    'd_ref1': (f'={SC}H7', 'Scenarij_demo!H7', 'P'),
    'jed_mreze_iznad': (f'={P}C17', 'Pretpostavke_demo!C17', 'P'),
    'vrh_po_gwh': (f'={P}C18', 'Pretpostavke_demo!C18', 'P'),
    'pv_prinos': (f'={P}C19', 'Pretpostavke_demo!C19', 'P'),
}

NOSITELJI = [
    {'kljuc': 'grad', 'naziv': 'Grad — obnova javnih zgrada', 'kratko': 'Grad', 'potpora': 0.0},
    {'kljuc': 'operator', 'naziv': 'Operator toplinskog sustava', 'kratko': 'Operator', 'potpora': 0.30, 'napomena': 'Izmišljeni intenzitet potpore'},
    {'kljuc': 'privatno_zgrade', 'naziv': 'Privatno — obnova zgrada', 'kratko': 'privatno zgrade', 'potpora': 0.0},
    {'kljuc': 'privatno_oie', 'naziv': 'Privatno — decentralizirani OIE, hlađenje i fotonapon', 'kratko': 'Privatno', 'potpora': 0.0},
]


def red(r):
    """Polja mjere iz retka r lista Mjere_demo (stupci D–R)."""
    return {'lcoh': f'={MJ}D{r}', 'maks': f'={MJ}E{r}', 'od_godine': f'={MJ}G{r}', 'strop_faze1': f'={MJ}H{r}', 'faza2_od': f'={MJ}I{r}',
            'capex_fiksni': f'={MJ}J{r}', 'capex_var': f'={MJ}K{r}', 'capex_kw': f'={MJ}L{r}', 'opex_kw': f'={MJ}M{r}', 'srmc': f'={MJ}N{r}',
            'vijek': f'={MJ}O{r}', 'sati': f'={MJ}P{r}', 'zimski_faktor': f'={MJ}Q{r}', 'spf': f'={MJ}R{r}'}


def polja(r, *imena):
    sva = red(r)
    return {k: sva[k] for k in imena}


MJERE = [
    {'oznaka': 'C1', 'naziv': 'Dizalica topline na otpadnu vodu', 'kratko': 'DT otpadna voda', 'uloga': 'cts', 'nositelj': 'operator',
     'nacin': 'auto', 'udio': 100, 'jedinica': 'GWh', 'dizalica_topline': True, 'opis': 'pročistač otpadnih voda',
     **polja(5, 'lcoh', 'maks', 'od_godine', 'capex_fiksni', 'capex_var', 'opex_kw', 'srmc', 'vijek', 'sati', 'zimski_faktor', 'spf')},
    {'oznaka': 'C2', 'naziv': 'Kotao na biomasu', 'kratko': 'Kotao na biomasu', 'uloga': 'cts', 'nositelj': 'operator',
     'nacin': 'auto', 'udio': 100, 'jedinica': 'GWh', 'opis': 'dvije faze',
     **polja(6, 'lcoh', 'maks', 'od_godine', 'strop_faze1', 'faza2_od', 'capex_var', 'opex_kw', 'srmc', 'vijek', 'sati', 'zimski_faktor')},
    {'oznaka': 'C3', 'naziv': 'Otpadna toplina industrije', 'kratko': 'Otpadna toplina', 'uloga': 'cts', 'nositelj': 'operator',
     'nacin': 'auto', 'udio': 100, 'jedinica': 'GWh', 'uvjet_prekidac': True, 'od_godine': '={S:prekidac_godina}',
     'opis': 'uz potpisan ugovor', 'upozorenje': 'Polovica snage računa se kao čvrsta (zimski faktor 0,5).',
     **polja(7, 'lcoh', 'maks', 'capex_var', 'opex_kw', 'srmc', 'vijek', 'sati', 'zimski_faktor')},
    {'oznaka': 'S1', 'naziv': 'Spremnik topline', 'kratko': 'Spremnik topline', 'uloga': 'spremnik', 'nositelj': 'operator',
     'nacin': 'auto', 'udio': 100, 'jedinica': 'MWh', 'snaga_pri_punom': (f'={P}C24', 'Pretpostavke_demo!C24', 'P'),
     **polja(8, 'maks', 'od_godine', 'capex_var', 'vijek')},
    {'oznaka': 'D1', 'naziv': 'Dizalice topline zrak–voda', 'kratko': 'DT zrak–voda', 'uloga': 'dec', 'nacin': 'auto', 'udio': 100,
     'jedinica': 'GWh', 'dizalica_topline': True, 'opis': 'kućanstva i zgrade',
     **polja(9, 'lcoh', 'maks', 'od_godine', 'capex_kw', 'vijek', 'sati', 'spf')},
    {'oznaka': 'D2', 'naziv': 'Kotlovi na pelete', 'kratko': 'Kotlovi na pelete', 'uloga': 'dec', 'nacin': 'auto', 'udio': 100,
     'jedinica': 'GWh', 'opis': 'dijeli resurs biomase s C2', **polja(10, 'lcoh', 'maks', 'od_godine', 'capex_kw', 'vijek', 'sati')},
    {'oznaka': 'H1', 'naziv': 'Učinkoviti rashladni uređaji', 'kratko': 'Rashladni uređaji', 'uloga': 'hladjenje', 'nacin': 'auto', 'udio': 100,
     'jedinica': 'GWh hl.', 'opis': 'samo hlađenje', 'sati': '={maks}/{S:hl_snaga}*1000',
     'snaga_pri_punom': (f'={P}C25', 'Pretpostavke_demo!C25', 'P'), **polja(11, 'maks', 'od_godine', 'capex_kw', 'opex_kw', 'vijek', 'spf')},
    {'oznaka': 'P1', 'naziv': 'Fotonapon na zgradama', 'kratko': 'Fotonapon na zgradama', 'uloga': 'pv_zgrade', 'nacin': 'auto', 'udio': 100,
     'jedinica': 'MWp', 'opis': 'krovovi', **polja(12, 'maks', 'od_godine', 'capex_kw')},
    {'oznaka': 'E1', 'naziv': 'Izravno električno grijanje (preostalo)', 'kratko': 'Izravno el. grijanje', 'uloga': 'el_grijanje',
     'nacin': 'auto', 'udio': 100, 'jedinica': 'GWh', 'maks': f'={SC}H8', 'opis': 'preostalo u zadnjoj godini'},
]

KONTROLNE_GODINE = {
    'bazna_godina': 2024, 'stupci': list('CDEFGH'), 'godine': f'={SC}{{s}}5',
    'hladjenje': {'naziv': 'Potreba za hlađenjem (GWh)', 'bazna': f'={SC}J6', 'niz': f'={SC}{{s}}6'},
    'isporuka': {'naziv': 'Isporuka centraliziranog sustava — referentna putanja (GWh)', 'bazna': f'={SC}J7', 'niz': f'={SC}{{s}}7'},
    'el_grijanje': {'naziv': 'Izravno električno grijanje (GWh)', 'bazna': f'={SC}J8', 'niz': f'={SC}{{s}}8'},
}

KONTROLA_OPIS = 'Kontrola naspram Mastera — vrijedi za zadane ulaze (ciljni scenarij demo-primjera)'
KONTROLA = [
    {'naziv': 'Potreba za grijanjem 2050. (GWh)', 'motor': '{Q:2050}', 'master': f'={SC}H13', 'tolerancija': 0.1, 'izvor': 'Scenarij_demo!H13'},
    {'naziv': 'Isporuka centraliziranog sustava 2050. (GWh)', 'motor': '{D:2050}', 'master': f'={SC}H7', 'tolerancija': 0.05, 'izvor': 'Scenarij_demo!H7'},
    {'naziv': 'Isporuka centraliziranog sustava 2035. (GWh)', 'motor': '{D:2035}', 'master': f'={SC}E7', 'tolerancija': 0.05, 'izvor': 'Scenarij_demo!E7'},
    {'vrsta': 'udio_obnove', 'naziv': 'Udio obnove u kontrolnim godinama — najveće odstupanje (p.b.)', 'godine': f'={SC}{{s}}5',
     'vrijednosti': f'={SC}{{s}}12', 'tolerancija': 0.05, 'izvor': 'Scenarij_demo!C12:H12'},
]

PRESETI = [
    {'kljuc': 'REF', 'naziv': 'Bez mjera', 'r': 0, 'prof': 'ravnomjerno', 'd': f'={P}C7', 'plin': 2050, 'prek': 'ne', 'ostale': ('isklj', 100),
     'mjere': {'E1': ('auto', 100)}},
    {'kljuc': 'CILJ', 'naziv': 'Ciljni scenarij', 'opis': 'Zadani ulazi (izmišljeni primjer)', 'zadani': True},
    {'kljuc': 'OT', 'naziv': 'S otpadnom toplinom', 'prek': 'da'},
    {'kljuc': 'BRZO', 'naziv': 'Brža obnova', 'r': 3.0, 'prof': 'Rastući'},
]

SUCELJE = {
    'naslov': 'Scenariji dekarbonizacije grijanja 2026.–2050. — izmišljeni primjer',
    'isporuka_max': 80,
    'oznake_r': [(2.0, 'cilj 2,0')],
    'oznake_isporuke': [(55, 'plan 55')],
    'zone': [{'id': 'Zona Centar', 'g': 9, 'uvjet': None}, {'id': 'Zona Istok', 'g': 10, 'uvjet': 'C1'}, {'id': 'Zona Jug', 'g': 8, 'uvjet': None}],
    'potpore_napomena': 'Intenziteti potpora u ovom primjeru su izmišljeni.',
    'izvori': 'IZMIŠLJENI PRIMJER: sve brojke i nazivi služe samo isprobavanju alata i ne opisuju nijedan stvarni grad (demo/izradi_demo_master.py).',
}

RIZIK = None
