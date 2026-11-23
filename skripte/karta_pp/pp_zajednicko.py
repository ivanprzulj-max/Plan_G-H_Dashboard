# -*- coding: utf-8 -*-
"""Zajedničke postavke lanca karte prostornih planova.

Sve što je vezano uz grad — prostor karte, listovi planova, katalog slojeva i razine ograničenja, podloge, slojevi
mjera — čita se iz modula karta_grada.py u mapi podataka grada (obrazac: predlozak/karta_grada.py). U repozitoriju
nema kataloga nijednog grada.

Putanja modula: opcija --grad <karta_grada.py> (bilo gdje u naredbi), inače varijabla PGH_KARTA, inače
<PGH_PODACI>/karta_grada.py.
"""
import importlib.util
import json
import os
import re
import sys

import numpy as np

ZADANI_OPIS_RAZINA = {
    'zabrana': 'Zahvat u pravilu nije dopušten bez izmjene plana ili posebne odluke.',
    'uvjet': 'Zahvat je moguć uz posebne uvjete ili postupak (ocjena, suglasnost, konzervatorski / vodopravni uvjeti).',
    'preporuka': 'Okolnost koju treba uzeti u obzir pri projektiranju; ne priječi zahvat.',
    'prilika': 'Planski preduvjet: koridor, lokacija ili prostor koji plan već predviđa za mjeru.',
}
# Vrsta sloja po nazivu CAD sloja (regularni izrazi, bez obzira na velika/mala slova): linija, simbol, preskoči; ostalo = površina.
# Nazivi slojeva razlikuju se od plana do plana — grad ih dopunjuje u karta_grada.py (VRSTE_SLOJEVA).
ZADANE_VRSTE = {
    'preskoci': r'blokovi|block|blok$|tekst',
    'linija': r'toplovod|plinovod|plin_|dalekovod|struja_(?!simboli)|granica|cest[ae]_os|vodotok|mostovi',
    'simbol': r'simbol|trafostanic|TS_|hidroelektran|ukidanje',
}


def _putanja():
    a = sys.argv
    if '--grad' in a:
        i = a.index('--grad')
        p = a[i + 1]
        del a[i:i + 2]          # ostale skripte čitaju pozicijske argumente — opcija im ne smije smetati
        return os.path.abspath(p)
    if os.environ.get('PGH_KARTA'):
        return os.path.abspath(os.environ['PGH_KARTA'])
    if os.environ.get('PGH_PODACI'):
        return os.path.join(os.path.abspath(os.environ['PGH_PODACI']), 'karta_grada.py')
    raise SystemExit('Nije zadan modul karte grada: --grad <karta_grada.py>, varijabla PGH_KARTA ili PGH_PODACI '
                     '(obrazac: predlozak/karta_grada.py; UPUTA.md, dio D).')


def _ucitaj():
    path = _putanja()
    if not os.path.isfile(path):
        raise SystemExit(f'Modul karte grada nije pronađen: {path}')
    spec = importlib.util.spec_from_file_location('karta_grada', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for obv in ('PROSTOR', 'LISTOVI', 'PLANOVI'):
        if not hasattr(mod, obv):
            raise SystemExit(f'{path}: nedostaje {obv} (vidi predlozak/karta_grada.py).')
    return mod, path


G, PUTANJA_GRADA = _ucitaj()
# Pikselski prostor karte dashboarda: px = (E - X0) / RES, py = (Y1 - N) / RES   (E, N u EPSG:3765)
X0, Y1, RES = float(G.PROSTOR['X0']), float(G.PROSTOR['Y1']), float(G.PROSTOR['RES'])
LISTOVI = G.LISTOVI
PLANOVI = G.PLANOVI
PRESKOCI = set(getattr(G, 'PRESKOCI', ()))
NAZIVI = getattr(G, 'NAZIVI', {})
RAZINE = getattr(G, 'RAZINE', {})
SKUPINE_REDOSLIJED = list(getattr(G, 'SKUPINE_REDOSLIJED', []))
RAZINE_OPIS = {**ZADANI_OPIS_RAZINA, **getattr(G, 'RAZINE_OPIS', {})}
_V = {**ZADANE_VRSTE, **getattr(G, 'VRSTE_SLOJEVA', {})}
RE_SKIP, RE_L, RE_S = (re.compile(_V[k], re.I) for k in ('preskoci', 'linija', 'simbol'))


def hexb(rgb):
    return '#%02x%02x%02x' % tuple(int(round(max(0.0, min(1.0, v)) * 255)) for v in rgb)


def transformacija(d, oznaka):
    """Funkcija (N,2) pt stranice -> (N,2) EPSG:3765 za list, uz pomak prema listu georeferenciranja."""
    L = LISTOVI[oznaka]
    t = json.load(open(os.path.join(d, L['georef'])))['zajednicka']
    a, b, tE, c, dd, tN = t['a'], t['b'], t['tE'], t['c'], t['d'], t['tN']
    px, py = L.get('pomak', (0.0, 0.0))

    def f(xy):
        x = xy[:, 0] + px
        y = xy[:, 1] + py
        return np.c_[a * x + b * y + tE, c * x + dd * y + tN]
    return f, float(np.hypot(a, c))


def u_piksele(xy):
    return np.c_[(xy[:, 0] - X0) / RES, (Y1 - xy[:, 1]) / RES]
