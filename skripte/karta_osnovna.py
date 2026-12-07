# -*- coding: utf-8 -*-
"""Osnovna karta dashboarda (mapdata_lokalno.json) iz GIS slojeva grada.

Karta nosi ono na čemu se vidi širenje centraliziranog sustava: postojeću toplinsku mrežu, zone širenja (koje se
„priključuju” kako raste isporuka), trase i lokacije mjera, pojednostavljena ograničenja te ceste i rijeke za
orijentaciju. Skripta te slojeve pretvara u piksele karte i slaže datoteku koju čita aplikacija i preslika.

Ulazni slojevi (GeoPackage, GML, GeoJSON, shapefile; EPSG:3765 ili sustav zapisan u datoteci):
  mreža         linije; duljina trase računa se bez povratnih vodova ako se zada atribut i vrijednost
  lokacije      točke s atributima  mjera (npr. 'C1' ili 'C2 + S1'), naziv
  trase         linije s atributima mjera, naziv
  zone          poligoni s atributima zona, tip, povrsina_ha; neobavezno toplina_gwh (indikativna toplina zone)
                i uvjet_mjera (mjera o kojoj priključenje ovisi)
  zone_uvjetne  poligoni s atributom zona (dodatne, uvjetne zone)
  ogranicenja   poligoni s atributom tip (pojednostavljeni sloj; neobavezno)
  ceste, rijeke linije za orijentaciju (neobavezno; npr. izvod iz OpenStreetMapa uz navođenje izvora)

Postavke su u modulu karte grada (karta_grada.py): PROSTOR (X0, Y1, RES, W, H) i OSNOVNA_KARTA (putanje slojeva,
prikaz lokacija). Obrazac: predlozak/karta_grada.py; opis oblika izlazne datoteke: docs/KARTA.md.

Upotreba: python skripte/karta_osnovna.py <mapa podataka grada> --grad <karta_grada.py> [--zadrzi-podlogu]
                                          [--definicija <definicija_grada.py>]
  --zadrzi-podlogu  ceste i rijeke (i ograničenja, ako sloj nije zadan) preuzmi iz postojeće mapdata_lokalno.json
  --definicija      provjeri da su oznake lokacija i trasa oznake mjera, a nazivi zona oni iz SUCELJE['zone']
Postojeća mapdata_lokalno.json sprema se kao mapdata_lokalno.prije.json.
"""
import datetime
import importlib.util
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'app'))
import pipgis   # noqa: E402  (pretvorba u piksele i slaganje karte — isti kod kao pri osvježavanju s GIS poslužitelja)


def ucitaj_grad(path):
    spec = importlib.util.spec_from_file_location('karta_grada', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def citaj_sloj(spec):
    """Sloj kao popis GeoJSON objekata u EPSG:3765. spec = putanja ili {'datoteka': …, 'sloj': …}."""
    import pyogrio
    import shapely
    if not spec:
        return None
    path, layer = (spec, None) if isinstance(spec, str) else (spec.get('datoteka'), spec.get('sloj'))
    if not path:
        return None
    if not os.path.exists(path):
        raise SystemExit(f'Sloj nije pronađen: {path}')
    meta, _, wkb, polja = pyogrio.raw.read(path, layer=layer)
    geom = shapely.force_2d(shapely.from_wkb(wkb))
    crs = str(meta.get('crs') or '')
    if crs and not re.search(r'(^|[^0-9])3765([^0-9]|$)', crs):
        from pyproj import Transformer
        tr = Transformer.from_crs(crs, 3765, always_xy=True)

        def f(xy):
            import numpy as np
            x, y = tr.transform(xy[:, 0], xy[:, 1])
            return np.c_[x, y]
        geom = shapely.transform(geom, f)
        print(f'  {os.path.basename(path)}: preračunato iz {crs.split(chr(10))[0][:40]} u EPSG:3765')
    elif not crs:
        print(f'  UPOZORENJE: {os.path.basename(path)} nema zapisan koordinatni sustav — pretpostavljen EPSG:3765')
    imena = list(meta['fields'])
    out = []
    for i, g in enumerate(geom):
        if g is None or g.is_empty:
            continue
        svojstva = {}
        for n, col in zip(imena, polja):
            v = col[i]
            v = v.item() if hasattr(v, 'item') else v
            svojstva[n] = None if (v is None or (isinstance(v, float) and v != v) or str(v) in ('nan', 'None', 'NaT')) else v
        out.append({'type': 'Feature', 'geometry': json.loads(shapely.to_geojson(g)), 'properties': svojstva})
    print(f'  {os.path.basename(path)}: {len(out)} objekata; atributi: {chr(44).join(imena) or chr(8212)}')
    return out


def linije_u_putanju(feats, platno, tol):
    return ''.join(platno.geom_d(f['geometry'], tol) for f in feats or [])


def main():
    argv = sys.argv[1:]
    opt = lambda k: argv[argv.index(k) + 1] if k in argv else None
    pos = [a for i, a in enumerate(argv) if not a.startswith('--') and (i == 0 or argv[i - 1] not in ('--grad', '--definicija'))]
    grad = opt('--grad') or os.environ.get('PGH_KARTA') or (pos and os.path.join(pos[0], 'karta_grada.py'))
    if not pos or not grad or not os.path.isfile(grad):
        raise SystemExit(__doc__)
    nema = [n for n in ('pyogrio', 'shapely', 'pyproj') if importlib.util.find_spec(n) is None]
    if nema:
        raise SystemExit('Nedostaju paketi za kartu: ' + ', '.join(nema) + '. Instalirajte ih u okruženje iz kojeg pokrećete skriptu:' + chr(10)
                         + '  .venv/Scripts/python -m pip install --only-binary=:all: -r requirements-karta.txt')
    podaci = os.path.abspath(pos[0])
    os.makedirs(podaci, exist_ok=True)
    G = ucitaj_grad(os.path.abspath(grad))
    P = G.PROSTOR
    W = int(P.get('W', 1000))
    if not P.get('H') and P.get('Y0') is None:
        raise SystemExit('PROSTOR: zadajte H (visina karte u pikselima) ili Y0 (južni rub obuhvata).')
    x0, y1, res = float(P['X0']), float(P['Y1']), float(P['RES'])
    y0 = float(P['Y0']) if P.get('Y0') is not None else y1 - float(P['H']) * res
    platno = pipgis.Platno([x0, y0, x0 + W * res, y1], W)
    O = dict(getattr(G, 'OSNOVNA_KARTA', {}) or {})
    MS = getattr(G, 'MJERE_SLOJEVI', {}) or {}
    for k in ('lokacije', 'trase', 'zone', 'zone_uvjetne'):      # ako nisu zadani posebno, isti slojevi kao za preklop s planovima
        O.setdefault(k, MS.get(k))

    dst = os.path.join(podaci, 'mapdata_lokalno.json')
    stara = None
    if os.path.exists(dst):
        stara = json.load(open(dst, encoding='utf-8'))
        shutil.copy2(dst, os.path.join(podaci, 'mapdata_lokalno.prije.json'))
    osnova = dict(pipgis.PRAZNA)
    osnova.pop('prazno', None)
    if '--zadrzi-podlogu' in argv and stara:
        for k in ('roads', 'rivers', 'constr'):
            osnova[k] = stara.get(k, osnova[k])
        print('podloga (ceste, rijeke) preuzeta iz postojeće karte')
    print('čitam slojeve:')
    ceste = citaj_sloj(O.get('ceste'))
    if ceste:
        osnova['roads'] = linije_u_putanju(ceste, platno, float((O.get('ceste') or {}).get('tolerancija', 6.0)) if isinstance(O.get('ceste'), dict) else 6.0)
    rij = O.get('rijeke')
    rijeke = citaj_sloj(rij)
    if rijeke:
        atr = (rij.get('naziv') if isinstance(rij, dict) else None) or 'name'
        sirine = (rij.get('sirine') if isinstance(rij, dict) else None) or {}
        po_imenu = {}
        for f in rijeke:
            po_imenu.setdefault(str(f['properties'].get(atr) or 'vodotok'), []).append(f)
        osnova['rivers'] = [{'name': n, 'w': sirine.get(n, 5), 'd': linije_u_putanju(fs, platno, 8.0)} for n, fs in po_imenu.items()]
    mr = O.get('mreza')
    slojevi = {'mreza': citaj_sloj(mr), 'lokacije': citaj_sloj(O.get('lokacije')), 'trase': citaj_sloj(O.get('trase')),
               'zone': citaj_sloj(O.get('zone')), 'zone_uvjetne': citaj_sloj(O.get('zone_uvjetne')), 'ogranicenja': citaj_sloj(O.get('ogranicenja'))}
    # prikaz lokacija (natpisi, pomaci, pomoćne lokacije, udjeli, spoj na mrežu) su podaci grada, ne kod
    postavke = {'mreza': {'iskljuci_iz_duljine': (mr.get('iskljuci_iz_duljine') if isinstance(mr, dict) else None)},
                'lokacije': {'prikaz': O.get('prikaz_lokacija') or {}}}
    m = pipgis.slozi_kartu(osnova, platno, slojevi, postavke)
    m['obuhvat'] = [x0, y0, x0 + W * res, y1]

    for p in m['pts']:
        p.setdefault('mjere', pipgis.mjere_iz_oznake(p['id']))
    for c in m.get('constr') or []:
        c.setdefault('vrsta', 'priroda' if re.search(r'natura|prirod', c['id'], re.I) else 'vojno' if re.search(r'vojn', c['id'], re.I) else 'bastina')
        if O.get('ogranicenja_opis'):
            c.setdefault('opis', O['ogranicenja_opis'])
    m['izvor'] = {'osvjezeno': None, 'slojevi': {k: 'lokalno' for k in pipgis.SLOJEVI_KARTE}}
    m['podrijetlo'] = {'izgradjeno': datetime.date.today().isoformat(),
                       'slojevi': {k: os.path.basename(v if isinstance(v, str) else (v or {}).get('datoteka') or '') for k, v in O.items()
                                   if k in ('mreza', 'lokacije', 'trase', 'zone', 'zone_uvjetne', 'ogranicenja', 'ceste', 'rijeke') and v}}
    json.dump(m, open(dst, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))

    zone = (m.get('zones') or []) + (m.get('zones_s4') or [])
    print(f'zapisano {dst} ({os.path.getsize(dst) / 1024:.0f} kB): karta {m["W"]} × {m["H"]} px, {m["scale_m_per_px"]} m/px')
    print(f'  mreža {m.get("net_km", 0)} km · lokacija {len(m["pts"])} · trasa {len(m["routes"])} ({", ".join(str(r["id"]) + " " + str(r["km"]) + " km" for r in m["routes"])}) · '
          f'zona {len(zone)} ({sum(z["ha"] for z in zone):.0f} ha) · ograničenja {len(m.get("constr") or [])} · rijeka {len(m.get("rivers") or [])}')
    izvan = [p['naziv'] for p in m['pts'] if not (0 <= p['x'] <= m['W'] and 0 <= p['y'] <= m['H'])]
    if izvan:
        print('  UPOZORENJE: lokacije izvan obuhvata karte:', izvan)
    bez_g = [z['id'] for z in zone if 'g' not in z]

    # provjera prema definiciji grada: oznake mjera i zone širenja
    dp = opt('--definicija') or os.environ.get('PGH_DEFINICIJA') or os.path.join(podaci, 'definicija_grada.py')
    if os.path.isfile(dp):
        sys.path.insert(0, HERE)
        import pgh_definicija as pg
        D = pg.ucitaj(dp)
        nepoznate = sorted({c for p in m['pts'] for c in p.get('mjere', []) if c not in D.CODES} | {r['id'] for r in m['routes'] if r['id'] not in D.CODES})
        if nepoznate:
            print('  UPOZORENJE: oznake na karti koje nisu mjere iz definicije grada:', nepoznate)
        dz = [z['id'] for z in (D.SUCELJE.get('zone') or [])]
        if dz:
            nema = [z for z in dz if z not in {x['id'] for x in zone}]
            visak = [z['id'] for z in zone if z['id'] not in dz]
            if nema:
                print('  UPOZORENJE: zone iz SUCELJE["zone"] kojih nema na karti (nazivi se moraju poklapati):', nema)
            if visak:
                print('  napomena: zone na karti koje nisu u SUCELJE["zone"] (crtaju se, ali ne sudjeluju u širenju):', visak)
        elif bez_g:
            print('  UPOZORENJE: zone bez topline (atribut toplina_gwh), a SUCELJE["zone"] nije zadan — širenje mreže na karti neće se prikazati za:', bez_g)
        print('  provjera prema definiciji grada:', 'U REDU' if not nepoznate else 'ima upozorenja')
    elif bez_g:
        print('  napomena: zone bez atributa toplina_gwh — toplinu i redoslijed zona zadajte u SUCELJE["zone"] definicije grada:', bez_g)


if __name__ == '__main__':
    main()
