# -*- coding: utf-8 -*-
"""Georeferenciranje lista PDF-a (pt stranice) u EPSG:3765 usklađivanjem mreža.

Postojeće mreže nacrtane na listu (npr. toplovod, plinovod, dalekovod, granica obuhvata) uspoređuju se s istim
mrežama poznatih koordinata u EPSG:3765 (npr. mjerena toplinska mreža, mreža operatora distribucije):
  1. početni pomak: unakrsna korelacija rasteriziranih mreža (10 m/px) uz nazivno
     mjerilo lista i sjever gore,
  2. ICP: najbliža točka referentne mreže -> afina transformacija (najmanji kvadrati),
     prag odbacivanja se sužava do 3 × medijan,
  3. izvještaj: reziduali po mreži i razlika transformacija iz dviju neovisnih mreža.

Upotreba:
  python georef_mreze.py <list.pkl> <mjerilo_nazivnika> <izlaz.json>
         --par "<sloj1;sloj2>" <referenca.gpkg|gml|geojson> [--par ...] [--slicnost] [--rot <stupnjevi>] [--init a,b,tE,c,d,tN]
  --par       CAD slojevi lista (odvojeni s ;) i datoteka iste mreže poznatih koordinata (EPSG:3765); može ih biti više
  --slicnost  sličnosna transformacija (mjerilo, zakret, pomak) umjesto afine — preporuka za konačnu transformaciju,
              jer afina na rubovima lista može „razvući” plan
  --rot       zakret stranice prema sjeveru u stupnjevima (npr. 90 za list položen bočno, /Rotate 270 u PDF-u)
  --init      poznata približna transformacija (preskače početnu korelaciju)
Izlazna datoteka nosi zajedničku transformaciju („zajednicka”) i reziduale po mreži („mreze”); nju navodi
karta_grada.py (LISTOVI[…]['georef'] i PLANOVI[…]['georef']). Točke kao referenca: sloj_u_referencu.py.
"""
import json
import pickle
import sys

import numpy as np
import pyogrio
import shapely
from scipy.spatial import cKDTree

INCH_PT = 72.0


def tocke_sloja(crt, slojevi, korak):
    pts = []
    for c in crt:
        if c['sloj'] not in slojevi:
            continue
        for zatv, p in c['sub']:
            p = np.asarray(p, float)
            if zatv and len(p) > 2:
                p = np.vstack([p, p[:1]])
            for a, b in zip(p[:-1], p[1:]):
                L = np.hypot(*(b - a))
                n = max(1, int(L / korak))
                t = np.linspace(0, 1, n, endpoint=False)[:, None]
                pts.append(a + t * (b - a))
            pts.append(p[-1:])
    return np.vstack(pts) if pts else np.zeros((0, 2))


def ref_tocke(path, korak=1.0):
    df = pyogrio.read_dataframe(path)
    out = []
    for g in df.geometry.values:
        if g is None:
            continue
        for part in shapely.get_parts(g):
            xy = shapely.get_coordinates(part)
            if len(xy) == 1:
                out.append(xy)
                continue
            if len(xy) < 2:
                continue
            for a, b in zip(xy[:-1], xy[1:]):
                n = max(1, int(np.hypot(*(b - a)) / korak))
                t = np.linspace(0, 1, n, endpoint=False)[:, None]
                out.append(a + t * (b - a))
            out.append(xy[-1:])
    return np.vstack(out)


def raster(xy, x0, y1, res, w, h):
    img = np.zeros((h, w), np.float32)
    i = ((xy[:, 0] - x0) / res).astype(int)
    j = ((y1 - xy[:, 1]) / res).astype(int)
    ok = (i >= 0) & (i < w) & (j >= 0) & (j < h)
    np.add.at(img, (j[ok], i[ok]), 1.0)
    from scipy import ndimage
    img = ndimage.gaussian_filter(np.minimum(img, 3.0), 1.5)
    return img


def pocetni_pomak(src_m, ref, res=10.0):
    """src_m: točke lista u metrima (mjerilo, bez pomaka, y prema gore)."""
    x0, y0 = ref.min(0) - 3000
    x1, y1 = ref.max(0) + 3000
    w, h = int((x1 - x0) / res) + 1, int((y1 - y0) / res) + 1
    R = raster(ref, x0, y1, res, w, h)
    sx0, sy0 = src_m.min(0)
    sx1, sy1 = src_m.max(0)
    sw, sh = int((sx1 - sx0) / res) + 1, int((sy1 - sy0) / res) + 1
    S = raster(src_m, sx0, sy1, res, sw, sh)
    S = S - S.mean()
    Rz = R - R.mean()
    H, W = sh + h, sw + w
    c = np.fft.irfft2(np.conj(np.fft.rfft2(S, (H, W))) * np.fft.rfft2(Rz, (H, W)), (H, W))
    j, i = np.unravel_index(np.argmax(c), c.shape)
    if j > H // 2:
        j -= H
    if i > W // 2:
        i -= W
    # gornji lijevi kut S (sx0, sy1) leži na (x0 + i*res, y1 - j*res)
    tE = x0 + i * res - sx0
    tN = (y1 - j * res) - sy1
    return tE, tN, float(c.max() / (np.abs(c).mean() + 1e-9))


SLICNOST = False   # True: sličnosna transformacija (mjerilo, zakret, pomak) umjesto afine


def fit_affine(src, dst):
    if SLICNOST:
        ps = src - src.mean(0)
        qs = dst - dst.mean(0)
        nn = (ps ** 2).sum()
        a = ((ps * qs).sum()) / nn
        b = (ps[:, 0] * qs[:, 1] - ps[:, 1] * qs[:, 0]).sum() / nn
        L = np.array([[a, -b], [b, a]])
        t = dst.mean(0) - L @ src.mean(0)
        return np.c_[L, t]
    A = np.c_[src, np.ones(len(src))]
    cx, *_ = np.linalg.lstsq(A, dst[:, 0], rcond=None)
    cy, *_ = np.linalg.lstsq(A, dst[:, 1], rcond=None)
    return np.array([[cx[0], cx[1], cx[2]], [cy[0], cy[1], cy[2]]])


def primijeni(T, p):
    return p @ T[:, :2].T + T[:, 2]


def icp(parovi, T0, iteracije=40):
    """parovi: lista (src_pt, kdtree, ref_xy) ; zajednička afina."""
    T = T0.copy()
    prag = 80.0
    for it in range(iteracije):
        S, D = [], []
        for src, tree, ref in parovi:
            P = primijeni(T, src)
            d, k = tree.query(P, distance_upper_bound=prag)
            ok = np.isfinite(d)
            S.append(src[ok])
            D.append(ref[k[ok]])
        S = np.vstack(S)
        D = np.vstack(D)
        if len(S) < 20:
            break
        Tn = fit_affine(S, D)
        r = np.hypot(*(primijeni(Tn, S) - D).T)
        med = np.median(r)
        promjena = np.abs(primijeni(Tn, S) - primijeni(T, S)).max()
        T = Tn
        prag = max(3 * 1.4826 * med, 4.0) if it > 3 else prag * 0.7
        if promjena < 0.01 and it > 6:
            break
    return T


def reziduali(T, src, tree, ref, prag):
    d, k = tree.query(primijeni(T, src), distance_upper_bound=prag)
    ok = np.isfinite(d)
    return d[ok], ok.mean()


def opis(T):
    a, b, tE = T[0]
    c, d, tN = T[1]
    return dict(a=a, b=b, tE=tE, c=c, d=d, tN=tN, mjerilo_x=float(np.hypot(a, c)), mjerilo_y=float(np.hypot(b, d)),
                rotacija_deg=float(np.degrees(np.arctan2(c, a))),
                smik_deg=float(np.degrees(np.arctan2(b, d)) + np.degrees(np.arctan2(c, a))))


def main():
    pkl, nazivnik, izlaz = sys.argv[1], float(sys.argv[2]), sys.argv[3]
    args = sys.argv[4:]
    parovi_def = []
    rot = 0.0
    init = None
    k = 0
    while k < len(args):
        if args[k] == '--par':
            parovi_def.append((args[k + 1].split(';'), args[k + 2]))
            k += 3
        elif args[k] == '--rot':      # zakret osi stranice prema osi E (° CCW); za /Rotate 270 -> 90
            rot = float(args[k + 1])
            k += 2
        elif args[k] == '--slicnost':
            global SLICNOST
            SLICNOST = True
            k += 1
        elif args[k] == '--init':     # a,b,tE,c,d,tN poznate približne transformacije
            v = [float(x) for x in args[k + 1].split(',')]
            init = np.array([[v[0], v[1], v[2]], [v[3], v[4], v[5]]])
            k += 2
        else:
            k += 1
    d = pickle.load(open(pkl, 'rb'))
    crt = d['crtanja']
    s0 = 0.0254 / INCH_PT * nazivnik   # m po pt
    parovi = []
    for slojevi, ref_path in parovi_def:
        src = tocke_sloja(crt, set(slojevi), korak=1.0)
        ref = ref_tocke(ref_path, 1.0)
        print(f'{slojevi} -> {ref_path.split("/")[-1]}: točaka lista {len(src)}, reference {len(ref)}')
        parovi.append((src, cKDTree(ref), ref))
    if init is not None:
        T0 = init
        print('početna transformacija zadana (--init)')
    else:
        # početni pomak iz svih parova zajedno (nazivno mjerilo, zadani zakret)
        th = np.radians(rot)
        L0 = s0 * np.array([[np.cos(th), -np.sin(th)], [np.sin(th), np.cos(th)]])
        src_all = np.vstack([p[0] for p in parovi]) @ L0.T
        ref_all = np.vstack([p[2] for p in parovi])
        tE, tN, q = pocetni_pomak(src_all, ref_all)
        print(f'početni pomak tE={tE:.1f} tN={tN:.1f} (kvaliteta vrha {q:.1f}, zakret {rot}°)')
        T0 = np.c_[L0, [tE, tN]]
    T = icp(parovi, T0)
    out = dict(list=d['meta']['pdf'], nazivnik=nazivnik, model='slicnost' if SLICNOST else 'afina',
               oblik='E = a*x + b*y + tE ; N = c*x + d*y + tN (x, y = pt stranice PDF-a, y prema gore)',
               zajednicka=opis(T), mreze=[])
    print('zajednička:', {k_: round(v, 5) for k_, v in opis(T).items()})
    for (slojevi, ref_path), (src, tree, ref) in zip(parovi_def, parovi):
        r, pokriv = reziduali(T, src, tree, ref, 25.0)
        Ti = icp([(src, tree, ref)], T)
        ri, pokr_i = reziduali(Ti, src, tree, ref, 25.0)
        # razlika transformacija na uglovima okvira lista
        box = np.array([[src[:, 0].min(), src[:, 1].min()], [src[:, 0].max(), src[:, 1].min()],
                        [src[:, 0].max(), src[:, 1].max()], [src[:, 0].min(), src[:, 1].max()]])
        diff = np.hypot(*(primijeni(T, box) - primijeni(Ti, box)).T)
        m = dict(slojevi=slojevi, referenca=ref_path.split('/')[-1],
                 zajednicka_rez_medijan_m=float(np.median(r)), zajednicka_rez_p90_m=float(np.percentile(r, 90)),
                 udio_unutar_25m=float(pokriv),
                 vlastita=opis(Ti), vlastita_rez_medijan_m=float(np.median(ri)),
                 razlika_na_uglovima_m=[float(v) for v in diff])
        out['mreze'].append(m)
        print(f'  {slojevi[0][:40]}: zajednička medijan {np.median(r):.2f} m p90 {np.percentile(r, 90):.2f} m, '
              f'unutar 25 m {pokriv * 100:.0f} % | vlastita medijan {np.median(ri):.2f} m, '
              f'razlika na uglovima {np.round(diff, 1)} m')
        print('     vlastita:', {k_: round(v, 5) for k_, v in opis(Ti).items()})
    json.dump(out, open(izlaz, 'w'), indent=1)


if __name__ == '__main__':
    main()
