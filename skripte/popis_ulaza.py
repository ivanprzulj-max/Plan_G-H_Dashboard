# -*- coding: utf-8 -*-
"""Popis svega što motor čita iz Mastera grada — „ugovor o ulazima”.

Iz definicije grada (bez Excela) nastaje ULAZI_MOTORA.md: svaka referenca na list Mastera, po listovima i po
parametrima. Služi za provjeru definicije s voditeljem plana i za kontrolu nakon svake revizije Mastera (umetnuti
redak u izvornom listu tiho pomiče ono što motor čita).

Upotreba: python skripte/popis_ulaza.py --definicija <definicija_grada.py> [izlaz.md]
  izlaz: zadano ULAZI_MOTORA.md u mapi definicije (mapa podataka grada — ne u repozitoriju)
"""
import collections
import datetime
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pgh_definicija as pg      # noqa: E402
import build_engine as be        # noqa: E402

REF = re.compile(r"((?:'[^']+'|[A-Za-zČĆŽŠĐčćžšđ_][A-Za-z0-9ČĆŽŠĐčćžšđ_.]*))!\$?([A-Z]{1,3})\$?(\d+)(?::\$?([A-Z]{1,3})\$?(\d+))?")
OWN = ('DB_Ulazi', 'DB_Motor', 'DB_Izlazi', 'DB_Scenariji')


def main():
    pos = pg.bez_opcija()
    D = pg.ucitaj()
    L = be.Plan(D)
    out = os.path.abspath(pos[0]) if pos else os.path.join(os.path.dirname(D.putanja), 'ULAZI_MOTORA.md')
    by_sheet = collections.defaultdict(list)

    def refs(v, what):
        n = 0
        for m in REF.finditer(str(v)):
            sheet = m.group(1).strip("'")
            if sheet in OWN:
                continue
            by_sheet[sheet].append((m.group(2) + m.group(3) + ((':' + m.group(4) + m.group(5)) if m.group(4) else ''), what))
            n += 1
        return n

    def vrsta(v, kval=None):
        if isinstance(v, str) and v.startswith('='):
            return 'Master' if refs(v, '') else 'izvedeno'
        return f'konstanta [{kval}]' if kval else 'konstanta'

    def cell(v):
        s = (str(v).replace('.', ',') if isinstance(v, float) else str(v)).replace('|', '/')
        return f'`{s}`' if isinstance(v, str) and v.startswith('=') else s

    A = []
    a = A.append
    a(f'# Ulazi motora — {D.GRAD["naziv"]}')
    a('')
    a(f'Generirano {datetime.date.today().isoformat()} iz `{os.path.basename(D.putanja)}` skriptom `skripte/popis_ulaza.py` (motor v{pg.VERZIJA_MOTORA}). '
      '**Ne uređivati ručno** — nakon izmjene definicije pokrenuti skriptu ponovno.')
    a('')
    a('Vrste: **Master** = formula na list Mastera; **izvedeno** = formula na ćelije motora; **konstanta [M]** = vrijednost iz Mastera upisana kao '
      'broj (provjeriti pri svakoj reviziji); **konstanta [P]** = pretpostavka dashboarda koje u Masteru nema (u motoru narančasta ćelija).')
    a('')
    sk = []
    for s in L.SC:
        v = L.razrijesi(s['v'])
        k = vrsta(s['v'], s['kval'])
        refs(s['v'], f'{s["naziv"]}')
        sk.append(f'| C{L.SR[s["k"]]} | `{s["k"]}` | {s["naziv"]} | {s["jed"]} | {cell(v)} | {k} | {str(s["izvor"]).replace("|", "/")} |')
    mj = []
    head = dict(zip(be.MT_COLS, be.MT_HEAD))
    for c in D.CODES:
        m = D.M[c]
        rows = []
        for col, v in L.vrijednosti_mjere(c).items():
            if col == 'T':
                continue
            k = vrsta(v, 'P' if not (isinstance(v, str) and v.startswith('=')) and col != 'G' else None) if col != 'G' else 'tekst'
            refs(v, f'{c} {head[col]}')
            rows.append(f'| {col} | {head[col]} | {cell(v)} | {k} |')
        mj.append((c, m, rows))
    kg = D.KONTROLNE
    nizovi = [('Godine', kg['godine'], kg['bazna_godina']), (kg['hladjenje'].get('naziv', 'Hlađenje'), kg['hladjenje']['niz'], kg['hladjenje']['bazna']),
              (kg['isporuka'].get('naziv', 'Isporuka'), kg['isporuka']['niz'], kg['isporuka']['bazna'])]
    if D.ULOGA['el_grijanje']:
        nizovi.append((kg['el_grijanje'].get('naziv', 'El. grijanje'), kg['el_grijanje']['niz'], kg['el_grijanje']['bazna']))
    kn = []
    for naziv, niz, bazna in nizovi:
        rng = niz.replace('{s}', kg['stupci'][0]) + ':' + re.sub(r'^.*!', '', niz.replace('{s}', kg['stupci'][-1]))
        refs(rng, f'kontrolne godine: {naziv}')
        refs(bazna, f'bazna godina: {naziv}')
        kn.append(f'| {naziv} | {cell(rng)} | {cell(bazna)} |')
    kt = []
    for ch in D.KONTROLA:
        ms = ch.get('master') if ch.get('vrsta') != 'udio_obnove' else ch['vrijednosti'].replace('{s}', kg['stupci'][0]) + ' … ' + ch['vrijednosti'].replace('{s}', kg['stupci'][-1])
        refs(ms, f'kontrola: {ch["naziv"]}')
        kt.append(f'| {ch["naziv"]} | {cell(ch.get("motor", "udio obnove po kontrolnim godinama"))} | {cell(ms)} | {str(ch.get("tolerancija", 0)).replace(".", ",")} |')
    ul = []
    for kljuc in ('naziv', 'r', 'isporuka', 'resurs', 'plin_do', 'el_obracun', 'prekidac', 'dinamika'):
        if kljuc in D.ULAZI:
            v, nap = D.ulaz(kljuc)
            refs(v, f'zadani ulaz: {kljuc}')
            ul.append(f'| {kljuc} | {cell(v)} | {nap} |')
    for p in D.PRESETI:
        for k in pg.PRESET_POLJA:
            refs(p.get(k), f'brzi scenarij {p["kljuc"]}: {k}')

    a('## 1. Listovi Mastera koje motor čita')
    a('')
    a('| List | Broj referenci | Što se s njega čita (primjeri) |')
    a('|---|---|---|')
    for sheet in sorted(by_sheet, key=lambda s: -len(by_sheet[s])):
        what = '; '.join(dict.fromkeys(w for _, w in by_sheet[sheet] if w))
        a(f'| `{sheet}` | {len(by_sheet[sheet])} | {what[:230] + ("…" if len(what) > 230 else "")} |')
    a('')
    a(f'Ukupno {sum(len(v) for v in by_sheet.values())} referenci na {len(by_sheet)} listova.')
    a('')
    a('## 2. Skalarni parametri (DB_Motor, stupac C)')
    a('')
    a('| Ćelija | Ključ | Parametar | Jedinica | Vrijednost / formula | Vrsta | Izvor / napomena |')
    a('|---|---|---|---|---|---|---|')
    A.extend(sk)
    a('')
    a('## 3. Tablica mjera (DB_Motor)')
    a('')
    for c, m, rows in mj:
        a(f'### {c} — {m["naziv"]} · uloga `{m["uloga"]}` · redak {L.M[c]} · zadano {m["nacin"]}, {str(m["udio"]).replace(".", ",")} %')
        a('')
        a('| Stupac | Značenje | Vrijednost / formula | Vrsta |')
        a('|---|---|---|---|')
        A.extend(rows)
        a('')
    a('## 4. Putanje po kontrolnim godinama')
    a('')
    a('| Niz | Kontrolne godine | Bazna godina |')
    a('|---|---|---|')
    A.extend(kn)
    a('')
    a('## 5. Kontrola naspram ciljnog scenarija Plana')
    a('')
    a('| Pokazatelj | Motor | Master | Tolerancija |')
    a('|---|---|---|---|')
    A.extend(kt)
    a('')
    a('## 6. Zadani ulazi (ciljni scenarij)')
    a('')
    a('| Ulaz | Zadano | Napomena |')
    a('|---|---|---|')
    A.extend(ul)
    a('')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, 'w', encoding='utf-8', newline='\n').write('\n'.join(A) + '\n')
    print(f'zapisano {out}: {sum(len(v) for v in by_sheet.values())} referenci na {len(by_sheet)} listova; skalara {len(sk)}, mjera {len(mj)}')


if __name__ == '__main__':
    main()
