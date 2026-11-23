# -*- coding: utf-8 -*-
"""Učitavanje i provjera DEFINICIJE GRADA — jedinog mjesta na kojem je upisano sve što je vezano uz grad.

Definicija je Python modul (obrazac: predlozak/definicija_grada.py; opis polja: docs/DEFINICIJA_GRADA.md).
Jezgra (build_engine.py, test_engine.py, dump_engine.py, aplikacija) iz nje čita popis mjera, reference na ćelije
Master tablice, zadane ulaze, kontrolu i tekstove sučelja. U repozitoriju nema definicije nijednog stvarnog grada —
ona živi u mapi podataka grada, uz Master.

Putanja definicije: argument --definicija <datoteka>, inače varijabla PGH_DEFINICIJA, inače
<PGH_PODACI>/definicija_grada.py.
"""
import importlib.util
import os
import re
import sys

VERZIJA_MOTORA = '4.0'
GODINA0, BROJ_GODINA = 2026, 25
GODINE = list(range(GODINA0, GODINA0 + BROJ_GODINA))

# skupovi (grupe u sučelju) i uloge (pravilo izračuna)
ULOGA_SKUP = {'cts': 'cts', 'dec': 'dec', 'spremnik': 'sto', 'el_kotao': 'sto', 'hladjenje': 'cool', 'pv_zgrade': 'el',
              'pv_elektrana': 'el', 'el_grijanje': 'el', 'industrija': 'ind'}
JEDINSTVENE = ('spremnik', 'el_kotao', 'hladjenje', 'pv_zgrade', 'pv_elektrana', 'el_grijanje', 'industrija')
# polja mjere koja idu u tablicu mjera (DB_Motor) i njihovi stupci
POLJA = [('lcoh', 'E'), ('maks', 'F'), ('jedinica', 'G'), ('od_godine', 'H'), ('strop_faze1', 'I'), ('faza2_od', 'J'),
         ('capex_fiksni', 'K'), ('capex_var', 'L'), ('capex_kw', 'M'), ('opex_kw', 'N'), ('srmc', 'O'), ('vijek', 'P'),
         ('sati', 'Q'), ('zimski_faktor', 'R'), ('spf', 'S')]
STUPAC = dict(POLJA)
# klase nositelja ulaganja (redoslijed prikaza) i njihove kratice u ključevima motora
NOSITELJI = ('grad', 'operator', 'drugi', 'komunalno', 'privatno_zgrade', 'privatno_oie', 'industrija')
KRATICA = {'grad': 'grad', 'operator': 'op', 'drugi': 'dn', 'komunalno': 'kom', 'privatno_zgrade': 'pz', 'privatno_oie': 'po',
           'industrija': 'ind'}
REDOSLIJED_POTPORA = ('operator', 'drugi', 'komunalno', 'grad', 'privatno_zgrade', 'privatno_oie', 'industrija')
NACINI = ('auto', 'fiks', 'isklj')
PRESET_POLJA = ('r', 'prof', 'd', 'res', 'plin', 'el', 'prek')   # skalarni ulazi brzog scenarija (None = ne mijenja)
# opći skalari koje definicija mora dati: ključ -> (naziv, jedinica)
OPCI_SKALARI = [
    ('q0', 'Bazna potreba za grijanjem', 'GWh'),
    ('usteda100', 'Potencijal uštede pri obnovi 100 % fonda', 'GWh'),
    ('d0', 'Bazna isporuka centraliziranog sustava', 'GWh'),
    ('gubici', 'Gubici toplinske mreže (udio)', '–'),
    ('disk', 'Diskontna stopa', '–'),
    ('capex_obnove', 'CAPEX obnove pri referentnom udjelu fonda', 'mil. EUR'),
    ('udio_obnove_ref', 'Referentni udio obnovljenog fonda (uz taj CAPEX)', '%'),
    ('udio_javnih', 'Udio javnih zgrada u CAPEX-u obnove', '–'),
    ('trosak_plina', 'Trošak plina po MWh topline', '€/MWh'),
    ('snaga_rezerve', 'Rezervni (vršni) kotlovi', 'MW'),
    ('trosak_rezerve_kw', 'Trošak zadržane rezervne snage', '€/kW·god'),
    ('mreza_capex', 'Širenje mreže do referentne isporuke — CAPEX', 'mil. EUR'),
    ('d_ref0', 'Referentna isporuka — prva kontrolna godina', 'GWh'),
    ('d_ref1', 'Referentna isporuka — ciljna godina', 'GWh'),
    ('jed_mreze_iznad', 'Jedinični trošak mreže iznad referentne isporuke', 'mil. EUR/GWh'),
    ('vrh_po_gwh', 'Vršno opterećenje po GWh proizvodnje', 'MW/GWh'),
]


class GreskaDefinicije(SystemExit):
    pass


def kk(oznaka):
    """Oznaka mjere kao dio ključa (bez točaka, razmaka i sl.): 'M2.1' -> 'M21'."""
    return re.sub(r'[^A-Za-z0-9]', '', str(oznaka))


def putanja_definicije(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if '--definicija' in argv:
        return os.path.abspath(argv[argv.index('--definicija') + 1])
    if os.environ.get('PGH_DEFINICIJA'):
        return os.path.abspath(os.environ['PGH_DEFINICIJA'])
    if os.environ.get('PGH_PODACI'):
        return os.path.join(os.path.abspath(os.environ['PGH_PODACI']), 'definicija_grada.py')
    raise GreskaDefinicije('Nije zadana definicija grada: --definicija <datoteka>, varijabla PGH_DEFINICIJA ili PGH_PODACI '
                           '(vidi UPUTA.md, dio C).')


def bez_opcija(argv=None, s_vrijednoscu=('--definicija', '--log', '--params', '--podaci')):
    """Pozicijski argumenti (bez opcija i njihovih vrijednosti)."""
    argv = sys.argv[1:] if argv is None else argv
    out, i = [], 0
    while i < len(argv):
        if argv[i] in s_vrijednoscu:
            i += 2
        elif argv[i].startswith('--'):
            i += 1
        else:
            out.append(argv[i]); i += 1
    return out


def _trojka(v, izvor='', kval='M'):
    """Vrijednost skalara: broj/formula ili (vrijednost, izvor, kvaliteta)."""
    if isinstance(v, (tuple, list)):
        v = list(v) + [None] * 3
        return v[0], (v[1] if v[1] is not None else izvor), (v[2] if v[2] is not None else kval)
    return v, izvor, kval


class Definicija:
    """Normalizirana definicija grada (polja opisana u docs/DEFINICIJA_GRADA.md)."""

    def __init__(self, mod, path):
        g = lambda n, d=None: getattr(mod, n, d)
        self.putanja = path
        self.GRAD = dict(g('GRAD') or {})
        self.MASTER = dict(g('MASTER') or {})
        self.ULAZI = dict(g('ULAZI') or {})
        self.PREKIDAC = g('PREKIDAC')
        self.RESURS = g('RESURS')
        self.PROFIL = g('PROFIL_OBNOVE') or {'naziv': 'Profil stope obnove', 'koraci': [(None, 1.0)]}
        self.PRAGOVI = g('PRAGOVI_UCINKOVITOG_CTS') or [(2040, 50), (2050, 75), (None, 100)]
        self.SKALARI = {k: _trojka(v) for k, v in (g('SKALARI') or {}).items()}
        self.DODATNI = [(d[0], d[1], d[2], d[3] if len(d) > 3 else '', d[4] if len(d) > 4 else '', d[5] if len(d) > 5 else 'M')
                        for d in (g('DODATNI_SKALARI') or [])]
        self.NOSITELJI = [dict(n) for n in (g('NOSITELJI') or [])]
        self.MJERE = [dict(m) for m in (g('MJERE') or [])]
        self.KONTROLNE = dict(g('KONTROLNE_GODINE') or {})
        self.KONTROLA = [dict(k) for k in (g('KONTROLA') or [])]
        self.KONTROLA_OPIS = g('KONTROLA_OPIS') or 'Kontrola naspram Mastera — vrijedi za zadane ulaze (ciljni scenarij Plana)'
        self.PRESETI = [dict(p) for p in (g('PRESETI') or [])]
        self.SUCELJE = dict(g('SUCELJE') or {})
        self.RIZIK = g('RIZIK')
        self._normaliziraj()

    # ------------------------------------------------------------------
    def _normaliziraj(self):
        err = []
        if not self.GRAD.get('naziv'):
            err.append('GRAD["naziv"] nije zadan.')
        self.GRAD.setdefault('oznaka', kk(self.GRAD.get('naziv', 'grad')).lower() or 'grad')
        seen = set()
        for m in self.MJERE:
            oz = m.get('oznaka')
            if not oz or oz in seen:
                err.append(f'Mjera bez oznake ili dvostruka oznaka: {oz!r}.')
                continue
            seen.add(oz)
            ul = m.get('uloga')
            if ul not in ULOGA_SKUP:
                err.append(f'{oz}: nepoznata uloga {ul!r} (dopušteno: {", ".join(ULOGA_SKUP)}).')
                continue
            m['k'] = kk(oz)
            m['skup'] = ULOGA_SKUP[ul]
            m.setdefault('naziv', oz)
            m.setdefault('kratko', m['naziv'])
            m.setdefault('nacin', 'auto'); m.setdefault('udio', 100)
            if m['nacin'] not in NACINI:
                err.append(f'{oz}: način {m["nacin"]!r} nije auto / fiks / isklj.')
            if ul not in ('cts', 'dec') and m['nacin'] == 'fiks':
                err.append(f'{oz}: način „fiks” postoji samo za izvore u skupovima cts i dec.')
            if ul in ('cts', 'spremnik', 'el_kotao', 'pv_elektrana'):
                m.setdefault('nositelj', 'operator')
                if m['nositelj'] not in ('operator', 'drugi', 'komunalno'):
                    err.append(f'{oz}: nositelj mora biti operator, drugi ili komunalno.')
            for obv in {'cts': ('lcoh', 'maks', 'od_godine', 'sati'), 'dec': ('lcoh', 'maks', 'capex_kw', 'sati'),
                        'spremnik': ('maks', 'od_godine', 'capex_var', 'vijek', 'snaga_pri_punom'),
                        'el_kotao': ('maks', 'od_godine', 'capex_fiksni', 'vijek', 'sati', 'spf'),
                        'hladjenje': ('maks', 'capex_kw', 'spf', 'snaga_pri_punom'), 'pv_zgrade': ('maks', 'od_godine', 'capex_kw'),
                        'pv_elektrana': ('maks', 'od_godine', 'capex_fiksni'), 'el_grijanje': ('maks',),
                        'industrija': ('maks', 'od_godine', 'capex_var', 'sati', 'omjer_el')}[ul]:
                if m.get(obv) in (None, ''):
                    err.append(f'{oz} ({ul}): nedostaje polje „{obv}”.')
            if ul == 'cts' and m.get('vijek') in (None, '') and m.get('crf') in (None, ''):
                err.append(f'{oz} (cts): zadati „vijek” (iz njega se računa CRF) ili izravno „crf”.')
            if m.get('dizalica_topline') and m.get('spf') in (None, ''):
                err.append(f'{oz}: dizalica_topline traži polje „spf”.')
            if m.get('dizalica_topline') and ul not in ('cts', 'dec'):
                err.append(f'{oz}: dizalica_topline vrijedi samo za izvore u skupovima cts i dec.')
            if not (0 <= float(m['udio']) <= 100):
                err.append(f'{oz}: udio mora biti 0–100.')
        for ul in JEDINSTVENE:
            if sum(1 for m in self.MJERE if m.get('uloga') == ul) > 1:
                err.append(f'Uloga „{ul}” smije imati najviše jednu mjeru.')
        self.CODES = [m['oznaka'] for m in self.MJERE if 'k' in m]
        self.CTS = [m['oznaka'] for m in self.MJERE if m.get('uloga') == 'cts']
        self.DEC = [m['oznaka'] for m in self.MJERE if m.get('uloga') == 'dec']
        self.M = {m['oznaka']: m for m in self.MJERE if 'k' in m}
        self.ULOGA = {ul: next((m for m in self.MJERE if m.get('uloga') == ul), None) for ul in JEDINSTVENE}
        if not self.CTS:
            err.append('Definicija mora imati barem jedan izvor u skupu cts.')
        if len({self.M[c]['k'] for c in self.CODES}) != len(self.CODES):
            err.append('Dvije oznake mjera daju isti ključ nakon uklanjanja točaka i razmaka.')
        for k, _, _ in OPCI_SKALARI:
            if k not in self.SKALARI or self.SKALARI[k][0] in (None, ''):
                err.append(f'SKALARI: nedostaje „{k}”.')
        if (self.ULOGA['pv_zgrade'] or self.ULOGA['pv_elektrana']) and 'pv_prinos' not in self.SKALARI:
            err.append('SKALARI: uz fotonaponske mjere treba „pv_prinos”.')
        if self.RESURS:
            for k in ('cts', 'dec', 'donja', 'srednja', 'gornja'):
                if k not in self.RESURS:
                    err.append(f'RESURS: nedostaje „{k}”.')
            if self.RESURS.get('cts') not in self.CTS or self.RESURS.get('dec') not in self.DEC:
                err.append('RESURS: „cts” i „dec” moraju biti oznake postojećih izvora.')
        if any(m.get('uvjet_prekidac') for m in self.MJERE) and not self.PREKIDAC:
            err.append('Mjera ima uvjet_prekidac, a PREKIDAC nije definiran.')
        if self.ULOGA['el_kotao'] and (self.ULOGA['el_kotao'].get('prihod') is None or self.ULOGA['el_kotao'].get('prihod_od') is None):
            err.append('el_kotao: zadati „prihod” i „prihod_od” (0 i godina pogona ako prihoda nema).')
        klase = [n.get('kljuc') for n in self.NOSITELJI]
        for n in klase:
            if n not in NOSITELJI:
                err.append(f'NOSITELJI: nepoznata klasa {n!r}.')
        for obv in ('grad', 'operator', 'privatno_zgrade', 'privatno_oie'):
            if obv not in klase:
                err.append(f'NOSITELJI: nedostaje klasa „{obv}”.')
        if self.ULOGA['industrija'] and 'industrija' not in klase:
            err.append('NOSITELJI: uz ulogu industrija treba klasa „industrija”.')
        for m in self.MJERE:
            if m.get('nositelj') and m['nositelj'] not in klase:
                err.append(f'{m.get("oznaka")}: nositelj „{m["nositelj"]}” nije u NOSITELJI.')
        self.NOSITELJI.sort(key=lambda n: NOSITELJI.index(n['kljuc']) if n.get('kljuc') in NOSITELJI else 99)
        for n in self.NOSITELJI:
            n.setdefault('naziv', n.get('kljuc')); n.setdefault('potpora', 0.0); n.setdefault('napomena', '')
        self.KLASE = [n['kljuc'] for n in self.NOSITELJI if n.get('kljuc') in NOSITELJI]
        self.POTPORE = [k for k in REDOSLIJED_POTPORA if k in self.KLASE and self.N(k)['potpora'] is not None]
        kg = self.KONTROLNE
        for k in ('bazna_godina', 'stupci', 'godine', 'hladjenje', 'isporuka'):
            if k not in kg:
                err.append(f'KONTROLNE_GODINE: nedostaje „{k}”.')
        if self.ULOGA['el_grijanje'] and 'el_grijanje' not in kg:
            err.append('KONTROLNE_GODINE: uz ulogu el_grijanje treba niz „el_grijanje”.')
        for k in ('naziv', 'r', 'isporuka', 'plin_do'):
            if k not in self.ULAZI:
                err.append(f'ULAZI: nedostaje „{k}”.')
        # brzi scenariji: jedan je „zadani” (= zadani ulazi i zadani načini mjera); ostali navode samo ono što mijenjaju
        zad = [p for p in self.PRESETI if p.get('zadani')]
        if len(zad) > 1:
            err.append('PRESETI: najviše jedan scenarij smije imati zadani=True.')
        if not zad:
            self.PRESETI.insert(0, {'kljuc': 'zadani', 'naziv': str(self.ulaz('naziv')[0] or 'Ciljni scenarij'), 'zadani': True})
        vidjeni = set()
        for p in self.PRESETI:
            kljuc = str(p.get('kljuc') or '')
            if not re.fullmatch(r'[A-Za-z0-9_]+', kljuc) or kljuc in vidjeni:
                err.append(f'PRESETI: ključ {kljuc!r} mora biti jedinstven i sastavljen od slova, znamenki i podvlake.')
                continue
            vidjeni.add(kljuc)
            p.setdefault('naziv', kljuc); p.setdefault('opis', '')
            for c in (p.get('mjere') or {}):
                if c not in self.CODES:
                    err.append(f'PRESETI „{kljuc}”: nepoznata mjera {c!r}.')
            for k in p:
                if k not in ('kljuc', 'naziv', 'opis', 'zadani', 'mjere', 'ostale') + PRESET_POLJA:
                    err.append(f'PRESETI „{kljuc}”: nepoznato polje {k!r}.')
            if p.get('zadani'):
                for k, ul_k, zadano in (('r', 'r', None), ('prof', 'dinamika', 'ravnomjerno'), ('d', 'isporuka', None), ('res', 'resurs', 'gornja'),
                                        ('plin', 'plin_do', None), ('el', 'el_obracun', 'konzervativno'), ('prek', 'prekidac', 'ne')):
                    p[k] = self.ulaz(ul_k, zadano)[0]
                p['mjere'] = {c: (self.M[c]['nacin'], self.M[c]['udio']) for c in self.CODES}
            else:
                mj, ost = dict(p.get('mjere') or {}), p.get('ostale')
                p['mjere'] = {c: tuple(mj.get(c) or ost or (self.M[c]['nacin'], self.M[c]['udio'])) for c in self.CODES if c in self.M}
                for c, (nacin, udio) in p['mjere'].items():
                    if nacin not in NACINI or (nacin == 'fiks' and self.M[c]['uloga'] not in ('cts', 'dec')):
                        err.append(f'PRESETI „{kljuc}”: {c} ima nedopušten način {nacin!r}.')
            p.pop('ostale', None)
        if err:
            raise GreskaDefinicije('Definicija grada nije ispravna (' + self.putanja + '):\n  - ' + '\n  - '.join(err))

    def N(self, kljuc):
        return next(n for n in self.NOSITELJI if n['kljuc'] == kljuc)

    def ulaz(self, kljuc, zadano=None):
        """(vrijednost, napomena) zadanog ulaza."""
        v = self.ULAZI.get(kljuc, zadano)
        if isinstance(v, (tuple, list)):
            return v[0], (v[1] if len(v) > 1 else '')
        return v, ''


def ucitaj(path=None):
    path = path or putanja_definicije()
    if not os.path.isfile(path):
        raise GreskaDefinicije(f'Definicija grada nije pronađena: {path}')
    spec = importlib.util.spec_from_file_location('definicija_grada', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    nepopunjeno = sorted({ime for ime in dir(mod) if not ime.startswith('_') and _ima_oznaku(getattr(mod, ime))})
    if nepopunjeno:
        raise GreskaDefinicije(f'Definicija grada nije popunjena ({path}): oznaka POPUNI ostala je u: {", ".join(nepopunjeno)}.')
    return Definicija(mod, path)


def _ima_oznaku(v, dubina=0):
    """Je li u vrijednosti (ugniježđeno) ostala oznaka nepopunjenog mjesta iz obrasca."""
    if isinstance(v, str):
        return 'POPUNI' in v
    if dubina > 8:
        return False
    if isinstance(v, dict):
        return any(_ima_oznaku(k, dubina + 1) or _ima_oznaku(x, dubina + 1) for k, x in v.items())
    if isinstance(v, (list, tuple, set)):
        return any(_ima_oznaku(x, dubina + 1) for x in v)
    return False
