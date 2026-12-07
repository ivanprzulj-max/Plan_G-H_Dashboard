# -*- coding: utf-8 -*-
"""Podloge karte: rasteri iz listova planova i vanjske georeferencirane slike, preuzorkovani u pikselski prostor
karte dashboarda (sjever gore).

Popis podloga zadaje modul karte grada (karta_grada.py, PODLOGE). Vrste:
  'slika'    jedna rasterska slika podloge na listu plana (npr. podloga u mjerilu plana) → siva PNG s prozirnošću
  'mozaik'   više ploča rasterske podloge na listu (npr. topografska karta u pločama) → JPEG u boji
  'georef'   vanjska slika s datotekom položaja (.jgw / .pgw; world file) u zadanom koordinatnom sustavu → JPEG

Upotreba: python podloge.py <radni_dir> <mapa podataka grada> --grad <karta_grada.py>
Izlaz: <mapa podataka>/karta/<izlaz iz popisa> i <mapa podataka>/karta/podloge.json (položaj slika u pikselima karte).
"""
import json
import os
import pickle
import sys

import numpy as np
from PIL import Image
from pyproj import Transformer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pp_zajednicko import G, LISTOVI, RES, X0, Y1  # noqa: E402

Image.MAX_IMAGE_PIXELS = None


def inverz(radni, oznaka):
    L = LISTOVI[oznaka]
    t = json.load(open(os.path.join(radni, L['georef'])))['zajednicka']
    A = np.array([[t['a'], t['b']], [t['c'], t['d']]])
    Ai = np.linalg.inv(A)
    tt = np.array([t['tE'], t['tN']])
    px, py = L.get('pomak', (0.0, 0.0))

    def f(E, N):
        xy = np.stack([E - tt[0], N - tt[1]], axis=-1) @ Ai.T
        return xy[..., 0] - px, xy[..., 1] - py

    def fw(x, y):
        x = np.asarray(x) + px
        y = np.asarray(y) + py
        return A[0, 0] * x + A[0, 1] * y + tt[0], A[1, 0] * x + A[1, 1] * y + tt[1]
    return f, fw


def platno(e0, n0, e1, n1, korak_px):
    """Mreža središta piksela platna (pikseli karte), poravnata na mrežu karte."""
    px0 = np.floor((e0 - X0) / RES / korak_px) * korak_px
    py0 = np.floor((Y1 - n1) / RES / korak_px) * korak_px
    px1 = np.ceil((e1 - X0) / RES / korak_px) * korak_px
    py1 = np.ceil((Y1 - n0) / RES / korak_px) * korak_px
    w = int(round((px1 - px0) / korak_px))
    h = int(round((py1 - py0) / korak_px))
    ii, jj = np.meshgrid(np.arange(w), np.arange(h))
    PX = px0 + (ii + 0.5) * korak_px
    PY = py0 + (jj + 0.5) * korak_px
    return PX, PY, dict(x=round(float(px0), 3), y=round(float(py0), 3), w=round(float(px1 - px0), 3), h=round(float(py1 - py0), 3))


def bilinearno(img, r, c):
    H, W = img.shape[:2]
    r = np.clip(r, 0, H - 1.001)
    c = np.clip(c, 0, W - 1.001)
    r0 = np.floor(r).astype(int)
    c0 = np.floor(c).astype(int)
    fr = (r - r0)[..., None] if img.ndim == 3 else r - r0
    fc = (c - c0)[..., None] if img.ndim == 3 else c - c0
    a = img[r0, c0]
    b = img[r0, c0 + 1]
    cc = img[r0 + 1, c0]
    d = img[r0 + 1, c0 + 1]
    return (a * (1 - fc) + b * fc) * (1 - fr) + (cc * (1 - fc) + d * fc) * fr


def opis(p, pol, out_dir, korak):
    path = os.path.join(out_dir, 'karta', p['izlaz'])
    return dict(id=p['id'], naziv=p['naziv'], src='karta/' + p['izlaz'], **pol, rez_m=round(RES * korak, 2), kb=os.path.getsize(path) // 1024,
                zadano=bool(p.get('zadano')), foto=bool(p.get('foto')))


def iz_slike(radni, out_dir, p):
    """Jedna rasterska slika podloge na listu → siva slika s prozirnošću (tamno = sadržaj)."""
    lst, slika, korak = p['list'], p.get('slika', 'Xop2'), float(p.get('korak_px', 1 / 3))
    base = os.path.join(radni, f'{lst}_{slika}')
    nema = [e for e in ('_idx.npy', '_pal.npy', '_smask.npy') if not os.path.exists(base + e)]
    if nema:
        raise SystemExit(f'PODLOGE „{p["id"]}”: u radnoj mapi nema datoteke {lst}_{slika}{nema[0]}. Ili slika „{slika}” na listu {lst} nije '
                         f'indeksirana slika s maskom (provjerite „slika” u modulu grada), ili je radna mapa nepotpuna — tada ponovite '
                         f'izvlačenje slojeva: izgradi_kartu.py … --od slojevi --listovi {lst}')
    idx = np.load(base + '_idx.npy')
    pal = np.load(base + '_pal.npy')
    sm = np.load(base + '_smask.npy')
    m = [s for s in pickle.load(open(os.path.join(radni, lst + '.pkl'), 'rb'))['slike'] if s['ime'] == slika][0]['m']
    tam = (255.0 - pal[idx].astype(np.float32).mean(axis=2)) / 255.0
    tam[sm == 0] = 0
    H, W = tam.shape
    tam2 = tam[:H // 2 * 2, :W // 2 * 2].reshape(H // 2, 2, W // 2, 2).mean(axis=(1, 3))
    vid = (sm[:H // 2 * 2, :W // 2 * 2].reshape(H // 2, 2, W // 2, 2).max(axis=(1, 3)) > 0).astype(np.float32)
    f, fw = inverz(radni, lst)
    x0, y0, x1, y1 = m[4], m[5], m[4] + m[0], m[5] + m[3]
    E, N = fw([x0, x1, x1, x0], [y0, y0, y1, y1])
    PX, PY, pol = platno(E.min(), N.min(), E.max(), N.max(), korak)
    x, y = f(X0 + PX * RES, Y1 - PY * RES)
    c = (x - m[4]) / m[0] * (W // 2) - 0.5
    r = (1 - (y - m[5]) / m[3]) * (H // 2) - 0.5
    unutra = (c >= 0) & (c <= W // 2 - 1) & (r >= 0) & (r <= H // 2 - 1)
    a = bilinearno(tam2, r, c) * bilinearno(vid, r, c)
    a[~unutra] = 0
    a = np.clip(a * 1.25, 0, 1)
    a = np.round(a * 15) * 17          # 16 razina prozirnosti
    out = np.zeros(a.shape + (2,), np.uint8)
    out[..., 1] = a.astype(np.uint8)
    Image.fromarray(out, 'LA').save(os.path.join(out_dir, 'karta', p['izlaz']), optimize=True)
    return opis(p, pol, out_dir, korak)


def iz_mozaika(radni, out_dir, p):
    """Ploče rasterske podloge na listu (slike u zadanom CAD sloju, veće od 1 Mpx) → jedna slika u boji."""
    lst, korak, k = p['list'], float(p.get('korak_px', 1.5)), int(p.get('usrednjavanje', 3))
    D = pickle.load(open(os.path.join(radni, lst + '.pkl'), 'rb'))
    ploce = [s for s in D['slike'] if (not p.get('sloj') or s['sloj'] == p['sloj']) and s['w'] * s['h'] > 1_000_000]
    f, fw = inverz(radni, lst)
    ok = LISTOVI[lst]['okvir']
    E, N = fw([ok[0], ok[2], ok[2], ok[0]], [ok[1], ok[1], ok[3], ok[3]])
    PX, PY, pol = platno(E.min(), N.min(), E.max(), N.max(), korak)
    x, y = f(X0 + PX * RES, Y1 - PY * RES)
    out = np.full(PX.shape + (3,), 255, np.float32)
    spremljene = (D.get('meta') or {}).get('slike_spremljene') or {}
    upotrijebljeno = 0
    for s in ploce:
        base = os.path.join(radni, f'{lst}_{s["ime"]}')
        if not os.path.exists(base + '_idx.npy'):
            if spremljene.get(s['ime'], {}).get('vrsta') == 'indexed':   # izvlačenje ju je spremilo, a u mapi je nema
                raise SystemExit(f'PODLOGE „{p["id"]}”: u radnoj mapi nema datoteke {lst}_{s["ime"]}_idx.npy koja pripada uz {lst}.pkl — radna mapa '
                                 f'je nepotpuna. Ponovite izvlačenje slojeva: izgradi_kartu.py … --od slojevi --listovi {lst}')
            continue
        idx = np.load(base + '_idx.npy')
        pal = np.load(base + '_pal.npy').astype(np.float32)
        img = pal[idx]
        H, W = idx.shape
        m = s['m']
        c = (x - m[4]) / m[0] * W - 0.5
        r = (1 - (y - m[5]) / m[3]) * H - 0.5
        sel = (c >= 0) & (c <= W - 1) & (r >= 0) & (r <= H - 1)
        if not sel.any():
            continue
        # piksel karte pokriva više piksela ploče: prosjek k×k susjeda prije uzorkovanja
        h2, w2 = H // k, W // k
        sm_img = img[:h2 * k, :w2 * k].reshape(h2, k, w2, k, 3).mean(axis=(1, 3))
        out[sel] = bilinearno(sm_img, r[sel] / k, c[sel] / k)
        upotrijebljeno += 1
    if not upotrijebljeno:
        raise SystemExit(f'PODLOGE „{p["id"]}”: na listu {lst} nema nijedne indeksirane ploče veće od 1 Mpx'
                         + (f' u sloju „{p["sloj"]}”' if p.get('sloj') else '') + ' unutar okvira karte — provjerite „list” i „sloj” u modulu grada.')
    # izvan okvira karte bijelo
    Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), 'RGB').save(os.path.join(out_dir, 'karta', p['izlaz']), quality=int(p.get('kvaliteta', 72)),
                                                                        optimize=True, progressive=True)
    return opis(p, pol, out_dir, korak)


def iz_georef_slike(out_dir, p):
    """Vanjska slika s datotekom položaja (world file) u koordinatnom sustavu p['epsg'] (zadano 3857)."""
    korak, epsg = float(p.get('korak_px', 0.5)), int(p.get('epsg', 3857))
    a, d_, b, e, c, f0 = [float(v) for v in open(p['polozaj']).read().split()]
    img = np.asarray(Image.open(p['slika_datoteka']).convert('RGB')).astype(np.float32)
    H, W = img.shape[:2]
    iz = Transformer.from_crs(3765, epsg, always_xy=True)
    u = Transformer.from_crs(epsg, 3765, always_xy=True)
    xs = c + np.array([0, W, W, 0]) * a
    ys = f0 + np.array([0, 0, H, H]) * e
    E, N = u.transform(xs, ys)
    PX, PY, pol = platno(min(E), min(N), max(E), max(N), korak)
    X, Y = iz.transform(X0 + PX * RES, Y1 - PY * RES)
    cc = (X - c) / a - 0.5
    rr = (Y - f0) / e - 0.5
    out = bilinearno(img, rr, cc)
    out[(cc < 0) | (cc > W - 1) | (rr < 0) | (rr > H - 1)] = 255
    Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), 'RGB').save(os.path.join(out_dir, 'karta', p['izlaz']), quality=int(p.get('kvaliteta', 74)),
                                                                        optimize=True, progressive=True)
    return opis(p, pol, out_dir, korak)


def main():
    radni, out_dir = sys.argv[1:3]
    os.makedirs(os.path.join(out_dir, 'karta'), exist_ok=True)
    pod = []
    for p in getattr(G, 'PODLOGE', []):
        if p['vrsta'] == 'slika':
            pod.append(iz_slike(radni, out_dir, p))
        elif p['vrsta'] == 'mozaik':
            pod.append(iz_mozaika(radni, out_dir, p))
        elif p['vrsta'] == 'georef':
            pod.append(iz_georef_slike(out_dir, p))
        else:
            raise SystemExit(f'PODLOGE: nepoznata vrsta {p["vrsta"]!r} (slika / mozaik / georef).')
    json.dump(pod, open(os.path.join(out_dir, 'karta', 'podloge.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for p in pod:
        print(p)


if __name__ == '__main__':
    main()
