# -*- coding: utf-8 -*-
"""Georeferenciranje lista plana (stranica PDF-a, pt) u HTRS96/TM (EPSG:3765) preko zgrada na rasterskoj podlozi.

Rasterska podloga lista (npr. HOK u mjerilu plana) nosi tlocrte zgrada; uspoređuju se sa slojem zgrada poznatih
koordinata (EPSG:3765):
  1. grubo: unakrsna korelacija (FFT) na četverostruko grubljoj mreži uz poznato mjerilo i sjever gore,
  2. fino: lokalne korelacije po pločicama u punoj razlučivosti -> parovi točaka,
  3. afina transformacija stranica -> EPSG:3765 metodom najmanjih kvadrata uz
     odbacivanje odstupanja (> 3 sigme), izvještaj o rezidualima.
Alternativa kad list ima ucrtane mreže poznatih koordinata: georef_mreze.py (u pravilu točnije).

Upotreba: python georef_zgrade.py <dir_s_npy> <oznaka_lista> <zgrade.gpkg> <izlaz.json> [--slika Xop2] [--mjerilo 10000]
  --slika    ime rasterske slike podloge u PDF-u (vidi ispis pdf_slojevi.py; zadano Xop2)
  --mjerilo  nazivnik mjerila lista (zadano 10000)
"""
import json
import pickle
import sys

import numpy as np
import pyogrio
import shapely
from PIL import Image, ImageDraw
from scipy import ndimage

PT_M = 0.0254 / 72 * 10000  # 1 pt na listu u metrima; zadano za 1:10 000 (3,5278 m), mijenja opcija --mjerilo
SLIKA = 'Xop2'               # ime rasterske slike podloge u PDF-u; mijenja opcija --slika


def ucitaj_hok(d, oz):
    idx = np.load(f'{d}/{oz}_{SLIKA}_idx.npy')
    pal = np.load(f'{d}/{oz}_{SLIKA}_pal.npy')
    sm = np.load(f'{d}/{oz}_{SLIKA}_smask.npy')
    meta = pickle.load(open(f'{d}/{oz}.pkl', 'rb'))
    m = [s for s in meta['slike'] if s['ime'] == SLIKA][0]['m']
    gray = pal[idx].astype(np.float32).mean(axis=2)
    dark = (255.0 - gray) / 255.0
    dark[sm == 0] = 0
    return dark, m


def gradjevnost(dark, k):
    """Mapa 'zgrada': gustoća tamnih piksela u prozoru k×k (linije i tekst slabije)."""
    dens = ndimage.uniform_filter(dark, k)
    return np.clip((dens - 0.28) / 0.3, 0, 1).astype(np.float32)


def rasteriziraj_zgrade(gpkg, e0, n1, res, w, h):
    df = pyogrio.read_dataframe(gpkg)
    polys = shapely.get_parts(shapely.polygonize(df.geometry.values))
    img = Image.new('L', (w, h), 0)
    dr = ImageDraw.Draw(img)
    n = 0
    for p in polys:
        if p.area < 15:
            continue
        xy = np.asarray(p.exterior.coords)
        px = (xy[:, 0] - e0) / res
        py = (n1 - xy[:, 1]) / res
        dr.polygon(list(zip(px.tolist(), py.tolist())), fill=255)
        n += 1
    return np.asarray(img, dtype=np.float32) / 255.0, n


def xcorr(a, b):
    """Unakrsna korelacija: pomak (dy, dx) lijepljenja a u b (a manji)."""
    a = a - a.mean()
    b = b - b.mean()
    H = a.shape[0] + b.shape[0]
    W = a.shape[1] + b.shape[1]
    fa = np.fft.rfft2(a, (H, W))
    fb = np.fft.rfft2(b, (H, W))
    c = np.fft.irfft2(np.conj(fa) * fb, (H, W))
    return c


def ncc_vrh(tile, win):
    """Normalizirana korelacija pločice unutar prozora (valid), subpikselni vrh."""
    th, tw = tile.shape
    t = tile - tile.mean()
    tn = np.sqrt((t * t).sum())
    if tn < 1e-6:
        return None
    H = win.shape[0] + th
    W = win.shape[1] + tw
    c = np.fft.irfft2(np.conj(np.fft.rfft2(t, (H, W))) * np.fft.rfft2(win, (H, W)), (H, W))
    vh = win.shape[0] - th + 1
    vw = win.shape[1] - tw + 1
    c = c[:vh, :vw]
    # lokalna norma prozora
    s1 = ndimage.uniform_filter(win, (th, tw), mode='constant') * th * tw
    s2 = ndimage.uniform_filter(win * win, (th, tw), mode='constant') * th * tw
    oy, ox = th // 2, tw // 2
    s1 = s1[oy:oy + vh, ox:ox + vw]
    s2 = s2[oy:oy + vh, ox:ox + vw]
    var = np.maximum(s2 - s1 * s1 / (th * tw), 1e-9)
    ncc = c / (tn * np.sqrt(var))
    j, i = np.unravel_index(np.argmax(ncc), ncc.shape)
    best = ncc[j, i]
    srt = np.sort(ncc.ravel())
    second = srt[-50] if srt.size > 50 else srt[0]
    # subpiksel (parabola)
    def par(f0, f1, f2):
        d = f0 - 2 * f1 + f2
        return 0.0 if abs(d) < 1e-12 else 0.5 * (f0 - f2) / d
    dy = par(ncc[j - 1, i], best, ncc[j + 1, i]) if 0 < j < vh - 1 else 0.0
    dx = par(ncc[j, i - 1], best, ncc[j, i + 1]) if 0 < i < vw - 1 else 0.0
    return j + dy, i + dx, float(best), float(second)


def fit_affine(src, dst, w=None):
    A = np.c_[src, np.ones(len(src))]
    if w is None:
        w = np.ones(len(src))
    W = np.sqrt(w)[:, None]
    cx, *_ = np.linalg.lstsq(A * W, dst[:, 0] * W[:, 0], rcond=None)
    cy, *_ = np.linalg.lstsq(A * W, dst[:, 1] * W[:, 0], rcond=None)
    return cx, cy


def main():
    global PT_M, SLIKA
    a = sys.argv
    if '--slika' in a:
        i = a.index('--slika'); SLIKA = a[i + 1]; del a[i:i + 2]
    if '--mjerilo' in a:
        i = a.index('--mjerilo'); PT_M = 0.0254 / 72 * float(a[i + 1]); del a[i:i + 2]
    d, oz, gpkg, izlaz = sys.argv[1:5]
    dark, m = ucitaj_hok(d, oz)
    H, W = dark.shape
    # piksel podloge (i, j) -> stranica (pt)
    def pix2page(i, j):
        return m[4] + (i + 0.5) / W * m[0], m[5] + (1 - (j + 0.5) / H) * m[3]
    res1 = m[0] / W * PT_M   # m/px na terenu uz nazivno mjerilo lista
    print('rezolucija podloge', round(res1, 4), 'm/px', 'dimenzije', W, H)

    bmap = gradjevnost(dark, 5)
    # svijet: okvir referentnih zgrada s rubom
    info = pyogrio.read_info(gpkg)
    e0, n0, e1, n1 = info['total_bounds']
    e0 -= 1500; n0 -= 1500; e1 += 1500; n1 += 1500
    wW = int((e1 - e0) / res1) + 1
    wH = int((n1 - n0) / res1) + 1
    zgr, nz = rasterizirati = rasteriziraj_zgrade(gpkg, e0, n1, res1, wW, wH)
    print('zgrada (poligona)', nz, 'raster svijeta', wW, wH)

    # 1) grubo na 4× rjeđoj mreži
    f = 4
    def blok(a):
        h, w = a.shape[0] // f * f, a.shape[1] // f * f
        return a[:h, :w].reshape(h // f, f, w // f, f).mean(axis=(1, 3))
    A = blok(bmap)
    B = blok(zgr)
    c = xcorr(A, B)
    jy, ix = np.unravel_index(np.argmax(c), c.shape)
    print('grubi vrh', jy, ix, 'vrijednost', round(float(c[jy, ix]), 1), 'medijan', round(float(np.median(c)), 2))
    # gornji lijevi kut A u B (mreža f): (jy, ix) -> svijet
    E_tl = e0 + ix * f * res1
    N_tl = n1 - jy * f * res1
    # početna transformacija: piksel HOK (i,j) -> svijet
    def hok2w0(i, j):
        return E_tl + i * res1, N_tl - j * res1

    # 2) fino: pločice
    T = 200        # pločica 254 m
    M = 48         # rub pretrage ±61 m
    pairs = []
    for j0 in range(0, H - T, T // 2):
        for i0 in range(0, W - T, T // 2):
            tile = bmap[j0:j0 + T, i0:i0 + T]
            if tile.mean() < 0.04:
                continue
            Ec, Nc = hok2w0(i0, j0)
            wi = int(round((Ec - e0) / res1)) - M
            wj = int(round((n1 - Nc) / res1)) - M
            if wi < 0 or wj < 0 or wi + T + 2 * M > wW or wj + T + 2 * M > wH:
                continue
            win = zgr[wj:wj + T + 2 * M, wi:wi + T + 2 * M]
            if win.mean() < 0.03:
                continue
            r = ncc_vrh(tile, win)
            if r is None:
                continue
            py_, px_, best, second = r
            if best < 0.25:
                continue
            # središte pločice
            ci, cj = i0 + T / 2, j0 + T / 2
            Ew = e0 + (wi + px_ + T / 2) * res1
            Nw = n1 - (wj + py_ + T / 2) * res1
            pairs.append((ci, cj, Ew, Nw, best, best - second))
    P = np.array(pairs)
    print('parova', len(P))
    src = np.array([pix2page(i, j) for i, j in P[:, :2]])
    dst = P[:, 2:4]
    wts = np.clip(P[:, 4], 0.05, 1) ** 2
    keep = np.ones(len(P), bool)
    for it in range(6):
        cx, cy = fit_affine(src[keep], dst[keep], wts[keep])
        pred = np.c_[src @ cx[:2] + cx[2], src @ cy[:2] + cy[2]]
        r = np.hypot(*(pred - dst).T)
        s = np.median(r[keep]) * 1.4826
        nk = r < max(3 * s, 3.0)
        print(f'  iteracija {it}: zadržano {keep.sum()} medijan reziduala {np.median(r[keep]):.2f} m, RMS {np.sqrt((r[keep]**2).mean()):.2f} m')
        if (nk == keep).all():
            break
        keep = nk
    a, b, tE = cx
    c_, d_, tN = cy
    sx = np.hypot(a, c_)
    sy = np.hypot(b, d_)
    rot = np.degrees(np.arctan2(c_, a))
    skew = np.degrees(np.arctan2(b, d_)) + rot
    print(f'afina: E = {a:.6f}·x + {b:.6f}·y + {tE:.3f} ; N = {c_:.6f}·x + {d_:.6f}·y + {tN:.3f}')
    print(f'mjerilo x {sx:.5f} m/pt, y {sy:.5f} m/pt (nazivno {PT_M:.5f}), rotacija {rot:.4f}°, smik {skew:.4f}°')
    out = dict(list=oz, oblik='E = a*x + b*y + tE ; N = c*x + d*y + tN (x, y = pt stranice PDF-a, y prema gore)',
               a=a, b=b, tE=tE, c=c_, d=d_, tN=tN, mjerilo_x=sx, mjerilo_y=sy, rotacija_deg=rot, smik_deg=skew,
               parova=int(len(P)), zadrzano=int(keep.sum()),
               rezidual_medijan_m=float(np.median(r[keep])), rezidual_rms_m=float(np.sqrt((r[keep] ** 2).mean())),
               rezidual_p95_m=float(np.percentile(r[keep], 95)),
               parovi=[dict(x=float(sx_), y=float(sy_), E=float(E), N=float(N), ncc=float(q), r=float(rr), ok=bool(k))
                       for (sx_, sy_), (E, N), q, rr, k in zip(src, dst, P[:, 4], r, keep)])
    json.dump(out, open(izlaz, 'w'), indent=1)


if __name__ == '__main__':
    main()
