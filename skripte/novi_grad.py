# -*- coding: utf-8 -*-
"""Priprema novoga grada: mapa podataka s obrascima, radna mapa i osobni pokretač dashboarda.

Upotreba: python skripte/novi_grad.py "<Naziv grada>" --podaci <mapa podataka grada> [--master <Master grada>] [--rad <radna mapa>]
  mapa podataka  u mapi grada na SharePointu (npr. …\\<grad>\\8_Radno\\Dashboard_podaci) — NE u repozitoriju
  --master       putanja do Master tablice grada (upisuje se u pokretač; može i kasnije — ponovite naredbu s --master)
  --rad          radna mapa izvan OneDrivea za kopije Mastera (zadano C:\\pgh-rad\\<oznaka>; korijen se mijenja
                 varijablom okruženja PGH_RAD)

Što nastaje (postojeće datoteke se ne prepisuju):
  <mapa podataka>\\definicija_grada.py, DNEVNIK_GRADA.md, karta_grada.py, karta_postavke.json   — obrasci za popunjavanje
  <radna mapa>\\prije, \\poslije                                                                — za kopije Mastera
  Pokreni_lokalno_<oznaka>.cmd u korijenu repozitorija                                          — dvoklik pokreće dashboard
"""
import os
import re
import shutil
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, '..'))
NEPOPUNJENO = 'C:\\POPUNI\\putanja\\do\\Mastera.xlsx'


def oznaka_iz(naziv):
    s = naziv.replace('đ', 'd').replace('Đ', 'D')
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode('ascii').lower()
    return re.sub(r'[^a-z0-9]+', '_', s).strip('_') or 'grad'


def main():
    argv = sys.argv[1:]
    opt = lambda k, d=None: argv[argv.index(k) + 1] if k in argv else d
    pos = [a for i, a in enumerate(argv) if not a.startswith('--') and (i == 0 or argv[i - 1] not in ('--podaci', '--master', '--rad'))]
    if not pos or not opt('--podaci'):
        raise SystemExit(__doc__)
    naziv, podaci = pos[0].strip(), os.path.abspath(opt('--podaci'))
    if os.path.normcase(podaci).startswith(os.path.normcase(REPO) + os.sep):
        raise SystemExit('Mapa podataka grada ne smije biti u repozitoriju (repozitorij je javan). Odaberite mapu u mapi grada.')
    oz = oznaka_iz(naziv)
    rad = os.path.abspath(opt('--rad') or os.path.join(os.environ.get('PGH_RAD') or 'C:\\pgh-rad', oz))
    master = opt('--master')
    os.makedirs(podaci, exist_ok=True)
    stvoreno, postoji = [], []
    for f in ('definicija_grada.py', 'DNEVNIK_GRADA.md', 'karta_grada.py', 'karta_postavke.json'):
        dst = os.path.join(podaci, f)
        if os.path.exists(dst):
            postoji.append(f)
            continue
        shutil.copyfile(os.path.join(REPO, 'predlozak', f), dst)
        stvoreno.append(f)
        t = open(dst, encoding='utf-8').read()
        if f == 'definicija_grada.py':
            t = t.replace("GRAD = {'naziv': 'POPUNI', 'puni_naziv': 'Grad POPUNI', 'oznaka': 'POPUNI'}",
                          f"GRAD = {{'naziv': {naziv!r}, 'puni_naziv': {('Grad ' + naziv)!r}, 'oznaka': {oz!r}}}")
        elif f == 'DNEVNIK_GRADA.md':
            t = t.replace('Grad: …', f'Grad: {naziv}', 1)
            if master:
                t = t.replace('Master: … (putanja na SharePointu)', f'Master: {os.path.abspath(master)}', 1)
        elif f == 'karta_postavke.json':
            t = t.replace('PGH/GIS/POPUNI-grad', f'PGH/GIS/{oz}')
        open(dst, 'w', encoding='utf-8', newline='\n').write(t)
    for d in ('prije', 'poslije'):
        os.makedirs(os.path.join(rad, d), exist_ok=True)
    cmd = os.path.join(REPO, f'Pokreni_lokalno_{oz}.cmd')
    if not os.path.exists(cmd):
        redci = ['@echo off', 'chcp 65001 >nul',
                 f'rem Osobni pokretac dashboarda ({oz}). Putanje ostaju na ovom racunalu (git ovu datoteku ne prati).',
                 f'set "PGH_MASTER={os.path.abspath(master) if master else NEPOPUNJENO}"', f'set "PGH_PODACI={podaci}"',
                 'call "%~dp0app\\Pokreni_dashboard.cmd"', '']
        open(cmd, 'w', encoding='utf-8', newline='').write('\r\n'.join(redci))
    elif master and NEPOPUNJENO in open(cmd, encoding='utf-8', errors='replace').read():   # pokretač ranije stvoren bez Mastera
        t = open(cmd, encoding='utf-8', newline='').read().replace(NEPOPUNJENO, os.path.abspath(master))
        open(cmd, 'w', encoding='utf-8', newline='').write(t)
    print(f'{naziv} (oznaka {oz})')
    print(f'  mapa podataka: {podaci}')
    print(f'    stvoreno: {", ".join(stvoreno) or "—"}' + (f'; već postoji (nije dirano): {", ".join(postoji)}' if postoji else ''))
    print(f'  radna mapa:    {rad}\\prije, {rad}\\poslije')
    nepopunjen = NEPOPUNJENO in open(cmd, encoding='utf-8', errors='replace').read()
    print(f'  pokretač:      {cmd}' + ('   (upišite putanju do Mastera)' if nepopunjen else ''))
    print('\nDalje (UPUTA.md, dio C; u Claude Codeu: /pgh-dashboard ' + naziv + '):')
    print('  1. odluke s voditeljem plana → DNEVNIK_GRADA.md → popuniti definicija_grada.py (svako POPUNI)')
    print(f'  2. python skripte\\izgradi.py --podaci "{podaci}" --master "<Master grada>"')
    print('  3. karta: popuniti karta_grada.py (PROSTOR, OSNOVNA_KARTA) → python skripte\\karta_osnovna.py "<mapa podataka>"')


if __name__ == '__main__':
    main()
