# -*- coding: utf-8 -*-
"""Sloj s već georeferenciranog lista kao referenca za georeferenciranje drugog plana.

Primjer: granica obuhvata GUP-a ucrtana je i na listovima GUP-a i na listovima plana šireg područja. Kad je GUP
georeferenciran (georef_mreze.py), točke njegove granice u EPSG:3765 služe kao jedna od referentnih „mreža” za
georeferenciranje drugog plana:

  python sloj_u_referencu.py <radni>/<LIST>.pkl <georef lista.json> "<CAD sloj>[;<CAD sloj 2>]" <izlaz.geojson>

Izlaz je GeoJSON (MultiPoint, EPSG:3765) s vrhovima svih crtanja zadanih slojeva; predaje se skripti
georef_mreze.py kao referenca (--par "<sloj na drugom planu>" <izlaz.geojson>).
"""
import json
import pickle
import sys

import numpy as np


def main():
    if len(sys.argv) < 5:
        raise SystemExit(__doc__)
    pkl, georef, slojevi, izlaz = sys.argv[1], sys.argv[2], set(sys.argv[3].split(';')), sys.argv[4]
    T = json.load(open(georef))['zajednicka']
    d = pickle.load(open(pkl, 'rb'))
    pts = []
    for c in d['crtanja']:
        if c['sloj'] in slojevi:
            for _, p in c['sub']:
                pts.extend(p)
    if not pts:
        nazivi = sorted({c['sloj'] for c in d['crtanja']})
        raise SystemExit(f'Na listu nema crtanja u slojevima {sorted(slojevi)}. Slojevi lista: {nazivi}')
    P = np.array(pts, float)
    E = T['a'] * P[:, 0] + T['b'] * P[:, 1] + T['tE']
    N = T['c'] * P[:, 0] + T['d'] * P[:, 1] + T['tN']
    fc = dict(type='FeatureCollection', crs=dict(type='name', properties=dict(name='urn:ogc:def:crs:EPSG::3765')),
              features=[dict(type='Feature', properties={}, geometry=dict(type='MultiPoint', coordinates=np.c_[E, N].round(2).tolist()))])
    json.dump(fc, open(izlaz, 'w'))
    print(f'{len(P)} točaka iz slojeva {sorted(slojevi)}: E {E.min():.0f}–{E.max():.0f}, N {N.min():.0f}–{N.max():.0f} → {izlaz}')


if __name__ == '__main__':
    main()
