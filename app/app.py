# -*- coding: utf-8 -*-
"""Scenarijski dashboard Plana grijanja i hlađenja — lokalna aplikacija.

Pokretanje:  python app.py --master <Master grada> --podaci <mapa podataka grada> [--port 8765] [--no-browser]
  Master       Master tablica grada s ugrađenim motorom DB_* (argument --master ili varijabla PGH_MASTER)
  podaci grada mapa s params_lokalno.json, mapdata_lokalno.json, karta/, karta_postavke.json (argument --podaci ili
               varijabla PGH_PODACI). U repozitoriju koda nema podataka nijednog grada.
Sučelje: http://127.0.0.1:8765/  (sluša samo na ovom računalu)

Izračun radi Excel nad lokalnom snimkom Mastera (listovi DB_*); karta čita slojeve iz mape podataka grada, a iz
GIS poslužitelja (pipGIS) samo na izričit zahtjev korisnika. Bez Mastera sučelje radi na JS preslici motora ako su u
mapi podataka izvezeni parametri (skripte/dump_engine.py).
"""
import os
import re
import sys
import json
import logging
import argparse
import mimetypes
import threading
import webbrowser
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse

from excel_motor import ExcelMotor, UserError
from pipgis import PipGIS, PipGISError

HERE = os.path.dirname(os.path.abspath(__file__))
STATIC = os.path.join(HERE, 'static')
DATA = None            # mapa podataka grada; postavlja main() prema --podaci / PGH_PODACI
DATA_FILES = ('params_lokalno.json', 'mapdata_lokalno.json', 'engine_dump.json')
VERSION = '2.0 (motor v4.0 — neutralna jezgra i definicija grada)'
APP_HEADER = 'X-PGH-Dashboard'

log = logging.getLogger('dashboard')
MOTOR = None
PIP = None
SHUTDOWN = None


def cache_dir(tag):
    """Predmemorija karte s GIS poslužitelja, po gradu, u korisničkoj mapi (izvan repozitorija i OneDrivea)."""
    tag = re.sub(r'[^A-Za-z0-9_-]+', '_', tag or 'grad') or 'grad'
    return os.path.join(os.path.expanduser('~'), '.pgh_dashboard', 'predmemorija', tag)


class Handler(BaseHTTPRequestHandler):
    server_version = 'PGH-dashboard/2.0'

    def log_message(self, fmt, *args):
        log.debug('%s %s', self.address_string(), fmt % args)

    # ---------------- pomoćno
    def _send(self, code, body, ctype):
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode('utf-8'), 'application/json; charset=utf-8')

    def _err(self, msg, code=400):
        self._json({'greska': msg}, code)

    def _host_ok(self):
        host = (self.headers.get('Host') or '').split(':')[0]
        return host in ('127.0.0.1', 'localhost')

    def _post_ok(self):
        origin = self.headers.get('Origin')
        if origin and urlparse(origin).hostname not in ('127.0.0.1', 'localhost'):
            return False
        return self.headers.get(APP_HEADER) == '1'

    def _body(self):
        n = int(self.headers.get('Content-Length') or 0)
        if n > 1_000_000:
            raise UserError('Zahtjev je prevelik.')
        try:
            return json.loads(self.rfile.read(n).decode('utf-8') or '{}')
        except (UnicodeDecodeError, ValueError):
            raise UserError('Zahtjev nije ispravan JSON u UTF-8.')

    # ---------------- GET
    def do_GET(self):
        if not self._host_ok():
            return self._err('Nedopušten Host.', 403)
        path = urlparse(self.path).path
        try:
            if path in ('/', '/index.html'):
                return self._static('index.html')
            if path.startswith('/static/'):
                return self._static(path[len('/static/'):])
            if path == '/api/stanje':
                return self._json({'verzija': VERSION, 'excel': MOTOR.info(), 'pipgis': PIP.status()})
            if path == '/api/parametri':
                return self._json(MOTOR.submit(MOTOR.get_params, timeout=90))
            if path == '/api/kontrola':
                return self._json(MOTOR.submit(MOTOR.control, timeout=90))
            if path == '/api/karta':
                return self._json(PIP.current_map())
            if path == '/api/scenariji':
                return self._json(MOTOR.submit(MOTOR.scenarios, timeout=90))
            return self._err('Nepoznata adresa.', 404)
        except UserError as e:
            return self._err(str(e), 409)
        except Exception as e:
            log.exception('GET %s', path)
            return self._err(f'{type(e).__name__}: {e}', 500)

    def _static(self, rel):
        # podaci grada (parametri, karta) čitaju se iz mape podataka grada, sve ostalo iz koda
        base = DATA if (rel in DATA_FILES or rel.startswith('karta/')) else STATIC
        if not base:
            return self._err('Mapa podataka grada nije zadana (--podaci ili PGH_PODACI).', 404)
        full = os.path.normpath(os.path.join(base, rel))
        if not full.startswith(base + os.sep) or not os.path.isfile(full):
            return self._err('Nema datoteke.', 404)
        ctype = mimetypes.guess_type(full)[0] or 'application/octet-stream'
        if ctype.startswith('text/') or ctype in ('application/javascript', 'application/json'):
            ctype += '; charset=utf-8'
        with open(full, 'rb') as fh:
            self._send(200, fh.read(), ctype)

    # ---------------- POST
    def do_POST(self):
        if not self._host_ok() or not self._post_ok():
            return self._err('Zahtjev nije došao iz sučelja dashboarda.', 403)
        path = urlparse(self.path).path
        try:
            if path == '/api/izracun':
                inp = self._body()
                return self._json(MOTOR.submit(lambda: MOTOR.compute(inp), timeout=60))
            if path == '/api/pipgis/spoji':
                st = PIP.connect_and_fetch()
                return self._json({'pipgis': st, 'karta': PIP.current_map()})
            if path == '/api/scenarij':
                body = self._body()
                return self._json(MOTOR.submit(lambda: MOTOR.write_scenario(body.get('naziv'), body.get('ulazi') or {}), timeout=120))
            if path == '/api/zatvori':
                self._json({'poruka': 'Dashboard se zatvara.'})
                threading.Thread(target=SHUTDOWN, daemon=True).start()
                return
            return self._err('Nepoznata adresa.', 404)
        except (UserError, PipGISError) as e:
            return self._err(str(e), 409)
        except Exception as e:
            log.exception('POST %s', path)
            return self._err(f'{type(e).__name__}: {e}', 500)


def setup_logging():
    os.makedirs(os.path.join(HERE, 'zapisnik'), exist_ok=True)
    fmt = logging.Formatter('%(asctime)s %(levelname)s %(name)s: %(message)s')
    fh = logging.FileHandler(os.path.join(HERE, 'zapisnik', 'dashboard.log'), encoding='utf-8')
    fh.setFormatter(fmt)
    try:   # konzola bez UTF-8 (npr. cp1252) ne smije rušiti zapisnik zbog dijakritika
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass
    ch = logging.StreamHandler(sys.stdout)
    ch.setFormatter(fmt)
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.handlers = [fh, ch]


def main():
    global MOTOR, PIP, SHUTDOWN, DATA
    ap = argparse.ArgumentParser(description='Scenarijski dashboard Plana grijanja i hlađenja')
    ap.add_argument('--master', default=os.environ.get('PGH_MASTER'), help='Master tablica grada s motorom DB_* (ili varijabla PGH_MASTER)')
    ap.add_argument('--podaci', default=os.environ.get('PGH_PODACI'),
                    help='mapa podataka grada: params_lokalno.json, mapdata_lokalno.json, karta/, karta_postavke.json (ili PGH_PODACI)')
    ap.add_argument('--port', type=int, default=8765)
    ap.add_argument('--no-browser', action='store_true')
    args = ap.parse_args()
    setup_logging()
    DATA = os.path.abspath(args.podaci) if args.podaci else None
    if not args.master and not DATA:
        log.error('Nije zadan ni Master (--master / PGH_MASTER) ni mapa podataka grada (--podaci / PGH_PODACI). Vidi UPUTA.md, dio B.')
    log.info('Pokrećem dashboard %s; Master: %s; podaci grada: %s', VERSION, args.master, DATA)
    MOTOR = ExcelMotor(args.master)
    MOTOR.start()
    tag = os.path.basename(DATA) if DATA else re.sub(r'^MasterSheet_', '', os.path.splitext(os.path.basename(args.master or 'grad'))[0])
    PIP = PipGIS(cache_dir(tag), DATA)
    srv = ThreadingHTTPServer(('127.0.0.1', args.port), Handler)
    srv.daemon_threads = True

    def shutdown(*_):
        log.info('Zatvaram dashboard i vlastitu instancu Excela')
        threading.Thread(target=srv.shutdown, daemon=True).start()
        MOTOR.stop()
        return True
    SHUTDOWN = shutdown

    try:
        import win32api
        win32api.SetConsoleCtrlHandler(lambda ev: shutdown() if ev in (0, 1, 2, 5, 6) else False, True)
    except Exception:
        pass
    url = f'http://127.0.0.1:{args.port}/'
    log.info('Sučelje: %s  (zatvaranje: Ctrl+C ili zatvorite ovaj prozor)', url)
    if not args.no_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        pass
    finally:
        MOTOR.stop()
        srv.server_close()
        log.info('Dashboard zatvoren')


if __name__ == '__main__':
    main()
