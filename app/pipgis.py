# -*- coding: utf-8 -*-
"""Karta dashboarda: lokalni slojevi grada i (po želji) osvježavanje s GIS poslužitelja (pipGIS).

- Lokalna karta je datoteka mapdata_lokalno.json u mapi podataka grada. Ako je nema, sučelje radi s praznom kartom.
- Veza s GIS poslužiteljem postoji samo ako je u mapi podataka grada datoteka karta_postavke.json s odjeljkom „gis”
  (obrazac: predlozak/karta_postavke.json). U kodu nema adrese poslužitelja ni naziva vjerodajnice.
- Prijava ide korisnikovom vjerodajnicom iz Windows Credential Managera (unos čije ime zadaje karta_postavke.json;
  sprema ga skripte/Pohrani_GIS_prijavu.cmd). Lozinka i ključ karte postoje samo u memoriji; ništa od toga ne ide u
  datoteke ni u zapisnik.
- Prijava se pokreće samo na izričit zahtjev iz sučelja (gumb „Spoji GIS”) — nikad automatski.
- Slojevi se dohvaćaju preko WFS-a (EPSG:3765) i pretvaraju u isti format karte koji koristi sučelje. Rezultat se
  sprema u lokalnu predmemoriju u korisničkoj mapi, pa karta radi i bez interneta.
"""
import os
import re
import json
import math
import logging
import datetime
import threading
import http.cookiejar
import urllib.parse
import urllib.request

try:
    import win32cred
except ImportError:      # modul se može uvesti i bez pywin32 (npr. za testove pretvorbe slojeva)
    win32cred = None

log = logging.getLogger('dashboard.gis')

UA = 'PGH-dashboard/2.0'
SLOJEVI_KARTE = ('net', 'pts', 'routes', 'zones', 'zones_s4', 'constr')
PRAZNA = {'W': 1000, 'H': 1000, 'scale_m_per_px': 10.0, 'net': '', 'net_km': 0, 'zones': [], 'zones_s4': [], 'constr': [], 'routes': [],
          'pts': [], 'rivers': [], 'roads': '', 'prazno': True}


class PipGISError(Exception):
    pass


# ------------------------------------------------------------------ geometrija
def _perp(p, a, b):
    (x, y), (x1, y1), (x2, y2) = p, a, b
    dx, dy = x2 - x1, y2 - y1
    if dx == 0 and dy == 0:
        return math.hypot(x - x1, y - y1)
    return abs(dy * x - dx * y + x2 * y1 - y2 * x1) / math.hypot(dx, dy)


def simplify(pts, tol):
    """Douglas–Peucker (iterativno)."""
    if len(pts) < 3 or tol <= 0:
        return pts
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        i, j = stack.pop()
        dmax, idx = 0.0, None
        for k in range(i + 1, j):
            d = _perp(pts[k], pts[i], pts[j])
            if d > dmax:
                dmax, idx = d, k
        if idx is not None and dmax > tol:
            keep[idx] = True
            stack += [(i, idx), (idx, j)]
    return [p for p, k in zip(pts, keep) if k]


class Platno:
    """Pretvorba HTRS96/TM (EPSG:3765) u piksele karte: obuhvat [x0, y0, x1, y1] na širinu W piksela."""

    def __init__(self, obuhvat, sirina=1000):
        self.x0, self.y0, self.x1, self.y1 = (float(v) for v in obuhvat)
        self.W = int(sirina)
        self.s = self.W / (self.x1 - self.x0)
        self.H = round((self.y1 - self.y0) * self.s)

    def tx(self, x):
        return round((x - self.x0) * self.s, 1)

    def ty(self, y):
        return round((self.y1 - y) * self.s, 1)

    def natrag(self, px, py):
        return self.x0 + px / self.s, self.y1 - py / self.s

    def _line_d(self, coords, tol, close=False):
        pts = simplify([(float(c[0]), float(c[1])) for c in coords], tol)
        if len(pts) < 2:
            return ''
        return 'M' + ' '.join(f'{self.tx(x)},{self.ty(y)}' for x, y in pts) + ('Z' if close else '')

    def geom_d(self, g, tol):
        if not g:
            return ''
        t, c = g.get('type'), g.get('coordinates')
        if t == 'LineString':
            return self._line_d(c, tol)
        if t == 'MultiLineString':
            return ''.join(self._line_d(l, tol) for l in c)
        if t == 'Polygon':
            return ''.join(self._line_d(r, tol, True) for r in c)
        if t == 'MultiPolygon':
            return ''.join(self._line_d(r, tol, True) for p in c for r in p)
        if t == 'GeometryCollection':
            return ''.join(self.geom_d(x, tol) for x in g.get('geometries', []))
        return ''


def _lines(g):
    t, c = g.get('type'), g.get('coordinates')
    if t == 'LineString':
        return [c]
    if t == 'MultiLineString':
        return c
    return []


def length_m(g):
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for l in _lines(g) for a, b in zip(l, l[1:]))


def area_ha(g):
    def ring(r):
        return 0.5 * sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(r, r[1:] + r[:1]))
    t, c = g.get('type'), g.get('coordinates')
    polys = [c] if t == 'Polygon' else c if t == 'MultiPolygon' else []
    return sum(abs(ring(p[0])) - sum(abs(ring(h)) for h in p[1:]) for p in polys) / 10000.0


def nearest_on_lines(pt, line_list):
    best, bp = None, None
    px, py = pt
    for l in line_list:
        for a, b in zip(l, l[1:]):
            ax, ay, bx, by = a[0], a[1], b[0], b[1]
            dx, dy = bx - ax, by - ay
            L2 = dx * dx + dy * dy
            u = 0 if L2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
            qx, qy = ax + u * dx, ay + u * dy
            d = math.hypot(px - qx, py - qy)
            if best is None or d < best:
                best, bp = d, (qx, qy)
    return best, bp


def _prop(f, *names):
    p = f.get('properties') or {}
    low = {k.lower(): v for k, v in p.items()}
    for n in names:
        if n.lower() in low and low[n.lower()] not in (None, ''):
            return low[n.lower()]
    return None


def mjere_iz_oznake(oznaka):
    """'M1 + M2' -> ['M1', 'M2'] (oznake mjera na lokaciji)."""
    return [s.strip() for s in str(oznaka or '').split('+') if s.strip()]


def slozi_kartu(lokalna, platno, slojevi, postavke=None):
    """Spaja lokalnu kartu grada sa slojevima dohvaćenima s GIS poslužitelja (čista funkcija, bez mreže).

    lokalna   karta iz mapdata_lokalno.json (ostaje izvor za sve što poslužitelj nije dao)
    slojevi   {'mreza': [objekti], 'lokacije': […], 'trase': […], 'zone': […], 'zone_uvjetne': […], 'ogranicenja': […],
               'zasticena_priroda': […]} — GeoJSON objekti; None ili izostavljeno = sloj nije dohvaćen
    postavke  odjeljak „slojevi” iz karta_postavke.json (atributi, preslikavanje starih oznaka)
    """
    P = postavke or {}
    m = json.loads(json.dumps(lokalna))
    m.pop('prazno', None)
    src = {k: 'lokalno' for k in SLOJEVI_KARTE}
    stare = lambda sloj, code: ((P.get(sloj) or {}).get('stare_oznake') or {}).get(code, code)
    net = slojevi.get('mreza')
    net_lines = []
    if net:
        isk = (P.get('mreza') or {}).get('iskljuci_iz_duljine') or {}
        m['net'] = ''.join(platno.geom_d(f.get('geometry'), 3.0) for f in net)
        net_lines = [l for f in net for l in _lines(f.get('geometry') or {})]
        duljina = sum(length_m(f['geometry']) for f in net if f.get('geometry')
                      and not (isk and str(_prop(f, isk.get('atribut', '')) or '') == str(isk.get('vrijednost'))))
        m['net_km'] = round(duljina / 1000.0, 1)
        src['net'] = 'GIS'
    l1 = slojevi.get('lokacije')
    if l1:
        po_id = {}
        for f in l1:
            g = f.get('geometry') or {}
            if g.get('type') == 'Point':
                po_id.setdefault(stare('lokacije', str(_prop(f, 'mjera') or '').strip()), []).append(f)
        pts, n_po_id = [dict(p) for p in m.get('pts') or []], {}
        for p in pts:                       # postojeće lokacije: nove koordinate i naziv, oznake i prikaz ostaju lokalni
            n = n_po_id.get(p.get('id'), 0)
            n_po_id[p.get('id')] = n + 1
            cand = po_id.get(p.get('id'), [])
            if len(cand) > n:
                x, y = cand[n]['geometry']['coordinates'][:2]
                p.update(x=platno.tx(x), y=platno.ty(y), naziv=_prop(cand[n], 'naziv') or p.get('naziv'))
                p['_xy'] = [x, y]
        vec = {pid: n_po_id.get(pid, 0) for pid in po_id}      # lokacije kojih lokalno nema — redom kako su u sloju
        rb = {}
        for f in l1:
            g = f.get('geometry') or {}
            if g.get('type') != 'Point':
                continue
            pid = stare('lokacije', str(_prop(f, 'mjera') or '').strip())
            rb[pid] = rb.get(pid, 0) + 1
            if rb[pid] <= vec[pid]:
                continue
            x, y = g['coordinates'][:2]
            pts.append({'id': pid, 'mjere': mjere_iz_oznake(pid), 'naziv': _prop(f, 'naziv') or pid, 'x': platno.tx(x), 'y': platno.ty(y),
                        '_xy': [x, y]})
        m['pts'] = pts
        src['pts'] = 'GIS'
    # prikaz lokacija (natpis, pomak, pomoćna lokacija, udio, spoj na mrežu): {(oznaka, redni broj) ili 'oznaka|redni broj': {...}}
    prikaz = (P.get('lokacije') or {}).get('prikaz') or {}
    if prikaz:
        br = {}
        for p in m.get('pts') or []:
            n = br.get(p.get('id'), 0)
            br[p.get('id')] = n + 1
            dod = prikaz.get((p.get('id'), n)) or prikaz.get(f"{p.get('id')}|{n}")
            if dod is None and n == 0:
                dod = prikaz.get(p.get('id'))
            p.update(dod or {})
    l2 = slojevi.get('trase')
    if l2:
        routes = {r['id']: r for r in m.get('routes') or []}
        for f in l2:
            code = stare('trase', str(_prop(f, 'mjera') or '').strip())
            if code and f.get('geometry'):
                routes[code] = {**routes.get(code, {}), 'id': code, 'km': round(length_m(f['geometry']) / 1000.0, 2),
                                'd': platno.geom_d(f['geometry'], 4.0)}
                routes[code].pop('indikativno', None)
        m['routes'] = list(routes.values())
        src['routes'] = 'GIS'
    # indikativni spoj lokacije na najbližu točku mreže (lokacija s poljem „spoj_na_mrezu”: oznaka mjere)
    if net_lines:
        for p in m.get('pts') or []:
            code = p.get('spoj_na_mrezu')
            if not code:
                continue
            px, py = p.get('_xy') or platno.natrag(p['x'], p['y'])
            d, q = nearest_on_lines((px, py), net_lines)
            if q:
                m['routes'] = [r for r in m.get('routes') or [] if r['id'] != code] + [
                    {'id': code, 'km': round(d / 1000.0, 2), 'd': f'M{platno.tx(px)},{platno.ty(py)} {platno.tx(q[0])},{platno.ty(q[1])}',
                     'indikativno': True}]
    for key, lk, tol in (('zones', 'zone', 10.0), ('zones_s4', 'zone_uvjetne', 10.0)):
        feats = slojevi.get(lk)
        if feats:
            zs = []
            for f in feats:
                g = f.get('geometry')
                if not g:
                    continue
                ha = _prop(f, 'povrsina_ha')
                z = {'id': str(_prop(f, 'zona') or _prop(f, 'naziv') or 'zona'), 'tip': _prop(f, 'tip') or '',
                     'ha': round(float(ha) if ha else area_ha(g), 1), 'd': platno.geom_d(g, tol)}
                # neobavezno: indikativna toplina zone (GWh) i mjera o kojoj priključenje ovisi — logika širenja mreže na karti
                toplina, uvjet = _prop(f, 'toplina_gwh', 'g'), _prop(f, 'uvjet_mjera', 'uvjet')
                try:
                    if toplina is not None and float(toplina) == float(toplina):
                        z['g'] = round(float(toplina), 3)
                except (TypeError, ValueError):
                    pass
                if uvjet and str(uvjet).lower() not in ('nan', 'none'):
                    z['uvjet'] = str(uvjet)
                zs.append(z)
            if zs:
                m[key] = zs
                src[key] = 'GIS'
    constr = list(m.get('constr') or [])
    l5 = slojevi.get('ogranicenja')
    if l5:
        constr = [{'id': str(_prop(f, 'tip') or 'ograničenje'), 'd': platno.geom_d(f.get('geometry'), 15.0)} for f in l5 if f.get('geometry')]
        src['constr'] = 'GIS'
    nat = slojevi.get('zasticena_priroda')
    if nat:
        naziv = (P.get('zasticena_priroda') or {}).get('naziv') or 'Zaštićena priroda / Natura 2000'
        constr = [c for c in constr if c['id'] != naziv] + [{'id': naziv, 'vrsta': 'priroda', 'd': ''.join(platno.geom_d(f.get('geometry'), 15.0) for f in nat)}]
        src['constr'] = 'GIS'
    m['constr'] = constr
    for p in m.get('pts') or []:
        p.pop('_xy', None)
    m['W'], m['H'], m['scale_m_per_px'] = platno.W, platno.H, round(1 / platno.s, 4)
    m['izvor'] = {'osvjezeno': datetime.datetime.now().strftime('%d. %m. %Y. %H:%M'), 'slojevi': src}
    return m


# ------------------------------------------------------------------ klijent
class PipGIS:
    def __init__(self, cache_dir, data_dir):
        self.cache_dir = cache_dir
        os.makedirs(cache_dir, exist_ok=True)
        self.cache_file = os.path.join(cache_dir, 'karta_gis.json')
        self.data_dir = data_dir
        self.local_map_path = os.path.join(data_dir, 'mapdata_lokalno.json') if data_dir else None
        self.cfg = self._read_cfg()
        self.opener = None
        self.map_key = None
        self.layers = {}
        self.state = 'nije spojen' if self.cfg else 'nije postavljen'
        self.message = ''
        self.connected_at = None
        self.lock = threading.Lock()

    def _read_cfg(self):
        """Odjeljak „gis” iz karta_postavke.json u mapi podataka grada; None ako veza s poslužiteljem nije postavljena."""
        if not self.data_dir:
            return None
        try:
            with open(os.path.join(self.data_dir, 'karta_postavke.json'), encoding='utf-8') as fh:
                g = (json.load(fh) or {}).get('gis') or {}
        except (OSError, ValueError):
            return None
        if 'POPUNI' in json.dumps(g, ensure_ascii=False):      # obrazac nije popunjen
            return None
        dom = str(g.get('domacin') or '').rstrip('/')
        if not re.match(r'^https://[A-Za-z0-9.-]+(:\d+)?$', dom) or not g.get('vjerodajnica'):
            return None
        g['domacin'] = dom
        return g

    # ---------------- stanje
    def status(self):
        return {'stanje': self.state, 'poruka': self.message, 'postavljen': bool(self.cfg),
                'domacin': urllib.parse.urlparse(self.cfg['domacin']).hostname if self.cfg else None,
                'spojeno': self.connected_at.strftime('%H:%M') if self.connected_at else None,
                'predmemorija': self._cached_meta(), 'vjerodajnica': self.has_credential()}

    def has_credential(self):
        if not self.cfg or win32cred is None:
            return False
        try:
            c = win32cred.CredRead(self.cfg['vjerodajnica'], win32cred.CRED_TYPE_GENERIC, 0)
            return bool(c.get('UserName'))
        except Exception:
            return False

    def _cached_meta(self):
        try:
            with open(self.cache_file, encoding='utf-8') as fh:
                m = json.load(fh)
            return {'osvjezeno': m.get('izvor', {}).get('osvjezeno'), 'slojevi': m.get('izvor', {}).get('slojevi', {})}
        except (OSError, ValueError):
            return None

    # ---------------- prijava i WFS
    def _credential(self):
        target = self.cfg['vjerodajnica']
        try:
            c = win32cred.CredRead(target, win32cred.CRED_TYPE_GENERIC, 0)
        except Exception:
            raise PipGISError(f'U Windows Credential Manageru nema unosa {target}. Pokrenite skripte/Pohrani_GIS_prijavu.cmd.')
        blob = c.get('CredentialBlob') or b''
        pwd = blob.decode('utf-16-le') if isinstance(blob, (bytes, bytearray)) else str(blob)
        return c.get('UserName'), pwd

    def _login(self):
        base = self.cfg['domacin']
        cj = http.cookiejar.CookieJar()
        op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
        op.addheaders = [('User-Agent', UA)]
        html = op.open(base + '/login?next=%2Fgis', timeout=20).read().decode('utf-8', 'replace')
        m = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', html) or re.search(r'value="([^"]+)"[^>]*name="csrf_token"', html)
        if not m:
            raise PipGISError('Stranica za prijavu nema CSRF polja — GIS poslužitelj je možda promijenio način prijave.')
        user, pwd = self._credential()
        body = urllib.parse.urlencode({'device_width': '1600', 'device': 'desktop', 'next': '/gis', 'csrf_token': m.group(1),
                                       'username': user, 'password': pwd}).encode('utf-8')
        pwd = None
        req = urllib.request.Request(base + '/login/native', data=body, headers={
            'Content-Type': 'application/x-www-form-urlencoded', 'Referer': base + '/login?next=%2Fgis', 'Origin': base})
        resp = op.open(req, timeout=30)
        body = None
        page = resp.read().decode('utf-8', 'replace')
        path = urllib.parse.urlparse(resp.geturl()).path
        if 'name="password"' in page and 'csrf_token' in page:
            raise PipGISError('Prijava nije uspjela — provjerite korisničko ime i lozinku (ponovno pokrenite Pohrani_GIS_prijavu.cmd).')
        if path != '/gis':
            page = op.open(base + '/gis', timeout=30).read().decode('utf-8', 'replace')
        k = re.search(r'MAP_KEY\s*=\s*["\']([^"\']+)["\']', page)
        self.map_key = k.group(1) if k else None
        self.opener = op
        log.info('GIS: prijava uspjela; ključ karte %s', 'pronađen' if self.map_key else 'nije pronađen')

    def _get_json(self, url, timeout=60):
        with self.opener.open(url, timeout=timeout) as r:
            return json.loads(r.read().decode('utf-8'))

    def wfs(self, type_name, bbox=None, props=None):
        base = self.cfg['domacin']
        params = {'service': 'wfs', 'version': '2.0.0', 'request': 'GetFeature', 'outputFormat': 'application/json',
                  'typeName': type_name, 'srsName': 'EPSG:3765'}
        if bbox:
            params['bbox'] = ','.join(f'{v:.0f}' for v in bbox) + ',EPSG:3765'
        if props:
            params['propertyNames'] = props
        headers = {'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8', 'X-Requested-With': 'XMLHttpRequest',
                   'Referer': base + '/gis'}
        if self.map_key:
            headers['Authorization'] = 'Basic ' + self.map_key
        req = urllib.request.Request(base + '/map-service/wfs', data=urllib.parse.urlencode(params).encode('utf-8'), headers=headers)
        with self.opener.open(req, timeout=120) as r:
            raw = r.read()
        try:
            return json.loads(raw.decode('utf-8'))
        except ValueError:
            snippet = raw[:200].decode('utf-8', 'replace').replace('\n', ' ')
            raise PipGISError(f'WFS nije vratio GeoJSON za {type_name}: {snippet}')

    def _discover(self, cfg_tree):
        """Pronalazi WFS nazive slojeva: po ključu sloja (kljuc / kljucevi) ili po uzorku naziva (uzorak, regularni izraz)."""
        S = self.cfg.get('slojevi') or {}
        prefiks = self.cfg.get('prefiks_projekata') or ''
        found = {k: [] for k in S}

        def walk(n):
            m = n.get('model') or {}
            key, label, wfs = m.get('key'), m.get('label') or '', m.get('wfs_layername')
            if key and wfs:
                for naziv, s in S.items():
                    kljucevi = ([s['kljuc']] if s.get('kljuc') else []) + list(s.get('kljucevi') or [])
                    if key in kljucevi:
                        found[naziv].append(wfs)
                    elif s.get('uzorak') and not found[naziv] and wfs.startswith(prefiks) and re.search(s['uzorak'], label, re.I):
                        found[naziv].append(wfs)
            for ch in n.get('children') or []:
                walk(ch)
        walk(cfg_tree.get('layer_tree') or {})
        return found

    # ---------------- karta
    def _local_map(self):
        try:
            with open(self.local_map_path, encoding='utf-8') as fh:
                return json.load(fh)
        except (OSError, ValueError, TypeError):
            # karta grada još nije pripremljena (UPUTA.md, dio D) — prazna podloga istog oblika, da sučelje radi
            return dict(PRAZNA)

    def _platno(self, lokalna):
        ob = self.cfg.get('obuhvat') or lokalna.get('obuhvat')
        if not ob or len(ob) != 4:
            raise PipGISError('Obuhvat karte nije zadan (karta_postavke.json → gis.obuhvat = [x0, y0, x1, y1] u HTRS96/TM).')
        return Platno(ob, self.cfg.get('sirina_px') or lokalna.get('W') or 1000)

    def connect_and_fetch(self):
        if not self.cfg:
            raise PipGISError('Veza s GIS poslužiteljem nije postavljena (karta_postavke.json u mapi podataka grada; UPUTA.md, dio D).')
        if win32cred is None:
            raise PipGISError('Nedostaje paket pywin32 (Windows Credential Manager).')
        if not self.lock.acquire(blocking=False):
            raise PipGISError('Spajanje je već u tijeku.')
        try:
            self.state, self.message = 'spajam', ''
            lokalna = self._local_map()
            platno = self._platno(lokalna)
            self._login()
            self.layers = self._discover(self._get_json(self.cfg['domacin'] + '/gis-config?extend.response=true'))
            bbox = (platno.x0, platno.y0, platno.x1, platno.y1)
            slojevi = {}
            for naziv, wfs_names in self.layers.items():
                feats = []
                for tn in wfs_names:
                    try:
                        fc = self.wfs(tn, bbox=bbox if (self.cfg['slojevi'][naziv] or {}).get('samo_obuhvat') else None)
                        feats += fc.get('features') or []
                        log.info('GIS: %s (%s) — %d objekata', naziv, tn, len(fc.get('features') or []))
                    except Exception as e:
                        log.warning('GIS: sloj %s nije dohvaćen: %s', naziv, e)
                slojevi[naziv] = feats or None
            m = slozi_kartu(lokalna, platno, slojevi, self.cfg.get('slojevi'))
            with open(self.cache_file, 'w', encoding='utf-8') as fh:
                json.dump(m, fh, ensure_ascii=False, separators=(',', ':'))
            self.state, self.connected_at = 'spojen', datetime.datetime.now()
            self.message = f"slojeva s poslužitelja: {sum(1 for v in m['izvor']['slojevi'].values() if v == 'GIS')}"
            return self.status()
        except PipGISError as e:
            self.state, self.message = 'greška', str(e)
            log.warning('GIS: %s', e)
            raise
        except Exception as e:
            self.state, self.message = 'greška', f'{type(e).__name__}: {e}'
            log.exception('GIS')
            raise PipGISError(self.message)
        finally:
            self.lock.release()

    def current_map(self):
        try:
            with open(self.cache_file, encoding='utf-8') as fh:
                return json.load(fh)
        except (OSError, ValueError):
            m = self._local_map()
            m['izvor'] = {'osvjezeno': None, 'slojevi': {k: 'lokalno' for k in SLOJEVI_KARTE}}
            return m
