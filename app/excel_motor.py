# -*- coding: utf-8 -*-
"""Excel kao računski motor dashboarda.

Jedna skrivena instanca Excela (DispatchEx — ne dira korisnikove otvorene datoteke) drži LOKALNU SNIMKU Mastera
otvorenu samo za čitanje. Snimka je kopija kanonskog Mastera u korisničkoj mapi ~/.pgh_dashboard/snimka (izvan
OneDrivea/SharePointa; mijenja se varijablom PGH_SNIMKA): Excel je otvara kao običnu datoteku, bez AutoSavea,
suautorstva i dijaloga usklađivanja s verzijom u oblaku, a kanonski Master ostaje slobodan (može biti otvoren u
Excelu dok dashboard radi). Kad se kanonski Master promijeni na disku, snimka se obnavlja sama.

Sav rad s COM-om ide kroz jednu dretvu, pa su izračuni serijalizirani. Ulazi se upisuju u DB_Ulazi snimke (samo u
memoriji), Excel preračuna, a rezultati se čitaju iz DB_Motor preko imenovanih raspona. Ništa se ne sprema, osim
retka u DB_Scenariji kanonskog Mastera na izričit zahtjev („Upiši u Master”) — to radi zasebna, kratkotrajna
instanca. Vlastita instanca koja ne odgovori na Quit (npr. čeka u skrivenom dijalogu) prekida se preko ručke
procesa otvorene pri pokretanju; tuđi Excel se nikad ne dira.

Popis mjera, raspored listova i tekstovi nisu upisani u kod: čitaju se iz Mastera (DB_meta), kamo ih je upisao
skripte/build_engine.py iz definicije grada.
"""
import os
import time
import queue
import shutil
import logging
import datetime
import tempfile
import threading

import pythoncom
import pywintypes
import win32api
import win32con
import win32process
import win32com.client as w32

import db_listovi as db

log = logging.getLogger('dashboard.excel')

RPC_BUSY = (-2147418111, -2147417846)  # RPC_E_CALL_REJECTED, RPC_E_SERVERCALL_RETRYLATER (Excel zauzet)
# Snimka mora biti u stvarnoj mapi koju vidi i Excel: Python iz Windows paketa (Store / install manager) virtualizira
# nove mape u %LOCALAPPDATA%, pa ih drugi programi ne vide. Zato korisnička mapa izvan OneDrivea; PGH_SNIMKA je mijenja.
SNAP_ROOT = os.environ.get('PGH_SNIMKA') or os.path.join(os.path.expanduser('~'), '.pgh_dashboard', 'snimka')


class UserError(Exception):
    """Greška koju treba prikazati korisniku (npr. Master je otvoren u Excelu)."""


class _Job:
    def __init__(self, fn):
        self.fn, self.ev, self.res, self.err = fn, threading.Event(), None, None


def _retry(fn, tries=40, delay=0.25):
    """Ponavlja COM poziv dok je Excel zauzet (npr. odmah nakon otvaranja knjige)."""
    for n in range(tries):
        try:
            return fn()
        except pywintypes.com_error as e:
            if e.hresult not in RPC_BUSY or n == tries - 1:
                raise
            time.sleep(delay)


def _own_process(xl):
    """Ručka na proces VLASTITE instance Excela (ne ovisi o ponovnoj upotrebi PID-a)."""
    try:
        pid = win32process.GetWindowThreadProcessId(xl.Hwnd)[1]
        return win32api.OpenProcess(win32con.PROCESS_TERMINATE | win32con.SYNCHRONIZE, False, pid)
    except Exception:
        return None


def _shutdown(xl, proc):
    """Gasi VLASTITU instancu Excela. Ako Excel ne primi Quit (zauzet ili čeka u skrivenom dijalogu), prekida se
    samo taj proces preko ručke otvorene pri pokretanju — tuđi Excel se nikad ne dira."""
    quit_ok = False
    try:
        if xl is not None:
            _retry(xl.Quit, tries=8)
            quit_ok = True
    except Exception:
        pass
    if proc is not None:
        try:
            if not quit_ok:
                win32api.TerminateProcess(proc, 1)
                log.warning('Vlastita skrivena instanca Excela nije odgovorila na Quit i prekinuta je.')
        except Exception:
            pass
        finally:
            try:
                win32api.CloseHandle(proc)
            except Exception:
                pass


def _prune_snapshots(max_age_h=24):
    """Briše zaostale snimke (npr. nakon nasilnog gašenja) starije od jednog dana."""
    try:
        now = time.time()
        for name in os.listdir(SNAP_ROOT):
            d = os.path.join(SNAP_ROOT, name)
            if os.path.isdir(d) and now - os.path.getmtime(d) > max_age_h * 3600:
                shutil.rmtree(d, ignore_errors=True)
    except OSError:
        pass


def _colname(n):
    s = ''
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


class ExcelMotor(threading.Thread):
    def __init__(self, path):
        super().__init__(daemon=True, name='excel-motor')
        self.path = os.path.abspath(path) if path else None
        self.q = queue.Queue()
        self.ok, self.err = False, None
        self.xl = self.wb = None
        self._proc = self._snap_dir = None
        self.mtime = None
        self.opened_at = None
        self.keys = []
        self.M = None            # opis strukture (DB_meta)
        self.params = None       # sve što sučelje treba: meta, parametri, zadano stanje, brzi scenariji
        self.zadano = None
        self.d_raspon = None
        self.last_ms = None

    # ------------------------------------------------------------ životni ciklus
    def run(self):
        pythoncom.CoInitialize()
        try:
            try:
                self._open()
            except Exception as e:  # prikazuje se u sučelju; sučelje prelazi na JS presliku
                self.err = f'Excel se nije otvorio: {e}'
                if not isinstance(e, UserError):
                    log.exception('otvaranje Mastera')
                else:
                    log.warning('%s', e)
            while True:
                job = self.q.get()
                if job is None:
                    break
                try:
                    if not self.ok:
                        self._open()
                    self._reload_if_changed()
                    job.res = job.fn()
                except Exception as e:
                    job.err = e
                    if not isinstance(e, UserError):
                        log.exception('posao motora')
                        if self._dead():
                            self.ok = False
                finally:
                    job.ev.set()
        finally:
            self._close()
            pythoncom.CoUninitialize()

    def stop(self, timeout=15):
        self.q.put(None)
        self.join(timeout)

    def submit(self, fn, timeout=60):
        job = _Job(fn)
        self.q.put(job)
        if not job.ev.wait(timeout):
            raise TimeoutError('Excel nije odgovorio na vrijeme')
        if job.err:
            raise job.err
        return job.res

    def _snapshot(self):
        """Kopira kanonski Master u lokalnu snimku izvan sinkronizirane mape; vraća (mapa, datoteka)."""
        os.makedirs(SNAP_ROOT, exist_ok=True)
        _prune_snapshots()
        d = tempfile.mkdtemp(prefix='snimka_', dir=SNAP_ROOT)
        dst = os.path.join(d, os.path.basename(self.path))
        try:
            shutil.copy2(self.path, dst)
        except OSError as e:
            shutil.rmtree(d, ignore_errors=True)
            raise UserError(f'Master se ne može kopirati u lokalnu snimku ({e}). Ako je datoteka u OneDriveu „samo u oblaku”, '
                            'označite je „Uvijek zadrži na ovom uređaju”.')
        real = os.path.normcase(os.path.realpath(dst))
        if not real.startswith(os.path.normcase(os.path.realpath(SNAP_ROOT))):   # virtualizirana mapa — Excel je ne bi našao
            shutil.rmtree(d, ignore_errors=True)
            raise UserError(f'Mapa snimke {SNAP_ROOT} nije stvarna mapa na disku (virtualizirana je za Python). '
                            'Postavite varijablu okruženja PGH_SNIMKA na mapu izvan OneDrivea i AppData.')
        return d, dst

    def _open(self):
        self._close()
        if not self.path:
            raise UserError('Putanja do Mastera nije zadana (argument --master ili varijabla PGH_MASTER).')
        if not os.path.exists(self.path):
            raise UserError(f'Master nije pronađen: {self.path}')
        t0 = time.time()
        mtime = os.path.getmtime(self.path)
        snap_dir, snap = self._snapshot()
        xl = proc = wb = None
        try:
            xl = w32.DispatchEx('Excel.Application')
            proc = _own_process(xl)
            xl.Visible = False
            xl.DisplayAlerts = False
            xl.AskToUpdateLinks = False
            xl.EnableEvents = False
            wb = _retry(lambda: xl.Workbooks.Open(snap, 0, True))
            _retry(lambda: setattr(xl, 'Calculation', -4105))  # automatski
            try:
                M = _retry(lambda: db.meta(wb))
            except Exception:
                raise UserError('Master nema ugrađen motor ove verzije (nedostaje imenovani raspon DB_meta). Izgradite ga na kopiji Mastera: '
                                'skripte/build_engine.py <kopija> --definicija <definicija_grada.py> (vidi UPUTA.md, dio C).')
            self.xl, self.wb, self._proc, self._snap_dir = xl, wb, proc, snap_dir
            self.M = M
            self.mtime = mtime
            self.opened_at = datetime.datetime.now()
            self.keys = _retry(lambda: db.kljucevi(wb))
            self.params = _retry(self._read_params)
        except Exception:
            # neuspjelo otvaranje ne smije ostaviti skrivenu instancu ni snimku
            self.xl = self.wb = self._proc = self._snap_dir = None
            try:
                if wb is not None:
                    wb.Close(False)
            except Exception:
                pass
            wb = None
            _shutdown(xl, proc)
            xl = None
            shutil.rmtree(snap_dir, ignore_errors=True)
            raise
        self.ok, self.err = True, None
        log.info('Snimka Mastera otvorena samo za čitanje (%.1f s): %s', time.time() - t0, self.path)

    def _close(self):
        wb, xl, proc, snap_dir = self.wb, self.xl, self._proc, self._snap_dir
        self.wb = self.xl = self._proc = self._snap_dir = None
        self.ok = False
        try:
            if wb is not None:
                wb.Close(False)
        except Exception:
            pass
        wb = None
        if xl is not None or proc is not None:
            _shutdown(xl, proc)  # samo vlastita instanca (DispatchEx)
        xl = None
        if snap_dir:
            shutil.rmtree(snap_dir, ignore_errors=True)

    def _dead(self):
        try:
            _ = self.xl.Version
            return False
        except Exception:
            return True

    def _reload_if_changed(self):
        try:
            mt = os.path.getmtime(self.path)
        except OSError:
            return
        if self.mtime is not None and mt != self.mtime:
            log.info('Master se promijenio na disku — ponovno otvaram')
            self._open()

    # ------------------------------------------------------------ čitanje parametara
    def _read_params(self):
        """Čita se odmah nakon otvaranja snimke, prije prvog upisa: ulazi u DB_Ulazi tada su zadani (ciljni scenarij)."""
        p = db.paket(self.wb, self.M, os.path.basename(self.path), self._mtime_txt())
        self.zadano, self.d_raspon = p['zadano'], p['d_raspon']
        return p

    def _mtime_txt(self):
        return datetime.datetime.fromtimestamp(self.mtime).strftime('%d. %m. %Y. %H:%M') if self.mtime else None

    def info(self):
        return {'ok': self.ok, 'err': self.err, 'master': self.path, 'datoteka': os.path.basename(self.path) if self.path else None,
                'mtime': self._mtime_txt(), 'otvoren': self.opened_at.strftime('%H:%M:%S') if self.opened_at else None,
                'zadnji_ms': self.last_ms, 'grad': (self.M or {}).get('grad')}

    # ------------------------------------------------------------ izračun
    def compute(self, raw_inp):
        t0 = time.perf_counter()
        st = db.normaliziraj(raw_inp, self.M, self.zadano, self.d_raspon)
        db.upisi(self.wb, self.M, st)
        B = db.blok(self.wb, self.keys)
        R = {k: ([str(v) for v in row] if k == 'stat' else [db.num(v) for v in row]) for k, row in B.items()}
        self.last_ms = round(1000 * (time.perf_counter() - t0))
        R['meta'] = {'engine': 'excel', 'ms': self.last_ms, 'ulazi': st}
        return R

    def get_params(self):
        return self.params

    def control(self):
        self.compute(self.zadano)
        return db.kontrola(self.wb)

    # ------------------------------------------------------------ scenariji u Masteru
    def scenarios(self):
        vals = self.wb.Names('DB_scenariji').RefersToRange.Value
        spec = self.M['scenariji']                      # [[naslov, izvor], …]
        head = list(vals[0])
        col = {src: (head.index(title) if title in head else None) for title, src in spec}
        get = lambda row, src: row[col[src]] if col.get(src) is not None else None
        out = []
        for row in vals[1:]:
            if not row[0]:
                continue
            st = {'r': get(row, 'ulaz:r'), 'd': get(row, 'ulaz:d'), 'res': get(row, 'ulaz:res'), 'plin': get(row, 'ulaz:plin'),
                  'el': get(row, 'ulaz:el'), 'prek': get(row, 'ulaz:prek'), 'prof': get(row, 'ulaz:prof'),
                  'potpore': [100 * db.num(get(row, 'potpora:' + k)) for k in self.M['potpore']], 'm': {}}
            for m in self.M['mjere']:
                mode, pct = get(row, 'nacin:' + m['oznaka']), get(row, 'udio:' + m['oznaka'])
                if mode in db.NACINI:       # mjera dodana nakon spremanja scenarija ostaje na zadanom
                    st['m'][m['oznaka']] = {'mode': mode, 'pct': db.num(pct, 100.0)}
            out.append({'naziv': row[0], 'spremljeno': str(get(row, 'vrijeme') or ''),
                        'stanje': db.normaliziraj(st, self.M, self.zadano, self.d_raspon)})
        return {'stupci': head, 'scenariji': out}

    def write_scenario(self, name, raw_inp):
        name = (name or '').strip()[:120]
        if not name:
            raise UserError('Upišite naziv scenarija.')
        R = self.compute(raw_inp)
        st = R['meta']['ulazi']
        j = len(self.M['godine']) - 1
        folder, base = os.path.split(self.path)
        if os.path.exists(os.path.join(folder, '~$' + base)):
            raise UserError('Master je otvoren u Excelu. Zatvorite ga i ponovite upis.')
        potp = dict(zip(self.M['potpore'], st['potpore']))
        row, pct_cols = [], []
        for n, (title, src) in enumerate(self.M['scenariji'], start=1):
            vrsta, _, kljuc = src.partition(':')
            if src == 'naziv':
                v = name
            elif src == 'vrijeme':
                v = datetime.datetime.now().strftime('%d.%m.%Y. %H:%M')
            elif vrsta == 'ulaz':
                v = st.get(kljuc)
            elif vrsta == 'potpora':
                v = potp.get(kljuc, 0) / 100.0
                pct_cols.append(n)
            elif vrsta == 'nacin':
                v = st['m'][kljuc]['mode']
            elif vrsta == 'udio':
                v = st['m'][kljuc]['pct']
            elif vrsta == 'rez':
                v = R[kljuc][j] if kljuc in R else None
            else:
                v = None
            row.append(v)
        # Upis ide u KANONSKI Master zasebnom, kratkotrajnom instancom Excela (motor radi na snimci i ne drži datoteku).
        # Excel datoteku iz sinkronizirane mape otvara kao dokument u oblaku, pa sinkronizaciju i suautorstvo vodi Office.
        xlw = procw = wbw = None
        out = None
        try:
            xlw = w32.DispatchEx('Excel.Application')
            procw = _own_process(xlw)
            xlw.Visible = False
            xlw.DisplayAlerts = False
            xlw.AskToUpdateLinks = False
            xlw.EnableEvents = False
            wbw = _retry(lambda: xlw.Workbooks.Open(self.path, 0, False))
            if _retry(lambda: wbw.ReadOnly):
                raise UserError('Master je zaključan za pisanje (otvoren negdje drugdje). Upis nije napravljen.')
            ws = _retry(lambda: wbw.Worksheets('DB_Scenariji'))
            col_a = _retry(lambda: ws.Range('A4:A500').Value)
            free = next((4 + i for i, cell in enumerate(col_a) if cell[0] in (None, '')), None)
            if free is None:
                raise UserError('DB_Scenariji je pun (500 redaka).')
            end = _colname(len(row))
            _retry(lambda: setattr(ws.Range(f'A{free}:{end}{free}'), 'Value', (tuple(row),)))
            for n in pct_cols:
                _retry(lambda n=n: setattr(ws.Range(f'{_colname(n)}{free}'), 'NumberFormat', '0.00%'))
            _retry(lambda: wbw.Save())
            log.info('Scenarij "%s" upisan u DB_Scenariji, redak %d', name, free)
            out = {'redak': free, 'naziv': name}
        except pywintypes.com_error as e:
            if e.hresult in RPC_BUSY:
                raise UserError('Excel pri otvaranju Mastera za upis čeka odluku u dijalogu (npr. usklađivanje s verzijom na '
                                'SharePointu). Otvorite Master u Excelu, riješite poruku, zatvorite ga i ponovite upis. '
                                'Scenarij nije upisan.') from e
            raise
        finally:
            try:
                if wbw is not None:
                    wbw.Close(False)
            except Exception:
                pass
            wbw = None
            _shutdown(xlw, procw)
            xlw = None
        try:
            self._open()   # nova snimka, s upisanim scenarijem
        except Exception as e:
            self.ok, self.err = False, f'Master se nije ponovno otvorio: {e}'
            log.exception('ponovno otvaranje')
        return out
