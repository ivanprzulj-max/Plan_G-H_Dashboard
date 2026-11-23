# -*- coding: utf-8 -*-
"""Izvoz parametara motora iz Mastera grada — za rad sučelja bez Excela i za objavljenu presliku (artefakt).

Što nastaje:
  params_lokalno.json  parametri za JS presliku motora: opis strukture (meta), skalari i tablica mjera za oba stanja
                       uvjetnog prekidača, putanje po kontrolnim godinama, zadano stanje, brzi scenariji i tablica
                       kontrole naspram Mastera. Ide u MAPU PODATAKA GRADA (nikad u repozitorij).
  engine_dump.json     kontrolni rezultati Excela za niz scenarija — provjera JS preslike (adresa …/?paritet=1).

Pokretanje: python dump_engine.py <kopija Mastera izvan OneDrivea> --podaci <mapa podataka grada> [--slucajeva 12]
  (umjesto --podaci vrijedi i varijabla PGH_PODACI; obje datoteke zapisuju se u tu mapu)
"""
import datetime
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'app'))
sys.path.insert(0, HERE)
import db_listovi as db          # noqa: E402
import test_engine as te         # noqa: E402


def main():
    import win32com.client as w32
    argv = sys.argv[1:]
    opt = lambda k, d=None: argv[argv.index(k) + 1] if k in argv else d
    pos = [a for i, a in enumerate(argv) if not a.startswith('--') and (i == 0 or argv[i - 1] not in ('--podaci', '--slucajeva'))]
    podaci = opt('--podaci') or os.environ.get('PGH_PODACI')
    if not pos or not podaci:
        raise SystemExit(__doc__)
    path, podaci, n_rand = os.path.abspath(pos[0]), os.path.abspath(podaci), int(opt('--slucajeva', 12))
    os.makedirs(podaci, exist_ok=True)
    xl = w32.DispatchEx('Excel.Application'); xl.Visible = False; xl.DisplayAlerts = False; xl.AskToUpdateLinks = False
    wb = None
    try:
        wb = xl.Workbooks.Open(path, 0, True)
        M = db.meta(wb)
        try:
            spremljen = wb.BuiltinDocumentProperties('Last Save Time').Value
            spremljen = datetime.datetime(spremljen.year, spremljen.month, spremljen.day, spremljen.hour, spremljen.minute).strftime('%d. %m. %Y. %H:%M')
        except Exception:
            spremljen = datetime.datetime.fromtimestamp(os.path.getmtime(path)).strftime('%d. %m. %Y. %H:%M')
        P = db.paket(wb, M, os.path.basename(path), spremljen)     # prije prvog upisa: ulazi su zadani
        P['kontrola'] = db.kontrola(wb)                           # kontrola vrijedi za zadane ulaze
        P['izvezeno'] = datetime.date.today().isoformat()
        kljucevi = db.kljucevi(wb)
        scen = te.scenariji(M, P['zadano'], P['preseti'], P['d_raspon'], n_rand, 11)
        # zadani + brzi scenariji + po jedan sustavni za prekidač/resurs/el. obračun + nasumični
        biraj = [s for s in scen if s[0].startswith(('zadani', 'brzi scenarij', 'prekidač', 'resurs donja', 'el. grijanje niskougljično,', 'sve fiksirano',
                                                     'nasumični'))]
        cases = []
        for name, raw in biraj:
            st = db.normaliziraj(raw, M, P['zadano'], P['d_raspon'])
            db.upisi(wb, M, st)
            B = db.blok(wb, kljucevi)
            cases.append({'naziv': name, 'st': st, 'blok': {k: ([str(v) for v in row] if k == 'stat' else [db.num(v) for v in row]) for k, row in B.items()}})
        dst = os.path.join(podaci, 'engine_dump.json')
        json.dump({'verzija': M.get('verzija_motora'), 'grad': M['grad'], 'cases': cases}, open(dst, 'w', encoding='utf-8'), ensure_ascii=False,
                  separators=(',', ':'))
        print(f'zapisano {dst}: {len(cases)} slučajeva × {len(kljucevi)} redaka bloka')
        dst = os.path.join(podaci, 'params_lokalno.json')
        json.dump(P, open(dst, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
        print(f'zapisano {dst}: {M["grad"]["naziv"]}, motor v{M.get("verzija_motora")}, mjera {len(M["mjere"])}, brzih scenarija {len(P["preseti"])}, '
              f'kontrola {len(P["kontrola"])} redaka; Master spremljen {spremljen}')
    finally:
        if wb is not None:
            wb.Close(False)
        xl.Quit()


if __name__ == '__main__':
    main()
