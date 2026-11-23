# -*- coding: utf-8 -*-
"""Provjera motora DB_* neovisnim Python izračunom istih pravila (bez Excela) i mjerenje odziva.

Skripta otvara kopiju Mastera samo za čitanje, čita opis strukture (DB_meta) i parametre, pa za niz scenarija
(zadani, brzi scenariji, sustavne promjene svake mjere i ulaza, nasumični) uspoređuje CIJELI godišnji blok motora
s funkcijom `reference` ispod. Razlika mora ostati na razini strojne točnosti.

Pokretanje: python test_engine.py <kopija Mastera izvan OneDrivea> [--nasumicnih 40] [--sjeme 7] [--tiho]
Izlazni kod: 0 = poklapa se (najveća razlika < 1e-6 i svi ključevi pokriveni), 1 = ne poklapa se.
"""
import os
import random
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'app'))
import db_listovi as db   # noqa: E402

PRAG = 1e-6


def interp(x, xs, ys):
    if x >= xs[-1]:
        return ys[-1]
    i = max(k for k in range(len(xs)) if xs[k] <= x)
    return ys[i] + (ys[i + 1] - ys[i]) * (x - xs[i]) / (xs[i + 1] - xs[i])


def koraci(y, lista, ukljucivo):
    """Stepenasta vrijednost: [(godina, vrijednost), …, (None, zadnja)]; ukljucivo=True → vrijedi do uključivo godine."""
    for god, v in lista:
        if god is None or (y <= god if ukljucivo else y < god):
            return v
    return lista[-1][1]


def reference(st, M, P, T, ctrl):
    """Neovisna implementacija pravila motora. st = stanje scenarija; M = meta; P, T = skalari i tablica mjera za
    stanje uvjetnog prekidača iz st; ctrl = putanje po kontrolnim godinama. Vraća {ključ: niz po godinama}."""
    Y = M['godine']; n = len(Y); G0, GN = Y[0], Y[-1]
    MJ = {m['oznaka']: m for m in M['mjere']}
    CTS, DEC, U = M['cts'], M['dec'], M['uloge']
    K = lambda c: MJ[c]['k']
    t = lambda c, col: db.num(T[c].get(col))
    mode = lambda c: st['m'][c]['mode']
    pct = lambda c: st['m'][c]['pct']
    on = lambda c: mode(c) != 'isklj'
    z = lambda: [0.0] * n
    R = {}
    sp, ek, hl, ind = U['spremnik'], U['el_kotao'], U['hladjenje'], U['industrija']
    pvz, pve, elg = U['pv_zgrade'], U['pv_elektrana'], U['el_grijanje']
    sw = bool(M.get('prekidac')) and st['prek'] == 'da'
    loss = P['gubici']
    res = M.get('resurs')
    res_lim = P['res_' + st['res']] if res else None

    def rank(keys):
        return {k: sum(1 for q in keys if t(q, 'E') < t(k, 'E')) + sum(1 for q in keys[:keys.index(k) + 1] if t(q, 'E') == t(k, 'E')) for k in keys}

    def alloc(keys, rk, caps, dem):
        fix = [k for k in keys if mode(k) == 'fiks']; au = [k for k in keys if mode(k) == 'auto']
        sf = sum(caps[k] for k in fix)
        kf = dem / sf if sf > dem else 1.0
        rem = dem - min(sf, dem)
        a = {k: 0.0 for k in keys}
        for k in fix:
            a[k] = caps[k] * kf
        for k in au:
            a[k] = min(caps[k], max(0.0, rem - sum(caps[q] for q in au if rk[q] < rk[k])))
        return a, sf, kf, rem

    rkC, rkD = rank(CTS), rank(DEC)
    for k in ['prof', 'rate', 'share', 'sav', 'Q', 'cool', 'frac', 'D', 'prevD', 'P', 'Pn', 'fixC', 'kfixC', 'remC', 'gas', 'unC', 'resC', 'shareC',
              'thr', 'decD', 'ramp', 'decR', 'unD', 'resD', 'cov', 'covP', 'gap']:
        R[k] = z()
    R['stat'] = [''] * n
    for c in CTS + DEC:
        R['cap_' + K(c)] = z(); R['a_' + K(c)] = z()
    if ek:
        R['a_ek'] = z(); R['n_ek'] = z()
    if elg:
        R['elT'] = z(); R['elC'] = z()
    if DEC:
        for k in ('fixD', 'kfixD', 'remD'):
            R[k] = z()
        if res:
            R['capraw_' + K(res['dec'])] = z(); R['resCut'] = z()
    if hl:
        for k in ('hl', 'mw_hl', 'hl_p', 'el_hl'):
            R[k] = z()
    if ind:
        for k in ('h_ind', 'el_ind', 'mw_ind'):
            R[k] = z()
    profil = [tuple(x) for x in M['profil']['koraci']]
    pragovi = [tuple(x) for x in M['pragovi']]
    prof_niz = [koraci(y, profil, True) for y in Y]
    r_prof = sum(prof_niz) / n
    cts_put = ctrl['cts']
    kum = 0.0
    for i, y in enumerate(Y):
        # potražnja
        rate = st['r'] if st['prof'] == 'ravnomjerno' else prof_niz[i] * st['r'] / r_prof
        kum += rate
        share = min(100.0, kum)
        sav = P['usteda100'] * share / 100; Q = P['q0'] - sav
        cool = interp(y, ctrl['years'], ctrl['cool'])
        # centralizirani sustav
        lin = (y - G0) / (n - 1)
        fr = lin if cts_put[-1] == cts_put[1] else (interp(y, ctrl['years'], cts_put) - cts_put[1]) / (cts_put[-1] - cts_put[1])
        fr = max(0.0, min(1.0, fr))
        D = P['d0'] + fr * (st['d'] - P['d0'])
        prevD = P['d0'] if i == 0 else R['D'][i - 1]
        Pp = D / (1 - loss)
        a_ek = 0.0
        if ek and on(ek) and (not sp or (on(sp) and pct(sp) > 0)) and y >= t(ek, 'H'):
            a_ek = min(Pp, pct(ek) / 100 * t(ek, 'F') * t(ek, 'Q') / 1000)
        Pn = Pp - a_ek
        caps = {}
        for c in CTS:
            if not on(c) or y < t(c, 'H') or (MJ[c]['uvjet_prekidac'] and not sw):
                caps[c] = 0.0
            else:
                caps[c] = min(pct(c) / 100 * t(c, 'F'), t(c, 'F') if y >= t(c, 'J') else t(c, 'I'))
        a, sf, kf, rem = alloc(CTS, rkC, caps, Pn)
        s = sum(a[c] for c in CTS)
        gas = max(0.0, Pn - s) if y <= st['plin'] else 0.0
        unC = max(0.0, Pn - s - gas)
        shareC = s / (Pp - unC) * 100 if Pp - unC > 0 else 0.0
        thr = koraci(y, pragovi, False)
        # decentralizirano
        decD = max(0.0, Q - D); ramp = max(0.0, min(1.0, (y - G0) / (n - 1)))
        elT = elC = 0.0
        if elg:
            elT = 0.0 if not on(elg) else interp(y, ctrl['years'], ctrl['el']) * (1 - (1 - pct(elg) / 100) * ramp)
            elC = min(elT, decD) if st['el'] == 'niskougljično' else 0.0
        decR = decD - elC
        dc = {c: (0.0 if not on(c) else pct(c) / 100 * t(c, 'F') * ramp) for c in DEC}
        if res and DEC:
            rd = res['dec']
            raw = dc[rd]
            dc[rd] = min(raw, max(0.0, res_lim - a[res['cts']]))
            R['capraw_' + K(rd)][i] = raw; R['resCut'][i] = raw - dc[rd]
        sd = 0.0
        if DEC:
            b, sfd, kfd, remd = alloc(DEC, rkD, dc, decR)
            sd = sum(b[c] for c in DEC)
            R['fixD'][i], R['kfixD'][i], R['remD'][i] = sfd, kfd, remd
            for c in DEC:
                R['cap_' + K(c)][i] = dc[c]; R['a_' + K(c)][i] = b[c]
        cov = s * (1 - loss) + sd + elC
        # zapis
        for k, v in (('prof', prof_niz[i]), ('rate', rate), ('share', share), ('sav', sav), ('Q', Q), ('cool', cool), ('frac', fr), ('D', D),
                     ('prevD', prevD), ('P', Pp), ('Pn', Pn), ('fixC', sf), ('kfixC', kf), ('remC', rem), ('gas', gas), ('unC', unC), ('resC', s),
                     ('shareC', shareC), ('thr', thr), ('decD', decD), ('ramp', ramp), ('decR', decR), ('unD', max(0.0, decR - sd)), ('resD', sd),
                     ('cov', cov), ('covP', min(100.0, cov / Q * 100) if Q > 0 else 0.0), ('gap', max(0.0, Q - cov))):
            R[k][i] = v
        R['stat'][i] = 'DA' if shareC + 0.0001 >= thr else 'NE'
        for c in CTS:
            R['cap_' + K(c)][i] = caps[c]; R['a_' + K(c)][i] = a[c]
        if ek:
            R['a_ek'][i] = a_ek; R['n_ek'][i] = a_ek * (1 - loss)
        if elg:
            R['elT'][i] = elT; R['elC'][i] = elC
        if hl:
            h = 0.0 if not on(hl) else min(cool, pct(hl) / 100 * t(hl, 'F') * ramp)
            R['hl'][i] = h
            R['mw_hl'][i] = 0.0 if not on(hl) else pct(hl) / 100 * P['hl_snaga'] * ramp
            R['hl_p'][i] = h / cool * 100 if cool > 0 else 0.0
            R['el_hl'][i] = h / t(hl, 'S')
        if ind:
            h = 0.0 if (not on(ind) or y < t(ind, 'H')) else pct(ind) / 100 * t(ind, 'F')
            R['h_ind'][i] = h; R['el_ind'][i] = h * P['ind_omjer']; R['mw_ind'][i] = h / t(ind, 'Q') * 1000

    # ---- izgradnja i CAPEX centraliziranog sustava
    cum = lambda v: [sum(v[:i + 1]) for i in range(n)]
    built = {c: max(R['a_' + K(c)]) for c in CTS}
    first = {c: next((Y[i] for i, v in enumerate(R['a_' + K(c)]) if v > 0.01), None) for c in CTS}
    faza2 = {c: next((Y[i] for i, v in enumerate(R['a_' + K(c)]) if v > t(c, 'I') + 0.01), None) for c in CTS}
    for c in CTS:
        cx = z()
        if built[c] > 0.01:
            for i, y in enumerate(Y):
                if y == first[c]:
                    cx[i] += t(c, 'K') + t(c, 'L') * min(built[c], t(c, 'I')) / t(c, 'F')
                if faza2[c] is not None and y == faza2[c]:
                    cx[i] += t(c, 'L') * (built[c] - t(c, 'I')) / t(c, 'F')
        R['cx_' + K(c)] = cx
    if sp:
        cx = z(); b = pct(sp) / 100 * t(sp, 'F')
        if on(sp):
            for i, y in enumerate(Y):
                if y == t(sp, 'H'):
                    cx[i] += t(sp, 'L') / t(sp, 'F') * min(b, t(sp, 'F') if t(sp, 'J') <= t(sp, 'H') else t(sp, 'I'))
                if t(sp, 'J') > t(sp, 'H') and y == t(sp, 'J'):
                    cx[i] += t(sp, 'L') / t(sp, 'F') * max(0.0, b - t(sp, 'I'))
        R['cx_sp'] = cx
    if ek:
        ukl = on(ek) and (not sp or (on(sp) and pct(sp) > 0))
        R['cx_ek'] = [t(ek, 'K') if (ukl and y == t(ek, 'H')) else 0.0 for y in Y]
    if pve:
        R['cx_pve'] = [t(pve, 'K') * pct(pve) / 100 if (on(pve) and y == t(pve, 'H')) else 0.0 for y in Y]
    d1 = P['d_ref1']
    R['cx_net'] = [P['jed_mreze'] * max(0.0, min(R['D'][i], d1) - min(R['prevD'][i], d1))
                   + P['jed_mreze_iznad'] * max(0.0, max(R['D'][i], d1) - max(R['prevD'][i], d1)) for i in range(n)]
    klase = [x['kljuc'] for x in M['nositelji']]
    kr = {x['kljuc']: x['kr'] for x in M['nositelji']}
    for kl in ('operator', 'drugi', 'komunalno'):
        if kl not in klase:
            continue
        dijelovi = [R['cx_' + K(c)] for c in CTS if MJ[c]['nositelj'] == kl]
        dijelovi += [R['cx_' + q] for q, mm in (('sp', sp), ('ek', ek), ('pve', pve)) if mm and MJ[mm]['nositelj'] == kl]
        if kl == 'operator':
            dijelovi.append(R['cx_net'])
        R['cx_' + kr[kl]] = [sum(d[i] for d in dijelovi) for i in range(n)]
    for c in CTS:
        R['k_' + K(c)] = cum(R['cx_' + K(c)])
    if sp:
        R['k_sp'] = cum(R['cx_sp'])
    if ek:
        R['k_ek'] = cum(R['cx_ek'])
    R['k_net'] = cum(R['cx_net'])
    for c in CTS:
        R['mw_' + K(c)] = [((built[c] if (faza2[c] is not None and y >= faza2[c]) else min(built[c], t(c, 'I'))) / t(c, 'Q') * 1000)
                           if R['k_' + K(c)][i] > 0 else 0.0 for i, y in enumerate(Y)]
    if ek:
        R['mw_ek'] = [t(ek, 'F') if R['k_ek'][i] > 0 else 0.0 for i in range(n)]
    # ---- snaga i sistemski LCOH
    R['peak'] = [P['vrh_po_gwh'] * R['P'][i] for i in range(n)]
    R['firm'] = [sum(R['mw_' + K(c)][i] * t(c, 'R') for c in CTS) for i in range(n)]
    R['defMW'] = [max(0.0, R['peak'][i] - R['firm'][i]) for i in range(n)]
    if sp:
        b = pct(sp) / 100 * t(sp, 'F')
        R['mw_sp'] = [P['sp_snaga'] * min(b, t(sp, 'F') if y >= t(sp, 'J') else t(sp, 'I')) / t(sp, 'F') if R['k_sp'][i] > 0 else 0.0
                      for i, y in enumerate(Y)]
    R['resMW'] = [P['snaga_rezerve']] * n
    R['fixM'], R['varM'], R['lcoh'] = z(), z(), z()
    for i, y in enumerate(Y):
        fx = sum(R['k_' + K(c)][i] * t(c, 'V') + t(c, 'N') * R['mw_' + K(c)][i] / 1000 for c in CTS)
        if sp:
            fx += R['k_sp'][i] * t(sp, 'V')
        fx += P['trosak_rezerve']
        vr = sum(R['a_' + K(c)][i] * t(c, 'O') for c in CTS)
        if ek:
            fx += R['k_ek'][i] * t(ek, 'V') + t(ek, 'N') * R['mw_ek'][i] / 1000 - (P['ek_prihod'] if (R['k_ek'][i] > 0 and y >= P['ek_prihod_od']) else 0.0)
            vr += R['a_ek'][i] * t(ek, 'O')
        vr = (vr + R['gas'][i] * P['trosak_plina']) / 1000
        served = R['P'][i] - R['unC'][i]
        R['fixM'][i], R['varM'][i] = fx, vr
        R['lcoh'][i] = (fx + vr) / served * 1000 if served > 0 else 0.0
    # ---- decentralizirano, hlađenje, fotonapon na zgradama, industrija
    dec_dijelovi = []
    for c in DEC:
        mwr = [max(R['a_' + K(c)][:i + 1]) / t(c, 'Q') * 1000 for i in range(n)]
        R['mwr_' + K(c)] = mwr
    for c in DEC:
        mwr = R['mwr_' + K(c)]
        R['cx_' + K(c)] = [(mwr[i] - (mwr[i - 1] if i else 0.0)) * t(c, 'M') / 1000 for i in range(n)]
        dec_dijelovi.append(R['cx_' + K(c)])
    if hl:
        R['cx_hl'] = [(R['mw_hl'][i] - (R['mw_hl'][i - 1] if i else 0.0)) * t(hl, 'M') / 1000 for i in range(n)]
        dec_dijelovi.append(R['cx_hl'])
    if pvz:
        R['cx_pvz'] = [pct(pvz) / 100 * t(pvz, 'F') * t(pvz, 'M') / 1000 / (GN - t(pvz, 'H') + 1) if (on(pvz) and y >= t(pvz, 'H')) else 0.0 for y in Y]
        dec_dijelovi.append(R['cx_pvz'])
    R['cx_dec'] = [sum(d[i] for d in dec_dijelovi) for i in range(n)]
    if ind:
        R['cx_ind'] = [pct(ind) / 100 * t(ind, 'L') if (on(ind) and y == t(ind, 'H')) else 0.0 for y in Y]
    # ---- obnova i nositelji
    R['cx_ren'] = [P['capex_pb'] * R['rate'][i] for i in range(n)]
    R['cx_renP'] = [v * P['udio_javnih'] for v in R['cx_ren']]
    R['cx_renV'] = [R['cx_ren'][i] - R['cx_renP'][i] for i in range(n)]
    izvor = {'grad': R['cx_renP'], 'operator': R.get('cx_op'), 'drugi': R.get('cx_dn'), 'komunalno': R.get('cx_kom'), 'privatno_zgrade': R['cx_renV'],
             'privatno_oie': R['cx_dec'], 'industrija': R['cx_ind'] if ind else z()}
    for kl in klase:
        R['o_' + kr[kl]] = list(izvor[kl])
    R['o_tot'] = [sum(R['o_' + kr[kl]][i] for kl in klase) for i in range(n)]
    for kl in klase:
        R['c_' + kr[kl]] = cum(R['o_' + kr[kl]])
    R['c_tot'] = [sum(R['c_' + kr[kl]][i] for kl in klase) for i in range(n)]
    R['c_ren'] = cum(R['cx_ren'])
    R['s_tot'] = [sum(R['c_' + kr[kl]][i] * st['potpore'][j] / 100 for j, kl in enumerate(M['potpore'])) for i in range(n)]
    # ---- električna bilanca
    R['elHP'] = z()
    for i in range(n):
        e = 0.0
        for c in CTS + DEC:
            if MJ[c]['pomocna_el']:
                e += R['a_' + K(c)][i] * P['pom_' + K(c)]
            if MJ[c]['dizalica_topline']:
                if not MJ[c]['spf_moze_biti_nula'] or t(c, 'S') > 0:
                    e += R['a_' + K(c)][i] / t(c, 'S')
        R['elHP'][i] = e
    if ek:
        R['el_ek'] = [R['a_ek'][i] / t(ek, 'S') for i in range(n)]
    if pvz or pve:
        R['pvMW'] = z()
        for i, y in enumerate(Y):
            v = 0.0
            if pvz and on(pvz):
                v += pct(pvz) / 100 * t(pvz, 'F') * max(0.0, min(1.0, (y - t(pvz, 'H') + 1) / (GN - t(pvz, 'H') + 1)))
            if pve and on(pve) and y >= t(pve, 'H'):
                v += pct(pve) / 100 * t(pve, 'F')
            R['pvMW'][i] = v
        R['pvG'] = [v * P['pv_prinos'] for v in R['pvMW']]
        R['pvS'] = [min(100.0, R['pvG'][i] / R['elHP'][i] * 100) if R['elHP'][i] > 0 else 0.0 for i in range(n)]
    return R


def scenariji(M, zadano, pres, d_raspon, n_rand, sjeme):
    """Zadani scenarij, brzi scenariji, sustavne promjene i nasumični scenariji — izvedeno iz strukture grada."""
    kop = lambda st, **kw: {**{k: (dict(v) if isinstance(v, dict) else v) for k, v in st.items()}, 'm': {c: dict(x) for c, x in st['m'].items()}, **kw}
    prof_k = M['profil']['kratko']
    out = [('zadani (ciljni scenarij Plana)', kop(zadano))]
    for p in pres:
        out.append((f'brzi scenarij {p["kljuc"]}', db.primijeni_preset(zadano, p)))
    out += [('obnova 0 %/god', kop(zadano, r=0.0)), ('obnova 4 %/god po profilu', kop(zadano, r=4.0, prof=prof_k)),
            ('obnova 4 %/god ravnomjerno', kop(zadano, r=4.0, prof='ravnomjerno')), ('isporuka najmanja', kop(zadano, d=d_raspon[0])),
            ('isporuka najveća', kop(zadano, d=d_raspon[1])), ('plin do prve godine', kop(zadano, plin=M['godine'][0])),
            ('plin do zadnje godine', kop(zadano, plin=M['godine'][-1]))]
    if M.get('resurs'):
        out += [(f'resurs {r}', kop(zadano, res=r)) for r in db.RAZINE]
    if M['uloge'].get('el_grijanje'):
        out.append(('el. grijanje niskougljično', kop(zadano, el='niskougljično')))
        s = kop(zadano, el='niskougljično'); s['m'][M['uloge']['el_grijanje']] = {'mode': 'auto', 'pct': 40}
        out.append(('el. grijanje niskougljično, 40 %', s))
    if M.get('prekidac'):
        s = kop(zadano, prek='da')
        for m in M['mjere']:
            if m['uloga'] == 'cts':
                s['m'][m['oznaka']] = {'mode': 'auto', 'pct': 100}
        out.append(('prekidač da, svi izvori auto', s))
    for m in M['mjere']:
        c = m['oznaka']
        s = kop(zadano); s['m'][c] = {'mode': 'isklj' if zadano['m'][c]['mode'] != 'isklj' else 'auto', 'pct': 100}
        out.append((f'{c} {s["m"][c]["mode"]}', s))
        s = kop(zadano); s['m'][c] = {'mode': 'auto', 'pct': 50}
        out.append((f'{c} auto 50 %', s))
        if m['uloga'] in ('cts', 'dec'):
            for p in (100, 30):
                s = kop(zadano); s['m'][c] = {'mode': 'fiks', 'pct': p}
                out.append((f'{c} fiks {p} %', s))
    s = kop(zadano, d=d_raspon[0])
    for m in M['mjere']:
        if m['uloga'] in ('cts', 'dec'):
            s['m'][m['oznaka']] = {'mode': 'fiks', 'pct': 100}
    out.append(('sve fiksirano uz najmanju isporuku', s))
    rnd = random.Random(sjeme)
    for k in range(n_rand):
        s = kop(zadano, r=round(rnd.uniform(0, 4), 2), prof=rnd.choice([prof_k, 'ravnomjerno']),
                d=round(rnd.uniform(d_raspon[0], d_raspon[1]), 1), res=rnd.choice(db.RAZINE), plin=rnd.choice(M['godine']),
                el=rnd.choice(db.EL), prek=rnd.choice(['ne', 'da']) if M.get('prekidac') else 'ne',
                potpore=[round(rnd.uniform(0, 50), 1) for _ in M['potpore']])
        for m in M['mjere']:
            mo = rnd.choice(['auto', 'auto', 'fiks', 'isklj'])
            if mo == 'fiks' and m['uloga'] not in ('cts', 'dec'):
                mo = 'auto'
            s['m'][m['oznaka']] = {'mode': mo, 'pct': rnd.choice([0, 10, 25, 50, 63.5, 75, 100])}
        out.append((f'nasumični {k + 1}', s))
    return out


def raspon_isporuke(M, PRM):
    d0 = db.num(PRM['P']['ne']['d0'])
    return d0, max(float((M.get('sucelje') or {}).get('isporuka_max') or 0), d0 * 1.5)


def main():
    import win32com.client as w32
    arg = [a for a in sys.argv[1:] if not a.startswith('--')]
    if not arg:
        raise SystemExit(__doc__)
    opt = lambda k, d: type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
    n_rand, sjeme, tiho = opt('--nasumicnih', 40), opt('--sjeme', 7), '--tiho' in sys.argv
    arg = [a for i, a in enumerate(sys.argv[1:]) if not a.startswith('--') and sys.argv[i] not in ('--nasumicnih', '--sjeme')]
    xl = w32.DispatchEx('Excel.Application'); xl.Visible = False; xl.DisplayAlerts = False; xl.AskToUpdateLinks = False
    wb = None
    try:
        t0 = time.time()
        wb = xl.Workbooks.Open(os.path.abspath(arg[0]), 0, True)
        M = db.meta(wb)
        zadano_raw = db.ulazi(wb, M)
        PRM = db.parametri(wb, M)
        dr = raspon_isporuke(M, PRM)
        zadano = db.normaliziraj(zadano_raw, M, zadano_raw, dr)
        pres = db.preseti(wb, M)
        kljucevi = db.kljucevi(wb)
        print(f'{M["grad"]["naziv"]}: motor v{M["verzija_motora"]}; mjera {len(M["mjere"])} (cts {len(M["cts"])}, dec {len(M["dec"])}); '
              f'otvaranje i parametri {time.time() - t0:.1f} s')
        scen = scenariji(M, zadano, pres, dr, n_rand, sjeme)
        worst, where, nvals, times, bez = 0.0, '', 0, [], set()
        for name, raw in scen:
            st = db.normaliziraj(raw, M, zadano, dr)
            t1 = time.perf_counter(); db.upisi(wb, M, st); B = db.blok(wb, kljucevi); t2 = time.perf_counter(); times.append(t2 - t1)
            ref = reference(st, M, PRM['P'][st['prek']], PRM['T'][st['prek']], PRM['ctrl'])
            md, mw = 0.0, ''
            for k, row in B.items():
                if k not in ref:
                    bez.add(k); continue
                for i, (x, y) in enumerate(zip(row, ref[k])):
                    nvals += 1
                    d = (0.0 if x == y else 1e9) if isinstance(y, str) else abs(db.num(x) - y)
                    if d > md:
                        md, mw = d, f'{k} {M["godine"][i]}.'
            if md > worst:
                worst, where = md, f'{name}: {mw}'
            if not tiho or md > PRAG:
                j = len(M['godine']) - 1
                print(f'  {name:44s} odziv {1000 * (t2 - t1):4.0f} ms | razlika {md:.2e} {("(" + mw + ")") if md > 0 else "":22s} | '
                      f'{M["godine"][j]}.: pokrivenost {db.num(B["covP"][j]):.1f} %, OIE u CTS-u {db.num(B["shareC"][j]):.1f} %, '
                      f'LCOH {db.num(B["lcoh"][j]):.2f}, ulaganja {db.num(B["c_tot"][j]):.1f}')
        visak = sorted(set(reference(zadano, M, PRM['P'][zadano['prek']], PRM['T'][zadano['prek']], PRM['ctrl'])) - set(kljucevi))
        ok = worst < PRAG and not bez and not visak
        print(f'scenarija {len(scen)}; uspoređeno {nvals} vrijednosti; odziv prosjek {1000 * sum(times) / len(times):.0f} ms, najviše {1000 * max(times):.0f} ms')
        print(f'najveća razlika motor–referenca {worst:.2e}{" (" + where + ")" if worst > 0 else ""}')
        if bez:
            print('ključevi motora bez reference:', sorted(bez))
        if visak:
            print('ključevi reference kojih nema u motoru:', visak)
        print('U REDU' if ok else 'NE POKLAPA SE — uskladiti reference() u test_engine.py i formule u build_engine.py')
        return 0 if ok else 1
    finally:
        if wb is not None:
            wb.Close(False)
        xl.Quit()


if __name__ == '__main__':
    sys.exit(main())
