# -*- coding: utf-8 -*-
"""Cijeli postupak gradnje i provjere motora jednom naredbom — na KOPIJAMA Mastera.

Kanonski Master se ne mijenja: skripta ga samo kopira u radnu mapu izvan OneDrivea i sve radi ondje. Redom:
  1. provjera definicije grada i popis ulaza (ULAZI_MOTORA.md u mapi podataka)
  2. kopije Mastera: <rad>/prije i <rad>/poslije
  3. gradnja motora u kopiji „poslije” (listovi DB_*)
  4. neovisna provjera: Excel naspram Python izračuna (test_engine.py)
  5. usporedba ostalih listova prije/poslije (usporedi_listove.py) — dokaz da ostatak Mastera nije dirnut
  6. izvoz parametara za sučelje i presliku (dump_engine.py) u mapu podataka
Na kraju ispisuje sažetak, kontrolu naspram ciljnog scenarija Plana i sljedeći korak.

Upotreba: python skripte/izgradi.py --podaci <mapa podataka grada> --master <Master grada> [--rad <radna mapa>]
                                    [--bez-kopiranja] [--bez-usporedbe] [--nasumicnih 40]
  --rad             radna mapa izvan OneDrivea (zadano C:\\pgh-rad\\<oznaka grada>; korijen se mijenja varijablom PGH_RAD)
  --definicija      definicija grada ako nije u mapi podataka (zadano <mapa podataka>\\definicija_grada.py)
  --bez-kopiranja   koristi postojeće kopije u radnoj mapi (npr. kad je Master u međuvremenu otvoren)
  --bez-usporedbe   preskoči korak 5 (na velikom Masteru traje nekoliko minuta); prije upisa u kanonski Master obavezan
Upis u kanonski Master NIJE dio ove skripte: radi se zasebno, nakon izričitog odobrenja (UPUTA.md, C-6).
"""
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pgh_definicija as pg   # noqa: E402


def pokreni(naziv, args, znak=None, rep=12):
    """Pokreće skriptu; vraća (uspjeh, izlaz). znak = tekst koji mora biti u izlazu."""
    print(f'\n── {naziv} ' + '─' * max(4, 86 - len(naziv)))
    t0 = time.time()
    env = dict(os.environ, PYTHONIOENCODING='utf-8')
    r = subprocess.run([sys.executable] + args, capture_output=True, text=True, encoding='utf-8', errors='replace', env=env)
    out = (r.stdout or '') + (r.stderr or '')
    redci = [x for x in out.splitlines() if x.strip() and 'Warning' not in x]
    for x in redci[-rep:]:
        print('   ' + x[:230])
    ok = r.returncode == 0 and (znak is None or znak in out)
    print(f'   → {"U REDU" if ok else "NIJE PROŠLO"} ({time.time() - t0:.0f} s)')
    return ok, out


def main():
    try:   # napredak se vidi odmah i kad izlaz ide u cijev ili datoteku (npr. kad skriptu pokreće Claude Code)
        sys.stdout.reconfigure(line_buffering=True)
    except Exception:
        pass
    argv = sys.argv[1:]
    opt = lambda k, d=None: argv[argv.index(k) + 1] if k in argv else d
    podaci = opt('--podaci') or os.environ.get('PGH_PODACI')
    master = opt('--master') or os.environ.get('PGH_MASTER')
    if not podaci or not master:
        raise SystemExit(__doc__)
    podaci, master = os.path.abspath(podaci), os.path.abspath(master)
    definicija = opt('--definicija') or os.path.join(podaci, 'definicija_grada.py')
    D = pg.ucitaj(definicija)          # zaustavlja se s popisom grešaka ako definicija nije ispravna
    rad = os.path.abspath(opt('--rad') or os.path.join(os.environ.get('PGH_RAD') or 'C:\\pgh-rad', D.GRAD['oznaka']))
    prije, poslije = os.path.join(rad, 'prije', os.path.basename(master)), os.path.join(rad, 'poslije', os.path.basename(master))
    if 'onedrive' in rad.lower() or 'sharepoint' in rad.lower():
        raise SystemExit(f'Radna mapa {rad} je u sinkroniziranoj mapi — odaberite mapu izvan OneDrivea (--rad).')
    print(f'Grad: {D.GRAD["naziv"]} · mjera {len(D.CODES)} · definicija {definicija}')
    print(f'Master: {master}\nRadna mapa: {rad}\nMapa podataka: {podaci}')
    os.makedirs(podaci, exist_ok=True)
    rez = []

    ok, _ = pokreni('1. Popis ulaza (ULAZI_MOTORA.md)', [os.path.join(HERE, 'popis_ulaza.py'), '--definicija', definicija, os.path.join(podaci, 'ULAZI_MOTORA.md')])
    rez.append(('Definicija i popis ulaza', ok))
    if not ok:
        return zavrsi(rez)

    if '--bez-kopiranja' not in argv:
        if not os.path.isfile(master):
            raise SystemExit(f'Master nije pronađen: {master}')
        if os.path.exists(os.path.join(os.path.dirname(master), '~$' + os.path.basename(master))):
            raise SystemExit('Master je otvoren u Excelu. Zatvorite ga pa ponovite (ili --bez-kopiranja uz postojeće kopije).')
        for p in (prije, poslije):
            os.makedirs(os.path.dirname(p), exist_ok=True)
            shutil.copy2(master, p)
        print(f'\n── 2. Kopije Mastera: {prije} i {poslije}')
    elif not (os.path.isfile(prije) and os.path.isfile(poslije)):
        raise SystemExit(f'--bez-kopiranja: nema kopija u {rad} (prije/ i poslije/).')
    rez.append(('Kopije Mastera izvan OneDrivea', True))

    ok, out = pokreni('3. Gradnja motora u kopiji', [os.path.join(HERE, 'build_engine.py'), poslije, '--definicija', definicija, '--zamijeni'],
                      znak='greške u ćelijama: 0', rep=30)
    rez.append(('Gradnja motora (0 grešaka u ćelijama)', ok))
    kontrola = [x.strip() for x in out.splitlines() if x.strip().startswith("('")]
    if not ok:
        return zavrsi(rez)

    ok, _ = pokreni('4. Excel naspram neovisnog Python izračuna',
                    [os.path.join(HERE, 'test_engine.py'), poslije, '--tiho', '--nasumicnih', opt('--nasumicnih', '40')], znak='U REDU', rep=6)
    rez.append(('Motor = neovisna referenca', ok))

    if '--bez-usporedbe' in argv:
        rez.append(('Ostatak Mastera netaknut', None))
    else:
        ok5, _ = pokreni('5. Usporedba ostalih listova prije/poslije (može potrajati)', [os.path.join(HERE, 'usporedi_listove.py'), prije, poslije], rep=6)
        rez.append(('Ostatak Mastera netaknut', ok5))

    ok6, _ = pokreni('6. Izvoz parametara u mapu podataka', [os.path.join(HERE, 'dump_engine.py'), poslije, '--podaci', podaci], rep=4)
    rez.append(('Parametri za sučelje i presliku', ok6))
    return zavrsi(rez, kontrola, poslije, podaci, master)


def zavrsi(rez, kontrola=None, poslije=None, podaci=None, master=None):
    print('\n══ SAŽETAK ' + '═' * 80)
    for naziv, ok in rez:
        print(f'  [{"✓" if ok else "–" if ok is None else "✗"}] {naziv}' + ('' if ok is not None else ' (preskočeno)'))
    sve = all(ok for _, ok in rez if ok is not None) and len(rez) >= 6
    if kontrola:
        odst = [k for k in kontrola if "'odstupa'" in k]
        print(f'\n  Kontrola naspram ciljnog scenarija Plana: {len(kontrola) - len(odst)} od {len(kontrola)} ✓')
        for k in odst:
            print('    odstupa:', k[:200])
        if odst:
            print('    Svako odstupanje treba objašnjenje u dnevniku grada (UPUTA.md, C-5); tolerancija se ne širi.')
    if sve:
        print(f'\n  Sljedeće: (a) pokrenite dashboard nad kopijom:  python app\\app.py --master "{poslije}" --podaci "{podaci}"')
        print('            (b) provjerite adresu  http://127.0.0.1:8765/?paritet=1  →  U REDU')
        print('            (c) upis u kanonski Master tek nakon izričitog odobrenja voditelja plana (UPUTA.md, C-6):')
        print(f'                sigurnosna kopija → build_engine.py "{poslije}" --definicija … --zamijeni --log "odobrio …" → kopirati na mjesto')
    else:
        print('\n  Postupak nije prošao do kraja — ispravite prvo navedeno pa ponovite. Kanonski Master nije dirnut.')
    return 0 if sve else 1


if __name__ == '__main__':
    sys.exit(main())
