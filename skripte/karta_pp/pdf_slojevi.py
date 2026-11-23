# -*- coding: utf-8 -*-
"""Izvlači slojeve (Optional Content Groups) iz PDF-ova kartografskih prikaza prostornih planova.

Listovi planova u PDF-u često su hibridni: podloga je raster, a tematski sadržaj su vektori u imenovanim slojevima
izvornog CAD-a. Skripta prolazi kroz sadržaj stranice i za svaki sloj bilježi:
  - crtanja (ispuna / linija) s bojom, prozirnošću, debljinom i podstazama
    u koordinatama stranice (pt, ishodište dolje lijevo, y prema gore),
  - smještaj slika (raster podloge, šrafure spremljene kao slike).
Rasteri podloge (> 1 Mpx) spremaju se kao .npy (indeksi + paleta) za georeferenciranje.
Prije upotrebe provjerite ima li PDF slojeve (npr. u pregledniku PDF-a, ploča „Slojevi”); skenirani list ih nema.

Upotreba: python pdf_slojevi.py <list.pdf> <izlazni_direktorij> <oznaka> [--podloga "<sloj podloge>;<sloj pečata>;…"]
Izlaz: <oznaka>.pkl (+ <oznaka>_<ime_slike>.npy za velike rastere)
"""
import os
import pickle
import re
import sys

import numpy as np
from pypdf import PdfReader
from pypdf.generic import ArrayObject, IndirectObject

TOK = re.compile(rb"""
 (?P<ws>[\x00\t\n\x0c\r ]+|%[^\r\n]*)
|(?P<num>[+-]?(?:\d+\.?\d*|\.\d+))
|(?P<name>/[^\x00\t\n\x0c\r ()<>\[\]{}/%]*)
|(?P<str>\()
|(?P<dopen><<)|(?P<dclose>>>)
|(?P<hex><[0-9A-Fa-f\s]*>)
|(?P<aopen>\[)|(?P<aclose>\])
|(?P<op>[A-Za-z'"*][A-Za-z0-9'"*]*)
|(?P<other>.)
""", re.X | re.S)

IDENT = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
# slojevi podloge i pečata: njihove male slike se ne spremaju (opcija --podloga dodaje nazive iz PDF-a)
NETEMATSKI = {'(bez sloja)', '0'}


def mul(m, n):
    """m × n (PDF poredak: točka × m × n)."""
    a, b, c, d, e, f = m
    A, B, C, D, E, F = n
    return (a * A + b * C, a * B + b * D, c * A + d * C, c * B + d * D,
            e * A + f * C + E, e * B + f * D + F)


def tp(m, x, y):
    return (m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5])


def cmyk2rgb(c, m, y, k):
    return ((1 - c) * (1 - k), (1 - m) * (1 - k), (1 - y) * (1 - k))


def read_string(data, i):
    """Literal string koji počinje na data[i] == '('; vraća (bajtovi, novi indeks)."""
    depth = 0
    out = bytearray()
    j = i
    n = len(data)
    while j < n:
        ch = data[j]
        if ch == 0x5C:  # backslash
            nxt = data[j + 1:j + 2]
            esc = {b'n': b'\n', b'r': b'\r', b't': b'\t', b'b': b'\b', b'f': b'\f',
                   b'(': b'(', b')': b')', b'\\': b'\\'}
            if nxt in esc:
                out += esc[nxt]
                j += 2
                continue
            m = re.match(rb'[0-7]{1,3}', data[j + 1:j + 4])
            if m:
                out.append(int(m.group(0), 8) & 255)
                j += 1 + len(m.group(0))
                continue
            j += 2
            continue
        if ch == 0x28:
            depth += 1
            if depth > 1:
                out.append(ch)
        elif ch == 0x29:
            depth -= 1
            if depth == 0:
                return bytes(out), j + 1
            out.append(ch)
        else:
            out.append(ch)
        j += 1
    return bytes(out), j


def tokens(data):
    """Generator (vrsta, vrijednost) s ugniježđenim nizovima i rječnicima."""
    i = 0
    n = len(data)
    stack = [[]]
    while i < n:
        m = TOK.match(data, i)
        if not m:
            i += 1
            continue
        kind = m.lastgroup
        val = m.group(kind)
        i = m.end()
        if kind == 'ws' or kind == 'other':
            continue
        if kind == 'num':
            v = float(val)
        elif kind == 'name':
            v = ('N', val[1:].decode('latin-1'))
        elif kind == 'str':
            s, i = read_string(data, m.start())
            v = ('S', s)
        elif kind == 'hex':
            h = re.sub(rb'\s', b'', val[1:-1])
            if len(h) % 2:
                h += b'0'
            v = ('S', bytes.fromhex(h.decode()))
        elif kind in ('aopen', 'dopen'):
            stack.append([])
            continue
        elif kind == 'aclose':
            arr = stack.pop()
            stack[-1].append(('A', arr))
            continue
        elif kind == 'dclose':
            arr = stack.pop()
            d = {}
            for k in range(0, len(arr) - 1, 2):
                if isinstance(arr[k], tuple) and arr[k][0] == 'N':
                    d[arr[k][1]] = arr[k + 1]
            stack[-1].append(('D', d))
            continue
        else:  # operator
            op = val.decode('latin-1')
            if op == 'BI':  # inline slika: preskoči do EI
                k = data.find(b'ID', i)
                e = re.compile(rb'\sEI[\s]').search(data, k + 3)
                i = e.end() if e else n
                stack[-1] = []
                continue
            if op in ('true', 'false', 'null'):
                stack[-1].append(op == 'true')
                continue
            yield op, stack[-1]
            stack[-1] = []
            continue
        stack[-1].append(v)


class Stanje:
    __slots__ = ('ctm', 'fill', 'stroke', 'lw', 'fa', 'sa', 'dash', 'fcs', 'scs')

    def __init__(self):
        self.ctm = IDENT
        self.fill = (0.0, 0.0, 0.0)
        self.stroke = (0.0, 0.0, 0.0)
        self.lw = 1.0
        self.fa = 1.0
        self.sa = 1.0
        self.dash = None
        self.fcs = 'DeviceGray'
        self.scs = 'DeviceGray'

    def copy(self):
        s = Stanje()
        for k in self.__slots__:
            setattr(s, k, getattr(self, k))
        return s


def lut_bytes(lut):
    lut = resolve(lut)
    if hasattr(lut, 'get_data'):
        return lut.get_data()
    if hasattr(lut, 'original_bytes'):
        return bytes(lut.original_bytes)
    if isinstance(lut, bytes):
        return bytes(lut)
    return str(lut).encode('latin-1')


def resolve(o):
    while isinstance(o, IndirectObject):
        o = o.get_object()
    return o


class Citac:
    def __init__(self, page, outdir, oznaka):
        self.page = page
        self.outdir = outdir
        self.oznaka = oznaka
        self.crtanja = []   # dict: sloj, op, fill, stroke, fa, sa, lw, dash, sub (lista (closed, pts))
        self.slike = []     # dict: sloj, ime, w, h, m (matrica slike -> stranica)
        self.tekstovi = []  # dict: sloj, txt, x, y, vel
        self.spremljene = {}

    # --- boje -------------------------------------------------------------
    def boja(self, cs, vals, res):
        nums = [v for v in vals if isinstance(v, float)]
        if cs in ('DeviceRGB', 'CalRGB', 'RGB') and len(nums) >= 3:
            return tuple(nums[:3])
        if cs in ('DeviceGray', 'CalGray', 'G') and nums:
            return (nums[0],) * 3
        if cs in ('DeviceCMYK', 'CMYK') and len(nums) >= 4:
            return cmyk2rgb(*nums[:4])
        # imenovani prostor boja iz resursa
        csd = resolve((res.get('/ColorSpace') or {}).get('/' + cs)) if res is not None else None
        if isinstance(csd, ArrayObject) or isinstance(csd, list):
            fam = str(resolve(csd[0]))
            if fam == '/ICCBased':
                ncomp = int(resolve(csd[1]).get('/N', 3))
                if ncomp == 3 and len(nums) >= 3:
                    return tuple(nums[:3])
                if ncomp == 1 and nums:
                    return (nums[0],) * 3
                if ncomp == 4 and len(nums) >= 4:
                    return cmyk2rgb(*nums[:4])
            if fam == '/Indexed' and nums:
                lut = lut_bytes(csd[3])
                k = int(nums[0]) * 3
                return tuple(c / 255 for c in lut[k:k + 3])
        if len(nums) >= 3:
            return tuple(nums[:3])
        if nums:
            return (nums[0],) * 3
        return None

    # --- glavni prolaz ----------------------------------------------------
    def obradi(self, data, res, ctm0=IDENT, props=None):
        st = Stanje()
        st.ctm = ctm0
        stog = []
        mc = []          # stog označenog sadržaja: ime sloja ili None
        path = []        # lista [closed, [pts]]
        cur = None
        start = None
        txt_m = IDENT
        txt_lm = IDENT
        tf_size = 1.0
        xobjs = resolve(res.get('/XObject')) or {} if res is not None else {}
        gss = resolve(res.get('/ExtGState')) or {} if res is not None else {}
        props = props if props is not None else (resolve(res.get('/Properties')) or {} if res is not None else {})

        def sloj():
            for s in reversed(mc):
                if s is not None:
                    return s
            return '(bez sloja)'

        def paint(op):
            nonlocal path
            sub = [(c, pts) for c, pts in path if len(pts) >= 2]
            if sub:
                det = abs(st.ctm[0] * st.ctm[3] - st.ctm[1] * st.ctm[2]) ** 0.5
                self.crtanja.append(dict(sloj=sloj(), op=op, fill=st.fill, stroke=st.stroke,
                                         fa=st.fa, sa=st.sa, lw=st.lw * det, dash=st.dash, sub=sub))
            path = []

        for op, a in tokens(data):
            if op == 'q':
                stog.append(st.copy())
            elif op == 'Q':
                if stog:
                    st = stog.pop()
            elif op == 'cm' and len(a) >= 6:
                st.ctm = mul(tuple(a[:6]), st.ctm)
            elif op == 'm' and len(a) >= 2:
                p = tp(st.ctm, a[0], a[1])
                path.append([False, [p]])
                cur = p
                start = p
            elif op == 'l' and len(a) >= 2:
                p = tp(st.ctm, a[0], a[1])
                if not path:
                    path.append([False, [cur or p]])
                path[-1][1].append(p)
                cur = p
            elif op in ('c', 'v', 'y'):
                if op == 'c' and len(a) >= 6:
                    p1, p2, p3 = tp(st.ctm, a[0], a[1]), tp(st.ctm, a[2], a[3]), tp(st.ctm, a[4], a[5])
                elif op == 'v' and len(a) >= 4:
                    p1, p2, p3 = cur, tp(st.ctm, a[0], a[1]), tp(st.ctm, a[2], a[3])
                elif op == 'y' and len(a) >= 4:
                    p1, p2, p3 = tp(st.ctm, a[0], a[1]), tp(st.ctm, a[2], a[3]), tp(st.ctm, a[2], a[3])
                else:
                    continue
                p0 = cur or p1
                if not path:
                    path.append([False, [p0]])
                for k in range(1, 7):
                    t = k / 6
                    u = 1 - t
                    x = u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0]
                    y = u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1]
                    path[-1][1].append((x, y))
                cur = p3
            elif op == 'h':
                if path:
                    path[-1][0] = True
                    cur = start
            elif op == 're' and len(a) >= 4:
                x, y, w, h = a[:4]
                pts = [tp(st.ctm, x, y), tp(st.ctm, x + w, y), tp(st.ctm, x + w, y + h), tp(st.ctm, x, y + h)]
                path.append([True, pts])
                cur = start = pts[0]
            elif op in ('f', 'F', 'f*'):
                paint('f')
            elif op in ('S',):
                paint('S')
            elif op == 's':
                for s_ in path:
                    s_[0] = True
                paint('S')
            elif op in ('B', 'B*'):
                paint('B')
            elif op in ('b', 'b*'):
                for s_ in path:
                    s_[0] = True
                paint('B')
            elif op == 'n':
                path = []
            elif op in ('W', 'W*'):
                pass
            elif op == 'w' and a:
                st.lw = a[0]
            elif op == 'd' and a:
                arr = a[0][1] if isinstance(a[0], tuple) and a[0][0] == 'A' else []
                st.dash = tuple(v for v in arr if isinstance(v, float)) or None
            elif op == 'rg':
                st.fill = tuple(a[:3]); st.fcs = 'DeviceRGB'
            elif op == 'RG':
                st.stroke = tuple(a[:3]); st.scs = 'DeviceRGB'
            elif op == 'g' and a:
                st.fill = (a[0],) * 3; st.fcs = 'DeviceGray'
            elif op == 'G' and a:
                st.stroke = (a[0],) * 3; st.scs = 'DeviceGray'
            elif op == 'k' and len(a) >= 4:
                st.fill = cmyk2rgb(*a[:4]); st.fcs = 'DeviceCMYK'
            elif op == 'K' and len(a) >= 4:
                st.stroke = cmyk2rgb(*a[:4]); st.scs = 'DeviceCMYK'
            elif op == 'cs' and a:
                st.fcs = a[0][1] if isinstance(a[0], tuple) else 'DeviceGray'
            elif op == 'CS' and a:
                st.scs = a[0][1] if isinstance(a[0], tuple) else 'DeviceGray'
            elif op in ('sc', 'scn'):
                b = self.boja(st.fcs, a, res)
                if b:
                    st.fill = b
            elif op in ('SC', 'SCN'):
                b = self.boja(st.scs, a, res)
                if b:
                    st.stroke = b
            elif op == 'gs' and a:
                g = resolve(gss.get('/' + a[0][1])) if isinstance(a[0], tuple) else None
                if g is not None:
                    if '/CA' in g:
                        st.sa = float(g['/CA'])
                    if '/ca' in g:
                        st.fa = float(g['/ca'])
            elif op == 'BDC':
                ime = None
                if len(a) >= 2 and isinstance(a[0], tuple) and a[0][1] == 'OC':
                    pr = a[1]
                    if isinstance(pr, tuple) and pr[0] == 'N':
                        o = resolve(props.get('/' + pr[1]))
                        if o is not None:
                            ime = str(o.get('/Name'))
                mc.append(ime)
            elif op == 'BMC':
                mc.append(None)
            elif op == 'EMC':
                if mc:
                    mc.pop()
            elif op == 'Do' and a:
                nm = a[0][1]
                xo = resolve(xobjs.get('/' + nm))
                if xo is None:
                    continue
                stype = xo.get('/Subtype')
                if stype == '/Image':
                    w, h = int(xo['/Width']), int(xo['/Height'])
                    self.slike.append(dict(sloj=sloj(), ime=nm, w=w, h=h, m=st.ctm))
                    tematska = sloj() not in NETEMATSKI
                    if (w * h > 1_000_000 or tematska) and nm not in self.spremljene:
                        try:
                            self.spremi_sliku(nm, xo)
                        except Exception as e:  # šrafure u neobičnim formatima nisu potrebne
                            self.spremljene[nm] = dict(w=w, h=h, greska=repr(e)[:200])
                elif stype == '/Form':
                    fm = tuple(float(v) for v in xo.get('/Matrix', [1, 0, 0, 1, 0, 0]))
                    fres = resolve(xo.get('/Resources')) or res
                    self.obradi(xo.get_data(), fres, mul(fm, st.ctm), props)
            elif op == 'BT':
                txt_m = IDENT
                txt_lm = IDENT
            elif op == 'Tf' and len(a) >= 2:
                tf_size = a[1]
            elif op == 'Tm' and len(a) >= 6:
                txt_m = txt_lm = tuple(a[:6])
            elif op in ('Td', 'TD') and len(a) >= 2:
                txt_lm = mul((1, 0, 0, 1, a[0], a[1]), txt_lm)
                txt_m = txt_lm
            elif op in ('Tj', "'", '"', 'TJ') and a:
                arg = a[-1]
                if isinstance(arg, tuple) and arg[0] == 'A':
                    s = b''.join(v[1] for v in arg[1] if isinstance(v, tuple) and v[0] == 'S')
                elif isinstance(arg, tuple) and arg[0] == 'S':
                    s = arg[1]
                else:
                    s = b''
                full = mul(txt_m, st.ctm)
                x, y = tp(full, 0, 0)
                vel = tf_size * (abs(full[0] * full[3] - full[1] * full[2]) ** 0.5)
                self.tekstovi.append(dict(sloj=sloj(), txt=s, x=x, y=y, vel=vel,
                                          rot=(full[0], full[1])))

    def spremi_sliku(self, nm, xo):
        cs = xo.get('/ColorSpace')
        cs = resolve(cs)
        filt = xo.get('/Filter')
        data = xo.get_data()
        w, h = int(xo['/Width']), int(xo['/Height'])
        bpc = int(xo.get('/BitsPerComponent', 8))
        info = dict(w=w, h=h, bpc=bpc, filter=str(filt))
        out = os.path.join(self.outdir, f'{self.oznaka}_{nm}')
        if isinstance(cs, (list, ArrayObject)) and str(resolve(cs[0])) == '/Indexed':
            lut = lut_bytes(cs[3])
            base = resolve(cs[1])
            ncomp = 3
            if str(base) == '/DeviceGray':
                ncomp = 1
            pal = np.frombuffer(lut, dtype=np.uint8)
            pal = pal[:len(pal) // ncomp * ncomp].reshape(-1, ncomp)
            idx = np.frombuffer(data, dtype=np.uint8)
            if bpc == 8:
                idx = idx[:w * h].reshape(h, w)
            else:
                row = (w * bpc + 7) // 8
                bits = np.unpackbits(idx[:row * h].reshape(h, row), axis=1)
                bits = bits.reshape(h, row * 8 // bpc, bpc)
                weights = 2 ** np.arange(bpc - 1, -1, -1)
                idx = (bits * weights).sum(axis=2)[:, :w].astype(np.uint8)
            np.save(out + '_idx.npy', idx)
            np.save(out + '_pal.npy', pal)
            info['vrsta'] = 'indexed'
        elif 'DCTDecode' in str(filt):
            with open(out + '.jpg', 'wb') as fh:
                fh.write(data)
            info['vrsta'] = 'jpeg'
        else:
            ncomp = {'/DeviceGray': 1, '/DeviceRGB': 3, '/DeviceCMYK': 4}.get(str(cs), 3)
            arr = np.frombuffer(data, dtype=np.uint8)[:w * h * ncomp].reshape(h, w, ncomp)
            np.save(out + '_raw.npy', arr)
            info['vrsta'] = f'raw{ncomp}'
        sm = xo.get('/SMask')
        if sm is not None:
            sm = resolve(sm)
            smd = sm.get_data()
            sw, sh = int(sm['/Width']), int(sm['/Height'])
            np.save(out + '_smask.npy', np.frombuffer(smd, dtype=np.uint8)[:sw * sh].reshape(sh, sw))
            info['smask'] = (sw, sh)
        self.spremljene[nm] = info


def main():
    a = sys.argv
    if '--podloga' in a:
        i = a.index('--podloga'); NETEMATSKI.update(s for s in a[i + 1].split(';') if s); del a[i:i + 2]
    pdf, outdir, oznaka = sys.argv[1], sys.argv[2], sys.argv[3]
    os.makedirs(outdir, exist_ok=True)
    r = PdfReader(pdf)
    page = r.pages[0]
    res = resolve(page['/Resources'])
    c = resolve(page['/Contents'])
    objs = c if isinstance(c, (list, ArrayObject)) else [c]
    data = b'\n'.join(resolve(o).get_data() for o in objs)
    cit = Citac(page, outdir, oznaka)
    cit.obradi(data, res)
    meta = dict(pdf=os.path.basename(pdf), mediabox=[float(v) for v in page.mediabox],
                rotate=int(page.get('/Rotate', 0) or 0), slike_spremljene=cit.spremljene)
    with open(os.path.join(outdir, oznaka + '.pkl'), 'wb') as fh:
        pickle.dump(dict(meta=meta, crtanja=cit.crtanja, slike=cit.slike, tekstovi=cit.tekstovi), fh,
                    protocol=pickle.HIGHEST_PROTOCOL)
    print(oznaka, 'crtanja', len(cit.crtanja), 'slika', len(cit.slike), 'tekstova', len(cit.tekstovi),
          'spremljeni rasteri', cit.spremljene)


if __name__ == '__main__':
    main()
