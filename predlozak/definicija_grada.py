# -*- coding: utf-8 -*-
"""DEFINICIJA GRADA — obrazac.

Kopirajte ovu datoteku u MAPU PODATAKA SVOJEGA GRADA (izvan repozitorija, uz Master) i zamijenite svako mjesto
označeno s POPUNI. Skripte odbijaju definiciju u kojoj je ostalo ijedno POPUNI.

Pravila (vidi CLAUDE.md i docs/DEFINICIJA_GRADA.md):
  - Svaka brojka je formula na ćeliju Mastera vašega grada ('=NazivLista!C12'). Broj upisan izravno dopušten je samo
    kao pretpostavka dashboarda uz odluku voditelja plana: tada ide s izvorom i oznakom kvalitete 'P' → (0.55, 'izvor', 'P').
  - Mjere su one koje identificiraju Plan i Master vašega grada — ni jedna više, ni jedna manje.
  - Ništa se ne prepisuje iz primjera (demo/) ni iz drugoga grada.
  - Vrijednost s izvorom piše se kao trojka: (vrijednost ili formula, 'izvor', 'M' | 'P' | 'O').
Radni primjer s izmišljenim podacima: demo/definicija_grada.py.
"""

GRAD = {'naziv': 'POPUNI', 'puni_naziv': 'Grad POPUNI', 'oznaka': 'POPUNI'}     # oznaka: mala slova bez razmaka (za nazive datoteka)

MASTER = {
    'list_evidencije': 'LOG_IZMJENA',      # list u koji gradnja s opcijom --log dodaje zapise; None ako ga Master nema
    'tko': 'build_engine.py',              # tko se upisuje kao izvršitelj u evidenciju
}

# ---------------------------------------------------------------- zadani ulazi = CILJNI SCENARIJ PLANA
ULAZI = {
    'naziv': ('POPUNI — naziv ciljnog scenarija', 'napomena'),
    'r': ('=POPUNI', 'prosječna stopa energetske obnove ciljnog scenarija, %/god'),
    'isporuka': ('=POPUNI', 'isporuka centraliziranog sustava u 2050., GWh'),
    'plin_do': ('=POPUNI', 'zadnja godina u kojoj je dopušten fosilni vršni plin'),
    'dinamika': ('ravnomjerno', 'ravnomjerno = ista stopa svake godine; inače kratica profila iz PROFIL_OBNOVE'),
    'el_obracun': ('konzervativno', 'konzervativno / niskougljično — samo ako postoji mjera uloge el_grijanje'),
    # 'resurs': ('gornja', '…'),     # donja / srednja / gornja — samo ako je definiran RESURS
    # 'prekidac': ('ne', '…'),       # ne / da — samo ako je definiran PREKIDAC
}

# Uvjetni prekidač (jedan): odluka ili uvjet koji otključava pojedine mjere ili mijenja njihove parametre.
# Ako ga Plan nema: PREKIDAC = None.
PREKIDAC = None
# PREKIDAC = {'naziv': 'POPUNI', 'godina': ('=POPUNI', 'izvor', 'M'), 'opis_da': 'POPUNI', 'opis_ne': 'POPUNI'}

# Zajednički resurs (jedan): granica koju dijele jedan izvor centraliziranog sustava i jedan decentralizirani izvor
# (tipično biomasa). Ako ga Plan nema: RESURS = None.
RESURS = None
# RESURS = {'naziv': 'POPUNI', 'jedinica': 'GWh', 'cts': 'oznaka mjere', 'dec': 'oznaka mjere',
#           'donja': ('=POPUNI', 'izvor', 'P'), 'srednja': ('=POPUNI', 'izvor', 'P'), 'gornja': ('=POPUNI', 'izvor', 'P')}

# Profil stope obnove po godinama (druga mogućnost uz „ravnomjerno”); skalira se na prosjek r. (godina do uključivo, %/god)
PROFIL_OBNOVE = {'naziv': 'POPUNI', 'kratko': 'POPUNI', 'koraci': [(2030, 0.0), (None, 0.0)]}   # POPUNI: koraci iz Plana ili nacionalnog okvira

# Pragovi udjela OIE i otpadne topline za status učinkovitog centraliziranog sustava (pojednostavljeno po čl. 26.
# Direktive (EU) 2023/1791): do godine (isključivo) vrijedi prag u %. Mijenjati samo uz odluku voditelja plana.
PRAGOVI_UCINKOVITOG_CTS = [(2040, 50), (2050, 75), (None, 100)]

# ---------------------------------------------------------------- skalarni parametri — svi su obavezni
SKALARI = {
    'q0': ('=POPUNI', 'izvor', 'M'),                  # bazna potreba za grijanjem, GWh
    'usteda100': ('=POPUNI', 'izvor', 'M'),           # ušteda pri obnovi 100 % fonda, GWh
    'd0': ('=POPUNI', 'izvor', 'M'),                  # bazna isporuka centraliziranog sustava, GWh
    'gubici': ('=POPUNI', 'izvor', 'M'),              # gubici toplinske mreže, udio (0–1)
    'disk': ('=POPUNI', 'izvor', 'M'),                # diskontna stopa, udio
    'capex_obnove': ('=POPUNI', 'izvor', 'M'),        # CAPEX obnove pri referentnom udjelu fonda, mil. EUR
    'udio_obnove_ref': ('=POPUNI', 'izvor', 'M'),     # taj referentni udio obnovljenog fonda, %
    'udio_javnih': ('=POPUNI', 'izvor', 'M'),         # udio javnih zgrada u CAPEX-u obnove, udio
    'trosak_plina': ('=POPUNI', 'izvor', 'M'),        # trošak plina po MWh topline, €/MWh
    'snaga_rezerve': ('=POPUNI', 'izvor', 'M'),       # rezervni (vršni) kotlovi, MW
    'trosak_rezerve_kw': ('=POPUNI', 'izvor', 'M'),   # trošak zadržane rezervne snage, €/kW·god
    'mreza_capex': ('=POPUNI', 'izvor', 'M'),         # CAPEX širenja mreže do referentne isporuke, mil. EUR
    'd_ref0': ('=POPUNI', 'izvor', 'M'),              # referentna isporuka u prvoj kontrolnoj godini, GWh
    'd_ref1': ('=POPUNI', 'izvor', 'M'),              # referentna isporuka u 2050., GWh
    'jed_mreze_iznad': ('=POPUNI', 'izvor', 'M'),     # jedinični trošak mreže iznad referentne isporuke, mil. EUR/GWh
    'vrh_po_gwh': ('=POPUNI', 'izvor', 'M'),          # vršno opterećenje po GWh proizvodnje, MW/GWh
    # 'pv_prinos': ('=POPUNI', 'izvor', 'M'),         # GWh/MWp — obavezno ako postoje fotonaponske mjere
}

# Dodatni skalari na koje se formule mjera mogu pozvati s {S:kljuc}: (ključ, naziv, vrijednost/formula, jedinica, izvor, kvaliteta)
DODATNI_SKALARI = []

# ---------------------------------------------------------------- nositelji ulaganja i sloj potpora
# Klase su zadane: grad, operator, drugi, komunalno, privatno_zgrade, privatno_oie, industrija. Obavezne: grad, operator,
# privatno_zgrade, privatno_oie. 'potpora' = intenzitet (udio 0–1); None = nositelj nije u sloju potpora.
NOSITELJI = [
    {'kljuc': 'grad', 'naziv': 'Grad — obnova javnih zgrada', 'kratko': 'Grad', 'potpora': 0.0, 'napomena': '[O] upisati kad bude poznato'},
    {'kljuc': 'operator', 'naziv': 'POPUNI — operator toplinskog sustava', 'kratko': 'POPUNI', 'potpora': 0.0, 'napomena': '[O]'},
    {'kljuc': 'privatno_zgrade', 'naziv': 'Privatno — obnova zgrada', 'kratko': 'privatno zgrade', 'potpora': 0.0, 'napomena': '[O]'},
    {'kljuc': 'privatno_oie', 'naziv': 'Privatno — decentralizirani OIE, hlađenje i fotonapon', 'kratko': 'Privatno', 'potpora': 0.0, 'napomena': '[O]'},
    # {'kljuc': 'drugi', 'naziv': 'POPUNI — drugi nositelj izvora centraliziranog sustava', 'potpora': 0.0},
    # {'kljuc': 'industrija', 'naziv': 'Industrija', 'potpora': 0.0},        # obavezno uz mjeru uloge industrija
]

# ---------------------------------------------------------------- mjere
# Redoslijed = redoslijed u sučelju i u Masteru. Uloga određuje pravilo izračuna (docs/DEFINICIJA_GRADA.md, dio 4):
#   cts (više), dec (više), spremnik, el_kotao, hladjenje, pv_zgrade, pv_elektrana, el_grijanje, industrija (po jedna)
# U formulama: {S:kljuc} = skalar, {PREKIDAC} = uvjet „prekidač uključen”, {polje} = polje iste mjere (npr. {maks}).
MJERE = [
    # --- izvor centraliziranog sustava (uloga 'cts'); barem jedan je obavezan
    {'oznaka': 'POPUNI', 'naziv': 'POPUNI', 'kratko': 'POPUNI', 'uloga': 'cts', 'nositelj': 'operator',
     'nacin': 'auto', 'udio': 100,                     # zadano u ciljnom scenariju: auto / fiks / isklj i udio potencijala (%)
     'lcoh': '=POPUNI',                                # €/MWh — po njemu se izvori redaju (najjeftiniji prvi)
     'maks': '=POPUNI', 'jedinica': 'GWh',             # potencijal (100 % klizača)
     'od_godine': '=POPUNI',                           # prva godina pogona
     # 'strop_faze1': '=POPUNI', 'faza2_od': '=POPUNI',  # ako se gradi u dvije faze
     'capex_fiksni': 0, 'capex_var': '=POPUNI',        # mil. EUR: fiksni dio + dio razmjeran izgrađenom (pri punom potencijalu)
     'opex_kw': '=POPUNI', 'srmc': '=POPUNI',          # €/kW·god i €/MWh
     'vijek': '=POPUNI', 'sati': '=POPUNI',            # god; h/god punog opterećenja (snaga = energija / sati)
     'zimski_faktor': 1,                               # udio nazivne snage raspoloživ pri zimskom vrhu (0–1)
     # 'spf': '=POPUNI', 'dizalica_topline': True,     # za dizalice topline (električna bilanca)
     # 'uvjet_prekidac': True,                         # mjera postoji samo uz uključen PREKIDAC
     'opis': '', 'upozorenje': ''},
    # --- ostale uloge dodajte prema Planu; obavezna polja po ulozi navodi docs/DEFINICIJA_GRADA.md, a primjer demo/definicija_grada.py
]

# ---------------------------------------------------------------- putanje po kontrolnim godinama (interpolacija)
# 'stupci' su stupci Mastera u kojima su kontrolne godine scenarija; '{s}' se zamjenjuje slovom stupca.
# Bazna godina mora biti ≤ 2026.; referentna putanja isporuke u prvoj kontrolnoj godini treba biti jednaka baznoj isporuci.
KONTROLNE_GODINE = {
    'bazna_godina': 2024, 'stupci': ['POPUNI'],        # slova stupaca, npr. list('CDEFGHIJ') 'godine': '=POPUNI!{s}1',
    'hladjenje': {'naziv': 'Potreba za hlađenjem (GWh)', 'bazna': '=POPUNI', 'niz': '=POPUNI!{s}2'},
    'isporuka': {'naziv': 'Isporuka centraliziranog sustava — referentna putanja (GWh)', 'bazna': '=POPUNI', 'niz': '=POPUNI!{s}3'},
    # 'el_grijanje': {'naziv': 'Izravno električno grijanje (GWh)', 'bazna': '=POPUNI', 'niz': '=POPUNI!{s}4'},   # uz ulogu el_grijanje
}

# ---------------------------------------------------------------- kontrola naspram ciljnog scenarija Plana
# Stalno vidljiva usporedba motora s Masterom za zadane ulaze. 'motor': izraz s {ključ:godina} (ključevi: docs/KAKO_RADI.md).
KONTROLA_OPIS = 'Kontrola naspram Mastera — vrijedi za zadane ulaze (ciljni scenarij Plana)'
KONTROLA = [
    {'naziv': 'Potreba za grijanjem 2050. (GWh)', 'motor': '{Q:2050}', 'master': '=POPUNI', 'tolerancija': 0.2, 'izvor': 'POPUNI'},
    {'naziv': 'Isporuka centraliziranog sustava 2050. (GWh)', 'motor': '{D:2050}', 'master': '=POPUNI', 'tolerancija': 0.05, 'izvor': 'POPUNI'},
    # {'vrsta': 'udio_obnove', 'naziv': 'Udio obnove u kontrolnim godinama — najveće odstupanje (p.b.)', 'godine': '=POPUNI!{s}1',
    #  'vrijednosti': '=POPUNI!{s}5', 'tolerancija': 0.05, 'izvor': 'POPUNI'},
]

# ---------------------------------------------------------------- brzi scenariji (gumbi u sučelju)
# Jedan ima 'zadani': True (= zadani ulazi i zadani načini mjera). Ostali navode samo ono što mijenjaju:
# r, prof, d, res, plin, el, prek; 'mjere': {oznaka: (način, udio)}; 'ostale': (način, udio) za nenavedene mjere.
PRESETI = [
    {'kljuc': 'CILJ', 'naziv': 'POPUNI — ciljni scenarij', 'zadani': True},
]

# ---------------------------------------------------------------- sučelje (tekstovi i prikaz; brojke dolaze iz Mastera)
SUCELJE = {
    'isporuka_max': 0,            # POPUNI: gornja granica klizača isporuke, GWh (odluka voditelja plana)
    # 'oznake_r': [(2.0, 'cilj 2,0')], 'oznake_isporuke': [(55, 'plan 55')],     # oznake na klizačima
    # 'plin_godine': [(2030, '2030.'), (2040, '2040.'), (2050, '2050.')],
    # 'zone': [{'id': 'naziv zone kao u karti', 'g': 0.0, 'uvjet': None}],      # indikativna toplina zone (GWh) i mjera-uvjet
    'izvori': 'POPUNI — izvori podataka (podnožje stranice)',
}

RIZIK = None      # ili {'mjera': 'oznaka', 'naziv': '…', 'tekst': '… {trosak_min}–{trosak_max} …', 'trosak_min': (…), 'trosak_max': (…), 'gubitak_min': (…), 'gubitak_max': (…)}
