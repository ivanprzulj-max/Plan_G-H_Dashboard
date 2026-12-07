# -*- coding: utf-8 -*-
"""Rekonstrukcija površina slojeva (zone, namjena) iz sastavnica lista PDF-a.

CAD na listovima površinu zone sprema na više načina: puna ispuna (trokuti), traka
obruba + šrafura, maska prozirnosti (slika), ili samo šrafura. Postupak za sloj vrste 'p':
  1. pune plohe: ispuna sloja i pratećeg sloja šrafure ako su pune (omjer površine prema
     površini s popunjenim rupama > 0,6) te maske prozirnosti,
  2. ako postoji šrafura (crte ili tanki poligoni): linije obruba (rubovi ispune, obrisi,
     rubovi maski, okvir karte) se poligoniziraju, a lice ulazi u površinu ako ga šrafura
     (proširena za ~0,55 razmaka) pokriva više od 50 %,
  3. ako dokaza nema, a ispuna je traka obruba: sva lica zatvorena obrubom.
Vrsta sloja ('p' površina, 'l' linija, 's' simbol, None preskoči) određuje se po nazivu.

Upotreba: python povrsine.py <dir> <list> [<list> ...] --grad <karta_grada.py>  -> <dir>/pov_<list>.pkl
(sve listove odjednom i ostale korake lanca pokreće izgradi_kartu.py)
"""
import os
import pickle
import re
import sys

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pp_zajednicko import LISTOVI, RE_L, RE_S, RE_SKIP, transformacija  # noqa: E402

# RE_SKIP, RE_L, RE_S: vrsta sloja po nazivu CAD sloja — zadano u pp_zajednicko.py, grad dopunjuje u karta_grada.py (VRSTE_SLOJEVA)
RE_HATCH = re.compile(r'\s*(-\s*)?_?\s*hatch$', re.I)


def osnova(ime):
    """Naziv osnovnog sloja za sloj šrafure (npr. 'X - hatch', 'X_hatch', 'X hatch' -> 'X')."""
    return RE_HATCH.sub('', ime).rstrip(' -_')


def vrsta(ime):
    if RE_SKIP.search(ime):
        return None
    if RE_S.search(ime):
        return 's'
    if RE_L.search(ime):
        return 'l'
    return 'p'


def puna(X):
    if X is None or X.is_empty:
        return False
    fh = shapely.union_all(np.array([shapely.Polygon(p.exterior) for p in shapely.get_parts(X) if p.geom_type == 'Polygon']))
    return fh.area > 0 and X.area / fh.area > 0.6


def razmak(H):
    """Razmak šrafure (pt): dominantni smjer odsječaka, razlike pomaka okomito na smjer."""
    segs = np.array([np.asarray(g.coords)[:2] for g in shapely.get_parts(H) if len(g.coords) >= 2])
    if len(segs) < 5:
        return None
    dv = segs[:, 1] - segs[:, 0]
    ang = np.degrees(np.arctan2(dv[:, 1], dv[:, 0])) % 180
    hist = np.bincount(np.round(ang).astype(int) % 180, minlength=180)
    a0 = int(hist.argmax())
    sel = np.abs(((ang - a0 + 90) % 180) - 90) < 2
    th = np.radians(a0)
    n = np.array([-np.sin(th), np.cos(th)])
    off = np.unique(np.round(segs[sel].mean(axis=1) @ n, 1))
    df = np.diff(off)
    df = df[df > 0.3]
    if len(df) < 3:
        return None
    p20 = np.percentile(df, 20)
    return float(np.median(df[df < 2.5 * p20]))


def unija(lst):
    lst = [g for g in lst if g is not None and not g.is_empty]
    if not lst:
        return None
    return shapely.union_all(np.array(lst), grid_size=0.01)


def samo_poligoni(g):
    if g is None or g.is_empty:
        return None
    parts = [p for p in shapely.get_parts(g) if p.geom_type in ('Polygon', 'MultiPolygon')]
    return unija(parts)


def rekonstruiraj(b, c, okvir):
    """b = sastavnice osnovnog sloja, c = sastavnice pratećeg sloja šrafure (ili None)."""
    c = c or {}
    U, Uc = b.get('ispuna'), c.get('ispuna')
    M = unija([b.get('maska_puna'), b.get('maska_uzorak'), c.get('maska_puna'), c.get('maska_uzorak')])
    dijelovi = [M]
    if puna(U):
        dijelovi.append(U)
    hatch_poly = None
    if Uc is not None:
        if puna(Uc):
            dijelovi.append(Uc)
        else:
            hatch_poly = Uc
    H = unija([b.get('srafura'), c.get('srafura')])
    if H is not None and H.length < 200:
        H = None
    pokrov = None
    s = 3.0
    if H is not None:
        s = razmak(H) or 3.0
        pokrov = shapely.buffer(H, 0.55 * s, cap_style='flat')
    if hatch_poly is not None:
        pokrov = unija([pokrov, shapely.buffer(hatch_poly, 1.5)])
    if pokrov is not None:
        # okvir i unutarnji prsten 2 pt: zatvara trake obruba koje završavaju malo prije ruba karte
        rubovi = [okvir.boundary, okvir.buffer(-2.0).boundary]
        for X in (U, M, Uc if not puna(Uc) else None):
            if X is not None:
                rubovi.append(shapely.boundary(X))
        if b.get('obrisi') is not None:
            rubovi.append(b['obrisi'])
        mreza = shapely.union_all(np.array([r for r in rubovi if r is not None]), grid_size=0.01)
        lica = shapely.get_parts(shapely.polygonize(shapely.get_parts(mreza)))
        pokrov = shapely.make_valid(pokrov)
        odabrano = np.array([])
        if len(lica):
            pk = shapely.area(shapely.intersection(lica, pokrov))
            pa = shapely.area(lica)
            odabrano = lica[(pa > 0) & (pk > 0.5 * pa)]
            dijelovi.extend(odabrano)
        # ako lica ne zatvaraju zonu (otvoren obrub), površina = zatvoreni pokrov šrafure
        zat = shapely.intersection(pokrov.buffer(0.5 * s).buffer(-0.5 * s), okvir)
        sel_a = float(shapely.area(odabrano).sum()) if len(odabrano) else 0.0
        if zat.area > 0 and sel_a < 0.6 * zat.area:
            dijelovi.append(zat)
    elif U is not None and not puna(U):
        mreza = unija([shapely.boundary(U), b.get('obrisi')])
        lica = shapely.get_parts(shapely.polygonize(shapely.get_parts(mreza)))
        dijelovi.extend(lica)
        dijelovi.append(U)
    return samo_poligoni(unija(dijelovi))


def main():
    d = sys.argv[1]
    for oznaka in sys.argv[2:]:
        G = pickle.load(open(os.path.join(d, f'geo_{oznaka}.pkl'), 'rb'))['slojevi']
        okvir = shapely.box(*LISTOVI[oznaka]['okvir'])
        f, mjerilo = transformacija(d, oznaka)
        osnovni = {}
        for ime in G:
            if RE_HATCH.search(ime):
                osnovni.setdefault(osnova(ime), [None, None])[1] = ime
            else:
                osnovni.setdefault(ime, [None, None])[0] = ime
        out = {}
        for baza, (ib, ih) in osnovni.items():
            b = G.get(ib) if ib else None
            c = G.get(ih) if ih else None
            if b is None:          # samo sloj šrafure: on je osnova
                b, c, ib = c, None, ih
            v = vrsta(baza)
            if v is None:
                continue
            zapis = dict(cad=ib, cad_srafura=ih if ib != ih else None, vrsta=v,
                         boja_ispune=b.get('boja_ispune'), boja_linije=b.get('boja_linije'),
                         boja_maske=b.get('boja_maske') or (c or {}).get('boja_maske'),
                         boja_srafure=(c or {}).get('boja_linije') or (c or {}).get('boja_ispune'),
                         debljina_m=b.get('debljina_pt', 0) * mjerilo)
            try:
                if v == 'p':
                    pov = rekonstruiraj(b, c, okvir)
                else:
                    pov = None
            except Exception as e:  # rekonstrukcija ne smije srušiti cijeli list
                print('   ! rekonstrukcija', baza, repr(e)[:120])
                pov = samo_poligoni(unija([b.get('ispuna'), b.get('maska_puna')]))
            prikaz_p = unija([b.get('ispuna'), b.get('maska_puna')]) if v != 'p' else pov
            prikaz_l = b.get('obrisi')
            T = lambda g: None if g is None or g.is_empty else shapely.transform(g, f)
            zapis.update(povrsina=T(pov), prikaz_p=T(samo_poligoni(prikaz_p)), prikaz_l=T(prikaz_l),
                         srafura=T(unija([b.get('srafura'), (c or {}).get('srafura')])) if v == 'p' else None)
            out[baza] = zapis
            ha = zapis['povrsina'].area / 1e4 if zapis['povrsina'] is not None else 0
            print(f'   {baza[:58]:58s} {v} površina {ha:9.1f} ha')
        pickle.dump(dict(list=oznaka, slojevi=out), open(os.path.join(d, f'pov_{oznaka}.pkl'), 'wb'),
                    protocol=pickle.HIGHEST_PROTOCOL)
        print(f'== {oznaka}: {len(out)} slojeva')


if __name__ == '__main__':
    main()
