# -*- coding: utf-8 -*-
"""Lanac karte prostornih planova jednom naredbom.

Kad je modul karte grada (karta_grada.py) popunjen, skripta redom pokreće korake lanca za sve listove i ispisuje
sažetak. Međurezultati koji već postoje i noviji su od svojih ulaza se preskaču, pa se nakon izmjene kataloga slojeva
ili razina ograničenja ponavlja samo gradnja karte.

  1. slojevi listova    pdf_slojevi.py   → <radna>/<LIST>.pkl          treba mapu s PDF-ovima (--pdf ili PDF_MAPA u modulu)
  2. georeferenciranje  provjera da transformacije navedene u LISTOVI postoje u radnoj mapi; ako ih nema, skripta staje
                        i ispisuje što napraviti (georef_mreze.py ili georef_zgrade.py — korak koji traži prosudbu)
  3. sastavnice         slojevi_geo.py   → <radna>/geo_<LIST>.pkl
  4. površine           povrsine.py      → <radna>/pov_<LIST>.pkl
  5. karta              gradi_kartu.py   → <mapa podataka>/karta/pp_*.json i <gis>/PP_*.gpkg, PP_preklop_mjere.csv
  6. podloge            podloge.py       → <mapa podataka>/karta/podloge.json i slike (ako modul ima PODLOGE)

Upotreba: python skripte/karta_pp/izgradi_kartu.py <radna mapa> <mapa podataka grada> --grad <karta_grada.py>
              [--pdf <mapa s PDF-ovima planova>] [--gis <mapa GIS izlaza>] [--listovi GUP_1,GUP_2] [--procesa 3]
              [--od slojevi|sastavnice|povrsine|karta|podloge]
  --pdf       mapa u kojoj su PDF-ovi listova (traži se i u podmapama, po nazivu datoteke iz LISTOVI[…]['pdf'])
  --gis       mapa za GIS izlaz (zadano <radna mapa>/gis)
  --listovi   samo navedeni listovi u koracima 1, 3 i 4 (karta se uvijek gradi iz svih listova)
  --procesa   koliko se listova obrađuje istodobno (zadano 3; veliki listovi troše dosta memorije)
  --od        ponovi od tog koraka nadalje i kad međurezultati postoje (npr. --od sastavnice nakon izmjene okvira lista,
              PRESKOCI ili VRSTE_SLOJEVA)
Radna mapa mora biti izvan OneDrivea. Zapisnici koraka: <radna mapa>/zapisnik/<korak>_<LIST>.txt.
"""
import importlib.util
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
KORACI = ['slojevi', 'sastavnice', 'povrsine', 'karta', 'podloge']
ENV = dict(os.environ, PYTHONIOENCODING='utf-8')


def ucitaj(path):
    spec = importlib.util.spec_from_file_location('karta_grada', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def nadji_pdf(mapa, ime):
    if os.path.isfile(ime):
        return os.path.abspath(ime)
    izravno = os.path.join(mapa, ime)
    if os.path.isfile(izravno):
        return izravno
    nadjeno = [os.path.join(d, f) for d, _, fs in os.walk(mapa) for f in fs if f == os.path.basename(ime)]
    if len(nadjeno) == 1:
        return nadjeno[0]
    raise SystemExit(f'PDF lista „{ime}” ' + ('nije pronađen u ' + mapa if not nadjeno else 'postoji na više mjesta: ' + '; '.join(nadjeno))
                     + ' — provjerite LISTOVI[…][\'pdf\'] u modulu grada i opciju --pdf.')


def zastarjelo(cilj, izvori):
    return not os.path.isfile(cilj) or os.path.getmtime(cilj) < max(os.path.getmtime(i) for i in izvori if os.path.isfile(i))


def zadnji_redak(put):
    redci = [r for r in open(put, encoding='utf-8', errors='replace').read().splitlines() if r.strip()]
    return (redci[-1][:300] if redci else '(prazan zapisnik)') + f'   [{put}]'


def provjeri_pakete():
    paketi = {'numpy': 'numpy', 'scipy': 'scipy', 'shapely': 'shapely', 'pyproj': 'pyproj', 'pyogrio': 'pyogrio', 'pypdf': 'pypdf', 'PIL': 'pillow'}
    nema = [ime for modul, ime in paketi.items() if importlib.util.find_spec(modul) is None]
    if nema:
        raise SystemExit('Nedostaju paketi za kartu: ' + ', '.join(nema) + '. Instalirajte ih u okruženje iz kojeg pokrećete skriptu:\n'
                         '  .venv\\Scripts\\python -m pip install --only-binary=:all: -r requirements-karta.txt')


def paralelno(korak, poslovi, n, zap):
    """poslovi = [(oznaka lista, [argumenti skripte])]; najviše n istodobno; vraća oznake koje nisu prošle."""
    red, aktivni, pali = list(poslovi), [], []
    while red or aktivni:
        while red and len(aktivni) < n:
            oz, args = red.pop(0)
            log = open(os.path.join(zap, f'{korak}_{oz}.txt'), 'w', encoding='utf-8')
            aktivni.append((oz, subprocess.Popen([sys.executable] + args, stdout=log, stderr=subprocess.STDOUT, env=ENV), log, time.time()))
        time.sleep(0.3)
        for a in list(aktivni):
            oz, p, log, t0 = a
            if p.poll() is None:
                continue
            log.close()
            aktivni.remove(a)
            print(f'     {oz:14s} {"u redu" if p.returncode == 0 else "GREŠKA"} ({time.time() - t0:.0f} s)', flush=True)
            if p.returncode:
                pali.append(oz)
                print('       ' + zadnji_redak(log.name), flush=True)
    return pali


def jedan(korak, args, zap):
    put = os.path.join(zap, korak + '.txt')
    t0 = time.time()
    with open(put, 'w', encoding='utf-8') as log:
        rc = subprocess.run([sys.executable] + args, stdout=log, stderr=subprocess.STDOUT, env=ENV).returncode
    return rc, put, time.time() - t0


def main():
    try:   # napredak se vidi odmah i kad izlaz ide u cijev ili datoteku (npr. kad skriptu pokreće Claude Code)
        sys.stdout.reconfigure(line_buffering=True)
    except Exception:
        pass
    argv = sys.argv[1:]
    s_vrijednoscu = ('--grad', '--pdf', '--gis', '--listovi', '--procesa', '--od')
    opt = lambda k, d=None: argv[argv.index(k) + 1] if k in argv else d
    pos = [a for i, a in enumerate(argv) if not a.startswith('--') and (i == 0 or argv[i - 1] not in s_vrijednoscu)]
    if len(pos) < 2:
        raise SystemExit(__doc__)
    radna, podaci = os.path.abspath(pos[0]), os.path.abspath(pos[1])
    grad = os.path.abspath(opt('--grad') or os.environ.get('PGH_KARTA') or os.path.join(podaci, 'karta_grada.py'))
    if not os.path.isfile(grad):
        raise SystemExit(f'Modul karte grada nije pronađen: {grad} (obrazac: predlozak/karta_grada.py).')
    if 'onedrive' in radna.lower() or 'sharepoint' in radna.lower():
        raise SystemExit(f'Radna mapa {radna} je u sinkroniziranoj mapi — odaberite mapu izvan OneDrivea (npr. C:\\pgh-rad\\<grad>\\karta).')
    if opt('--od') and opt('--od') not in KORACI:
        raise SystemExit('--od: ' + ' | '.join(KORACI))
    provjeri_pakete()
    G = ucitaj(grad)
    L = G.LISTOVI
    if not L:
        raise SystemExit(f'{grad}: LISTOVI je prazan — upišite listove planova (predlozak/karta_grada.py, docs/KARTA.md).')
    odabrani = [x.strip() for x in opt('--listovi').split(',')] if opt('--listovi') else list(L)
    nepoznati = [x for x in odabrani if x not in L]
    if nepoznati:
        raise SystemExit(f'--listovi: {nepoznati} nisu u LISTOVI ({", ".join(L)}).')
    od = KORACI.index(opt('--od')) if opt('--od') else None
    ponovi = lambda korak: od is not None and KORACI.index(korak) >= od
    n = max(1, int(opt('--procesa', '3')))
    gis = os.path.abspath(opt('--gis') or os.path.join(radna, 'gis'))
    zap = os.path.join(radna, 'zapisnik')
    for d in (radna, zap, gis, podaci):
        os.makedirs(d, exist_ok=True)
    sk = lambda f: os.path.join(HERE, f)
    u_radnoj = lambda f: os.path.join(radna, f)
    t_poc = time.time()
    print(f'Modul grada: {grad}\nListova: {len(L)} ({", ".join(L)})\nRadna mapa: {radna}\nMapa podataka: {podaci}')

    # ---- 1. slojevi listova iz PDF-a
    treba = [x for x in odabrani if ponovi('slojevi') or not os.path.isfile(u_radnoj(x + '.pkl'))]
    print(f'\n── 1. Slojevi listova iz PDF-a: {len(treba)} od {len(odabrani)}' + ('' if treba else ' (postoje)'), flush=True)
    if treba:
        pdf_mapa = opt('--pdf') or getattr(G, 'PDF_MAPA', None)
        if not pdf_mapa or not os.path.isdir(pdf_mapa):
            raise SystemExit('   Treba mapa s PDF-ovima listova: opcija --pdf <mapa> ili PDF_MAPA u modulu grada.')
        podl = ';'.join(getattr(G, 'PDF_PODLOGA', None) or [])
        poslovi = [(x, [sk('pdf_slojevi.py'), nadji_pdf(pdf_mapa, L[x]['pdf']), radna, x] + (['--podloga', podl] if podl else [])) for x in treba]
        pali = paralelno('slojevi', poslovi, n, zap)
        if pali:
            raise SystemExit(f'   Nije prošlo: {pali}. Ako list nema slojeve (skenirani PDF), lanac ga ne može obraditi — navedite ga u NEDOSTAJE.')
        print('   Nazive CAD slojeva po listu (za NAZIVI i RAZINE u modulu grada) ispisuje korak 5: „slojevi PDF-a kojih nema u katalogu”.')

    # ---- 2. georeferenciranje (provjera)
    transf = sorted({L[x]['georef'] for x in L})
    nema = [f for f in transf if not os.path.isfile(u_radnoj(f))]
    print(f'\n── 2. Georeferenciranje: {len(transf) - len(nema)} od {len(transf)} transformacija postoji', flush=True)
    if nema:
        print('   Nedostaje: ' + ', '.join(nema))
        print('   Georeferenciranje traži prosudbu (koju mrežu s lista usporediti s kojom mrežom poznatih koordinata), pa se radi zasebno:')
        print(f'     python skripte\\karta_pp\\georef_mreze.py "{radna}\\<LIST>.pkl" <nazivnik mjerila> "{radna}\\<transformacija>.json" ^')
        print('            --par "<CAD sloj mreže na listu>" <ista mreža poznatih koordinata.gpkg> [--par …] --slicnost')
        print('   Provjerite medijan odstupanja u ispisu (docs/KARTA.md, dio 2) pa ponovite ovu naredbu.')
        return 2

    # ---- 3. sastavnice geometrije
    treba = [x for x in odabrani if ponovi('sastavnice') or zastarjelo(u_radnoj(f'geo_{x}.pkl'), [u_radnoj(x + '.pkl')])]
    print(f'\n── 3. Sastavnice geometrije: {len(treba)} od {len(odabrani)}' + ('' if treba else ' (postoje)'), flush=True)
    if treba:
        pali = paralelno('sastavnice', [(x, [sk('slojevi_geo.py'), radna, x, '--grad', grad]) for x in treba], n, zap)
        if pali:
            raise SystemExit(f'   Nije prošlo: {pali}.')

    # ---- 4. površine
    treba = [x for x in odabrani if ponovi('povrsine') or zastarjelo(u_radnoj(f'pov_{x}.pkl'), [u_radnoj(f'geo_{x}.pkl')])]
    print(f'\n── 4. Površine slojeva: {len(treba)} od {len(odabrani)}' + ('' if treba else ' (postoje)'), flush=True)
    if treba:
        pali = paralelno('povrsine', [(x, [sk('povrsine.py'), radna, x, '--grad', grad]) for x in treba], n, zap)
        if pali:
            raise SystemExit(f'   Nije prošlo: {pali}.')
    bez_pov = [x for x in L if not os.path.isfile(u_radnoj(f'pov_{x}.pkl'))]
    if bez_pov:
        raise SystemExit(f'   Listovi bez izračunatih površina: {bez_pov} — pokrenite bez --listovi ili ih navedite.')
    stari = [x for x in L if os.path.getmtime(u_radnoj(f'pov_{x}.pkl')) < os.path.getmtime(grad)]
    if stari and not ponovi('povrsine'):
        print('   Napomena: modul grada mijenjan je nakon izračuna površina. Ako ste mijenjali okvire listova, PRESKOCI ili')
        print('   VRSTE_SLOJEVA, ponovite s --od sastavnice; izmjene kataloga (NAZIVI, RAZINE) to ne traže.')

    # ---- 5. karta
    print('\n── 5. Karta: katalog slojeva, razine ograničenja, presjeci s mjerama', flush=True)
    rc, put, dt = jedan('karta', [sk('gradi_kartu.py'), radna, podaci, gis, '--grad', grad], zap)
    redci = open(put, encoding='utf-8', errors='replace').read().splitlines()
    for r in redci:
        if 'kojih nema u katalogu' in r or r.startswith('razine (ha)') or r.startswith('presjeka s mjerama'):
            print('   ' + r[:400])
    if rc:
        for r in redci[-12:]:
            print('   ' + r[:300])
        raise SystemExit(f'   Gradnja karte nije prošla — zapisnik: {put}')
    print(f'   → u redu ({dt:.0f} s); potpuni ispis s presjecima po mjerama: {put}')

    # ---- 6. podloge
    pod_json = os.path.join(podaci, 'karta', 'podloge.json')
    if not getattr(G, 'PODLOGE', None):
        print('\n── 6. Podloge: modul grada nema PODLOGE (preskočeno)')
    elif ponovi('podloge') or zastarjelo(pod_json, [grad]):
        print('\n── 6. Rasterske podloge', flush=True)
        rc, put, dt = jedan('podloge', [sk('podloge.py'), radna, podaci, '--grad', grad], zap)
        if rc:
            for r in open(put, encoding='utf-8', errors='replace').read().splitlines()[-12:]:
                print('   ' + r[:300])
            raise SystemExit(f'   Podloge nisu prošle — zapisnik: {put}')
        print(f'   → u redu ({dt:.0f} s): ' + ', '.join(p.get('izlaz', '?') for p in G.PODLOGE))
    else:
        print('\n── 6. Podloge: postoje i novije su od modula grada (preskočeno; --od podloge za ponovnu izradu)')

    karta = os.path.join(podaci, 'karta')
    mb = sum(os.path.getsize(os.path.join(karta, f)) for f in os.listdir(karta)) / 1e6
    print(f'\n══ Gotovo za {time.time() - t_poc:.0f} s: {karta} ({len(os.listdir(karta))} datoteka, {mb:.1f} MB); GIS izlaz: {gis}')
    print('   Provjerite: slojeve PDF-a kojih nema u katalogu (dopunite NAZIVI ili PRESKOCI), površine zona prema tekstu plana,')
    print('   poklapanje podloga s mrežom u dashboardu (gumbi „Slojevi” i „Preklop ograničenja”). Razine ograničenja su prijedlog [P].')
    return 0


if __name__ == '__main__':
    sys.exit(main())
