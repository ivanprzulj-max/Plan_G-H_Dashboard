# -*- coding: utf-8 -*-
"""Usporedba dviju verzija Mastera ćeliju po ćeliju — dokaz da gradnja motora nije dirnula ostatak Mastera.

Uspoređuju se FORMULE i SPREMLJENI REZULTATI na svim listovima osim listova motora (prefiks DB_). Samo čitanje
(openpyxl); datoteke se ne mijenjaju. Pokreće se na kopijama izvan OneDrivea: <prije> = kopija kanonskog Mastera
prije gradnje, <poslije> = kopija s novim motorom.

Upotreba: python skripte/usporedi_listove.py <prije.xlsx> <poslije.xlsx> [--prefiks DB_] [--dopusti LOG_IZMJENA ...]
  --prefiks   listovi s tim prefiksom se preskaču (zadano DB_)
  --dopusti   listovi na kojima su razlike očekivane (npr. LOG_IZMJENA dobiva nove retke); ispisuju se, ali ne ruše provjeru
Izlazni kod: 0 = bez neočekivanih razlika, 1 = ima razlika.

Napomena: ako Excel pri spremanju osvježi zastarjele spremljene rezultate (Master prije toga mijenjan izvan Excela),
razlike će se pojaviti samo u „vrijednostima” — to treba zapisati u evidenciju izmjena Mastera kao zaseban redak.
"""
import math
import sys
import warnings

import openpyxl

warnings.filterwarnings('ignore', category=UserWarning)   # openpyxl: nepodržana proširenja uvjetnog oblikovanja


def arg_list(flag):
    out = []
    if flag in sys.argv:
        i = sys.argv.index(flag) + 1
        while i < len(sys.argv) and not sys.argv[i].startswith('--'):
            out.append(sys.argv[i]); i += 1
    return out


def norm(v):
    """Formule polja (ArrayFormula) uspoređuju se po tekstu i rasponu, ne po identitetu objekta."""
    if hasattr(v, 'text') and hasattr(v, 'ref'):
        return ('polje', v.ref, v.text)
    return v


def same(x, y):
    x, y = norm(x), norm(y)
    if x == y:
        return True
    return isinstance(x, (int, float)) and isinstance(y, (int, float)) and math.isclose(x, y, rel_tol=1e-9, abs_tol=1e-9)


def main():
    pos = [a for a in sys.argv[1:] if not a.startswith('--')]
    if len(pos) < 2:
        raise SystemExit(__doc__)
    a_path, b_path = pos[0], pos[1]
    prefix = (arg_list('--prefiks') or ['DB_'])[0]
    allowed = set(arg_list('--dopusti'))
    res = {}
    for vals in (False, True):
        wa = openpyxl.load_workbook(a_path, data_only=vals, keep_links=False)
        wb = openpyxl.load_workbook(b_path, data_only=vals, keep_links=False)
        na = [n for n in wa.sheetnames if not n.startswith(prefix)]
        nb = [n for n in wb.sheetnames if not n.startswith(prefix)]
        if set(na) != set(nb):
            res.setdefault('(popis listova)', {})['razlika'] = [('', sorted(set(na) - set(nb)), sorted(set(nb) - set(na)))]
        for n in na:
            if n not in nb:
                continue
            sa, sb = wa[n], wb[n]
            diffs = []
            # samo ćelije koje postoje u barem jednoj verziji (prazni dijelovi lista se ne obilaze)
            ca = {(c.row, c.column): c.value for row in sa.iter_rows() for c in row if c.value is not None}
            cb = {(c.row, c.column): c.value for row in sb.iter_rows() for c in row if c.value is not None}
            for key in ca.keys() | cb.keys():
                x, y = ca.get(key), cb.get(key)
                if x is y or x == y:          # brzi put: velika većina ćelija
                    continue
                if not same(x, y):
                    diffs.append((f'{openpyxl.utils.get_column_letter(key[1])}{key[0]}', x, y))
            diffs.sort(key=lambda d: (len(d[0]), d[0]))
            if diffs:
                res.setdefault(n, {})['vrijednosti' if vals else 'formule'] = diffs
        print(('spremljeni rezultati' if vals else 'formule') + f': uspoređeno {len(na)} listova')
    bad = 0
    for n, d in res.items():
        ok = n in allowed
        for k, lst in d.items():
            print(f'{"(očekivano) " if ok else "RAZLIKA "}{n} [{k}]: {len(lst)} ćelija; npr. ' + '; '.join(f'{a}: {str(x)[:40]!r} → {str(y)[:40]!r}' for a, x, y in lst[:4]))
        bad += 0 if ok else 1
    if not res:
        print(f'NEMA RAZLIKA izvan listova {prefix}*')
    elif not bad:
        print('Nema neočekivanih razlika.')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
