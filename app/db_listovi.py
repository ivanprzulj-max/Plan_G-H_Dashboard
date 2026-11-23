# -*- coding: utf-8 -*-
"""Čitanje i pisanje listova motora (DB_*) preko Excel COM-a — zajedničko aplikaciji i skriptama.

Raspored listova nije upisan u kod: opisuje ga „meta” koju build_engine.py sprema u Master (imenovani raspon DB_meta)
i koja se ovdje čita. Sve funkcije primaju otvorenu radnu knjigu (COM objekt) i ništa ne spremaju.

Stanje scenarija (isto u aplikaciji, skriptama i JS preslici):
  {'r': %/god, 'prof': 'ravnomjerno' | <kratica profila>, 'd': GWh, 'res': 'donja'|'srednja'|'gornja', 'plin': godina,
   'el': 'konzervativno'|'niskougljično', 'prek': 'ne'|'da', 'potpore': [% po nositeljima iz meta['potpore']],
   'm': {oznaka: {'mode': 'auto'|'fiks'|'isklj', 'pct': 0–100}}}
"""
import json

MT_COLS = [chr(c) for c in range(ord('B'), ord('Z') + 1)] + ['AA']   # tablica mjera u DB_Motor: B..AA
PARAM_COLS = 'EFHIJKLMNOPQRSTUV'                                      # stupci koje koristi preslika motora
NACINI = ('auto', 'fiks', 'isklj')
RAZINE = ('donja', 'srednja', 'gornja')
EL = ('konzervativno', 'niskougljično')


def num(v, default=0.0):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else default


def _rng(wb, name):
    return wb.Names(name).RefersToRange


def meta(wb):
    """Opis strukture motora i sučelja (JSON iz raspona DB_meta)."""
    vals = _rng(wb, 'DB_meta').Value
    if not isinstance(vals, tuple):
        vals = ((vals,),)
    return json.loads(''.join(str(r[0]) for r in vals if r[0]))


def blok(wb, kljucevi=None):
    """Godišnji blok motora: {ključ: [vrijednosti po godinama]}."""
    if kljucevi is None:
        kljucevi = [r[0] for r in _rng(wb, 'DB_motor_kljucevi').Value]
    return {k: list(row) for k, row in zip(kljucevi, _rng(wb, 'DB_motor_blok').Value) if k}


def kljucevi(wb):
    return [r[0] for r in _rng(wb, 'DB_motor_kljucevi').Value]


def _fiks_dopusten(m):
    return m['uloga'] in ('cts', 'dec')


def normaliziraj(st, M, zadano=None, d_raspon=None):
    """Provjera i ograničavanje ulaza na dopuštene raspone; što nedostaje, uzima se iz zadanog stanja."""
    st, zadano = st or {}, zadano or {}

    def clamp(v, lo, hi, default):
        try:
            v = float(v)
        except (TypeError, ValueError):
            return default
        if v != v:
            return default
        return min(hi, max(lo, v))
    prof_k = (M.get('profil') or {}).get('kratko') or 'profil'
    d_lo, d_hi = d_raspon or (0.0, 1e6)
    g0, gn = M['godine'][0], M['godine'][-1]
    out = {
        'r': clamp(st.get('r'), 0, 4, num(zadano.get('r'))),
        'prof': st.get('prof') if st.get('prof') in ('ravnomjerno', prof_k) else zadano.get('prof', 'ravnomjerno'),
        'd': clamp(st.get('d'), d_lo, d_hi, num(zadano.get('d'), d_lo)),
        'res': st.get('res') if st.get('res') in RAZINE else zadano.get('res', 'gornja'),
        'plin': int(clamp(st.get('plin'), g0, gn, num(zadano.get('plin'), g0))),
        'el': st.get('el') if st.get('el') in EL else zadano.get('el', 'konzervativno'),
        'prek': st.get('prek') if st.get('prek') in ('ne', 'da') else zadano.get('prek', 'ne'),
        'm': {},
    }
    if not M.get('prekidac'):
        out['prek'] = 'ne'
    n = len(M['potpore'])
    zp = list(zadano.get('potpore') or []) + [0] * n
    sp = list(st.get('potpore') or [])
    out['potpore'] = [clamp(sp[i] if i < len(sp) else None, 0, 100, num(zp[i])) for i in range(n)]
    sm, zm = st.get('m') or {}, zadano.get('m') or {}
    for m in M['mjere']:
        c = m['oznaka']
        v = sm.get(c)
        if v is None:
            v = zm.get(c) or {'mode': m['zadano'][0], 'pct': m['zadano'][1]}
        if isinstance(v, (list, tuple)):
            mode, pct = (list(v) + ['auto', 100])[:2]
        else:
            mode, pct = v.get('mode', 'auto'), v.get('pct', 100)
        mode = mode if mode in NACINI else 'auto'
        if mode == 'fiks' and not _fiks_dopusten(m):
            mode = 'auto'
        out['m'][c] = {'mode': mode, 'pct': clamp(pct, 0, 100, 100.0)}
    return out


def ulazi(wb, M):
    """Trenutni ulazi u DB_Ulazi kao stanje scenarija."""
    ws = wb.Worksheets('DB_Ulazi')
    sk = [r[0] for r in ws.Range('C5:C11').Value]
    red = M['redovi']
    r0, r1 = red['mjere']
    mv = ws.Range(f'C{r0}:D{r1}').Value
    st = {'naziv': sk[0], 'r': num(sk[1]), 'd': num(sk[2]), 'res': sk[3], 'plin': int(num(sk[4])), 'el': sk[5], 'prek': sk[6],
          'prof': ws.Range(f'C{red["dinamika"]}').Value,
          'potpore': [100.0 * num(ws.Range(f'C{red["potpore"][k]}').Value) for k in M['potpore']],
          'm': {m['oznaka']: {'mode': row[0], 'pct': num(row[1])} for m, row in zip(M['mjere'], mv)}}
    return st


def upisi(wb, M, st):
    """Upis (normaliziranog) stanja u DB_Ulazi — samo u memoriji; Excel sam preračuna."""
    ws = wb.Worksheets('DB_Ulazi')
    red = M['redovi']
    r0, r1 = red['mjere']
    ws.Range('C6:C11').Value = ((st['r'],), (st['d'],), (st['res'],), (st['plin'],), (st['el'],), (st['prek'],))
    ws.Range(f'C{r0}:D{r1}').Value = tuple((st['m'][m['oznaka']]['mode'], st['m'][m['oznaka']]['pct']) for m in M['mjere'])
    ws.Range(f'C{red["dinamika"]}').Value = st['prof']
    for k, v in zip(M['potpore'], st['potpore']):
        ws.Range(f'C{red["potpore"][k]}').Value = v / 100.0


def _tablica_mjera(wb, M):
    T = {}
    oznake = {m['oznaka'] for m in M['mjere']}
    for row in _rng(wb, 'DB_motor_mjere').Value:
        if row[0] in oznake:
            T[row[0]] = {col: v for col, v in zip(MT_COLS, row) if col in PARAM_COLS and v not in (None, '')}
    return T


def _skalari(wb):
    return {row[5]: row[1] for row in _rng(wb, 'DB_motor_parametri').Value if row[5]}


def parametri(wb, M):
    """Parametri za presliku motora (JS, Python referenca): skalari P i tablica mjera T za oba stanja uvjetnog
    prekidača (formule u definiciji smiju ovisiti o njemu) te putanje po kontrolnim godinama."""
    ws = wb.Worksheets('DB_Ulazi')
    prije = ws.Range('C11').Value
    P, T = {}, {}
    for stanje in (('ne', 'da') if M.get('prekidac') else ('ne',)):
        ws.Range('C11').Value = stanje
        P[stanje], T[stanje] = _skalari(wb), _tablica_mjera(wb, M)
    ws.Range('C11').Value = prije if prije in ('ne', 'da') else 'ne'
    kt = _rng(wb, 'DB_motor_kontrolne').Value            # stupci B..; vrijednosti od stupca D
    ctrl = {'years': [v for v in kt[0][2:]], 'cool': list(kt[1][2:]), 'cts': list(kt[2][2:])}
    if len(kt) > 3:
        ctrl['el'] = list(kt[3][2:])
    return {'P': P, 'T': T, 'ctrl': ctrl}


def preseti(wb, M):
    """Brzi scenariji iz tablice DB_preseti (formule je izračunao Excel). Prazno polje = scenarij ga ne mijenja."""
    vals = _rng(wb, 'DB_preseti').Value
    info = {p['kljuc']: p for p in M.get('preseti') or []}
    out = []
    for row in vals[1:]:
        if not row[0]:
            continue
        kljuc = str(row[0])
        st = {}
        for k, v in zip(('r', 'prof', 'd', 'res', 'plin', 'el', 'prek'), row[2:9]):
            if v not in (None, ''):
                st[k] = int(v) if k == 'plin' else v
        st['m'] = {}
        for i, m in enumerate(M['mjere']):
            mode, pct = row[9 + 2 * i], row[10 + 2 * i]
            if mode in NACINI:
                st['m'][m['oznaka']] = {'mode': mode, 'pct': num(pct, 100.0)}
        out.append({'kljuc': kljuc, 'naziv': str(row[1] or kljuc), 'opis': (info.get(kljuc) or {}).get('opis', ''),
                    'zadani': bool((info.get(kljuc) or {}).get('zadani')), 'stanje': st})
    return out


def kontrola(wb):
    """Tablica kontrole naspram Mastera (vrijedi za zadane ulaze = ciljni scenarij Plana)."""
    rows = _rng(wb, 'DB_izlaz_kontrola').Value
    out = []
    for r in rows[1:]:
        if not r[0]:
            continue
        out.append({'naziv': r[0], 'motor': num(r[1]), 'master': num(r[2]), 'razlika': num(r[3]), 'tolerancija': num(r[4]),
                    'status': r[5], 'izvor': r[6] or ''})
    return out


def paket(wb, M, datoteka='', spremljen=None):
    """Sve što sučelje i preslika motora trebaju iz Mastera. Zvati odmah nakon otvaranja knjige, prije prvog upisa:
    ulazi u DB_Ulazi tada su zadani (ciljni scenarij Plana)."""
    zadano_raw = ulazi(wb, M)
    prm = parametri(wb, M)
    d0 = num(prm['P']['ne'].get('d0'))
    dr = [d0, max(float((M.get('sucelje') or {}).get('isporuka_max') or 0), d0 * 1.5)]
    zadano = normaliziraj(zadano_raw, M, zadano_raw, dr)
    return {'verzija': M.get('verzija_motora'), 'meta': M, 'P': prm['P'], 'T': prm['T'], 'ctrl': prm['ctrl'], 'zadano': zadano,
            'naziv_zadanog': zadano_raw.get('naziv') or '', 'preseti': preseti(wb, M), 'd_raspon': dr,
            'master': {'datoteka': datoteka, 'spremljen': spremljen}}


def primijeni_preset(st, preset):
    """Vraća novo stanje: preko trenutnog stanja upisuje ono što brzi scenarij zadaje."""
    out = json.loads(json.dumps(st))
    for k, v in preset['stanje'].items():
        if k == 'm':
            for c, mv in v.items():
                out['m'][c] = dict(mv)
        else:
            out[k] = v
    return out
