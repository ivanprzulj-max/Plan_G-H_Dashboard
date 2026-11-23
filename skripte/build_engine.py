# -*- coding: utf-8 -*-
"""Gradi računski motor scenarijskog dashboarda (listovi DB_*) u KOPIJI Master tablice grada.

Motor je opći. Sve što je vezano uz grad — popis mjera, reference na ćelije Mastera, zadani ulazi, kontrola i
tekstovi sučelja — dolazi iz DEFINICIJE GRADA (obrazac: predlozak/definicija_grada.py; opis: docs/DEFINICIJA_GRADA.md).
Postojeće ćelije Mastera se ne mijenjaju: dodaju se listovi DB_Ulazi, DB_Motor, DB_Izlazi, DB_Scenariji i imenovani
rasponi DB_*.

Pokretanje: python build_engine.py <kopija Mastera> --definicija <definicija_grada.py> [--zamijeni] [--log "odobrio (ime, datum)"]
  --zamijeni  postojeće listove DB_* i imenovane raspone DB_* zamijeni novima; spremljeni scenariji iz DB_Scenariji
              prenose se u novi list (stupci po nazivu zaglavlja)
  --log       dodaj zapise u list evidencije izmjena Mastera (MASTER['list_evidencije'] u definiciji)
Gradnja uvijek na lokalnoj kopiji izvan OneDrivea; gotovu datoteku kopirati na mjesto tek nakon odobrenja.
"""
import datetime
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pgh_definicija as pg   # noqa: E402
from pgh_definicija import kk, KRATICA, STUPAC, POLJA   # noqa: E402

DB_SHEETS = ['DB_Ulazi', 'DB_Motor', 'DB_Izlazi', 'DB_Scenariji']
YEAR_COLS = [chr(c) for c in range(ord('D'), ord('Z') + 1)] + ['AA', 'AB']   # D..AB = 2026..2050
assert len(YEAR_COLS) == pg.BROJ_GODINA
FIRST, LAST = 'D', 'AB'
MT_HEAD = ['Oznaka', 'Naziv', 'Skup', 'LCOH (€/MWh)', 'Maks.', 'Jedinica', 'Od godine', 'Strop faze I', 'Faza II od',
           'CAPEX fiksni (mil. EUR)', 'CAPEX var. pri maks. (mil. EUR)', 'CAPEX (€/kW)', 'OPEX (€/kW·god)', 'SRMC (€/MWh)',
           'Vijek (god)', 'Sati (h/god)', 'Zimski faktor', 'SPF / η / SEER', 'Nositelj', 'Rang LCOH', 'CRF', 'Način', 'Udio (%)',
           'Izgrađeno', 'Prva godina', 'Prva godina faze II']
MT_COLS = [chr(c) for c in range(ord('B'), ord('Z') + 1)] + ['AA']   # B..AA
assert len(MT_COLS) == len(MT_HEAD)
META_CHUNK = 30000


def colname(n):  # 1 -> A
    s = ''
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


class Plan:
    """Raspored listova i formule motora izvedeni iz definicije grada (bez Excela — koristi ga i popis_ulaza.py)."""

    def __init__(self, D):
        self.D = D
        n = len(D.CODES)
        self.U = {c: 13 + i for i, c in enumerate(D.CODES)}            # DB_Ulazi: redci mjera
        self.ROW_DIN = 13 + n                                          # dinamika stope obnove
        self.ROW_SUBH = self.ROW_DIN + 1
        self.SUBROW = {k: self.ROW_SUBH + 1 + i for i, k in enumerate(D.POTPORE)}
        self.SC = self._skalari()
        self.SR = {s['k']: 5 + i for i, s in enumerate(self.SC)}       # DB_Motor: redci skalara
        self.HEAD = 5 + len(self.SC) + 1
        self.M = {c: self.HEAD + 1 + i for i, c in enumerate(D.CODES)}  # DB_Motor: redci mjera
        self.CY = self.HEAD + n + 3
        self.CCOOL, self.CCTS, self.CEL = self.CY + 1, self.CY + 2, self.CY + 3
        self.YR_ROW = self.CY + 5
        self.BLOCK0 = self.YR_ROW + 1
        self.YR = f'D${self.YR_ROW}'
        self.NCTRL = 1 + len(D.KONTROLNE['stupci'])                    # bazna godina + kontrolne godine
        self.CTRL_LAST = colname(3 + self.NCTRL)                        # D = bazna, E.. = kontrolne
        self.ANNUAL = self._godisnji_blok()
        self.rows, r = {}, self.BLOCK0
        for key, *_ in self.ANNUAL:
            assert key not in self.rows, key
            self.rows[key] = r
            r += 1
        self.BLOCK_END = r - 1
        self.OUT = self._izlazi()

    # ---------------------------------------------------------------- pomoćno
    def s(self, key):
        """Apsolutna adresa skalara u DB_Motor."""
        return f'$C${self.SR[key]}'

    def razrijesi(self, v, code=None):
        """Zamjenska mjesta u formulama definicije: {S:kljuc} skalar, {PREKIDAC} uvjet, {polje} ćelija vlastitog retka."""
        if not (isinstance(v, str) and v.startswith('=')):
            return v
        v = re.sub(r'\{S:([A-Za-z0-9_]+)\}', lambda m: self.s(m.group(1)), v)
        if '{PREKIDAC}' in v:
            v = v.replace('{PREKIDAC}', f'{self.s("prekidac")}=1')
        if code is not None:
            v = re.sub(r'\{(' + '|'.join(STUPAC) + r')\}', lambda m: f'{STUPAC[m.group(1)]}{self.M[code]}', v)
        return v

    # ---------------------------------------------------------------- skalari
    def _skalari(self):
        D, out = self.D, []

        def add(k, naziv, v, jed, izvor='', kval='M'):
            out.append(dict(k=k, naziv=naziv, v=v, jed=jed, izvor=izvor, kval=kval))

        for k, naziv, jed in pg.OPCI_SKALARI:
            v, izvor, kval = D.SKALARI[k]
            add(k, naziv, v, jed, izvor, kval)
            if k == 'udio_obnove_ref':
                add('capex_pb', 'CAPEX obnove po postotnom bodu fonda', '={S:capex_obnove}/{S:udio_obnove_ref}', 'mil. EUR/p.b.', 'izvedeno')
            if k == 'trosak_rezerve_kw':
                add('trosak_rezerve', 'Rezervna snaga — godišnji trošak', '={S:snaga_rezerve}*{S:trosak_rezerve_kw}/1000', 'mil. EUR/god', 'izvedeno')
            if k == 'd_ref1':
                add('jed_mreze', 'Jedinični trošak mreže do referentne isporuke', '={S:mreza_capex}/({S:d_ref1}-{S:d_ref0})', 'mil. EUR/GWh', 'izvedeno')
        add('r_profil', 'Prosječna stopa profila obnove', '=AVERAGE(D{prof}:AB{prof})', '%/god', 'izvedeno iz profila (godišnji blok)')
        if D.RESURS:
            R = D.RESURS
            for raz in ('donja', 'srednja', 'gornja'):
                v, izvor, kval = pg._trojka(R[raz], '', 'P')
                add('res_' + raz, f'{R.get("naziv", "Zajednički resurs")} — {raz}', v, R.get('jedinica', 'GWh'), izvor, kval)
            add('res_odabrano', f'Odabrana granica ({R["cts"]} + {R["dec"]})',
                '=IF(DB_Ulazi!C8="donja",{S:res_donja},IF(DB_Ulazi!C8="srednja",{S:res_srednja},{S:res_gornja}))', R.get('jedinica', 'GWh'), 'DB_Ulazi!C8')
        if D.ULOGA['pv_zgrade'] or D.ULOGA['pv_elektrana']:
            v, izvor, kval = D.SKALARI['pv_prinos']
            add('pv_prinos', 'Specifični prinos fotonapona', v, 'GWh/MWp', izvor, kval)
        if D.PREKIDAC:
            add('prekidac', f'{D.PREKIDAC.get("naziv", "Uvjetni prekidač")} — odabrano (1 = da)', '=IF(DB_Ulazi!C11="da",1,0)', '0/1', 'DB_Ulazi!C11')
            v, izvor, kval = pg._trojka(D.PREKIDAC.get('godina', pg.GODINA0))
            add('prekidac_godina', 'Godina od koje vrijedi uvjetni prekidač', v, 'god', izvor, kval)
        m = D.ULOGA['spremnik']
        if m:
            v, izvor, kval = pg._trojka(m['snaga_pri_punom'])
            add('sp_snaga', f'{m["oznaka"]} — snaga spremnika pri punom kapacitetu (nije čvrsta snaga)', v, 'MW', izvor, kval)
        m = D.ULOGA['el_kotao']
        if m:
            v, izvor, kval = pg._trojka(m['prihod'], '', 'P')
            add('ek_prihod', f'{m["oznaka"]} — godišnji prihod od usluga fleksibilnosti', v, 'mil. EUR/god', izvor, kval)
            v, izvor, kval = pg._trojka(m['prihod_od'])
            add('ek_prihod_od', f'{m["oznaka"]} — prihod od godine', v, 'god', izvor, kval)
        m = D.ULOGA['hladjenje']
        if m:
            v, izvor, kval = pg._trojka(m['snaga_pri_punom'])
            add('hl_snaga', f'{m["oznaka"]} — rashladna snaga pri punom opsegu', v, 'MWc', izvor, kval)
        m = D.ULOGA['industrija']
        if m:
            v, izvor, kval = pg._trojka(m['omjer_el'])
            add('ind_omjer', f'{m["oznaka"]} — omjer električne i toplinske energije', v, '–', izvor, kval)
        for m in D.MJERE:
            if m.get('pomocna_el') not in (None, ''):
                v, izvor, kval = pg._trojka(m['pomocna_el'])
                add('pom_' + m['k'], f'{m["oznaka"]} — pomoćna el. energija (udio topline)', v, '–', izvor, kval)
        if D.RIZIK:
            for k, naziv in (('trosak_min', 'istražni trošak — donji'), ('trosak_max', 'istražni trošak — gornji'),
                             ('gubitak_min', 'očekivani gubitak — donji'), ('gubitak_max', 'očekivani gubitak — gornji')):
                v, izvor, kval = pg._trojka(D.RIZIK[k])
                add('rz_' + k, f'{D.RIZIK.get("naziv", "Istražni rizik")} — {naziv}', v, 'mil. EUR', izvor, kval)
        for k, naziv, v, jed, izvor, kval in D.DODATNI:
            add(k, naziv, v, jed, izvor, kval)
        assert len({s['k'] for s in out}) == len(out), 'dvostruki ključ skalara'
        return out

    # ---------------------------------------------------------------- tablica mjera
    def vrijednosti_mjere(self, code):
        """Stupac -> vrijednost/formula za redak mjere u DB_Motor (stupci E..T)."""
        D, m = self.D, self.D.M[code]
        v = {}
        for polje, col in POLJA:
            x = m.get(polje)
            if isinstance(x, (tuple, list)):
                x = x[0]
            if x in (None, ''):
                if m['uloga'] in ('cts', 'spremnik'):
                    x = {'strop_faze1': '={maks}', 'faza2_od': '={od_godine}', 'capex_fiksni': 0}.get(polje)
                if x is None and m['uloga'] == 'cts':
                    x = {'capex_var': 0, 'zimski_faktor': 1, 'opex_kw': 0, 'srmc': 0}.get(polje)
                if x is None:
                    continue
            v[col] = self.razrijesi(x, code)
        if m['uloga'] in ('cts', 'spremnik', 'el_kotao', 'pv_elektrana'):
            nos = D.N(m['nositelj'])
        elif m['uloga'] == 'industrija':
            nos = D.N('industrija')
        else:
            nos = D.N('privatno_oie')
        v['T'] = nos.get('kratko') or nos['naziv']
        return v

    # ---------------------------------------------------------------- godišnji blok
    def _godisnji_blok(self):
        D, U, M, S, YR = self.D, self.U, self.M, self.s, self.YR
        CTS, DEC, ROLE = D.CTS, D.DEC, D.ULOGA
        K = lambda c: D.M[c]['k']
        A = []
        add = lambda key, naziv, jed, f: A.append((key, naziv, jed, f))
        sec = lambda key, naziv: A.append((key, naziv, None, None))
        interp = lambda red: (f'LET(x,{YR},xs,$D${self.CY}:${self.CTRL_LAST}${self.CY},ys,$D${red}:${self.CTRL_LAST}${red},i,MATCH(x,xs,1),n,COUNT(xs),'
                              'IF(i>=n,INDEX(ys,n),INDEX(ys,i)+(INDEX(ys,i+1)-INDEX(ys,i))*(x-INDEX(xs,i))/(INDEX(xs,i+1)-INDEX(xs,i))))')
        ul = lambda c: f'DB_Ulazi!$C${U[c]}'
        ud = lambda c: f'DB_Ulazi!$D${U[c]}'
        sp, ek, hl, ind = ROLE['spremnik'], ROLE['el_kotao'], ROLE['hladjenje'], ROLE['industrija']
        pvz, pve, elg = ROLE['pv_zgrade'], ROLE['pv_elektrana'], ROLE['el_grijanje']

        # ---- B) potražnja
        sec('sec_dem', 'B) POTRAŽNJA')
        koraci = D.PROFIL['koraci']
        prof = ''
        for god, stopa in reversed(koraci):
            prof = repr(stopa) if not prof else f'IF({YR}<={god},{stopa!r},{prof})'
        add('prof', D.PROFIL.get('naziv', 'Profil stope obnove'), '%/god', '=' + prof)
        add('rate', 'Stopa obnove scenarija (ravnomjerno = r svake godine; inače profil skaliran na r)', '%/god',
            f'=IF(DB_Ulazi!$C${self.ROW_DIN}="ravnomjerno",DB_Ulazi!$C$6,D{{prof}}*DB_Ulazi!$C$6/{S("r_profil")})')
        add('share', 'Udio obnovljenog fonda', '%', '=MIN(100,SUM($D{rate}:D{rate}))')
        add('sav', 'Ušteda obnove', 'GWh', f'={S("usteda100")}*D{{share}}/100')
        add('Q', 'Potreba za grijanjem', 'GWh', f'={S("q0")}-D{{sav}}')
        add('cool', 'Potreba za hlađenjem', 'GWh', '=' + interp(self.CCOOL))

        # ---- C) centralizirani sustav
        sec('sec_cts', 'C) CENTRALIZIRANI SUSTAV — PROIZVODNJA NA PRAGU MREŽE')
        lin = f'({YR}-{pg.GODINA0})/{pg.BROJ_GODINA - 1}'
        add('frac', 'Napredak širenja mreže po obliku referentne putanje (ravna putanja: linearno)', '0–1',
            f'=MAX(0,MIN(1,IF(${self.CTRL_LAST}${self.CCTS}=$E${self.CCTS},{lin},'
            f'({interp(self.CCTS)}-$E${self.CCTS})/(${self.CTRL_LAST}${self.CCTS}-$E${self.CCTS}))))')
        add('D', 'Isporuka centraliziranog sustava', 'GWh', f'={S("d0")}+D{{frac}}*(DB_Ulazi!$C$7-{S("d0")})')
        add('prevD', 'Isporuka prethodne godine', 'GWh', f'=IF(ISNUMBER(C{{D}}),C{{D}},{S("d0")})')
        add('P', 'Proizvodnja centraliziranog sustava', 'GWh', f'=D{{D}}/(1-{S("gubici")})')
        if ek:
            uvjet_sp = f'{ul(sp["oznaka"])}<>"isklj",{ud(sp["oznaka"])}>0,' if sp else ''
            self.ek_uvjet = f'{ul(ek["oznaka"])}<>"isklj",{uvjet_sp}'
            me = M[ek['oznaka']]
            add('a_ek', f'{ek["oznaka"]} električni kotao — planska toplina (nije OIE)', 'GWh',
                f'=IF(AND({self.ek_uvjet}{YR}>=$H${me}),MIN(D{{P}},{ud(ek["oznaka"])}/100*$F${me}*$Q${me}/1000),0)')
            add('Pn', 'Proizvodnja za OIE izvore i plin (bez električnog kotla)', 'GWh', '=D{P}-D{a_ek}')
        else:
            add('Pn', 'Proizvodnja za OIE izvore i plin', 'GWh', '=D{P}')
        cts_ul = f'DB_Ulazi!$C${U[CTS[0]]}:$C${U[CTS[-1]]}'
        cts_rk = f'$U${M[CTS[0]]}:$U${M[CTS[-1]]}'
        for c in CTS:
            m, u = M[c], U[c]
            body = (f'IF(OR(DB_Ulazi!$C${u}="isklj",{YR}<$H${m}),0,'
                    f'MIN(DB_Ulazi!$D${u}/100*$F${m},IF({YR}>=$J${m},$F${m},$I${m})))')
            if D.M[c].get('uvjet_prekidac'):
                body = f'IF({S("prekidac")}=0,0,{body})'
            add('cap_' + K(c), f'Dopušteno — {c}', 'GWh', '=' + body)
        capF, capL = 'cap_' + K(CTS[0]), 'cap_' + K(CTS[-1])
        add('fixC', 'Zbroj fiksiranih mjera (cts)', 'GWh', f'=SUMPRODUCT(--({cts_ul}="fiks"),D{{{capF}}}:D{{{capL}}})')
        add('kfixC', 'Faktor skaliranja fiksiranih (cts)', '–', '=IF(D{fixC}>D{Pn},D{Pn}/D{fixC},1)')
        add('remC', 'Preostalo za redoslijed po LCOH-u (cts)', 'GWh', '=D{Pn}-MIN(D{fixC},D{Pn})')

        def alloc(c, pool_ul, rank_rng, first, last, kfix, rem):
            m, u, key = M[c], U[c], K(c)
            return (f'=IF(DB_Ulazi!$C${u}="fiks",D{{cap_{key}}}*D{{{kfix}}},IF(DB_Ulazi!$C${u}="auto",'
                    f'MIN(D{{cap_{key}}},MAX(0,D{{{rem}}}-SUMPRODUCT(--({pool_ul}="auto"),--({rank_rng}<$U${m}),'
                    f'D{{{first}}}:D{{{last}}}))),0))')
        for c in CTS:
            add('a_' + K(c), f'Proizvodnja — {c}', 'GWh', alloc(c, cts_ul, cts_rk, capF, capL, 'kfixC', 'remC'))
        aF, aL = 'a_' + K(CTS[0]), 'a_' + K(CTS[-1])
        add('gas', 'Plin (vršno, fosilni)', 'GWh', f'=IF({YR}<=DB_Ulazi!$C$9,MAX(0,D{{Pn}}-SUM(D{{{aF}}}:D{{{aL}}})),0)')
        add('unC', 'Nepokriveno (cts)', 'GWh', f'=MAX(0,D{{Pn}}-SUM(D{{{aF}}}:D{{{aL}}})-D{{gas}})')
        add('resC', 'OIE i otpadna toplina u centraliziranom sustavu', 'GWh', f'=SUM(D{{{aF}}}:D{{{aL}}})')
        add('shareC', 'Udio OIE i otpadne topline u centraliziranom sustavu', '%', '=IF(D{P}-D{unC}>0,D{resC}/(D{P}-D{unC})*100,0)')
        thr = ''
        for god, prag in reversed(D.PRAGOVI):
            thr = repr(prag) if not thr else f'IF({YR}<{god},{prag!r},{thr})'
        add('thr', 'Prag učinkovitog centraliziranog sustava (čl. 26. Direktive (EU) 2023/1791)', '%', '=' + thr)
        add('stat', 'Status učinkovitog centraliziranog sustava', '', '=IF(D{shareC}+0.0001>=D{thr},"DA","NE")')

        # ---- D) decentralizirano
        sec('sec_dec', 'D) DECENTRALIZIRANO — KORISNA TOPLINA IZVAN CENTRALIZIRANOG SUSTAVA')
        add('decD', 'Decentralizirana potreba', 'GWh', '=MAX(0,D{Q}-D{D})')
        add('ramp', 'Dinamika uvođenja decentraliziranih mjera (linearno)', '0–1', f'=MAX(0,MIN(1,({YR}-{pg.GODINA0})/{pg.BROJ_GODINA - 1}))')
        if elg:
            ue = U[elg['oznaka']]
            add('elT', 'Izravno električno grijanje — preostalo', 'GWh',
                f'=IF(DB_Ulazi!$C${ue}="isklj",0,{interp(self.CEL)}*(1-(1-DB_Ulazi!$D${ue}/100)*D{{ramp}}))')
            add('elC', 'Električno grijanje uračunato kao pokriveno', 'GWh', '=IF(DB_Ulazi!$C$10="niskougljično",MIN(D{elT},D{decD}),0)')
            add('decR', 'Decentralizirana potreba za OIE', 'GWh', '=D{decD}-D{elC}')
        else:
            add('decR', 'Decentralizirana potreba za OIE', 'GWh', '=D{decD}')
        if DEC:
            dec_ul = f'DB_Ulazi!$C${U[DEC[0]]}:$C${U[DEC[-1]]}'
            dec_rk = f'$U${M[DEC[0]]}:$U${M[DEC[-1]]}'
            dcap = lambda c: f'=IF(DB_Ulazi!$C${U[c]}="isklj",0,DB_Ulazi!$D${U[c]}/100*$F${M[c]}*D{{ramp}})'
            rd = D.RESURS['dec'] if D.RESURS else None
            if rd:
                add('capraw_' + K(rd), f'Dopušteno — {rd} prije granice zajedničkog resursa', 'GWh', dcap(rd))
            for c in DEC:
                if c == rd:
                    add('cap_' + K(c), f'Dopušteno — {c} (uz granicu zajedničkog resursa)', 'GWh',
                        f'=MIN(D{{capraw_{K(c)}}},MAX(0,{S("res_odabrano")}-D{{a_{K(D.RESURS["cts"])}}}))')
                else:
                    add('cap_' + K(c), f'Dopušteno — {c}', 'GWh', dcap(c))
            if rd:
                add('resCut', 'Odrezano granicom zajedničkog resursa', 'GWh', f'=D{{capraw_{K(rd)}}}-D{{cap_{K(rd)}}}')
            dF, dL = 'cap_' + K(DEC[0]), 'cap_' + K(DEC[-1])
            add('fixD', 'Zbroj fiksiranih mjera (dec)', 'GWh', f'=SUMPRODUCT(--({dec_ul}="fiks"),D{{{dF}}}:D{{{dL}}})')
            add('kfixD', 'Faktor skaliranja fiksiranih (dec)', '–', '=IF(D{fixD}>D{decR},D{decR}/D{fixD},1)')
            add('remD', 'Preostalo za redoslijed po LCOH-u (dec)', 'GWh', '=D{decR}-MIN(D{fixD},D{decR})')
            for c in DEC:
                add('a_' + K(c), f'Proizvodnja — {c}', 'GWh', alloc(c, dec_ul, dec_rk, dF, dL, 'kfixD', 'remD'))
            adF, adL = 'a_' + K(DEC[0]), 'a_' + K(DEC[-1])
            add('unD', 'Nepokriveno dec. (postojeći sustavi / jaz)', 'GWh', f'=MAX(0,D{{decR}}-SUM(D{{{adF}}}:D{{{adL}}}))')
            add('resD', 'OIE decentralizirano ukupno', 'GWh', f'=SUM(D{{{adF}}}:D{{{adL}}})')
        else:
            add('unD', 'Nepokriveno dec. (postojeći sustavi / jaz)', 'GWh', '=D{decR}')
            add('resD', 'OIE decentralizirano ukupno', 'GWh', '=0')

        # ---- E) bilanca
        sec('sec_bal', 'E) BILANCA GRIJANJA')
        add('cov', 'Pokriveno OIE-om i otpadnom toplinom (korisna toplina)', 'GWh',
            f'=D{{resC}}*(1-{S("gubici")})+D{{resD}}' + ('+D{elC}' if elg else ''))
        add('covP', 'Pokrivenost potrebe', '%', '=IF(D{Q}>0,MIN(100,D{cov}/D{Q}*100),0)')
        add('gap', 'Nepokriveno OIE-om / jaz', 'GWh', '=MAX(0,D{Q}-D{cov})')
        if ek:
            add('n_ek', f'od toga isporučeno iz {ek["oznaka"]} (korisna toplina, nije OIE)', 'GWh', f'=D{{a_ek}}*(1-{S("gubici")})')

        # ---- F) hlađenje, G) industrija
        if hl:
            u, m = U[hl['oznaka']], M[hl['oznaka']]
            sec('sec_cool', f'F) HLAĐENJE — {hl["oznaka"]} (izvan bilance grijanja)')
            add('hl', f'Hlađenje iz {hl["oznaka"]}', 'GWh', f'=IF(DB_Ulazi!$C${u}="isklj",0,MIN(D{{cool}},DB_Ulazi!$D${u}/100*$F${m}*D{{ramp}}))')
            add('mw_hl', f'Rashladna snaga {hl["oznaka"]}', 'MWc', f'=IF(DB_Ulazi!$C${u}="isklj",0,DB_Ulazi!$D${u}/100*{S("hl_snaga")}*D{{ramp}})')
            add('hl_p', f'Udio {hl["oznaka"]} u potrebi za hlađenjem', '%', '=IF(D{cool}>0,D{hl}/D{cool}*100,0)')
            add('el_hl', 'Električna energija za hlađenje', 'GWh', f'=D{{hl}}/$S${m}')
        if ind:
            u, m = U[ind['oznaka']], M[ind['oznaka']]
            sec('sec_ind', f'G) INDUSTRIJA — {ind["oznaka"]} (izvan bilance centraliziranog sustava i zgrada)')
            add('h_ind', f'Toplina {ind["oznaka"]}', 'GWh', f'=IF(OR(DB_Ulazi!$C${u}="isklj",{YR}<$H${m}),0,DB_Ulazi!$D${u}/100*$F${m})')
            add('el_ind', f'Električna energija {ind["oznaka"]}', 'GWh', f'=D{{h_ind}}*{S("ind_omjer")}')
            add('mw_ind', f'Toplinska snaga {ind["oznaka"]}', 'MW', f'=D{{h_ind}}/$Q${m}*1000')

        # ---- H) izgradnja i CAPEX — centralizirani sustav
        sec('sec_cap', 'H) IZGRADNJA I CAPEX — CENTRALIZIRANI SUSTAV (mil. EUR)')
        for c in CTS:
            m = M[c]
            add('cx_' + K(c), f'CAPEX — {c}', 'mil. EUR',
                f'=IF($Y${m}>0.01,IF({YR}=$Z${m},$K${m}+$L${m}*MIN($Y${m},$I${m})/$F${m},0)'
                f'+IF(AND($AA${m}<>"",{YR}=$AA${m}),$L${m}*($Y${m}-$I${m})/$F${m},0),0)')
        if sp:
            u, m = U[sp['oznaka']], M[sp['oznaka']]
            add('cx_sp', f'CAPEX — {sp["oznaka"]} spremnik (faza I u godini pogona, faza II od godine faze II)', 'mil. EUR',
                f'=IF(DB_Ulazi!$C${u}="isklj",0,IF({YR}=$H${m},$L${m}/$F${m}*MIN(DB_Ulazi!$D${u}/100*$F${m},IF($J${m}<=$H${m},$F${m},$I${m})),0)'
                f'+IF(AND($J${m}>$H${m},{YR}=$J${m}),$L${m}/$F${m}*MAX(0,DB_Ulazi!$D${u}/100*$F${m}-$I${m}),0))')
        if ek:
            me = M[ek['oznaka']]
            add('cx_ek', f'CAPEX — {ek["oznaka"]} električni kotao (u godini pogona)', 'mil. EUR', f'=IF(AND({self.ek_uvjet}{YR}=$H${me}),$K${me},0)')
        if pve:
            u, m = U[pve['oznaka']], M[pve['oznaka']]
            add('cx_pve', f'CAPEX — {pve["oznaka"]} sunčana elektrana', 'mil. EUR', f'=IF(AND(DB_Ulazi!$C${u}<>"isklj",{YR}=$H${m}),$K${m}*DB_Ulazi!$D${u}/100,0)')
        add('cx_net', 'CAPEX — širenje mreže', 'mil. EUR',
            f'={S("jed_mreze")}*MAX(0,MIN(D{{D}},{S("d_ref1")})-MIN(D{{prevD}},{S("d_ref1")}))'
            f'+{S("jed_mreze_iznad")}*MAX(0,MAX(D{{D}},{S("d_ref1")})-MAX(D{{prevD}},{S("d_ref1")}))')
        for klasa in ('operator', 'drugi', 'komunalno'):
            if klasa not in D.KLASE:
                continue
            terms = [f'D{{cx_{K(c)}}}' for c in CTS if D.M[c]['nositelj'] == klasa]
            terms += [f'D{{cx_{kr}}}' for kr, mm in (('sp', sp), ('ek', ek), ('pve', pve)) if mm and mm['nositelj'] == klasa]
            if klasa == 'operator':
                terms.append('D{cx_net}')
            add('cx_' + KRATICA[klasa], f'CAPEX — {D.N(klasa)["naziv"]} ukupno', 'mil. EUR', '=' + ('+'.join(terms) if terms else '0'))
        for c in CTS:
            add('k_' + K(c), f'Kumulativni CAPEX — {c}', 'mil. EUR', f'=SUM($D{{cx_{K(c)}}}:D{{cx_{K(c)}}})')
        for kr, mm in (('sp', sp), ('ek', ek)):
            if mm:
                add('k_' + kr, f'Kumulativni CAPEX — {mm["oznaka"]}', 'mil. EUR', f'=SUM($D{{cx_{kr}}}:D{{cx_{kr}}})')
        add('k_net', 'Kumulativni CAPEX — mreža', 'mil. EUR', '=SUM($D{cx_net}:D{cx_net})')
        for c in CTS:
            m = M[c]
            add('mw_' + K(c), f'Snaga u pogonu — {c}', 'MW',
                f'=IF(D{{k_{K(c)}}}>0,IF(AND($AA${m}<>"",{YR}>=$AA${m}),$Y${m},MIN($Y${m},$I${m}))/$Q${m}*1000,0)')
        if ek:
            add('mw_ek', f'Snaga u pogonu — {ek["oznaka"]} (MW el.)', 'MW', f'=IF(D{{k_ek}}>0,$F${M[ek["oznaka"]]},0)')

        # ---- I) snaga
        sec('sec_mw', 'I) SNAGA CENTRALIZIRANOG SUSTAVA')
        add('peak', 'Vršno opterećenje (središnja procjena)', 'MW', f'={S("vrh_po_gwh")}*D{{P}}')
        add('firm', 'Čvrsta bezfosilna snaga pri zimskom vrhu', 'MW', '=' + '+'.join(f'D{{mw_{K(c)}}}*$R${M[c]}' for c in CTS))
        add('defMW', 'Manjak čvrste snage', 'MW', '=MAX(0,D{peak}-D{firm})')
        if sp:
            u, m = U[sp['oznaka']], M[sp['oznaka']]
            add('mw_sp', f'{sp["oznaka"]} spremnik (nije čvrsta snaga)', 'MW',
                f'=IF(D{{k_sp}}>0,{S("sp_snaga")}*MIN(DB_Ulazi!$D${u}/100*$F${m},IF({YR}>=$J${m},$F${m},$I${m}))/$F${m},0)')
        add('resMW', 'Hladna rezerva (rezervni kotlovi)', 'MW', f'={S("snaga_rezerve")}')

        # ---- J) sistemski LCOH
        sec('sec_lcoh', 'J) SISTEMSKI LCOH CENTRALIZIRANOG SUSTAVA (bez potpora)')
        fix = '+'.join(f'D{{k_{K(c)}}}*$V${M[c]}+$N${M[c]}*D{{mw_{K(c)}}}/1000' for c in CTS)
        if sp:
            fix += f'+D{{k_sp}}*$V${M[sp["oznaka"]]}'
        fix += f'+{S("trosak_rezerve")}'
        var = '+'.join(f'D{{a_{K(c)}}}*$O${M[c]}' for c in CTS)
        if ek:
            me = M[ek['oznaka']]
            fix += f'+D{{k_ek}}*$V${me}+$N${me}*D{{mw_ek}}/1000-IF(AND(D{{k_ek}}>0,{YR}>={S("ek_prihod_od")}),{S("ek_prihod")},0)'
            var += f'+D{{a_ek}}*$O${me}'
        add('fixM', 'Fiksni trošak (anuitet CAPEX-a + fiksni OPEX + spremnik + rezerva − prihod fleksibilnosti)', 'mil. EUR/god', '=' + fix)
        add('varM', 'Varijabilni trošak (granični trošak × proizvodnja + plin)', 'mil. EUR/god', f'=({var}+D{{gas}}*{S("trosak_plina")})/1000')
        add('lcoh', 'Sistemski LCOH proizvodnje', '€/MWh', '=IF(D{P}-D{unC}>0,(D{fixM}+D{varM})/(D{P}-D{unC})*1000,0)')

        # ---- K) CAPEX decentralizirano, hlađenje, PV na zgradama
        sec('sec_decx', 'K) CAPEX — DECENTRALIZIRANO, HLAĐENJE I FOTONAPON NA ZGRADAMA (privatno, mil. EUR)')
        for c in DEC:
            add('mwr_' + K(c), f'Instalirana snaga — {c}', 'MW', f'=MAX($D{{a_{K(c)}}}:D{{a_{K(c)}}})/$Q${M[c]}*1000')
        dkeys = []
        for c in DEC:
            add('cx_' + K(c), f'CAPEX — {c}', 'mil. EUR', f'=(D{{mwr_{K(c)}}}-N(C{{mwr_{K(c)}}}))*$M${M[c]}/1000')
            dkeys.append('cx_' + K(c))
        if hl:
            add('cx_hl', f'CAPEX — {hl["oznaka"]} (hlađenje)', 'mil. EUR', f'=(D{{mw_hl}}-N(C{{mw_hl}}))*$M${M[hl["oznaka"]]}/1000')
            dkeys.append('cx_hl')
        if pvz:
            u, m = U[pvz['oznaka']], M[pvz['oznaka']]
            zadnja = pg.GODINA0 + pg.BROJ_GODINA - 1
            add('cx_pvz', f'CAPEX — {pvz["oznaka"]} fotonapon na zgradama', 'mil. EUR',
                f'=IF(AND(DB_Ulazi!$C${u}<>"isklj",{YR}>=$H${m}),DB_Ulazi!$D${u}/100*$F${m}*$M${m}/1000/({zadnja}-$H${m}+1),0)')
            dkeys.append('cx_pvz')
        add('cx_dec', 'CAPEX — decentralizirani OIE, hlađenje i fotonapon ukupno', 'mil. EUR',
            f'=SUM(D{{{dkeys[0]}}}:D{{{dkeys[-1]}}})' if dkeys else '=0')
        if ind:
            u, m = U[ind['oznaka']], M[ind['oznaka']]
            add('cx_ind', f'CAPEX — {ind["oznaka"]} (industrija)', 'mil. EUR', f'=IF(AND(DB_Ulazi!$C${u}<>"isklj",{YR}=$H${m}),DB_Ulazi!$D${u}/100*$L${m},0)')

        # ---- L) obnova
        sec('sec_ren', 'L) CAPEX — ENERGETSKA OBNOVA (puni trošak)')
        add('cx_ren', 'CAPEX obnove', 'mil. EUR', f'={S("capex_pb")}*D{{rate}}')
        add('cx_renP', 'od toga javne zgrade', 'mil. EUR', f'=D{{cx_ren}}*{S("udio_javnih")}')
        add('cx_renV', 'od toga privatne zgrade', 'mil. EUR', '=D{cx_ren}-D{cx_renP}')

        # ---- M/N) ulaganja po nositelju
        sec('sec_own', 'M) ULAGANJA PO NOSITELJU — godišnje (mil. EUR)')
        izvor = {'grad': 'D{cx_renP}', 'operator': 'D{cx_op}', 'drugi': 'D{cx_dn}', 'komunalno': 'D{cx_kom}', 'privatno_zgrade': 'D{cx_renV}',
                 'privatno_oie': 'D{cx_dec}', 'industrija': 'D{cx_ind}' if ind else '0'}
        for kl in D.KLASE:
            add('o_' + KRATICA[kl], D.N(kl)['naziv'], 'mil. EUR', '=' + izvor[kl])
        oF, oL = 'o_' + KRATICA[D.KLASE[0]], 'o_' + KRATICA[D.KLASE[-1]]
        add('o_tot', 'Ukupno', 'mil. EUR', f'=SUM(D{{{oF}}}:D{{{oL}}})')
        sec('sec_cum', 'N) ULAGANJA PO NOSITELJU — kumulativno (mil. EUR)')
        for kl in D.KLASE:
            kr = KRATICA[kl]
            add('c_' + kr, f'{D.N(kl)["naziv"]} — kumulativno', 'mil. EUR', f'=SUM($D{{o_{kr}}}:D{{o_{kr}}})')
        cF, cL = 'c_' + KRATICA[D.KLASE[0]], 'c_' + KRATICA[D.KLASE[-1]]
        add('c_tot', 'Ukupno — kumulativno', 'mil. EUR', f'=SUM(D{{{cF}}}:D{{{cL}}})')
        add('c_ren', 'Obnova ukupno — kumulativno', 'mil. EUR', '=SUM($D{cx_ren}:D{cx_ren})')
        add('s_tot', 'od toga potpore (sloj potpora) — kumulativno', 'mil. EUR',
            '=' + ('+'.join(f'D{{c_{KRATICA[kl]}}}*DB_Ulazi!$C${self.SUBROW[kl]}' for kl in D.POTPORE) or '0'))

        # ---- O) električna bilanca
        sec('sec_el', 'O) ELEKTRIČNA BILANCA (informativno, godišnja energija)')
        terms = []
        for c in CTS + DEC:
            mm, m = D.M[c], M[c]
            if mm.get('pomocna_el') not in (None, ''):
                terms.append(f'D{{a_{K(c)}}}*{S("pom_" + K(c))}')
            if mm.get('dizalica_topline'):
                terms.append(f'IF($S${m}>0,D{{a_{K(c)}}}/$S${m},0)' if mm.get('spf_moze_biti_nula') else f'D{{a_{K(c)}}}/$S${m}')
        add('elHP', 'Električna energija dizalica topline i pomoćnih pogona (grijanje)', 'GWh', '=' + ('+'.join(terms) or '0'))
        if ek:
            add('el_ek', f'Električna energija {ek["oznaka"]}', 'GWh', f'=D{{a_ek}}/$S${M[ek["oznaka"]]}')
        pv = []
        if pvz:
            u, m = U[pvz['oznaka']], M[pvz['oznaka']]
            zadnja = pg.GODINA0 + pg.BROJ_GODINA - 1
            pv.append(f'IF(DB_Ulazi!$C${u}<>"isklj",DB_Ulazi!$D${u}/100*$F${m}*MAX(0,MIN(1,({YR}-$H${m}+1)/({zadnja}-$H${m}+1))),0)')
        if pve:
            u, m = U[pve['oznaka']], M[pve['oznaka']]
            pv.append(f'IF(AND(DB_Ulazi!$C${u}<>"isklj",{YR}>=$H${m}),DB_Ulazi!$D${u}/100*$F${m},0)')
        if pv:
            add('pvMW', 'Instalirani fotonapon', 'MWp', '=' + '+'.join(pv))
            add('pvG', 'Proizvodnja fotonapona', 'GWh', f'=D{{pvMW}}*{S("pv_prinos")}')
            add('pvS', 'Udio fotonapona u električnoj energiji dizalica', '%', '=IF(D{elHP}>0,MIN(100,D{pvG}/D{elHP}*100),0)')
        return A

    # ---------------------------------------------------------------- DB_Izlazi
    def _izlazi(self):
        D, R = self.D, self.D.ULOGA
        K = lambda c: D.M[c]['k']
        O = [('Godina', None), ('Potreba za grijanjem (GWh)', 'Q'), ('Hlađenje (GWh)', 'cool'), ('Stopa obnove (%/god)', 'rate'),
             ('Udio obnovljenog fonda (%)', 'share'), ('Isporuka CTS-a (GWh)', 'D'), ('Proizvodnja CTS-a (GWh)', 'P')]
        O += [(f'{c} (GWh)', 'a_' + K(c)) for c in D.CTS]
        if R['el_kotao']:
            O.append((f'{R["el_kotao"]["oznaka"]} el. kotao (GWh)', 'a_ek'))
        O += [('Plin (GWh)', 'gas'), ('Nepokriveno CTS (GWh)', 'unC'), ('Udio OIE CTS (%)', 'shareC'), ('Prag učinkovitog CTS-a (%)', 'thr'),
              ('Status učinkovitog CTS-a', 'stat'), ('Dec. potreba (GWh)', 'decD')]
        if R['el_grijanje']:
            O += [('El. grijanje preostalo (GWh)', 'elT'), ('El. grijanje uračunato (GWh)', 'elC')]
        O += [(f'{c} (GWh)', 'a_' + K(c)) for c in D.DEC]
        if D.RESURS:
            O.append(('Zajednički resurs — odrezano (GWh)', 'resCut'))
        O += [('Nepokriveno dec. (GWh)', 'unD'), ('Pokriveno OIE (GWh)', 'cov'), ('Pokrivenost (%)', 'covP'), ('Jaz (GWh)', 'gap'),
              ('Sistemski LCOH CTS (€/MWh)', 'lcoh'), ('Vrh (MW)', 'peak'), ('Čvrsta snaga (MW)', 'firm'), ('Manjak snage (MW)', 'defMW')]
        if R['spremnik']:
            O.append(('Spremnik (MW)', 'mw_sp'))
        O.append(('Rezervni kotlovi (MW)', 'resMW'))
        O += [(f'Kum. {D.N(kl).get("kratko") or D.N(kl)["naziv"]}', 'c_' + KRATICA[kl]) for kl in D.KLASE]
        O += [('Kum. ukupno', 'c_tot'), ('Kum. potpore', 's_tot'), ('Kum. mreža', 'k_net'), ('Kum. obnova', 'c_ren'),
              ('El. energija dizalica topline (GWh)', 'elHP')]
        if R['pv_zgrade'] or R['pv_elektrana']:
            O += [('Fotonapon (GWh)', 'pvG'), ('Udio fotonapona (%)', 'pvS'), ('Instalirani fotonapon (MWp)', 'pvMW')]
        if R['hladjenje']:
            c = R['hladjenje']['oznaka']
            O += [(f'{c} hlađenje (GWh)', 'hl'), (f'{c} snaga (MWc)', 'mw_hl'), ('El. energija hlađenja (GWh)', 'el_hl')]
        if R['industrija']:
            c = R['industrija']['oznaka']
            O += [(f'{c} toplina (GWh)', 'h_ind'), (f'{c} el. energija (GWh)', 'el_ind')]
        return O

    # ---------------------------------------------------------------- ključevi po mjeri (tablica mjera, meta)
    def kljucevi_mjere(self, code):
        """(izgrađeno, snaga, kumulativni CAPEX ili niz godišnjeg CAPEX-a) — ključevi godišnjeg bloka za mjeru."""
        m = self.D.M[code]
        ul, k = m['uloga'], m['k']
        return {'cts': ('a_' + k, 'mw_' + k, 'k_' + k, None), 'dec': ('a_' + k, 'mwr_' + k, None, 'cx_' + k),
                'spremnik': (None, 'mw_sp', 'k_sp', None), 'el_kotao': ('a_ek', 'mw_ek', 'k_ek', None),
                'hladjenje': ('hl', 'mw_hl', None, 'cx_hl'), 'pv_zgrade': (None, None, None, 'cx_pvz'),
                'pv_elektrana': (None, None, None, 'cx_pve'), 'el_grijanje': (None, None, None, None),
                'industrija': ('h_ind', 'mw_ind', None, 'cx_ind')}[ul]

    def meta(self):
        """Opis strukture motora i sučelja — sprema se u Master (DB_meta) i u params_lokalno.json."""
        D = self.D
        mj = []
        for c in D.CODES:
            m = D.M[c]
            a, mw, kcx, cx = self.kljucevi_mjere(c)
            mj.append({'oznaka': c, 'k': m['k'], 'naziv': m['naziv'], 'kratko': m['kratko'], 'skup': m['skup'], 'uloga': m['uloga'], 'nositelj': m.get('nositelj'),
                       'red_ulaz': self.U[c], 'red_motor': self.M[c], 'uvjet_prekidac': bool(m.get('uvjet_prekidac')),
                       'dizalica_topline': bool(m.get('dizalica_topline')), 'spf_moze_biti_nula': bool(m.get('spf_moze_biti_nula')),
                       'pomocna_el': m.get('pomocna_el') not in (None, ''), 'opis': m.get('opis', ''), 'upozorenje': m.get('upozorenje', ''),
                       'boja': m.get('boja'), 'jedinica': m.get('jedinica') if isinstance(m.get('jedinica'), str) else None, 'kljucevi': {'a': a, 'mw': mw, 'k': kcx, 'cx': cx},
                       'zadano': [m['nacin'], m['udio']]})
        scen = [('Naziv', 'naziv'), ('Spremljeno', 'vrijeme'), ('r (%/god)', 'ulaz:r'), ('Isporuka CTS-a ciljne godine (GWh)', 'ulaz:d'),
                ('Zajednički resurs', 'ulaz:res'), ('Plin do', 'ulaz:plin'), ('El. obračun', 'ulaz:el'), ('Uvjetni prekidač', 'ulaz:prek')]
        scen += [(f'Potpora — {D.N(kl)["naziv"]}', 'potpora:' + kl) for kl in D.POTPORE]
        for c in D.CODES:
            scen += [(f'{c} način', 'nacin:' + c), (f'{c} udio', 'udio:' + c)]
        scen += [('Potreba 2050.', 'rez:Q'), ('Pokrivenost 2050. (%)', 'rez:covP'), ('Jaz 2050. (GWh)', 'rez:gap'), ('LCOH CTS 2050.', 'rez:lcoh'),
                 ('Ulaganja ukupno', 'rez:c_tot')]
        scen += [(f'Ulaganja — {D.N(kl).get("kratko") or D.N(kl)["naziv"]}', 'rez:c_' + KRATICA[kl]) for kl in D.KLASE]
        if D.ULOGA['hladjenje']:
            scen.append(('Hlađenje 2050. (GWh)', 'rez:hl'))
        scen.append(('Dinamika obnove', 'ulaz:prof'))
        return {
            'verzija_motora': pg.VERZIJA_MOTORA, 'grad': D.GRAD, 'godine': pg.GODINE,
            'mjere': mj, 'cts': D.CTS, 'dec': D.DEC, 'uloge': {u: (m['oznaka'] if m else None) for u, m in D.ULOGA.items()},
            'skalari': self.SR, 'redovi': {'dinamika': self.ROW_DIN, 'potpore': self.SUBROW, 'mjere': [self.U[D.CODES[0]], self.U[D.CODES[-1]]]},
            'nositelji': [{'kljuc': n['kljuc'], 'kr': KRATICA[n['kljuc']], 'naziv': n['naziv'], 'kratko': n.get('kratko') or n['naziv'],
                           'potpora': n['kljuc'] in D.POTPORE, 'napomena': n.get('napomena', '')} for n in D.NOSITELJI],
            'potpore': D.POTPORE,
            'resurs': ({'naziv': D.RESURS.get('naziv', 'Zajednički resurs'), 'cts': D.RESURS['cts'], 'dec': D.RESURS['dec']} if D.RESURS else None),
            'prekidac': ({'naziv': D.PREKIDAC.get('naziv', 'Uvjetni prekidač'), 'opis_da': D.PREKIDAC.get('opis_da', ''),
                          'opis_ne': D.PREKIDAC.get('opis_ne', '')} if D.PREKIDAC else None),
            'profil': {'naziv': D.PROFIL.get('naziv', ''), 'kratko': D.PROFIL.get('kratko', 'profil'), 'koraci': D.PROFIL['koraci']},
            'pragovi': D.PRAGOVI,
            'rizik': ({'mjera': D.RIZIK.get('mjera'), 'naziv': D.RIZIK.get('naziv', 'Istražni rizik'), 'tekst': D.RIZIK.get('tekst', '')} if D.RIZIK else None),
            'preseti': [{'kljuc': p['kljuc'], 'naziv': p['naziv'], 'opis': p.get('opis', ''), 'zadani': bool(p.get('zadani'))} for p in D.PRESETI],
            'kontrola_opis': D.KONTROLA_OPIS, 'sucelje': D.SUCELJE, 'kontrolne_stupci': self.NCTRL, 'scenariji': scen,
        }


def main():
    import win32com.client as w32
    pos = pg.bez_opcija()
    if not pos:
        raise SystemExit(__doc__)
    PATH = os.path.abspath(pos[0])
    ZAMIJENI = '--zamijeni' in sys.argv
    LOG_ODOBRIO = sys.argv[sys.argv.index('--log') + 1] if '--log' in sys.argv else None
    D = pg.ucitaj()
    L = Plan(D)
    rows, U, M = L.rows, L.U, L.M
    K = lambda c: D.M[c]['k']
    print(f'Definicija: {D.GRAD["naziv"]} ({D.putanja}); mjera {len(D.CODES)}: cts {len(D.CTS)}, dec {len(D.DEC)}; skalara {len(L.SC)}')

    xl = w32.DispatchEx('Excel.Application')
    xl.Visible = False
    xl.DisplayAlerts = False
    xl.AskToUpdateLinks = False
    xl.ScreenUpdating = False
    wb = None
    t0 = time.time()
    try:
        wb = xl.Workbooks.Open(PATH, UpdateLinks=0, ReadOnly=False)
        existing = [ws.Name for ws in wb.Worksheets]
        db_present = [n for n in DB_SHEETS if n in existing]
        saved_head, saved_rows = [], []
        if db_present and not ZAMIJENI:
            raise SystemExit(f'Listovi {db_present} već postoje — prekidam (za zamjenu pokrenite s --zamijeni).')
        xl.Calculation = -4135  # ručno za vrijeme gradnje
        if db_present:
            if 'DB_Scenariji' in db_present:   # sačuvaj spremljene scenarije
                wso = wb.Worksheets('DB_Scenariji')
                used = wso.UsedRange
                lr, lc = used.Row + used.Rows.Count - 1, used.Column + used.Columns.Count - 1
                saved_head = list(wso.Range(wso.Cells(3, 1), wso.Cells(3, lc)).Value[0])
                if lr >= 4:
                    data = wso.Range(wso.Cells(4, 1), wso.Cells(lr, lc)).Value
                    saved_rows = [list(x) for x in data if x[0] not in (None, '')]
            for i in range(wb.Names.Count, 0, -1):
                nm = wb.Names(i)
                if nm.Name.startswith('DB_'):
                    nm.Delete()
            for n in db_present:
                wb.Worksheets(n).Delete()
            print(f'zamijenjeni listovi {db_present}; sačuvano scenarija: {len(saved_rows)}')
        last = wb.Worksheets(wb.Worksheets.Count)
        wsU = wb.Worksheets.Add(None, last); wsU.Name = 'DB_Ulazi'
        wsM = wb.Worksheets.Add(None, wsU); wsM.Name = 'DB_Motor'
        wsO = wb.Worksheets.Add(None, wsM); wsO.Name = 'DB_Izlazi'
        wsS = wb.Worksheets.Add(None, wsO); wsS.Name = 'DB_Scenariji'
        for ws in (wsU, wsM, wsO, wsS):
            ws.Tab.Color = 0x736E1F  # BGR tamno teal
            ws.Cells.Font.Name = 'Calibri'; ws.Cells.Font.Size = 10

        def put(ws, addr, v):
            rng = ws.Range(addr)
            if isinstance(v, str) and v.startswith('='):
                rng.Formula2 = v
            else:
                rng.Value = v

        # ---------------- DB_Ulazi
        put(wsU, 'A1', 'DB_Ulazi — ulazi scenarijskog dashboarda')
        wsU.Range('A1').Font.Size = 13; wsU.Range('A1').Font.Bold = True
        put(wsU, 'A2', 'Vrijednosti upisuje dashboard pri svakom pomaku klizača (ručno samo za test). Žuta polja su ulazi. Listovi DB_* samo čitaju '
                       f'ostatak Mastera i ne mijenjaju ga. Zadani ulazi = ciljni scenarij Plana. Motor v{pg.VERZIJA_MOTORA}; definicija grada: '
                       f'{D.GRAD["naziv"]}; izgrađeno {datetime.date.today().isoformat()}.')
        for c, h in zip('BCDEF', ['Parametar', 'Vrijednost', 'Jedinica', 'Dopušteno', 'Napomena']):
            put(wsU, f'{c}4', h)
        d_min = '=DB_Motor!' + L.s('d0').replace('$', '')
        res_naziv = D.RESURS.get('naziv', 'Zajednički resurs') if D.RESURS else 'Zajednički resurs (nije definiran za ovaj grad)'
        prek_naziv = D.PREKIDAC.get('naziv', 'Uvjetni prekidač') if D.PREKIDAC else 'Uvjetni prekidač (nije definiran za ovaj grad)'
        ul_rows = [
            (5, 'Naziv scenarija', D.ulaz('naziv'), '', 'tekst'),
            (6, 'Prosječna stopa energetske obnove r', D.ulaz('r'), '%/god', '0–4'),
            (7, 'Isporuka centraliziranog sustava u ciljnoj godini', D.ulaz('isporuka'), 'GWh', 'od bazne isporuke naviše'),
            (8, res_naziv, D.ulaz('resurs', 'gornja'), '', 'donja / srednja / gornja'),
            (9, 'Fosilni vršni plin dopušten do godine', D.ulaz('plin_do'), 'god', f'{pg.GODINA0}–{pg.GODINE[-1]}'),
            (10, 'Izravno električno grijanje — obračun', D.ulaz('el_obracun', 'konzervativno'), '', 'konzervativno / niskougljično'),
            (11, prek_naziv, D.ulaz('prekidac', 'ne'), '', 'ne / da'),
            (L.ROW_DIN, 'Dinamika stope obnove (uz C6)', D.ulaz('dinamika', 'ravnomjerno'), '', f'{D.PROFIL.get("kratko", "profil")} / ravnomjerno'),
        ]
        for row, naziv, (v, nap), jed, dop in ul_rows:
            put(wsU, f'B{row}', naziv); put(wsU, f'C{row}', v); put(wsU, f'D{row}', jed); put(wsU, f'E{row}', dop); put(wsU, f'F{row}', nap)
        for c, h in zip('BCDEF', ['Mjera', 'Način', 'Udio potencijala (%)', 'Maks.', 'Napomena']):
            put(wsU, f'{c}12', h)
        for code in D.CODES:
            m, row = D.M[code], U[code]
            put(wsU, f'B{row}', f'{code} — {m["naziv"]}')
            put(wsU, f'C{row}', m['nacin']); put(wsU, f'D{row}', m['udio'])
            put(wsU, f'E{row}', f'=DB_Motor!F{M[code]}&" "&DB_Motor!G{M[code]}')
            if m.get('napomena_ulaza'):
                put(wsU, f'F{row}', m['napomena_ulaza'])
        for c, h in zip('BCD', ['Sloj potpora — nositelj', 'Intenzitet', 'Izvor']):
            put(wsU, f'{c}{L.ROW_SUBH}', h)
        for kl in D.POTPORE:
            n, row = D.N(kl), L.SUBROW[kl]
            put(wsU, f'B{row}', n['naziv']); put(wsU, f'C{row}', n['potpora']); put(wsU, f'D{row}', n.get('napomena', ''))
        if D.POTPORE:
            wsU.Range(f'C{L.SUBROW[D.POTPORE[0]]}:C{L.SUBROW[D.POTPORE[-1]]}').NumberFormat = '0.00%'
        # popisi za provjeru unosa
        popisi = {'H': ['auto', 'fiks', 'isklj'], 'I': ['donja', 'srednja', 'gornja'], 'J': ['konzervativno', 'niskougljično'], 'K': ['ne', 'da'],
                  'L': [D.PROFIL.get('kratko', 'profil'), 'ravnomjerno']}
        for col, vals in popisi.items():
            for i, v in enumerate(vals):
                put(wsU, f'{col}{4 + i}', v)
        wsU.Range('H3').Value = 'popisi'
        wsU.Range('H3:L6').Font.Color = 0x999999
        mj_rng = f'C{U[D.CODES[0]]}:C{U[D.CODES[-1]]}'
        wsU.Range(mj_rng).Validation.Add(3, 1, 1, '=$H$4:$H$6')
        wsU.Range('C8').Validation.Add(3, 1, 1, '=$I$4:$I$6')
        wsU.Range('C10').Validation.Add(3, 1, 1, '=$J$4:$J$5')
        wsU.Range('C11').Validation.Add(3, 1, 1, '=$K$4:$K$5')
        wsU.Range(f'C{L.ROW_DIN}').Validation.Add(3, 1, 1, '=$L$4:$L$5')
        # brzi scenariji: formule (npr. stopa obnove ciljnog scenarija iz Mastera) izračuna Excel, aplikacija čita vrijednosti
        ph = ['Ključ', 'Naziv', 'r (%/god)', 'Dinamika', 'Isporuka (GWh)', 'Resurs', 'Plin do', 'El. obračun', 'Prekidač']
        for c in D.CODES:
            ph += [f'{c} način', f'{c} udio']
        put(wsU, 'N3', 'Brzi scenariji (čita ih aplikacija; prazno = ne mijenja trenutnu vrijednost)')
        for j, h in enumerate(ph):
            put(wsU, f'{colname(14 + j)}4', h)
        for i, p in enumerate(D.PRESETI):
            red = [p['kljuc'], p['naziv']] + [p.get(k) for k in pg.PRESET_POLJA]
            for c in D.CODES:
                red += list(p['mjere'][c])
            for j, v in enumerate(red):
                if v is not None:
                    put(wsU, f'{colname(14 + j)}{5 + i}', L.razrijesi(v))
        pres_last = colname(13 + len(ph))
        pres_rng = f'$N$4:${pres_last}${4 + len(D.PRESETI)}'
        wsU.Range(f'N4:{pres_last}4').Font.Bold = True; wsU.Range(f'N4:{pres_last}4').Interior.Color = 0xE8E3DC
        wsU.Range('N3').Font.Bold = True
        zuto = ['C5:C11', f'C{L.ROW_DIN}', f'C{U[D.CODES[0]]}:D{U[D.CODES[-1]]}']
        if D.POTPORE:
            zuto.append(f'C{L.SUBROW[D.POTPORE[0]]}:C{L.SUBROW[D.POTPORE[-1]]}')
        for a in zuto:
            wsU.Range(a).Interior.Color = 0xCCF2FF  # svijetlo žuta (BGR)
        for a in ['B4:F4', 'B12:F12', f'B{L.ROW_SUBH}:D{L.ROW_SUBH}']:
            wsU.Range(a).Font.Bold = True; wsU.Range(a).Interior.Color = 0xE8E3DC
        wsU.Columns('B').ColumnWidth = 60; wsU.Columns('C').ColumnWidth = 16; wsU.Columns('D').ColumnWidth = 18
        wsU.Columns('E').ColumnWidth = 22; wsU.Columns('F').ColumnWidth = 90

        # ---------------- DB_Motor — skalari
        put(wsM, 'A1', 'DB_Motor — računski motor scenarijskog dashboarda')
        wsM.Range('A1').Font.Size = 13; wsM.Range('A1').Font.Bold = True
        put(wsM, 'A2', f'Godišnja bilanca {pg.GODINE[0]}.–{pg.GODINE[-1]}. Izbor mjera po LCOH-u (najjeftinije prve; fiksirane mjere imaju prednost, '
                       'a kad premaše potrebu smanjuju se razmjerno). Svi parametri su formule na postojeće listove Mastera; narančasto = '
                       'pretpostavka dashboarda [P] koje u Masteru nema.')
        put(wsM, 'A4', 'A) PARAMETRI IZ MASTERA')
        for c, h in zip('BCDEF', ['Parametar', 'Vrijednost', 'Jedinica', 'Izvor', 'Kvaliteta']):
            put(wsM, f'{c}4', h)
        for sc in L.SC:
            row = L.SR[sc['k']]
            v = sc['v']
            if isinstance(v, str) and v.startswith('='):
                v = L.razrijesi(v).format(**rows) if '{' in L.razrijesi(v) else L.razrijesi(v)
            put(wsM, f'B{row}', sc['naziv']); put(wsM, f'C{row}', v); put(wsM, f'D{row}', sc['jed']); put(wsM, f'E{row}', sc['izvor'])
            put(wsM, f'F{row}', f'[{sc["kval"]}]'); put(wsM, f'G{row}', sc['k'])
            if not (isinstance(v, str) and v.startswith('=')):
                wsM.Range(f'C{row}').Interior.Color = 0x9CCBF8 if sc['kval'] == 'P' else 0xDDEFE2
        wsM.Range(f'G5:G{4 + len(L.SC)}').Font.Color = 0x999999
        # tablica mjera
        head_row = L.HEAD
        put(wsM, f'A{head_row}', 'Mjere')
        for col, h in zip(MT_COLS, MT_HEAD):
            put(wsM, f'{col}{head_row}', h)
        put(wsM, f'AB{head_row}', 'Napomena')
        for code in D.CODES:
            m, mm = M[code], D.M[code]
            put(wsM, f'B{m}', code); put(wsM, f'C{m}', mm['naziv']); put(wsM, f'D{m}', mm['skup'])
            for col, v in L.vrijednosti_mjere(code).items():
                put(wsM, f'{col}{m}', v)
            if mm.get('napomena_motora'):
                put(wsM, f'AB{m}', mm['napomena_motora'])
            for polje in mm.get('pretpostavke', []):   # pretpostavke dashboarda [P] — narančasto
                wsM.Range(f'{STUPAC[polje]}{m}').Interior.Color = 0x9CCBF8
        for code in D.CODES:
            m, mm = M[code], D.M[code]
            for lista in (D.CTS, D.DEC):
                if code in lista:
                    put(wsM, f'U{m}', f'=COUNTIF($E${M[lista[0]]}:$E${M[lista[-1]]},"<"&E{m})+COUNTIF($E${M[lista[0]]}:E{m},E{m})')
            crf = mm.get('crf')[0] if isinstance(mm.get('crf'), (tuple, list)) else mm.get('crf')
            put(wsM, f'V{m}', L.razrijesi(crf, code) if crf not in (None, '')
                else f'=IF(P{m}="","",{L.s("disk")}*(1+{L.s("disk")})^P{m}/((1+{L.s("disk")})^P{m}-1))')
            put(wsM, f'W{m}', f'=DB_Ulazi!C{U[code]}')
            put(wsM, f'X{m}', f'=DB_Ulazi!D{U[code]}')
            a, _, _, _ = L.kljucevi_mjere(code)
            if a:
                ar = rows[a]
                put(wsM, f'Y{m}', f'=MAX(D{ar}:AB{ar})')
                zr, zt = (rows['k_ek'], 0) if mm['uloga'] == 'el_kotao' else (ar, 0.01)   # el. kotao: prva godina = godina ulaganja
                put(wsM, f'Z{m}', f'=IFERROR(INDEX($D${L.YR_ROW}:$AB${L.YR_ROW},XMATCH(TRUE,D{zr}:AB{zr}>{zt})),"")')
                if mm['uloga'] == 'cts':
                    put(wsM, f'AA{m}', f'=IFERROR(INDEX($D${L.YR_ROW}:$AB${L.YR_ROW},XMATCH(TRUE,D{ar}:AB{ar}>I{m}+0.01)),"")')
        wsM.Range(f'B{head_row}:AB{head_row}').Font.Bold = True; wsM.Range(f'B{head_row}:AB{head_row}').Interior.Color = 0xE8E3DC
        # kontrolne godine
        kg = D.KONTROLNE
        put(wsM, f'A{L.CY - 1}', 'Kontrolne godine iz Mastera (za interpolaciju)')
        put(wsM, f'B{L.CY}', 'Godina'); put(wsM, f'D{L.CY}', kg['bazna_godina'])
        nizovi = [(L.CCOOL, kg['hladjenje']), (L.CCTS, kg['isporuka'])] + ([(L.CEL, kg['el_grijanje'])] if D.ULOGA['el_grijanje'] else [])
        for red, niz in nizovi:
            put(wsM, f'B{red}', niz.get('naziv', '')); put(wsM, f'D{red}', niz['bazna'])
        for i, s_col in enumerate(kg['stupci']):
            tc = colname(5 + i)
            put(wsM, f'{tc}{L.CY}', kg['godine'].replace('{s}', s_col))
            for red, niz in nizovi:
                put(wsM, f'{tc}{red}', niz['niz'].replace('{s}', s_col))
        # godišnji blok
        put(wsM, f'B{L.YR_ROW}', 'Godina'); put(wsM, f'AD{L.YR_ROW}', 'ključ (za aplikaciju)')
        for i, col in enumerate(YEAR_COLS):
            put(wsM, f'{col}{L.YR_ROW}', pg.GODINA0 + i)
        wsM.Range(f'B{L.YR_ROW}:AB{L.YR_ROW}').Font.Bold = True; wsM.Range(f'B{L.YR_ROW}:AB{L.YR_ROW}').Interior.Color = 0xE8E3DC
        for key, label, unit, f in L.ANNUAL:
            rr = rows[key]
            put(wsM, f'B{rr}', label)
            if f is None:
                wsM.Range(f'B{rr}').Font.Bold = True
                wsM.Range(f'B{rr}:AB{rr}').Interior.Color = 0xF3EFEA
                continue
            put(wsM, f'C{rr}', unit)
            put(wsM, f'AD{rr}', key)
            wsM.Range(f'{FIRST}{rr}:{LAST}{rr}').Formula2 = f.format(**rows)
        wsM.Columns('B').ColumnWidth = 60; wsM.Columns('C').ColumnWidth = 12
        wsM.Range(f'D{L.BLOCK0}:AB{L.BLOCK_END}').NumberFormat = '0.00'
        wsM.Range(f'C5:C{4 + len(L.SC)}').NumberFormat = '0.0000'
        wsM.Range(f'E{M[D.CODES[0]]}:Y{M[D.CODES[-1]]}').NumberFormat = '0.00'
        for a in ['A4', f'A{head_row}', f'A{L.CY - 1}']:
            wsM.Range(a).Font.Bold = True
        wsM.Range('B4:F4').Font.Bold = True; wsM.Range('B4:F4').Interior.Color = 0xE8E3DC
        # opis strukture (za aplikaciju): JSON u dijelovima
        meta_txt = json.dumps(L.meta(), ensure_ascii=False, separators=(',', ':'))
        chunks = [meta_txt[i:i + META_CHUNK] for i in range(0, len(meta_txt), META_CHUNK)]
        put(wsM, 'AF4', 'opis strukture motora i sučelja (JSON; čita ga aplikacija)')
        wsM.Range(f'AF5:AF{4 + len(chunks)}').NumberFormat = '@'
        for i, ch in enumerate(chunks):
            wsM.Range(f'AF{5 + i}').Value = ch
        wsM.Range(f'AF4:AF{4 + len(chunks)}').Font.Color = 0x999999
        wsM.Columns('AF').ColumnWidth = 12

        # ---------------- DB_Izlazi
        put(wsO, 'A1', 'DB_Izlazi — izlazi za dashboard')
        wsO.Range('A1').Font.Size = 13; wsO.Range('A1').Font.Bold = True
        for j, (title, key) in enumerate(L.OUT, start=1):
            c = colname(j)
            put(wsO, f'{c}3', title)
            src = f'$D${L.YR_ROW}:$AB${L.YR_ROW}' if key is None else f'$D${rows[key]}:$AB${rows[key]}'
            wsO.Range(f'{c}4').Formula2 = f'=TRANSPOSE(DB_Motor!{src})'
        lastc = colname(len(L.OUT))
        wsO.Range(f'A3:{lastc}3').Font.Bold = True; wsO.Range(f'A3:{lastc}3').WrapText = True
        wsO.Range(f'A3:{lastc}3').Interior.Color = 0xE8E3DC
        wsO.Range(f'B4:{lastc}28').NumberFormat = '0.00'
        # tablica mjera
        put(wsO, 'A31', 'Mjere (stanje scenarija)')
        heads = ['Oznaka', 'Naziv', 'Način', 'Udio (%)', 'Izgrađeno', 'Prva godina', f'Snaga {pg.GODINE[-1]}. (MW)', f'CAPEX do {pg.GODINE[-1]}. (mil. EUR)',
                 'LCOH (€/MWh)', 'Nositelj']
        for j, h in enumerate(heads, start=1):
            put(wsO, f'{colname(j)}32', h)
        orow = 33
        for code in D.CODES:
            m = M[code]
            a, mw, kcx, cx = L.kljucevi_mjere(code)
            put(wsO, f'A{orow}', f'=DB_Motor!B{m}'); put(wsO, f'B{orow}', f'=DB_Motor!C{m}')
            put(wsO, f'C{orow}', f'=DB_Motor!W{m}'); put(wsO, f'D{orow}', f'=DB_Motor!X{m}')
            if a:
                put(wsO, f'E{orow}', f'=DB_Motor!Y{m}'); put(wsO, f'F{orow}', f'=DB_Motor!Z{m}')
            if mw:
                put(wsO, f'G{orow}', f'=DB_Motor!AB{rows[mw]}')
            if kcx:
                put(wsO, f'H{orow}', f'=DB_Motor!AB{rows[kcx]}')
            elif cx:
                put(wsO, f'H{orow}', f'=SUM(DB_Motor!D{rows[cx]}:AB{rows[cx]})')
            else:
                put(wsO, f'H{orow}', 0)
            put(wsO, f'I{orow}', f'=IF(DB_Motor!E{m}="","",DB_Motor!E{m})')
            put(wsO, f'J{orow}', f'=DB_Motor!T{m}')
            orow += 1
        put(wsO, f'A{orow}', 'Mreža'); put(wsO, f'B{orow}', 'Širenje i progušćivanje mreže')
        put(wsO, f'H{orow}', f'=DB_Motor!AB{rows["k_net"]}'); put(wsO, f'J{orow}', D.N('operator').get('kratko') or D.N('operator')['naziv'])
        mt_last = orow
        wsO.Range('A32:J32').Font.Bold = True; wsO.Range('A32:J32').Interior.Color = 0xE8E3DC
        wsO.Range(f'D33:I{mt_last}').NumberFormat = '0.00'
        # pokazatelji i zastavice
        put(wsO, 'L31', 'Pokazatelji i zastavice')
        sc_out = [('Naziv scenarija', '=DB_Ulazi!C5'), ('Dinamika obnove', f'=DB_Ulazi!C{L.ROW_DIN}'),
                  ('Fiksirane mjere (cts) premašuju potrebu (najveći višak, GWh)',
                   f'=MAX(0,MAX(DB_Motor!D{rows["fixC"]}:AB{rows["fixC"]})-MIN(DB_Motor!D{rows["Pn"]}:AB{rows["Pn"]}))')]
        if D.RESURS:
            sc_out += [('Najveće odrezivanje granicom zajedničkog resursa (GWh)', f'=MAX(DB_Motor!D{rows["resCut"]}:AB{rows["resCut"]})'),
                       ('Granica zajedničkog resursa (GWh)', '=DB_Motor!' + L.s('res_odabrano').replace('$', ''))]
        if D.PREKIDAC:
            sc_out.append((D.PREKIDAC.get('naziv', 'Uvjetni prekidač'), '=DB_Ulazi!C11'))
        if D.RIZIK and D.RIZIK.get('mjera') in D.CTS:
            ym = f'DB_Motor!Y{M[D.RIZIK["mjera"]]}'
            c = lambda k: 'DB_Motor!' + L.s('rz_' + k).replace('$', '')
            sc_out += [(f'{D.RIZIK.get("naziv", "Istražni rizik")} — trošak (mil. EUR), samo ako je mjera u scenariju',
                        f'=IF({ym}>0.01,TEXT({c("trosak_min")},"0.0")&"–"&TEXT({c("trosak_max")},"0.0"),"")'),
                       (f'{D.RIZIK.get("naziv", "Istražni rizik")} — očekivani gubitak (mil. EUR)',
                        f'=IF({ym}>0.01,TEXT({c("gubitak_min")},"0.0")&"–"&TEXT({c("gubitak_max")},"0.0"),"")')]
        for i, (a, f) in enumerate(sc_out):
            put(wsO, f'L{32 + i}', a); put(wsO, f'M{32 + i}', f)
        wsO.Range('L31').Font.Bold = True
        # kontrola naspram ciljnog scenarija Plana
        vr = mt_last + 3
        put(wsO, f'A{vr}', D.KONTROLA_OPIS)
        wsO.Range(f'A{vr}').Font.Bold = True
        for j, h in enumerate(['Pokazatelj', 'Motor', 'Master', 'Razlika', 'Tolerancija', 'Status', 'Izvor u Masteru'], start=1):
            put(wsO, f'{colname(j)}{vr + 1}', h)
        wsO.Range(f'A{vr + 1}:G{vr + 1}').Font.Bold = True; wsO.Range(f'A{vr + 1}:G{vr + 1}').Interior.Color = 0xE8E3DC

        def motor_izraz(txt):   # {kljuc:godina} -> adresa u DB_Motor
            return re.sub(r'\{([A-Za-z0-9_]+):(\d{4})\}', lambda q: f'DB_Motor!{YEAR_COLS[int(q.group(2)) - pg.GODINA0]}{rows[q.group(1)]}', txt)
        for i, ch in enumerate(D.KONTROLA):
            rr = vr + 2 + i
            if ch.get('vrsta') == 'udio_obnove':
                stupci = ch.get('stupci') or kg['stupci']
                mv = '=MAX(' + ','.join(
                    f'ABS(INDEX(DB_Motor!$D${rows["share"]}:$AB${rows["share"]},{ch["godine"].replace("{s}", s_)[1:]}-{pg.GODINA0 - 1})-{ch["vrijednosti"].replace("{s}", s_)[1:]})'
                    for s_ in stupci) + ')'
                ms = 0
            else:
                mv, ms = '=' + motor_izraz(ch['motor']).lstrip('='), ch['master']
            put(wsO, f'A{rr}', ch['naziv']); put(wsO, f'B{rr}', mv); put(wsO, f'C{rr}', ms); put(wsO, f'D{rr}', f'=B{rr}-C{rr}')
            put(wsO, f'E{rr}', ch.get('tolerancija', 0)); put(wsO, f'F{rr}', f'=IF(ABS(D{rr})<=E{rr},"✓","odstupa")'); put(wsO, f'G{rr}', ch.get('izvor', ''))
        chk_last = vr + 1 + len(D.KONTROLA)
        if D.KONTROLA:
            wsO.Range(f'B{vr + 2}:E{chk_last}').NumberFormat = '0.00'
        wsO.Columns('A').ColumnWidth = 14; wsO.Columns('B').ColumnWidth = 30
        wsO.Columns('L').ColumnWidth = 58; wsO.Columns('M').ColumnWidth = 16

        # ---------------- DB_Scenariji
        put(wsS, 'A1', 'DB_Scenariji — spremljeni scenariji (upisuje dashboard na zahtjev „Upiši u Master”)')
        wsS.Range('A1').Font.Size = 13; wsS.Range('A1').Font.Bold = True
        sh = [t for t, _ in L.meta()['scenariji']]
        for j, h in enumerate(sh, start=1):
            put(wsS, f'{colname(j)}3', h)
        wsS.Range(f'A3:{colname(len(sh))}3').Font.Bold = True; wsS.Range(f'A3:{colname(len(sh))}3').Interior.Color = 0xE8E3DC
        wsS.Range(f'A3:{colname(len(sh))}3').WrapText = True
        wsS.Range('A4:B500').NumberFormat = '@'   # naziv i vrijeme spremanja ostaju tekst
        if saved_rows:
            hidx = {h: j for j, h in enumerate(saved_head) if h}
            stari = D.MASTER.get('preimenovani_stupci') or {}     # novi naziv stupca -> naziv u prethodnoj verziji motora
            for novi, st in stari.items():
                if novi not in hidx and st in hidx:
                    hidx[novi] = hidx[st]
            out_rows = [[row[hidx[h]] if h in hidx else None for h in sh] for row in saved_rows]
            wsS.Range(wsS.Cells(4, 1), wsS.Cells(3 + len(out_rows), len(sh))).Value = tuple(tuple(x) for x in out_rows)
            print('vraćeno spremljenih scenarija:', len(out_rows))

        # ---------------- imenovani rasponi
        names = {
            'DB_ulaz_skalari': "=DB_Ulazi!$C$5:$C$11", 'DB_ulaz_dinamika': f"=DB_Ulazi!$C${L.ROW_DIN}",
            'DB_ulaz_mjere': f"=DB_Ulazi!$C${U[D.CODES[0]]}:$D${U[D.CODES[-1]]}",
            'DB_izlaz_godisnje': f"=DB_Izlazi!$A$3:${lastc}$28", 'DB_izlaz_mjere': f"=DB_Izlazi!$A$32:$J${mt_last}",
            'DB_izlaz_pokazatelji': f"=DB_Izlazi!$L$32:$M${32 + len(sc_out) - 1}",
            'DB_izlaz_kontrola': f"=DB_Izlazi!$A${vr + 1}:$G${max(chk_last, vr + 1)}",
            'DB_scenariji': f"=DB_Scenariji!$A$3:${colname(len(sh))}$500",
            'DB_motor_blok': f"=DB_Motor!$D${L.BLOCK0}:$AB${L.BLOCK_END}", 'DB_motor_kljucevi': f"=DB_Motor!$AD${L.BLOCK0}:$AD${L.BLOCK_END}",
            'DB_motor_mjere': f"=DB_Motor!$B${M[D.CODES[0]]}:$AA${M[D.CODES[-1]]}", 'DB_motor_parametri': f"=DB_Motor!$B$5:$G${4 + len(L.SC)}",
            'DB_motor_kontrolne': f"=DB_Motor!$B${L.CY}:${L.CTRL_LAST}${L.CEL if D.ULOGA['el_grijanje'] else L.CCTS}",
            'DB_meta': f"=DB_Motor!$AF$5:$AF${4 + len(chunks)}", 'DB_preseti': f"=DB_Ulazi!{pres_rng}",
        }
        if D.POTPORE:
            names['DB_ulaz_potpore'] = f"=DB_Ulazi!$C${L.SUBROW[D.POTPORE[0]]}:$C${L.SUBROW[D.POTPORE[-1]]}"
        for n, ref in names.items():
            wb.Names.Add(Name=n, RefersTo=ref)

        xl.Calculation = -4105  # automatski
        t1 = time.time(); xl.CalculateFull(); t2 = time.time()
        print(f'Gradnja {t1 - t0:.1f} s; puni izračun {t2 - t1:.1f} s; godišnji blok {L.BLOCK0}–{L.BLOCK_END} ({len(rows)} redaka); izlaz A–{lastc}')
        errs = []
        for ws in (wsU, wsM, wsO):
            used = ws.UsedRange
            vals = used.Value
            for i, row in enumerate(vals):
                for j, v in enumerate(row):
                    if isinstance(v, int) and v < -2146820000:  # COM kod greške (#N/A itd.)
                        errs.append((ws.Name, used.Row + i, used.Column + j, v))
        print('greške u ćelijama:', len(errs), errs[:15])
        if D.KONTROLA:
            for row in wsO.Range(f'A{vr + 2}:F{chk_last}').Value:
                print('  ', row)
        log_list = D.MASTER.get('list_evidencije')
        if LOG_ODOBRIO and log_list:   # zapisi u evidenciju izmjena Mastera
            if log_list not in existing:
                print(f'UPOZORENJE: list evidencije „{log_list}” ne postoji — zapis nije dodan; upišite ga ručno.')
            else:
                wsL = wb.Worksheets(log_list)
                col_a = wsL.Range('A1:A20000').Value
                last_log = max(i + 1 for i, c in enumerate(col_a) if c[0] not in (None, ''))
                d = datetime.date.today()
                datum = f'{d.day}.{d.month}.{d.year}.'
                tko = D.MASTER.get('tko') or 'build_engine.py'
                verb = 'zamijenjen' if db_present else 'dodan'
                stara = 'prethodna verzija lista (motor zamijenjen)' if db_present else 'list nije postojao'
                izvor = (f'Motor scenarijskog dashboarda v{pg.VERZIJA_MOTORA} (skripte/build_engine.py; definicija grada {os.path.basename(D.putanja)}). '
                         'Listovi DB_* samo čitaju postojeće listove Mastera; nijedna postojeća ćelija nije mijenjana.')
                log_rows = [
                    (datum, tko, 'DB_Ulazi', f'A1:L{max(L.SUBROW.values()) if L.SUBROW else L.ROW_DIN}', stara,
                     f'{verb} list: ulazi scenarijskog dashboarda ({len(D.CODES)} mjera); zadano ciljni scenarij Plana'),
                    (datum, tko, 'DB_Motor', f'A1:AF{L.BLOCK_END}', stara,
                     f'{verb} list: računski motor (parametri C5:C{4 + len(L.SC)}, tablica mjera, godišnji blok D{L.BLOCK0}:AB{L.BLOCK_END})'),
                    (datum, tko, 'DB_Izlazi', f'A1:{lastc}{chk_last}', stara, f'{verb} list: izlazi dashboarda i kontrola naspram ciljnog scenarija'),
                    (datum, tko, 'DB_Scenariji', f'A3:{colname(len(sh))}500', stara,
                     f'{verb} list: spremljeni scenariji' + (f'; preneseno {len(saved_rows)} scenarija' if saved_rows else '')),
                    (datum, tko, '(radna knjiga)', 'imenovani rasponi DB_*', 'nisu postojali' if not db_present else 'prethodni rasponi DB_*',
                     f'{verb}o {len(names)} imenovanih raspona: ' + ', '.join(names)),
                ]
                rng = wsL.Range(f'A{last_log + 1}:I{last_log + len(log_rows)}')
                rng.NumberFormat = '@'
                rng.Value = tuple(row + (izvor, LOG_ODOBRIO, '-') for row in log_rows)
                print(f'{log_list}: dodani retci {last_log + 1}–{last_log + len(log_rows)}')
        wb.Save()
        print('Spremljeno:', PATH)
    finally:
        if wb is not None:
            wb.Close(SaveChanges=False)
        xl.Quit()


if __name__ == '__main__':
    main()
