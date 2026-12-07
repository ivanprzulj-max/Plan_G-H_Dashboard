# -*- coding: utf-8 -*-
"""MODUL KARTE GRADA — obrazac za lanac karte prostornih planova (skripte/karta_pp/).

Kopirajte u MAPU PODATAKA SVOJEGA GRADA i popunite prema kartografskim prikazima prostornih planova svojega grada.
Ovdje je sve što je vezano uz grad: prostor karte, listovi planova, katalog slojeva s razinama ograničenja,
podloge i slojevi mjera. U repozitoriju nema kataloga nijednog grada. Postupak: UPUTA.md, dio D i docs/KARTA.md.

Razine ograničenja (zabrana / uvjet / preporuka / prilika) su PRIJEDLOG [P] dok ih ne potvrdi pravna analiza.
Sloj koji nedostaje navodi se u NEDOSTAJE — ne ucrtava se okvirno.
"""

# ---------------------------------------------------------------- prostor karte dashboarda
# Piksel karte: px = (E − X0) / RES, py = (Y1 − N) / RES; E, N u HTRS96/TM (EPSG:3765).
# X0 = zapadni rub, Y1 = sjeverni rub obuhvata; RES = metara po pikselu (širina karte 1000 px → RES = širina obuhvata / 1000).
# W, H = širina i visina karte u pikselima (W je u pravilu 1000; H = visina obuhvata / RES).
PROSTOR = {'X0': 0.0, 'Y1': 0.0, 'RES': 10.0, 'W': 1000, 'H': 1000}        # POPUNI prema obuhvatu grada

# ---------------------------------------------------------------- planovi
PLANOVI = {
    # 'GUP': dict(naziv='Generalni urbanistički plan … (službeno glasilo, brojevi)', kratko='GUP …', mjerilo='1:10 000',
    #             georef='georef_GUP.json',            # izlaz georef_mreze.py / georef_zgrade.py u radnoj mapi
    #             georef_metoda='sličnosna transformacija; ICP na … (koje mreže i s čime su uspoređene)',
    #             tol=1.0, tol_ogr=1.5),               # pojednostavljenje geometrije za prikaz (m)
    # 'PPUG': dict(naziv='Prostorni plan uređenja grada … ', kratko='PPUG …', mjerilo='1:25 000', georef='georef_PPUG.json',
    #              georef_metoda='…', tol=2.5, tol_ogr=3.0, rotacija_pomak=0),
}

# ---------------------------------------------------------------- listovi (kartografski prikazi u PDF-u sa slojevima)
# okvir = okvir karte na stranici u pt (x0, y0, x1, y1) — bez tumača znakova i pečata; pomak = ispravak položaja lista
# prema listu na kojem je rađeno georeferenciranje (pt); georef = datoteka transformacije u radnoj mapi.
LISTOVI = {
    # 'GUP_1': dict(plan='GUP', oznaka='1.', naziv='Korištenje i namjena površina', pdf='naziv_datoteke.pdf',
    #               georef='georef_GUP.json', pomak=(0.0, 0.0), okvir=(0.0, 0.0, 0.0, 0.0)),
}
# Mapa s PDF-ovima listova (izgradi_kartu.py ih traži i u podmapama, po nazivu iz LISTOVI[…]['pdf']) i CAD slojevi
# rasterske podloge i pečata na listovima (njihove slike se ne obrađuju kao tematske; nazivi iz ploče „Slojevi” u PDF-u).
PDF_MAPA = None        # npr. r'C:\…\<grad>\Prostorni_planovi'
PDF_PODLOGA = []       # npr. ['NAZIV_SLOJA_PODLOGE', 'NAZIV_SLOJA_PECATA']
# CAD slojevi koji se preskaču (pečati, podloge, pomoćni slojevi) — nazivi iz ispisa pdf_slojevi.py
PRESKOCI = {'(bez sloja)', '0'}

# Vrsta sloja po nazivu CAD sloja (regularni izrazi); ono što ne odgovara nijednom uzorku je površina.
# Zadane vrijednosti su u skripte/karta_pp/pp_zajednicko.py; ovdje se dopunjuju nazivima iz planova grada.
VRSTE_SLOJEVA = {
    # 'linija': r'toplovod|plinovod|dalekovod|granica|…',
    # 'simbol': r'simbol|trafostanic|…',
    # 'preskoci': r'blokovi|tekst|…',
}

# ---------------------------------------------------------------- katalog slojeva
# (list, naziv CAD sloja) -> (naziv za prikaz, skupina)   ; None = sloj se ne prikazuje
NAZIVI = {
    # ('GUP_1', 'NAZIV_CAD_SLOJA'): ('Naziv sloja kako piše u tumaču znakova', 'Skupina'),
}
SKUPINE_REDOSLIJED = ['Granice', 'Namjena površina', 'Promet', 'Vode', 'Toplinarstvo', 'Plin', 'Elektroenergetika', 'Vodozaštita',
                      'Zaštita prirode', 'Kulturna baština', 'Posebna namjena']

# (list, naziv CAD sloja) -> (razina, obrazloženje)   ; razine: 'zabrana' | 'uvjet' | 'preporuka' | 'prilika'
# Obrazloženje navodi propis ili odredbu plana i tijelo koje daje uvjete. Sve su razine prijedlog [P].
RAZINE = {
    # ('GUP_4', 'VODOZASTITA_II'): ('uvjet', 'II. zona sanitarne zaštite: vodopravni uvjeti; odredba plana čl. …'),
}

# ---------------------------------------------------------------- podloge (skripte/karta_pp/podloge.py)
PODLOGE = [
    # dict(id='TK', naziv='Topografska podloga plana (raster iz PDF-a)', vrsta='mozaik', list='PPUG_1', sloj='NAZIV_SLOJA_PODLOGE',
    #      korak_px=1.5, izlaz='podloga_tk.jpg', zadano=True),
    # dict(id='HOK', naziv='Podloga u mjerilu plana (raster iz PDF-a)', vrsta='slika', list='GUP_1', slika='Xop2', korak_px=1 / 3,
    #      izlaz='podloga_hok.png', zadano=True),
    # dict(id='ORTO', naziv='Ortofoto izvod (datum, izvor)', vrsta='georef', slika_datoteka='…/izvod.jpg', polozaj='…/izvod.jgw', epsg=3857,
    #      korak_px=0.5, izlaz='podloga_orto.jpg', foto=True),
]

# ---------------------------------------------------------------- slojevi mjera grada (EPSG:3765; GeoPackage)
# lokacije: točke s atributima 'mjera' (npr. 'C1' ili 'C2 + S1') i 'naziv'; trase: linije s 'mjera' i 'naziv';
# zone, zone_uvjetne: poligoni s atributom 'zona'.
MJERE_SLOJEVI = {
    # 'lokacije': r'C:\…\L1_lokacije_mjera.gpkg', 'trase': r'C:\…\L2_trase.gpkg', 'zone': r'C:\…\L3_zone.gpkg', 'zone_uvjetne': None,
}

# ---------------------------------------------------------------- osnovna karta (skripte/karta_osnovna.py)
# Slojevi iz kojih nastaje mapdata_lokalno.json: mreža, lokacije, trase i zone (širenje centraliziranog sustava na karti).
# 'lokacije', 'trase', 'zone', 'zone_uvjetne' uzimaju se iz MJERE_SLOJEVI ako ovdje nisu navedeni.
OSNOVNA_KARTA = {
    # 'mreza': {'datoteka': r'C:\…\toplinska_mreza.gpkg', 'iskljuci_iz_duljine': {'atribut': 'smjer_toka', 'vrijednost': 'povrat'}},
    # 'ogranicenja': r'C:\…\ogranicenja.gpkg',                     # poligoni s atributom 'tip' (neobavezno)
    # 'ceste': r'C:\…\ceste.gpkg',                                 # za orijentaciju (npr. izvod iz OpenStreetMapa, uz navođenje izvora)
    # 'rijeke': {'datoteka': r'C:\…\rijeke.gpkg', 'naziv': 'name', 'sirine': {'Naziv rijeke': 7}},
    # prikaz lokacija: ključ = (oznaka iz atributa 'mjera', redni broj lokacije s tom oznakom)
    # 'prikaz_lokacija': {('C2 + S1', 0): dict(oznaka='C2+S1 · toplana'),                    # natpis na karti
    #                     ('C1', 1): dict(oznaka='C1 (alt.)', vrsta='pomocna'),               # alternativna lokacija
    #                     ('C3', 0): dict(udio=0.5), ('C3', 1): dict(udio=0.5),               # mjera na dvije lokacije
    #                     ('C4', 0): dict(spoj_na_mrezu='C4')},                               # indikativni najkraći spoj na mrežu
}
# Zone širenja: toplina zone (GWh) i mjera-uvjet zadaju se u definiciji grada (SUCELJE['zone']) ili kao atributi sloja zona
# (toplina_gwh, uvjet_mjera). Bez toga se zone crtaju, ali se ne „priključuju” s rastom isporuke.

# ---------------------------------------------------------------- tekstovi i dopune
OZNAKA = ''        # kratka oznaka podloga, npr. 'GUP i PPUG nakon … izmjena'
NAPOMENA = ''      # rečenica o podrijetlu i točnosti slojeva (prikazuje se ispod tablice preklopa)
TRASE = {}         # naslovi kartica trasa: {'oznaka mjere': 'Trasa … · od – do'}
NEDOSTAJE = [      # što u podlogama nedostaje (prikazuje se u ploči slojeva)
    # dict(naziv='List …', napomena='zašto ga nema i što ga privremeno zamjenjuje'),
]
OKVIRI = [         # rubovi listova koje treba istaknuti (slojevi lista ondje prestaju)
    # dict(list='GUP_1', naziv='Rub lista GUP-a', opis='Slojevi GUP-a prikazani su samo do ruba lista.'),
]
# Slojevi razine 'prilika' koji se ne uspoređuju s trasama općim pravilom (udio trase unutar 30 m), npr. jer imaju vlastitu
# provjeru u funkciji dodatna_dosljednost: {(list, 'naziv CAD sloja'), …}
DOSLJEDNOST_BEZ = set()


# Neobavezno: slojevi koji traže poseban postupak (npr. jedan CAD sloj nosi dvije kategorije koje se razlikuju šrafurom).
# def dodatni_slojevi(radni):
#     """Vraća {(list, 'cad#oznaka'): dict(g=<shapely poligon u EPSG:3765>, boja='#rrggbb', vrsta='p')}; ključ mora biti i u NAZIVI."""
#     return {}
#
# def dodatna_dosljednost(mjere, slojevi_ogranicenja, dodatni):
#     """Vraća popis rječnika za tablicu dosljednosti, npr. dict(mjera='C1', objekt='…', sloj='…', sloj_naziv='…', list='GUP_1', unutar=True)."""
#     return []
