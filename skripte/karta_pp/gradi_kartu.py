# -*- coding: utf-8 -*-
"""Gradi podatke karte prostornih planova za dashboard i GIS.

Ulaz:  <radni>/pov_<list>.pkl (povrsine.py), georef_*.json, slojevi mjera grada (lokacije, trase, zone; karta_grada.py)
Izlaz: <podaci>/karta/pp_index.json       katalog slojeva, razine, preklop s mjerama, podrijetlo
       <podaci>/karta/pp_<list>.json      putanje slojeva u pikselskom prostoru karte (lijeno učitavanje)
       <podaci>/karta/pp_ogranicenja.json unije po razini, slojevi ograničenja, isticanje presjeka s mjerama
       <gis>/PP_slojevi.gpkg, PP_ogranicenja.gpkg, PP_preklop_mjere.csv (EPSG:3765)

Sve gradsko (listovi, katalog slojeva i razine ograničenja, nazivi planova, slojevi mjera) zadaje modul karte grada.
Razine ograničenja su prijedlog [P] dok ih ne potvrdi pravna analiza; sloj koji nedostaje navodi se u NEDOSTAJE,
ne ucrtava se okvirno.

Upotreba: python gradi_kartu.py <radni_dir> <mapa podataka grada> <gis_dir> --grad <karta_grada.py>
"""
import datetime
import json
import os
import pickle
import sys

import numpy as np
import pyogrio
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from povrsine import samo_poligoni, unija  # noqa: E402
from pp_zajednicko import (G, LISTOVI, NAZIVI, PLANOVI, RAZINE, RAZINE_OPIS, RES, SKUPINE_REDOSLIJED, X0, Y1, transformacija,  # noqa: E402
                           u_piksele)


def f10(v):
    neg = v < 0
    v = abs(int(v))
    i, f = divmod(v, 10)
    return ('-' if neg else '') + (f'{i}.{f}' if f else f'{i}')


def prsten(xy, zatvoren):
    r = np.round(u_piksele(xy) * 10).astype(np.int64)
    if len(r) > 1:
        r = r[np.r_[True, np.any(np.diff(r, axis=0) != 0, axis=1)]]
    if zatvoren and len(r) > 1 and (r[0] == r[-1]).all():
        r = r[:-1]
    if len(r) < (3 if zatvoren else 2):
        return ''
    dd = np.diff(r, axis=0)
    return f'M{f10(r[0, 0])},{f10(r[0, 1])}l' + ' '.join(f'{f10(a)},{f10(b)}' for a, b in dd) + ('z' if zatvoren else '')


def putanja(g, tol):
    if g is None or g.is_empty:
        return ''
    g = shapely.simplify(g, tol, preserve_topology=True)
    out = []
    for p in shapely.get_parts(g):
        if p.geom_type == 'Polygon':
            out.append(prsten(np.asarray(p.exterior.coords), True))
            out.extend(prsten(np.asarray(r.coords), True) for r in p.interiors)
        elif p.geom_type == 'LineString':
            out.append(prsten(np.asarray(p.coords), False))
        elif p.geom_type in ('MultiPolygon', 'MultiLineString', 'GeometryCollection'):
            out.append(putanja(p, 0))
    return ''.join(out)


def bbox_px(g):
    if g is None or g.is_empty:
        return None
    x0, y0, x1, y1 = shapely.bounds(g)
    return [round((x0 - X0) / RES, 1), round((Y1 - y1) / RES, 1), round((x1 - X0) / RES, 1), round((Y1 - y0) / RES, 1)]


def ucitaj_mjere():
    """Slojevi mjera grada (EPSG:3765): lokacije (točke; atributi mjera, naziv), trase (linije; mjera, naziv), zone (poligoni; zona)."""
    S = getattr(G, 'MJERE_SLOJEVI', {}) or {}
    rd = lambda k: pyogrio.read_dataframe(S[k]) if S.get(k) else None
    obj = []
    L2, L3, L4, L1 = rd('trase'), rd('zone'), rd('zone_uvjetne'), rd('lokacije')
    if L2 is not None:
        for _, r in L2.iterrows():
            obj.append(dict(mjera=str(r['mjera']), tip='trasa', naziv=f"Trasa {r['mjera']} — {r['naziv']}", g=r.geometry, mjera_iznos=r.geometry.length))
    if L3 is not None:
        for _, r in L3.iterrows():
            obj.append(dict(mjera='zone', tip='zona', naziv=f"Zona širenja — {r['zona']}", g=r.geometry, mjera_iznos=r.geometry.area))
    if L4 is not None:
        for _, r in L4.iterrows():
            obj.append(dict(mjera='zone_uvjetne', tip='zona', naziv=f"Uvjetna zona — {r['zona']}", g=r.geometry, mjera_iznos=r.geometry.area))
    if L1 is not None:
        for _, r in L1.iterrows():
            obj.append(dict(mjera=str(r['mjera']), tip='lokacija', naziv=f"{r['mjera']} — {r['naziv']}", g=r.geometry, mjera_iznos=0))
    return obj


def main():
    radni, podaci, gis = sys.argv[1:4]
    os.makedirs(os.path.join(podaci, 'karta'), exist_ok=True)
    os.makedirs(gis, exist_ok=True)
    # slojevi koje grad izvodi posebnim postupkom (npr. razdvajanje jednog CAD sloja na dvije kategorije): {(list, 'cad#oznaka'): dict(g=…, boja=…)}
    dodatni = G.dodatni_slojevi(radni) if hasattr(G, 'dodatni_slojevi') else {}
    katalog, geom_po_listu, ogr_slojevi = [], {}, []
    gis_p, gis_l = [], []
    for lst, L in LISTOVI.items():
        P = pickle.load(open(os.path.join(radni, f'pov_{lst}.pkl'), 'rb'))['slojevi']
        plan = L['plan']
        tol = float(PLANOVI[plan].get('tol', 1.0))
        geom_po_listu[lst] = {}
        stavke = []
        kandidati = [((lst, cad), z) for cad, z in P.items()] + [(kl, None) for kl in dodatni if kl[0] == lst]
        for kl, z in kandidati:
            if kl not in NAZIVI or NAZIVI[kl] is None:
                continue
            naziv, skupina = NAZIVI[kl]
            if z is None:
                dod = dodatni[kl]
                gp, gl, vr = dod['g'], None, dod.get('vrsta', 'p')
                boja = obrub = dod.get('boja', '#777777')
            else:
                vr = z['vrsta']
                gp = z['povrsina'] if vr == 'p' else z['prikaz_p']
                gl = z['prikaz_l']
                if vr == 'p' and gp is None:
                    gp = z['prikaz_p']
                boja = z.get('boja_maske') or z.get('boja_ispune') or z.get('boja_srafure') or z.get('boja_linije') or '#777777'
                obrub = z.get('boja_linije') or boja
            if (gp is None or gp.is_empty) and (gl is None or gl.is_empty):
                continue
            razina, obr = RAZINE.get(kl, (None, None))
            sid = f'{lst}__{len(stavke):02d}'
            ha = round(gp.area / 1e4, 1) if gp is not None and vr == 'p' else None
            km = round(gl.length / 1e3, 2) if gl is not None else None
            geom_po_listu[lst][sid] = {k: v for k, v in (('p', putanja(gp, tol)), ('l', putanja(gl, tol))) if v}
            stavke.append(dict(id=sid, list=lst, cad=kl[1], naziv=naziv, skupina=skupina, vrsta=vr, boja=boja, obrub=obrub,
                               razina=razina, obrazlozenje=obr, ha=ha, km=km, bbox=bbox_px(unija([gp, gl]))))
            if razina:
                ogr_g = gp if vr == 'p' else unija([gp, shapely.buffer(gl, 2.0) if gl is not None else None])
                if ogr_g is not None and not ogr_g.is_empty:
                    ogr_slojevi.append(dict(id=sid, list=lst, cad=kl[1], plan=plan, naziv=naziv, razina=razina, obrazlozenje=obr,
                                            vrsta=vr, g=samo_poligoni(ogr_g) if vr == 'p' else ogr_g))
            atr = dict(plan=plan, list=L['oznaka'], cad=kl[1], naziv=naziv, skupina=skupina, vrsta=vr,
                       razina=razina or '', obrazlozenje=obr or '', izvor=L.get('pdf', ''))
            if gp is not None and not gp.is_empty:
                gis_p.append(dict(atr, povrsina_ha=round(gp.area / 1e4, 2), geometry=shapely.make_valid(gp)))
            if gl is not None and not gl.is_empty:
                gis_l.append(dict(atr, duljina_km=round(gl.length / 1e3, 3), geometry=gl))
        stavke.sort(key=lambda s: (SKUPINE_REDOSLIJED.index(s['skupina']) if s['skupina'] in SKUPINE_REDOSLIJED else 99, s['naziv']))
        katalog.append(dict(id=lst, plan=plan, oznaka=L['oznaka'], naziv=L['naziv'], pdf=L.get('pdf', ''), slojevi=stavke))
        bez = sorted(cad for cad in P if (lst, cad) not in NAZIVI)
        print(f'{lst}: {len(stavke)} slojeva, {sum(len(v.get("p", "")) + len(v.get("l", "")) for v in geom_po_listu[lst].values()) / 1e6:.2f} MB putanja'
              + (f'; slojevi PDF-a kojih nema u katalogu (NAZIVI): {bez}' if bez else ''))

    # ---------- ograničenja po razini
    razine = {}
    for rz in ('zabrana', 'uvjet', 'preporuka', 'prilika'):
        gg = [o['g'] for o in ogr_slojevi if o['razina'] == rz]
        razine[rz] = unija([g if g.geom_type in ('Polygon', 'MultiPolygon') else shapely.buffer(g, 3.0) for g in gg])
    # ---------- preklop s mjerama
    mjere = ucitaj_mjere()
    bez_dosljednosti = set(getattr(G, 'DOSLJEDNOST_BEZ', ()))     # slojevi „prilika” s vlastitom provjerom u modulu grada
    sukobi, dosljednost = [], []
    for m in mjere:
        g = m['g']
        for o in ogr_slojevi:
            if o['razina'] == 'prilika':
                continue
            og = o['g']
            if m['tip'] == 'trasa':
                if not shapely.intersects(g, og):
                    continue
                presjek = shapely.intersection(g, og)
                dulj = presjek.length
                if dulj < 5:
                    continue
                dijelovi = [p for p in shapely.get_parts(shapely.line_merge(presjek)) if p.length > 0.5] if presjek.geom_type != 'LineString' else [presjek]
                sukobi.append(dict(mjera=m['mjera'], objekt=m['naziv'], tip='trasa', sloj=o['id'], sloj_naziv=o['naziv'], list=o['list'],
                                   razina=o['razina'], kolicina=round(dulj), jed='m', udio=round(dulj / m['mjera_iznos'], 3),
                                   prijelaza=len(dijelovi), napomena=o['obrazlozenje'], d=putanja(presjek, 1.0)))
            elif m['tip'] == 'zona':
                if not shapely.intersects(g, og):
                    continue
                presjek = samo_poligoni(shapely.intersection(g, og))
                if presjek is None:
                    continue
                pov = presjek.area
                if pov < 2000 or o['razina'] == 'preporuka':
                    continue
                sukobi.append(dict(mjera=m['mjera'], objekt=m['naziv'], tip='zona', sloj=o['id'], sloj_naziv=o['naziv'], list=o['list'],
                                   razina=o['razina'], kolicina=round(pov / 1e4, 1), jed='ha', udio=round(pov / m['mjera_iznos'], 3),
                                   napomena=o['obrazlozenje'], d=putanja(presjek, 2.0)))
            else:
                dist = shapely.distance(g, og)
                if dist > 25:
                    continue
                sukobi.append(dict(mjera=m['mjera'], objekt=m['naziv'], tip='lokacija', sloj=o['id'], sloj_naziv=o['naziv'], list=o['list'],
                                   razina=o['razina'], kolicina=round(dist), jed='m od ruba' if dist > 0 else 'unutar',
                                   napomena=o['obrazlozenje'], xy=[round((g.x - X0) / RES, 1), round((Y1 - g.y) / RES, 1)]))
        if m['tip'] == 'trasa':      # dosljednost: koliki dio trase prati koridor ili prostor koji plan već predviđa (razina „prilika”)
            for o in ogr_slojevi:
                if o['razina'] != 'prilika' or (o['list'], o['cad']) in bez_dosljednosti:
                    continue
                koridor = shapely.buffer(o['g'], 30.0)
                udio = shapely.intersection(g, koridor).length / m['mjera_iznos']
                if udio >= 0.02:
                    dosljednost.append(dict(mjera=m['mjera'], objekt=m['naziv'], sloj=o['id'], sloj_naziv=o['naziv'], list=o['list'],
                                            udio_30m=round(udio, 3)))
    if hasattr(G, 'dodatna_dosljednost'):     # gradske provjere (npr. lokacija unutar područja koje plan određuje za tu namjenu)
        dosljednost += list(G.dodatna_dosljednost(mjere, ogr_slojevi, dodatni) or [])
    red = {'zabrana': 0, 'uvjet': 1, 'preporuka': 2}
    sukobi.sort(key=lambda s: (s['mjera'], s['objekt'], red[s['razina']], -float(s['kolicina'] if isinstance(s['kolicina'], (int, float)) else 0)))

    # ---------- georeferenciranje (podrijetlo)
    planovi = {}
    for k, pl in PLANOVI.items():
        gr = None
        if pl.get('georef'):
            gj = json.load(open(os.path.join(radni, pl['georef'])))
            gr = dict(metoda=pl.get('georef_metoda', ''), mjerilo_m_po_pt=round(gj['zajednicka']['mjerilo_x'], 5),
                      rotacija_deg=round(gj['zajednicka']['rotacija_deg'] + float(pl.get('rotacija_pomak', 0)), 4),
                      rezidual_medijan_m=[round(m['zajednicka_rez_medijan_m'], 1) for m in gj['mreze']],
                      reference=[os.path.basename(str(m['referenca'])) for m in gj['mreze']])
        planovi[k] = dict(naziv=pl['naziv'], kratko=pl.get('kratko', k), mjerilo=pl.get('mjerilo', ''), georef=gr)
    # rubovi listova (slojevi s lista ondje prestaju)
    okviri = []
    for o in getattr(G, 'OKVIRI', []):
        f, _ = transformacija(radni, o['list'])
        okviri.append(dict(naziv=o['naziv'], opis=o.get('opis', ''), d=putanja(shapely.transform(shapely.box(*LISTOVI[o['list']]['okvir']), f).boundary, 1.0)))
    idx = dict(verzija=datetime.date.today().isoformat(), prostor=dict(X0=X0, Y1=Y1, RES=RES, opis='px = (E − X0)/RES, py = (Y1 − N)/RES; EPSG:3765'),
               oznaka=getattr(G, 'OZNAKA', ''), napomena=getattr(G, 'NAPOMENA', ''), trase=getattr(G, 'TRASE', {}),
               planovi=planovi, listovi=katalog, razine_opis=RAZINE_OPIS,
               razine_ha={k: round(v.area / 1e4, 1) if v is not None else 0 for k, v in razine.items()},
               sukobi=[{k: v for k, v in s.items() if k != 'd'} for s in sukobi], dosljednost=dosljednost, nedostaje=list(getattr(G, 'NEDOSTAJE', [])))
    kd = os.path.join(podaci, 'karta')
    json.dump(idx, open(os.path.join(kd, 'pp_index.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    for lst, gg in geom_po_listu.items():
        json.dump(gg, open(os.path.join(kd, f'pp_{lst}.json'), 'w', encoding='utf-8'), separators=(',', ':'))
    tol_ogr = lambda plan: float(PLANOVI[plan].get('tol_ogr', 1.5 * float(PLANOVI[plan].get('tol', 1.0))))
    ogr = dict(razine={k: putanja(v, 4.0 if k == 'preporuka' else 2.5) for k, v in razine.items() if v is not None}, okviri=okviri,
               slojevi=[dict(id=o['id'], razina=o['razina'], p=putanja(o['g'] if o['g'].geom_type in ('Polygon', 'MultiPolygon') else shapely.buffer(o['g'], 3.0), tol_ogr(o['plan']))) for o in ogr_slojevi],
               sukobi=[dict(i=i, d=s.get('d', ''), xy=s.get('xy')) for i, s in enumerate(sukobi)])
    json.dump(ogr, open(os.path.join(kd, 'pp_ogranicenja.json'), 'w', encoding='utf-8'), separators=(',', ':'))

    # ---------- GIS izlazi
    import geopandas as gpd
    import pandas as pd
    pp = os.path.join(gis, 'PP_slojevi.gpkg')
    if os.path.exists(pp):
        os.remove(pp)
    if gis_p:
        gpd.GeoDataFrame(gis_p, crs='EPSG:3765').to_file(pp, layer='povrsine', driver='GPKG')
    if gis_l:
        gpd.GeoDataFrame(gis_l, crs='EPSG:3765').to_file(pp, layer='linije', driver='GPKG')
    po = os.path.join(gis, 'PP_ogranicenja.gpkg')
    if os.path.exists(po):
        os.remove(po)
    if ogr_slojevi:
        gpd.GeoDataFrame([dict(razina=o['razina'], plan=o['plan'], list=LISTOVI[o['list']]['oznaka'], naziv=o['naziv'], obrazlozenje=o['obrazlozenje'],
                               geometry=o['g'] if o['g'].geom_type in ('Polygon', 'MultiPolygon') else shapely.buffer(o['g'], 3.0)) for o in ogr_slojevi],
                         crs='EPSG:3765').to_file(po, layer='slojevi_ogranicenja', driver='GPKG')
        gpd.GeoDataFrame([dict(razina=k, opis=RAZINE_OPIS[k], povrsina_ha=round(v.area / 1e4, 1), geometry=v) for k, v in razine.items() if v is not None],
                         crs='EPSG:3765').to_file(po, layer='razine_unija', driver='GPKG')
    rows = [dict(mjera=s['mjera'], objekt=s['objekt'], tip=s['tip'], sloj=s['sloj_naziv'], list=LISTOVI[s['list']]['oznaka'],
                 razina=s['razina'], kolicina=s['kolicina'], jedinica=s['jed'], napomena=s['napomena']) for s in sukobi]
    pd.DataFrame(rows).to_csv(os.path.join(gis, 'PP_preklop_mjere.csv'), index=False, encoding='utf-8-sig', sep=';')
    print('razine (ha):', idx['razine_ha'])
    print('presjeka s mjerama:', len(sukobi), '| dosljednost:', len(dosljednost))
    for s in sukobi:
        if s['tip'] == 'trasa' or s['razina'] == 'zabrana':
            print(f"   {s['mjera']:7s} {s['tip']:8s} {s['razina']:9s} {s['kolicina']} {s['jed']} ({s.get('udio', '')}) · {s['sloj_naziv']} [{s['list']}]")
    for f in sorted(os.listdir(kd)):
        print('   ', f, os.path.getsize(os.path.join(kd, f)) // 1024, 'kB')


if __name__ == '__main__':
    main()
