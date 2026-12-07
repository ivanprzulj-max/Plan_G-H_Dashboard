# -*- coding: utf-8 -*-
"""Rastavlja slojeve lista PDF-a na sastavnice geometrije (koordinate stranice, pt).

Ulaz:  <dir>/<list>.pkl (pdf_slojevi.py) i slike šrafura/zona (<list>_<Xop>.jpg, _smask.npy).
Izlaz: <dir>/geo_<list>.pkl = {sloj_cad: dict(...)} s ovim sastavnicama (shapely, pt stranice):
  ispuna      unija ispuna 'f' / 'B' (CAD ih izvozi kao trokute) — puna površina ili traka obruba
  srafura     ravni odsječci s dvije točke (crte šrafure)
  obrisi      ostale linije (obrisi, osi vodova, granice)
  maska_puna  poligoni iz maski prozirnosti koje su pune plohe (zone, I. zona zaštite)
  maska_uzorak poligoni iz maski koje su uzorak šrafure (zatvoreno 7 × 7 px)
te bojama i debljinom. Geometrija je izrezana na okvir karte lista (bez tumača i pečata).
Georeferenciranje se primjenjuje kasnije (pp_zajednicko.transformacija).

Upotreba: python slojevi_geo.py <dir> <list> [<list> ...] --grad <karta_grada.py>
(sve listove odjednom i ostale korake lanca pokreće izgradi_kartu.py)
"""
import collections
import os
import pickle
import sys

import numpy as np
import shapely
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pp_zajednicko import LISTOVI, PRESKOCI, hexb  # noqa: E402


def poligoni_iz_podstaza(subs):
    tro = [s for s in subs if len(s) >= 3]
    if not tro:
        return None
    t3 = [s for s in tro if len(s) == 3]
    ostali = [s for s in tro if len(s) != 3]
    dijelovi = []
    if t3:
        arr = np.asarray(t3, float)
        dijelovi.append(shapely.polygons(np.concatenate([arr, arr[:, :1]], axis=1)))
    if ostali:
        dijelovi.append(np.array([shapely.Polygon(s) for s in ostali]))
    polys = shapely.make_valid(np.concatenate(dijelovi))
    polys = polys[~shapely.is_empty(polys)]
    polys = polys[shapely.area(polys) > 1e-6]
    if len(polys) == 0:
        return None
    return shapely.make_valid(shapely.union_all(polys, grid_size=0.01))


def maska_u_poligone(m, slika):
    """Binarna maska (gore = red 0) -> poligoni u pt stranice prema matrici slike."""
    hh, ww = m.shape
    a, b, c, dd, e, f = slika['m']
    sx = a / ww
    sy = dd / hh
    rects = []
    for r in range(hh):
        row = m[r]
        if not row.any():
            continue
        dif = np.diff(np.r_[0, row.astype(np.int8), 0])
        y0 = f + (hh - r - 1) * sy
        for s0, e0 in zip(np.flatnonzero(dif == 1), np.flatnonzero(dif == -1)):
            rects.append(shapely.box(e + s0 * sx, y0, e + e0 * sx, y0 + sy))
    if not rects:
        return None
    return shapely.union_all(np.array(rects), grid_size=0.01)


def maske_sloja(d, oznaka, slike, korak=2):
    pune, uzorci = [], []
    for sl in slike:
        mp = os.path.join(d, f'{oznaka}_{sl["ime"]}_smask.npy')
        if not os.path.exists(mp):
            continue
        m = np.load(mp) > 0
        H, W = m.shape
        h2, w2 = H // korak, W // korak
        m = m[:h2 * korak, :w2 * korak].reshape(h2, korak, w2, korak).any(axis=(1, 3))
        if not m.any():
            continue
        zat = ndimage.binary_closing(m, structure=np.ones((7, 7)), border_value=0)
        omjer = m.sum() / max(zat.sum(), 1)
        if omjer > 0.85:
            g = maska_u_poligone(m, sl)
            if g is not None:
                pune.append(g)
        else:
            g = maska_u_poligone(zat, sl)
            if g is not None:
                uzorci.append(g)
    un = lambda L: shapely.union_all(np.array(L), grid_size=0.01) if L else None
    return un(pune), un(uzorci)


def boja_maske(d, oznaka, slike):
    try:
        from PIL import Image
        for sl in slike:
            jp = os.path.join(d, f'{oznaka}_{sl["ime"]}.jpg')
            mp = os.path.join(d, f'{oznaka}_{sl["ime"]}_smask.npy')
            if not (os.path.exists(jp) and os.path.exists(mp)):
                continue
            im = np.asarray(Image.open(jp).convert('RGB'))
            mk = np.load(mp) > 0
            if mk.shape == im.shape[:2] and mk.any():
                return '#%02x%02x%02x' % tuple(int(v) for v in np.median(im[mk], axis=0))
    except Exception:
        pass
    return None


def main():
    d = sys.argv[1]
    for oznaka in sys.argv[2:]:
        okv = shapely.box(*LISTOVI[oznaka]['okvir'])
        D = pickle.load(open(os.path.join(d, oznaka + '.pkl'), 'rb'))
        # Slike maski (šrafure i plohe spremljene kao slike) leže uz <list>.pkl. Ako je u radnu mapu prenesen samo .pkl,
        # slojevi bi bez upozorenja ostali bez ploha — zato se nepotpuna mapa odbija.
        spremljene = (D.get('meta') or {}).get('slike_spremljene') or {}
        nema = sorted({sl['ime'] for sl in D['slike'] if sl['sloj'] not in PRESKOCI and 'smask' in spremljene.get(sl['ime'], {})
                       and not os.path.exists(os.path.join(d, f'{oznaka}_{sl["ime"]}_smask.npy'))})
        if nema:
            raise SystemExit(f'{oznaka}: u radnoj mapi nedostaje {len(nema)} slika maski (npr. {oznaka}_{nema[0]}_smask.npy) koje pripadaju uz '
                             f'{oznaka}.pkl; bez njih bi slojevi ostali bez ploha. Ponovite izvlačenje slojeva tog lista: '
                             f'izgradi_kartu.py … --od slojevi --listovi {oznaka}')
        po = collections.OrderedDict()
        nov = lambda: dict(fill=[], hatch=[], outl=[], cf=collections.Counter(), cs=collections.Counter(), lw=[], slike=[])
        for c in D['crtanja']:
            if c['sloj'] in PRESKOCI:
                continue
            s = po.setdefault(c['sloj'], nov())
            if c['op'] in ('f', 'B'):
                s['fill'].extend(pts for zatv, pts in c['sub'])
                s['cf'][hexb(c['fill'])] += len(c['sub'])
            if c['op'] == 'S' or (c['op'] == 'B' and c['lw'] > 0.3):
                for zatv, pts in c['sub']:
                    p = list(pts) + ([pts[0]] if zatv and len(pts) > 2 else [])
                    if len(p) < 2:
                        continue
                    (s['hatch'] if len(p) == 2 and c['op'] == 'S' else s['outl']).append(p)
                s['cs'][hexb(c['stroke'])] += len(c['sub'])
                s['lw'].append(c['lw'])
        for sl in D['slike']:
            if sl['sloj'] not in PRESKOCI:
                po.setdefault(sl['sloj'], nov())['slike'].append(sl)
        out = collections.OrderedDict()
        for ime, s in po.items():
            isp = poligoni_iz_podstaza(s['fill']) if s['fill'] else None
            mp, mu = maske_sloja(d, oznaka, s['slike']) if s['slike'] else (None, None)

            def lin(L):
                if not L:
                    return None
                return shapely.MultiLineString([np.asarray(p, float) for p in L])
            g = dict(ispuna=isp, srafura=lin(s['hatch']), obrisi=lin(s['outl']), maska_puna=mp, maska_uzorak=mu)
            for k, v in list(g.items()):
                if v is not None:
                    v = shapely.intersection(v, okv)
                    g[k] = None if v.is_empty else v
            if all(v is None for v in g.values()):
                continue
            g.update(boja_ispune=s['cf'].most_common(1)[0][0] if s['cf'] else None,
                     boja_linije=s['cs'].most_common(1)[0][0] if s['cs'] else None,
                     boja_maske=boja_maske(d, oznaka, s['slike']) if s['slike'] else None,
                     debljina_pt=float(np.median(s['lw'])) if s['lw'] else 0.0,
                     n_slika=len(s['slike']))
            out[ime] = g
        pickle.dump(dict(list=oznaka, slojevi=out), open(os.path.join(d, f'geo_{oznaka}.pkl'), 'wb'),
                    protocol=pickle.HIGHEST_PROTOCOL)
        print(f'== {oznaka}: slojeva {len(out)}')
        for ime, g in out.items():
            opis = []
            for k in ('ispuna', 'maska_puna', 'maska_uzorak'):
                if g[k] is not None:
                    opis.append(f'{k} {g[k].area:.0f} pt²/{shapely.get_num_coordinates(g[k])} v')
            for k in ('srafura', 'obrisi'):
                if g[k] is not None:
                    opis.append(f'{k} {g[k].length:.0f} pt/{shapely.get_num_coordinates(g[k])} v')
            print(f'   {ime[:56]:56s} ' + ' | '.join(opis))


if __name__ == '__main__':
    main()
