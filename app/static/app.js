'use strict';
/* Scenarijski dashboard Plana grijanja i hlađenja — sučelje (motor v4: neutralna jezgra + definicija grada).
   Brojke računa Excel nad Masterom grada (preko lokalnog poslužitelja, app.py). JS preslika motora (run) koristi se kad Excel nije
   dostupan i u objavljenoj preslici. Popis mjera, nazivi, brzi scenariji i tekstovi dolaze iz opisa strukture
   koji je build_engine.py upisao u Master (meta) — u ovom kodu nema podataka nijednog grada. */
const EMBED = window.__EMBED || null;   // objavljena preslika: parametri i karta ugrađeni u stranicu, bez poslužitelja
let MAP = null, PR = null, M = null, MJ = {}, CODES = [], CTS = [], DEC = [], U = {}, YRS = [], NOS = [], PRESETS = [], SU = {};
const NF1 = new Intl.NumberFormat('hr-HR', {minimumFractionDigits: 1, maximumFractionDigits: 1});
const NF0 = new Intl.NumberFormat('hr-HR', {maximumFractionDigits: 0});
const NF2 = new Intl.NumberFormat('hr-HR', {minimumFractionDigits: 2, maximumFractionDigits: 2});
/* hrvatski zapis brojeva: razmak (nbsp) za tisućice, zarez za decimale */
const fmtG = (nf, v) => nf.formatToParts(v).map(p => p.type === 'group' ? ' ' : p.value).join('');
const f1 = v => fmtG(NF1, Math.abs(v) < 0.05 ? 0 : v), f0 = v => fmtG(NF0, v), f2 = v => fmtG(NF2, v);
const fN = v => Math.abs(v - Math.round(v)) < 0.05 ? f0(v) : f1(v);
const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
const $ = id => document.getElementById(id);
const POOLS = {cts: 'modes3', sto: 'toggle', dec: 'modes3', cool: 'toggle', el: 'toggle', ind: 'toggle'};
const PALETA = {cts: ['--s1', '--s2', '--s3', '--s4', '--s9', '--s5'], dec: ['--s8', '--s7', '--s6'], spremnik: '--ink-2', el_kotao: '--el21',
  hladjenje: '--cool', pv_zgrade: '--o4', pv_elektrana: '--o2', el_grijanje: '--gas', industrija: '--ind'};
const BOJA_NOSITELJA = {grad: '--o1', operator: '--o2', drugi: '--o3', komunalno: null, privatno_oie: '--o4', privatno_zgrade: '--o5', industrija: '--o6'};
const RED_NOSITELJA = ['grad', 'operator', 'drugi', 'komunalno', 'privatno_oie', 'privatno_zgrade', 'industrija'];
const S = {r: 0, prof: 'ravnomjerno', d: 0, year: 2050, res: 'gornja', plin: 2050, el: 'konzervativno', prek: 'ne', potpore: [], pool: 'cts', preset: null, m: {}};
const kopija = o => JSON.parse(JSON.stringify(o));

/* ---------------- opis grada ---------------- */
function setup(p) {
  PR = p; M = p.meta; SU = M.sucelje || {}; YRS = M.godine; CODES = M.mjere.map(m => m.oznaka);
  MJ = Object.fromEntries(M.mjere.map(m => [m.oznaka, m])); CTS = M.cts; DEC = M.dec; U = M.uloge; NOS = M.nositelji; PRESETS = p.preseti || [];
  Object.assign(S, kopija(p.zadano)); S.year = YRS[YRS.length - 1]; S.pool = 'cts';
  S.preset = (PRESETS.find(x => x.zadani) || {}).kljuc || null;
}
const stanjeP = prek => (PR.P[prek] ? prek : 'ne');
const TT = (c, prek) => PR.T[stanjeP(prek || S.prek)][c] || {};
const PP = prek => PR.P[stanjeP(prek || S.prek)];
const tv = (t, col) => (typeof t[col] === 'number' ? t[col] : 0);
const colOf = c => { const m = MJ[c]; if (m.boja) return m.boja; const p = PALETA[m.uloga]; return Array.isArray(p) ? p[(m.uloga === 'cts' ? CTS : DEC).indexOf(c) % p.length] : p; };
const fillMissing = st => {
  st.m = st.m || {};
  Object.keys(st.m).forEach(k => { if (!MJ[k]) delete st.m[k]; });
  CODES.forEach(c => { if (!st.m[c]) st.m[c] = {...PR.zadano.m[c]}; });
  ['r', 'prof', 'd', 'res', 'plin', 'el', 'prek'].forEach(k => { if (st[k] === undefined || st[k] === null) st[k] = PR.zadano[k]; });
  if (!M.prekidac || st.prek !== 'da') st.prek = 'ne';
  if (st.prof !== 'ravnomjerno') st.prof = M.profil.kratko;
  st.potpore = (st.potpore || []).concat(PR.zadano.potpore.slice((st.potpore || []).length)).slice(0, M.potpore.length);
  return st;
};
function applyPreset(st, key) {
  const p = PRESETS.find(x => x.kljuc === key); if (!p) return;
  Object.entries(p.stanje).forEach(([k, v]) => { if (k !== 'm') st[k] = v; });
  Object.entries(p.stanje.m || {}).forEach(([c, v]) => { if (MJ[c]) st.m[c] = {...v}; });
  st.preset = key;
}

/* ---------------- poslužitelj ---------------- */
let ENGINE = EMBED ? 'js' : 'excel', ENGINE_MSG = '', LAST_MS = null, MASTER_MTIME = null, MASTER_SCN = [], GIS = null;
/*<<POSLUZITELJ*/
async function api(path, opts = {}) {
  const post = (opts.method || 'GET') === 'POST';
  const r = await fetch(path, {...opts, headers: post ? {'Content-Type': 'application/json', 'X-PGH-Dashboard': '1'} : {}});
  let j = null; try { j = await r.json(); } catch (e) { /* prazan odgovor */ }
  if (!r.ok) throw new Error((j && j.greska) || ('HTTP ' + r.status));
  return j;
}
/*POSLUZITELJ>>*/
const inputsOf = st => ({r: st.r, prof: st.prof, d: st.d, res: st.res, plin: st.plin, el: st.el, prek: st.prek, potpore: st.potpore, m: st.m});
const CACHE = new Map();
async function compute(st) {
  const body = JSON.stringify(inputsOf(st));
  if (CACHE.has(body)) return CACHE.get(body);
  let res = null;
  /*<<POSLUZITELJ*/
  if (ENGINE === 'excel') {
    try { res = await api('/api/izracun', {method: 'POST', body}); LAST_MS = res.meta && res.meta.ms; }
    catch (e) { setEngine('js', 'Excel ne odgovara (' + e.message + '). Brojke računa JS preslika motora.'); }
  }
  /*POSLUZITELJ>>*/
  if (!res) { res = run(st); res.meta = {engine: 'js'}; }
  CACHE.set(body, res);
  if (CACHE.size > 60) CACHE.delete(CACHE.keys().next().value);
  return res;
}
function setEngine(mode, msg) {
  if (ENGINE !== mode) CACHE.clear();
  ENGINE = mode; ENGINE_MSG = msg || '';
  const b = $('banner'); b.hidden = mode === 'excel' || !ENGINE_MSG; b.className = 'banner'; b.textContent = ENGINE_MSG;
  $('scn-master').disabled = mode !== 'excel';
  updateEngineChip();
}
function updateEngineChip() {
  if (EMBED) { $('dot-engine').className = 'dot'; $('txt-engine').textContent = `izračun: preglednik · preslika Excel motora v${PR ? PR.verzija : ''}`; return; }
  $('dot-engine').className = 'dot' + (ENGINE === 'excel' ? '' : ' w');
  $('txt-engine').textContent = ENGINE === 'excel' ? `izračun: Excel${LAST_MS != null ? ' · ' + LAST_MS + ' ms' : ''}` : 'izračun: JS preslika (Excel nedostupan)';
}
function showBanner(msg, isErr) { const b = $('banner'); b.hidden = false; b.className = 'banner' + (isErr ? ' e' : ''); b.textContent = msg; }
/*<<POSLUZITELJ*/
async function loadStatus() {
  try {
    const st = await api('/api/stanje');
    const ex = st.excel;
    $('dot-master').className = 'dot' + (ex.ok ? '' : ' e');
    $('txt-master').textContent = ex.ok ? `Master · ${ex.datoteka} · ${ex.mtime}` : `Master · ${ex.err || 'nije otvoren'}`;
    if (MASTER_MTIME && ex.mtime && ex.mtime !== MASTER_MTIME && PR) { CACHE.clear(); requestUpdate(); loadCheck(); }
    MASTER_MTIME = ex.mtime;
    if (ex.ok && ENGINE !== 'excel' && PR) { setEngine('excel'); requestUpdate(); loadCheck(); loadMasterScenarios(); }
    if (!ex.ok && ENGINE === 'excel' && ex.err) setEngine('js', ex.err + ' Brojke računa JS preslika motora.');
    updateGisChip(st.pipgis);
    return st;
  } catch (e) {
    $('dot-master').className = 'dot e'; $('txt-master').textContent = 'Master · poslužitelj ne odgovara';
    if (ENGINE === 'excel') setEngine('js', 'Poslužitelj dashboarda ne odgovara. Brojke računa JS preslika motora.');
    return null;
  }
}
function updateGisChip(st) {
  if (!st) return;
  GIS = st;
  const btn = $('btn-pip'), dot = $('dot-pip'), txt = $('txt-pip');
  btn.hidden = !st.postavljen;
  if (!st.postavljen) { dot.className = 'dot'; txt.textContent = 'karta · lokalni slojevi grada'; txt.title = 'Veza s GIS poslužiteljem nije postavljena (karta_postavke.json u mapi podataka grada).'; return; }
  btn.disabled = st.stanje === 'spajam' || !st.vjerodajnica;
  btn.title = st.vjerodajnica ? 'Prijava vašom vjerodajnicom iz Windows Credential Managera' : 'Nema vjerodajnice — pokrenite skripte/Pohrani_GIS_prijavu.cmd';
  btn.textContent = st.stanje === 'spojen' || (st.predmemorija && st.predmemorija.osvjezeno) ? 'Osvježi iz GIS-a' : 'Spoji GIS';
  if (st.stanje === 'spojen') { dot.className = 'dot'; txt.textContent = `GIS · spojen ${st.spojeno} · ${st.poruka}`; }
  else if (st.stanje === 'spajam') { dot.className = 'dot w'; txt.textContent = 'GIS · spajam…'; }
  else if (st.stanje === 'greška') { dot.className = 'dot e'; txt.textContent = 'GIS · greška'; txt.title = st.poruka; showBanner('GIS: ' + st.poruka, true); }
  else if (st.predmemorija && st.predmemorija.osvjezeno) { dot.className = 'dot w'; txt.textContent = `GIS · karta iz predmemorije (${st.predmemorija.osvjezeno})`; }
  else { dot.className = 'dot w'; txt.textContent = 'GIS · nije spojen (lokalni slojevi)'; }
}
async function connectGis() {
  const btn = $('btn-pip'); btn.disabled = true; $('txt-pip').textContent = 'GIS · spajam…'; $('dot-pip').className = 'dot w';
  try {
    const j = await api('/api/pipgis/spoji', {method: 'POST', body: '{}'});
    MAP = j.karta; buildMap(); renderMap(); updateGisChip(j.pipgis);
    if (ENGINE === 'excel') $('banner').hidden = true;
  } catch (e) {
    updateGisChip({...(GIS || {}), postavljen: true, stanje: 'greška', poruka: e.message, vjerodajnica: true});
  } finally { btn.disabled = false; }
}
/*POSLUZITELJ>>*/

/* ---------------- JS preslika motora (ista pravila kao formule u build_engine.py i reference() u test_engine.py) ---------------- */
function interp(x, xs, ys) {
  if (x >= xs[xs.length - 1]) return ys[ys.length - 1];
  let i = 0; for (let k = 0; k < xs.length; k++) if (xs[k] <= x) i = k;
  return ys[i] + (ys[i + 1] - ys[i]) * (x - xs[i]) / (xs[i + 1] - xs[i]);
}
const koraci = (y, lista, ukljucivo) => { for (const [g, v] of lista) if (g === null || (ukljucivo ? y <= g : y < g)) return v; return lista[lista.length - 1][1]; };
function run(st) {
  const n = YRS.length, G0 = YRS[0], GN = YRS[n - 1], z = () => new Array(n).fill(0);
  const P = PP(st.prek), T = PR.T[stanjeP(st.prek)], CT = PR.ctrl;
  const t = (c, col) => { const v = T[c] ? T[c][col] : null; return typeof v === 'number' ? v : 0; };
  const K = c => MJ[c].k, mode = c => st.m[c].mode, pct = c => st.m[c].pct, on = c => mode(c) !== 'isklj';
  const sp = U.spremnik, ek = U.el_kotao, hl = U.hladjenje, ind = U.industrija, pvz = U.pv_zgrade, pve = U.pv_elektrana, elg = U.el_grijanje;
  const sw = !!M.prekidac && st.prek === 'da', loss = P.gubici, res = M.resurs, resLim = res ? P['res_' + st.res] : null;
  const sum = (keys, f) => keys.reduce((s, k) => s + f(k), 0);
  const cumA = arr => { let c = 0; return arr.map(v => c += v); };
  const rank = keys => { const o = {}; keys.forEach((k, i) => { o[k] = keys.filter(q => t(q, 'E') < t(k, 'E')).length + keys.slice(0, i + 1).filter(q => t(q, 'E') === t(k, 'E')).length; }); return o; };
  const alloc = (keys, rk, caps, dem) => {
    const fx = keys.filter(k => mode(k) === 'fiks'), au = keys.filter(k => mode(k) === 'auto');
    const sf = sum(fx, k => caps[k]), kf = sf > dem ? dem / sf : 1, rem = dem - Math.min(sf, dem), a = {};
    keys.forEach(k => a[k] = 0); fx.forEach(k => a[k] = caps[k] * kf);
    au.forEach(k => { a[k] = Math.min(caps[k], Math.max(0, rem - sum(au.filter(q => rk[q] < rk[k]), q => caps[q]))); });
    return {a, sf, kf, rem};
  };
  const R = {};
  ['prof', 'rate', 'share', 'sav', 'Q', 'cool', 'frac', 'D', 'prevD', 'P', 'Pn', 'fixC', 'kfixC', 'remC', 'gas', 'unC', 'resC', 'shareC', 'thr', 'decD', 'ramp',
    'decR', 'unD', 'resD', 'cov', 'covP', 'gap'].forEach(k => R[k] = z());
  R.stat = new Array(n).fill('');
  CTS.concat(DEC).forEach(c => { R['cap_' + K(c)] = z(); R['a_' + K(c)] = z(); });
  if (ek) { R.a_ek = z(); R.n_ek = z(); }
  if (elg) { R.elT = z(); R.elC = z(); }
  if (DEC.length) { R.fixD = z(); R.kfixD = z(); R.remD = z(); if (res) { R['capraw_' + K(res.dec)] = z(); R.resCut = z(); } }
  if (hl) ['hl', 'mw_hl', 'hl_p', 'el_hl'].forEach(k => R[k] = z());
  if (ind) ['h_ind', 'el_ind', 'mw_ind'].forEach(k => R[k] = z());
  const profNiz = YRS.map(y => koraci(y, M.profil.koraci, true)), rProf = profNiz.reduce((s, v) => s + v, 0) / n;
  const rkC = rank(CTS), rkD = rank(DEC), put = CT.cts, e1 = put[1], eN = put[put.length - 1];
  let kum = 0;
  YRS.forEach((y, i) => {
    const rate = st.prof === 'ravnomjerno' ? st.r : profNiz[i] * st.r / rProf; kum += rate;
    const share = Math.min(100, kum), sav = P.usteda100 * share / 100, Q = P.q0 - sav, cool = interp(y, CT.years, CT.cool);
    let fr = eN === e1 ? (y - G0) / (n - 1) : (interp(y, CT.years, put) - e1) / (eN - e1);
    fr = Math.max(0, Math.min(1, fr));
    const D = P.d0 + fr * (st.d - P.d0), prevD = i === 0 ? P.d0 : R.D[i - 1], Pp = D / (1 - loss);
    let aEk = 0;
    if (ek && on(ek) && (!sp || (on(sp) && pct(sp) > 0)) && y >= t(ek, 'H')) aEk = Math.min(Pp, pct(ek) / 100 * t(ek, 'F') * t(ek, 'Q') / 1000);
    const Pn = Pp - aEk, caps = {};
    CTS.forEach(c => { caps[c] = (!on(c) || y < t(c, 'H') || (MJ[c].uvjet_prekidac && !sw)) ? 0 : Math.min(pct(c) / 100 * t(c, 'F'), y >= t(c, 'J') ? t(c, 'F') : t(c, 'I')); });
    const A = alloc(CTS, rkC, caps, Pn), s = sum(CTS, c => A.a[c]);
    const gas = y <= st.plin ? Math.max(0, Pn - s) : 0, unC = Math.max(0, Pn - s - gas);
    const shareC = Pp - unC > 0 ? s / (Pp - unC) * 100 : 0, thr = koraci(y, M.pragovi, false);
    const decD = Math.max(0, Q - D), ramp = Math.max(0, Math.min(1, (y - G0) / (n - 1)));
    let elT = 0, elC = 0;
    if (elg) { elT = !on(elg) ? 0 : interp(y, CT.years, CT.el) * (1 - (1 - pct(elg) / 100) * ramp); elC = st.el === 'niskougljično' ? Math.min(elT, decD) : 0; }
    const decR = decD - elC, dc = {};
    DEC.forEach(c => { dc[c] = !on(c) ? 0 : pct(c) / 100 * t(c, 'F') * ramp; });
    if (res && DEC.length) { const raw = dc[res.dec]; dc[res.dec] = Math.min(raw, Math.max(0, resLim - A.a[res.cts])); R['capraw_' + K(res.dec)][i] = raw; R.resCut[i] = raw - dc[res.dec]; }
    let sd = 0;
    if (DEC.length) {
      const B = alloc(DEC, rkD, dc, decR); sd = sum(DEC, c => B.a[c]);
      R.fixD[i] = B.sf; R.kfixD[i] = B.kf; R.remD[i] = B.rem;
      DEC.forEach(c => { R['cap_' + K(c)][i] = dc[c]; R['a_' + K(c)][i] = B.a[c]; });
    }
    const cov = s * (1 - loss) + sd + elC;
    R.prof[i] = profNiz[i]; R.rate[i] = rate; R.share[i] = share; R.sav[i] = sav; R.Q[i] = Q; R.cool[i] = cool; R.frac[i] = fr; R.D[i] = D; R.prevD[i] = prevD;
    R.P[i] = Pp; R.Pn[i] = Pn; R.fixC[i] = A.sf; R.kfixC[i] = A.kf; R.remC[i] = A.rem; R.gas[i] = gas; R.unC[i] = unC; R.resC[i] = s; R.shareC[i] = shareC;
    R.thr[i] = thr; R.stat[i] = shareC + 0.0001 >= thr ? 'DA' : 'NE'; R.decD[i] = decD; R.ramp[i] = ramp; R.decR[i] = decR;
    R.unD[i] = Math.max(0, decR - sd); R.resD[i] = sd; R.cov[i] = cov; R.covP[i] = Q > 0 ? Math.min(100, cov / Q * 100) : 0; R.gap[i] = Math.max(0, Q - cov);
    CTS.forEach(c => { R['cap_' + K(c)][i] = caps[c]; R['a_' + K(c)][i] = A.a[c]; });
    if (ek) { R.a_ek[i] = aEk; R.n_ek[i] = aEk * (1 - loss); }
    if (elg) { R.elT[i] = elT; R.elC[i] = elC; }
    if (hl) {
      const h = !on(hl) ? 0 : Math.min(cool, pct(hl) / 100 * t(hl, 'F') * ramp);
      R.hl[i] = h; R.mw_hl[i] = !on(hl) ? 0 : pct(hl) / 100 * P.hl_snaga * ramp; R.hl_p[i] = cool > 0 ? h / cool * 100 : 0; R.el_hl[i] = h / t(hl, 'S');
    }
    if (ind) { const h = (!on(ind) || y < t(ind, 'H')) ? 0 : pct(ind) / 100 * t(ind, 'F'); R.h_ind[i] = h; R.el_ind[i] = h * P.ind_omjer; R.mw_ind[i] = h / t(ind, 'Q') * 1000; }
  });
  // izgradnja i CAPEX centraliziranog sustava
  const built = {}, first = {}, faza2 = {};
  CTS.forEach(c => {
    const a = R['a_' + K(c)]; built[c] = Math.max(...a);
    const fi = a.findIndex(v => v > 0.01), f2i = a.findIndex(v => v > t(c, 'I') + 0.01);
    first[c] = fi < 0 ? null : YRS[fi]; faza2[c] = f2i < 0 ? null : YRS[f2i];
    const cx = z();
    if (built[c] > 0.01) YRS.forEach((y, i) => {
      if (y === first[c]) cx[i] += t(c, 'K') + t(c, 'L') * Math.min(built[c], t(c, 'I')) / t(c, 'F');
      if (faza2[c] !== null && y === faza2[c]) cx[i] += t(c, 'L') * (built[c] - t(c, 'I')) / t(c, 'F');
    });
    R['cx_' + K(c)] = cx;
  });
  if (sp) {
    const cx = z(), b = pct(sp) / 100 * t(sp, 'F');
    if (on(sp)) YRS.forEach((y, i) => {
      if (y === t(sp, 'H')) cx[i] += t(sp, 'L') / t(sp, 'F') * Math.min(b, t(sp, 'J') <= t(sp, 'H') ? t(sp, 'F') : t(sp, 'I'));
      if (t(sp, 'J') > t(sp, 'H') && y === t(sp, 'J')) cx[i] += t(sp, 'L') / t(sp, 'F') * Math.max(0, b - t(sp, 'I'));
    });
    R.cx_sp = cx;
  }
  if (ek) { const ukl = on(ek) && (!sp || (on(sp) && pct(sp) > 0)); R.cx_ek = YRS.map(y => (ukl && y === t(ek, 'H')) ? t(ek, 'K') : 0); }
  if (pve) R.cx_pve = YRS.map(y => (on(pve) && y === t(pve, 'H')) ? t(pve, 'K') * pct(pve) / 100 : 0);
  const d1 = P.d_ref1;
  R.cx_net = YRS.map((y, i) => P.jed_mreze * Math.max(0, Math.min(R.D[i], d1) - Math.min(R.prevD[i], d1)) + P.jed_mreze_iznad * Math.max(0, Math.max(R.D[i], d1) - Math.max(R.prevD[i], d1)));
  const klase = NOS.map(x => x.kljuc), kr = Object.fromEntries(NOS.map(x => [x.kljuc, x.kr]));
  ['operator', 'drugi', 'komunalno'].forEach(kl => {
    if (!klase.includes(kl)) return;
    const dij = CTS.filter(c => MJ[c].nositelj === kl).map(c => R['cx_' + K(c)]);
    [['sp', sp], ['ek', ek], ['pve', pve]].forEach(([q, mm]) => { if (mm && MJ[mm].nositelj === kl) dij.push(R['cx_' + q]); });
    if (kl === 'operator') dij.push(R.cx_net);
    R['cx_' + kr[kl]] = YRS.map((y, i) => dij.reduce((s, d) => s + d[i], 0));
  });
  CTS.forEach(c => { R['k_' + K(c)] = cumA(R['cx_' + K(c)]); });
  if (sp) R.k_sp = cumA(R.cx_sp);
  if (ek) R.k_ek = cumA(R.cx_ek);
  R.k_net = cumA(R.cx_net);
  CTS.forEach(c => { R['mw_' + K(c)] = YRS.map((y, i) => R['k_' + K(c)][i] > 0 ? ((faza2[c] !== null && y >= faza2[c]) ? built[c] : Math.min(built[c], t(c, 'I'))) / t(c, 'Q') * 1000 : 0); });
  if (ek) R.mw_ek = YRS.map((y, i) => R.k_ek[i] > 0 ? t(ek, 'F') : 0);
  // snaga i sistemski LCOH
  R.peak = YRS.map((y, i) => P.vrh_po_gwh * R.P[i]);
  R.firm = YRS.map((y, i) => sum(CTS, c => R['mw_' + K(c)][i] * t(c, 'R')));
  R.defMW = YRS.map((y, i) => Math.max(0, R.peak[i] - R.firm[i]));
  if (sp) { const b = pct(sp) / 100 * t(sp, 'F'); R.mw_sp = YRS.map((y, i) => R.k_sp[i] > 0 ? P.sp_snaga * Math.min(b, y >= t(sp, 'J') ? t(sp, 'F') : t(sp, 'I')) / t(sp, 'F') : 0); }
  R.resMW = YRS.map(() => P.snaga_rezerve);
  R.fixM = z(); R.varM = z(); R.lcoh = z();
  YRS.forEach((y, i) => {
    let fx = sum(CTS, c => R['k_' + K(c)][i] * t(c, 'V') + t(c, 'N') * R['mw_' + K(c)][i] / 1000);
    if (sp) fx += R.k_sp[i] * t(sp, 'V');
    fx += P.trosak_rezerve;
    let vr = sum(CTS, c => R['a_' + K(c)][i] * t(c, 'O'));
    if (ek) { fx += R.k_ek[i] * t(ek, 'V') + t(ek, 'N') * R.mw_ek[i] / 1000 - ((R.k_ek[i] > 0 && y >= P.ek_prihod_od) ? P.ek_prihod : 0); vr += R.a_ek[i] * t(ek, 'O'); }
    vr = (vr + R.gas[i] * P.trosak_plina) / 1000;
    const served = R.P[i] - R.unC[i];
    R.fixM[i] = fx; R.varM[i] = vr; R.lcoh[i] = served > 0 ? (fx + vr) / served * 1000 : 0;
  });
  // decentralizirano, hlađenje, fotonapon na zgradama, industrija
  const decDij = [];
  DEC.forEach(c => { const a = R['a_' + K(c)]; let m = 0; R['mwr_' + K(c)] = a.map(v => { m = Math.max(m, v); return m / t(c, 'Q') * 1000; }); });
  DEC.forEach(c => { const mwr = R['mwr_' + K(c)]; R['cx_' + K(c)] = mwr.map((v, i) => (v - (i ? mwr[i - 1] : 0)) * t(c, 'M') / 1000); decDij.push(R['cx_' + K(c)]); });
  if (hl) { R.cx_hl = R.mw_hl.map((v, i) => (v - (i ? R.mw_hl[i - 1] : 0)) * t(hl, 'M') / 1000); decDij.push(R.cx_hl); }
  if (pvz) { R.cx_pvz = YRS.map(y => (on(pvz) && y >= t(pvz, 'H')) ? pct(pvz) / 100 * t(pvz, 'F') * t(pvz, 'M') / 1000 / (GN - t(pvz, 'H') + 1) : 0); decDij.push(R.cx_pvz); }
  R.cx_dec = YRS.map((y, i) => decDij.reduce((s, d) => s + d[i], 0));
  if (ind) R.cx_ind = YRS.map(y => (on(ind) && y === t(ind, 'H')) ? pct(ind) / 100 * t(ind, 'L') : 0);
  // obnova i nositelji
  R.cx_ren = R.rate.map(v => P.capex_pb * v); R.cx_renP = R.cx_ren.map(v => v * P.udio_javnih); R.cx_renV = R.cx_ren.map((v, i) => v - R.cx_renP[i]);
  const izvor = {grad: R.cx_renP, operator: R.cx_op, drugi: R.cx_dn, komunalno: R.cx_kom, privatno_zgrade: R.cx_renV, privatno_oie: R.cx_dec, industrija: ind ? R.cx_ind : z()};
  klase.forEach(kl => { R['o_' + kr[kl]] = izvor[kl].slice(); });
  R.o_tot = YRS.map((y, i) => sum(klase, kl => R['o_' + kr[kl]][i]));
  klase.forEach(kl => { R['c_' + kr[kl]] = cumA(R['o_' + kr[kl]]); });
  R.c_tot = YRS.map((y, i) => sum(klase, kl => R['c_' + kr[kl]][i]));
  R.c_ren = cumA(R.cx_ren);
  R.s_tot = YRS.map((y, i) => M.potpore.reduce((s, kl, j) => s + R['c_' + kr[kl]][i] * st.potpore[j] / 100, 0));
  // električna bilanca
  R.elHP = YRS.map((y, i) => {
    let e = 0;
    CTS.concat(DEC).forEach(c => {
      if (MJ[c].pomocna_el) e += R['a_' + K(c)][i] * P['pom_' + K(c)];
      if (MJ[c].dizalica_topline && (!MJ[c].spf_moze_biti_nula || t(c, 'S') > 0)) e += R['a_' + K(c)][i] / t(c, 'S');
    });
    return e;
  });
  if (ek) R.el_ek = R.a_ek.map(v => v / t(ek, 'S'));
  if (pvz || pve) {
    R.pvMW = YRS.map(y => {
      let v = 0;
      if (pvz && on(pvz)) v += pct(pvz) / 100 * t(pvz, 'F') * Math.max(0, Math.min(1, (y - t(pvz, 'H') + 1) / (GN - t(pvz, 'H') + 1)));
      if (pve && on(pve) && y >= t(pve, 'H')) v += pct(pve) / 100 * t(pve, 'F');
      return v;
    });
    R.pvG = R.pvMW.map(v => v * P.pv_prinos); R.pvS = R.pvG.map((v, i) => R.elHP[i] > 0 ? Math.min(100, v / R.elHP[i] * 100) : 0);
  }
  return R;
}

/* ---------------- sučelje ---------------- */
const tok = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const HAS_CHART = typeof Chart !== 'undefined';
function hexA(h, a) { const x = h.replace('#', ''); return `rgba(${parseInt(x.slice(0, 2), 16)},${parseInt(x.slice(2, 4), 16)},${parseInt(x.slice(4, 6), 16)},${a})`; }
function hatch(ink, bg) {
  const c = document.createElement('canvas'); c.width = c.height = 8; const x = c.getContext('2d');
  x.fillStyle = bg; x.fillRect(0, 0, 8, 8); x.strokeStyle = ink; x.lineWidth = 1.2;
  x.beginPath(); x.moveTo(0, 8); x.lineTo(8, 0); x.moveTo(-2, 2); x.lineTo(2, -2); x.moveTo(6, 10); x.lineTo(10, 6); x.stroke();
  return x.createPattern(c, 'repeat');
}
const idOf = c => c.replace(/[^A-Za-z0-9]/g, '');
let R = null, charts = {};
const idx = y => YRS.indexOf(y);
const GN = () => YRS[YRS.length - 1], JN = () => YRS.length - 1;
/* rezultat mjere u godini: proizvodnja / snaga / kumulativni CAPEX (ključeve zadaje opis strukture) */
const rA = (c, i, r = R) => { const k = MJ[c].kljucevi.a; return k && r[k] ? r[k][i] : 0; };
const rMW = (c, i) => { const k = MJ[c].kljucevi.mw; return k && R[k] ? R[k][i] : 0; };
const rCX = (c, i) => { const q = MJ[c].kljucevi; if (q.k && R[q.k]) return R[q.k][i]; if (q.cx && R[q.cx]) return R[q.cx].slice(0, i + 1).reduce((s, v) => s + v, 0); return 0; };
const overC = i => Math.max(0, R.fixC[i] - R.Pn[i]);
const overD = i => R.fixD ? Math.max(0, R.fixD[i] - R.decR[i]) : 0;
const jed = c => MJ[c].jedinica || 'GWh';
/* izgrađeni dio spremnika u godini y: faza I od godine pogona, faza II od godine faze II */
function sto2(t, pct, y) {
  const b = pct / 100 * tv(t, 'F'), I2 = t.I != null ? t.I : tv(t, 'F'), J2 = t.J != null ? t.J : t.H;
  return y < t.H ? 0 : Math.min(b, y >= J2 ? tv(t, 'F') : I2);
}
function subOf(c) {
  const m = MJ[c], t = TT(c), P = PP(), F = tv(t, 'F'), Q = tv(t, 'Q'), H = t.H, d = [];
  if (m.opis) d.push(m.opis);
  if (m.uloga === 'cts') {
    const I = t.I != null ? t.I : F, J = t.J != null ? t.J : H;
    d.push(Q > 0 ? `${fN(F / Q * 1000)} MW / ${fN(F)} GWh` : `${fN(F)} GWh`); if (H) d.push(`od ${H}.`);
    if (I < F - 1e-9) d.push(`faza I ${fN(I)} GWh, ostatak od ${J}.`);
    if (tv(t, 'K') + tv(t, 'L') > 0) d.push(`CAPEX ${f1(tv(t, 'K') + tv(t, 'L'))} mil. EUR`);
  } else if (m.uloga === 'dec') { d.push(`do ${fN(F)} GWh`); if (t.M) d.push(`${f0(t.M)} €/kW`); }
  else if (m.uloga === 'spremnik') {
    const I = t.I != null ? t.I : F, J = t.J != null ? t.J : H;
    d.push(`100 % = ${f0(F)} ${jed(c)} / ${fN(P.sp_snaga)} MW`); d.push(`faza I ${f0(I)} ${jed(c)} ${H}.${J > H ? ` + faza II ${f0(F - I)} ${jed(c)} ${J}.` : ''}`); d.push(`${f1(tv(t, 'L'))} mil. EUR`);
  } else if (m.uloga === 'el_kotao') {
    d.push(`${fN(F)} MW`); d.push(`${f1(tv(t, 'K'))} mil. EUR ${H}.`); d.push(`klizač = planska toplina (100 % = ${f1(F * Q / 1000)} GWh, nije OIE)`); if (U.spremnik) d.push(`traži ${U.spremnik}`);
  } else if (m.uloga === 'hladjenje') { d.push(`100 % = ${fN(F)} ${jed(c)} / ${fN(P.hl_snaga)} MWc`); if (t.M) d.push(`${f0(t.M)} €/kW`); }
  else if (m.uloga === 'pv_zgrade') { d.push(`do ${fN(F)} MWp`); if (t.M) d.push(`${f0(t.M)} €/kW`); }
  else if (m.uloga === 'pv_elektrana') { d.push(`${fN(F)} MWp`); if (H) d.push(`od ${H}.`); if (tv(t, 'K') > 0) d.push(`${f1(tv(t, 'K'))} mil. EUR`); }
  else if (m.uloga === 'el_grijanje') d.push(`100 % = ${fN(F)} GWh u ${GN()}.`);
  else if (m.uloga === 'industrija') { d.push(`${fN(F)} GWh`); if (H) d.push(`od ${H}.`); d.push('izvan bilance centraliziranog sustava'); }
  return d.join(' · ');
}
function buildStatic() {
  const g = M.grad, P = PP('ne'), d0 = PR.d_raspon[0], dMax = PR.d_raspon[1];
  document.title = `${g.naziv} — scenarijski dashboard`;
  $('lbl-grad').textContent = `Plan grijanja i hlađenja · ${g.puni_naziv || g.naziv} · scenarijski dashboard`;
  $('naslov').textContent = SU.naslov || `Scenariji dekarbonizacije grijanja ${YRS[0]}.–${GN()}.`;
  $('map').setAttribute('aria-label', SU.karta_opis || `Karta: ${g.naziv} — postojeća toplinska mreža, zone širenja, trase i lokacije mjera za odabranu godinu`);
  // brzi scenariji
  $('presets').innerHTML = '<span class="lbl">Brzi scenariji</span>' + PRESETS.map(p => `<button class="btn" data-p="${esc(p.kljuc)}" aria-pressed="false"${p.opis ? ` title="${esc(p.opis)}"` : ''}>${esc(p.naziv)}</button>`).join('');
  document.querySelectorAll('#presets .btn').forEach(b => b.addEventListener('click', () => { applyPreset(S, b.dataset.p); syncControls(); requestUpdate(); }));
  // klizači
  const tick = (v, lo, hi, txt) => `<span style="left:${Math.max(0, Math.min(100, (v - lo) / (hi - lo) * 100)).toFixed(1)}%">${esc(txt)}</span>`;
  const ozR = (SU.oznake_r || []).map(([v, t]) => [v, t]);
  const tR = [0, 1, 2, 3, 4].filter(v => !ozR.some(o => Math.abs(o[0] - v) < 0.35)).map(v => [v, String(v)]).concat(ozR).sort((a, b) => a[0] - b[0]);
  $('ticks-r').innerHTML = tR.map(([v, t]) => tick(v, 0, 4, t)).join('');
  $('lbl-prof-n').textContent = `${M.profil.kratko} profil`; $('prof-n').value = M.profil.kratko;
  const inD = $('in-d'); inD.min = d0; inD.max = dMax; inD.step = (dMax - d0) > 40 ? 0.5 : 0.1;
  const ozD = (SU.oznake_isporuke || []).filter(([v]) => v > d0 + (dMax - d0) * 0.12 && v < dMax - (dMax - d0) * 0.12);
  $('ticks-d').innerHTML = [[d0, `danas ${f1(d0)}`]].concat(ozD, [[dMax, `strop ${fN(dMax)}`]]).map(([v, t]) => tick(v, d0, dMax, t)).join('');
  $('lbl-d').textContent = `Isporuka centraliziranog sustava u ${GN()}.`;
  $('in-y').min = YRS[0]; $('in-y').max = GN(); $('in-y').value = S.year;
  // skupine mjera
  Object.keys(POOLS).forEach(pool => { const grp = $('grp-' + pool); if (grp) grp.hidden = !M.mjere.some(m => m.skup === pool); });
  $('blk-prek').hidden = !M.prekidac; if (M.prekidac) $('prek-naziv').textContent = M.prekidac.naziv;
  $('blk-el').hidden = !U.el_grijanje;
  // pretpostavke i potpore
  $('blk-res').hidden = !M.resurs;
  if (M.resurs) {
    $('lbl-res').textContent = `${M.resurs.naziv} (${M.resurs.cts} + ${M.resurs.dec})`;
    $('in-res').innerHTML = ['donja', 'srednja', 'gornja'].map(k => `<option value="${k}">${k} ${fN(P['res_' + k])} GWh</option>`).join('');
  }
  const pg = (SU.plin_godine || [YRS[1], 2030, 2035, 2040, GN()].filter((v, i, a) => v >= YRS[0] && v <= GN() && a.indexOf(v) === i).map(v => [v, v + '.']));
  $('in-plin').innerHTML = pg.map(([v, t]) => `<option value="${v}">${esc(t)}</option>`).join('');
  $('subs').innerHTML = M.potpore.map((kl, q) => { const no = NOS.find(x => x.kljuc === kl); return `<label for="sub-${q}">${esc(no.naziv)} <input type="number" id="sub-${q}" min="0" max="100" step="0.05" value="0"></label>`; }).join('');
  M.potpore.forEach((kl, q) => $('sub-' + q).addEventListener('input', e => { S.potpore[q] = Math.max(0, Math.min(100, +e.target.value || 0)); requestUpdate(); }));
  $('subs-note').textContent = SU.potpore_napomena || 'Intenzitet potpore upisuje se kad bude poznat; dotad 0 % (otvoreno).';
  $('lbl-kontrola').textContent = SU.kontrola_naslov || 'Kontrola naspram Mastera · zadani (ciljni) scenarij · zadržite pokazivač za izvor';
  $('foot').textContent = (SU.izvori ? SU.izvori + ' ' : '') + 'Izbor mjera je godišnja bilanca po LCOH-u (najjeftiniji izvori prvi), pa pojedini izvori mogu odstupati od satnog ili dnevnog dispečinga u Planu — vidi kontrolu. Toplina po zonama širenja je indikativna.';
  $('tab-cts').textContent = 'Centralizirano'; $('tab-dec').hidden = !DEC.length;
  if (EMBED) {
    $('dot-master').className = 'dot'; $('txt-master').textContent = `Master · ${(PR.master && PR.master.spremljen) || ''} · motor v${PR.verzija}`;
    $('chip-master').title = `${(PR.master && PR.master.datoteka) || 'Master'}; parametri izvezeni ${PR.izvezeno || ''}`;
    $('dot-pip').className = 'dot'; $('txt-pip').textContent = 'karta · slojevi grada'; $('btn-pip').hidden = true; $('scn-master').hidden = true;
    $('sub-opis').textContent = 'Objavljena preslika lokalne aplikacije. Brojke računa preglednik po istim pravilima kao Excel motor u Master tablici grada (listovi DB_*), uz dokazano poklapanje s Excelom. Upis scenarija u Master radi lokalna aplikacija.';
    $('scn-lbl').textContent = 'spremljeno u ovom pregledniku'; $('scn-note').textContent = '„Spremi” pamti scenarij u ovom pregledniku. Upis scenarija u Master (list DB_Scenariji) radi lokalna aplikacija.';
  }
}
function buildControls() {
  for (const pool of Object.keys(POOLS)) {
    const host = $('ctl-' + pool); if (!host) continue; host.innerHTML = '';
    CODES.filter(c => MJ[c].skup === pool).forEach(c => {
      const m = MJ[c], id = idOf(c), t = TT(c);
      const modes = POOLS[pool] === 'toggle' ? [['auto', 'Uklj.'], ['isklj', 'Isklj.']] : [['auto', 'Auto'], ['fiks', 'Fiks'], ['isklj', 'Isklj.']];
      const row = document.createElement('div'); row.className = 'mrow'; row.id = 'row-' + id;
      row.innerHTML = `<span class="sw" style="background:var(${colOf(c)})"></span>
        <div class="mname">${esc(c)} · ${esc(m.kratko)}<small id="sub-m-${id}">${esc(subOf(c))}</small></div>
        <span class="lc" id="lc-${id}">${t.E ? f1(t.E) + ' €/MWh' : ''}</span>
        <div class="mctl">
          <span class="seg" role="radiogroup" aria-label="Način za ${esc(m.kratko)}">${modes.map(([v, tx]) => `<input type="radio" name="mode-${id}" id="mode-${id}-${v}" value="${v}"><label for="mode-${id}-${v}">${tx}</label>`).join('')}</span>
          <input type="range" id="pct-${id}" min="0" max="100" step="1" aria-label="Udio za ${esc(m.kratko)}">
          <span class="val" id="val-${id}"></span>
        </div>
        <div class="flag" id="flag-${id}" hidden></div>`;
      host.appendChild(row);
      row.querySelectorAll('input[type=radio]').forEach(inp => inp.addEventListener('change', () => { S.m[c].mode = inp.value; S.preset = null; requestUpdate(); }));
      $('pct-' + id).addEventListener('input', e => { S.m[c].pct = +e.target.value; S.preset = null; requestUpdate(); });
    });
  }
}
function syncControls() {
  $('in-r').value = S.r; $('in-d').value = S.d; $('in-y').value = S.year;
  if (M.resurs) $('in-res').value = S.res;
  const sel = $('in-plin');
  if (![...sel.options].some(o => +o.value === S.plin)) { const o = document.createElement('option'); o.value = S.plin; o.textContent = S.plin + '.'; sel.appendChild(o); }
  sel.value = String(S.plin);
  $('elob-k').checked = S.el === 'konzervativno'; $('elob-n').checked = S.el === 'niskougljično';
  $('prek-ne').checked = S.prek !== 'da'; $('prek-da').checked = S.prek === 'da';
  $('prof-r').checked = S.prof === 'ravnomjerno'; $('prof-n').checked = S.prof !== 'ravnomjerno';
  S.potpore.forEach((v, i) => { const e = $('sub-' + i); if (e) e.value = v; });
  CODES.forEach(c => {
    const id = idOf(c), s = S.m[c], toggle = POOLS[MJ[c].skup] === 'toggle';
    const r = $('mode-' + id + '-' + (toggle && s.mode === 'fiks' ? 'auto' : s.mode)); if (r) r.checked = true;
    const p = $('pct-' + id); if (p) p.value = s.pct;
  });
  syncPresetButtons();
}
function syncPresetButtons() { document.querySelectorAll('#presets .btn').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.p === S.preset))); }

function renderControls() {
  const i = idx(S.year), J = JN(), P = PP(), sp = U.spremnik;
  $('out-r').textContent = f2(S.r) + ' %/god';
  $('hint-r').textContent = `${S.prof === 'ravnomjerno' ? 'Ista stopa svake godine' : `${M.profil.kratko} profil skaliran na prosjek`} · ${GN()}.: obnovljeno ${f1(R.share[J])} % fonda · potreba ${f1(R.Q[J])} GWh`;
  $('out-d').textContent = f1(S.d) + ' GWh';
  $('hint-d').textContent = `${f1(R.D[J] / R.Q[J] * 100)} % potrebe ${GN()}. preko centraliziranog sustava · proizvodnja ${f1(R.P[J])} GWh`;
  if (M.prekidac) $('hint-prek').textContent = S.prek === 'da' ? (M.prekidac.opis_da || `Vrijedi od ${P.prekidac_godina}.`) : (M.prekidac.opis_ne || '');
  CODES.forEach(c => {
    const id = idOf(c), s = S.m[c], m = MJ[c], t = TT(c), off = s.mode === 'isklj';
    let txt = 'isklj.';
    if (!off) {
      if (m.uloga === 'cts' || m.uloga === 'dec') txt = `${f1(rA(c, i))} / ${f1(s.pct / 100 * tv(t, 'F'))}`;
      else if (m.uloga === 'spremnik') txt = `${f0(s.pct / 100 * tv(t, 'F'))} ${jed(c)}`;
      else if (m.uloga === 'el_kotao') txt = s.pct > 0 ? `${f1(R.a_ek[i])} GWh` : 'bez topline';
      else if (m.uloga === 'hladjenje') txt = `${f1(R.hl[i])} ${jed(c)}`;
      else if (m.uloga === 'industrija') txt = `${f1(R.h_ind[i])} GWh`;
      else if (m.uloga === 'el_grijanje') txt = `${f1(R.elT[i])} GWh`;
      else txt = `${f1(s.pct / 100 * tv(t, 'F'))} MWp`;
    }
    $('val-' + id).textContent = txt;
    $('pct-' + id).disabled = off || (m.uloga === 'el_grijanje' && S.el === 'konzervativno');
    $('row-' + id).classList.toggle('off', off);
    $('sub-m-' + id).textContent = subOf(c);
    $('lc-' + id).textContent = t.E ? f1(t.E) + ' €/MWh' : '';
    let msg = '';
    if (M.resurs && c === M.resurs.dec && R.resCut && R.resCut[i] > 0.05) msg = `${M.resurs.naziv}: ${M.resurs.cts} + ${M.resurs.dec} ≤ ${f1(P['res_' + S.res])} GWh — odrezano ${f1(R.resCut[i])} GWh`;
    if (m.uloga === 'cts' && s.mode === 'fiks' && overC(i) > 0.05) msg = `Fiksirane mjere premašuju potrebu centraliziranog sustava za ${f1(overC(i))} GWh — skalirano`;
    if (m.uloga === 'dec' && s.mode === 'fiks' && overD(i) > 0.05) msg = `Fiksirane mjere premašuju potrebu za ${f1(overD(i))} GWh — skalirano`;
    if (m.uvjet_prekidac && !off && S.prek !== 'da') msg = `Traži: ${M.prekidac.naziv} — uključite prekidač ispod; dotad 0 GWh`;
    if (m.uloga === 'el_kotao' && !off) msg = (sp && (S.m[sp].mode === 'isklj' || S.m[sp].pct <= 0)) ? `Traži spremnik ${sp} — bez njega nema pogona`
      : s.pct <= 0 ? `Mjera fleksibilnosti bez planske proizvodnje topline${P.ek_prihod > 0 ? `; prihod ${f2(P.ek_prihod)} mil. EUR/god od ${P.ek_prihod_od}. umanjuje LCOH` : ''}`
      : `Toplina električnog kotla nije OIE: udio OIE u centraliziranom sustavu ${S.year}. ${f1(R.shareC[i])} %${R.stat[i] === 'NE' ? ' → status učinkovitog sustava NE' : ''}`;
    if (!msg && m.upozorenje && !off && (MJ[c].kljucevi.a ? rA(c, i) > 0.01 : true)) msg = m.upozorenje;
    const fl = $('flag-' + id); fl.hidden = !msg; fl.textContent = msg;
  });
  if (U.el_grijanje) $('hint-el').textContent = S.el === 'konzervativno' ? 'Ne računa se kao pokriveno; zamjenjuju ga OIE mjere.' : `Računa se kao niskougljično: ${f1(R.elC[i])} GWh u ${S.year}.`;
  $('out-y').textContent = S.year;
  ['map-year-t', 'kp-y', 'cx-y', 'mr-y', 'tb-y'].forEach(k => $(k).textContent = S.year + '.');
}
const javneKlase = () => ['grad', 'operator', 'drugi', 'komunalno'].filter(k => NOS.some(x => x.kljuc === k));
const cK = (kl, i, r = R) => { const no = NOS.find(x => x.kljuc === kl); return no && r['c_' + no.kr] ? r['c_' + no.kr][i] : 0; };
function renderKPIs() {
  const i = idx(S.year), Q = R.Q[i], gap = R.gap[i], nEk = R.n_ek ? R.n_ek[i] : 0, real = Math.max(0, gap - nEk), final = S.year === GN(), P = PP();
  const ek = U.el_kotao, hl = U.hladjenje, ind = U.industrija, onlyEk = gap >= 0.5 && real < 0.5;
  $('hero').className = 'hero ' + (gap < 0.5 ? 'ok' : (final && !onlyEk) ? 'bad' : '');
  $('hero-l').textContent = `Pokrivenost potrebe za grijanjem OIE-om · ${S.year}.`;
  $('hero-n').textContent = gap < 0.5 ? '≈ 100 %' : f1(R.covP[i]) + ' %';
  $('hero-s').innerHTML = gap < 0.5 ? '<span aria-hidden="true">●</span> Potreba u potpunosti pokrivena bez fosilnih goriva'
    : onlyEk ? `Ostatak ${f1(nEk)} GWh daje električni kotao ${esc(ek)} — ta toplina nije OIE`
    : final ? `<span aria-hidden="true">▲</span> Nedostaje ${f1(real)} GWh${nEk > 0.05 ? ` (uz ${f1(nEk)} GWh iz ${esc(ek)})` : ''} — scenarij nije izvediv s odabranim mjerama`
    : `${f1(real)} GWh još na postojećim sustavima (fosilna goriva, stara ložišta, električno grijanje)${nEk > 0.05 ? ` · ${esc(ek)} ${f1(nEk)} GWh` : ''}`;
  const fm = R.firm[i], pk = R.peak[i], rez = SU.rezerva_naziv || 'rezervni kotlovi';
  const tiles = [
    {k: 'Potreba za grijanjem', v: f1(Q), u: 'GWh', d: `ušteda obnovom ${f1(P.q0 - Q)} GWh`},
    {k: 'Isporuka centraliziranog sustava', v: f1(R.D[i]), u: 'GWh', d: `${f1(R.D[i] / Q * 100)} % potrebe`},
    {k: 'Sistemski LCOH centraliziranog sustava', v: R.lcoh[i] ? f1(R.lcoh[i]) : '—', u: '€/MWh', d: 'proizvodnja, bez potpora (metoda Mastera)'},
    {k: 'Udio OIE i otpadne topline u centraliziranom sustavu', v: f1(R.shareC[i]), u: '%', d: `učinkoviti sustav: prag ${R.thr[i]} % → ${R.stat[i]}${ek && R.a_ek[i] > 0.01 ? ` · ${ek} nije OIE` : ''}`, crit: R.stat[i] === 'NE'},
    {k: 'Nepokriveno u centraliziranom sustavu', v: f1(R.unC[i]), u: 'GWh', d: R.gas[i] > 0.05 ? `plin (vršno) ${f1(R.gas[i])} GWh` : 'bez fosilnog plina', crit: R.unC[i] > 0.05},
    {k: 'Čvrsta snaga / vrh', v: `${f0(fm)} / ${f0(pk)}`, u: 'MW', d: fm >= pk ? 'OIE pokrivaju zimski vrh' : `manjak ${f0(pk - fm)} MW${R.mw_sp ? ` · spremnik ${f0(R.mw_sp[i])} MW (nije čvrsta snaga)` : ''} · ${rez} ${f0(P.snaga_rezerve)} MW`, meter: [fm, pk], crit: fm < pk},
    {k: 'El. energija dizalica topline', v: f1(R.elHP[i]), u: 'GWh', d: [R.pvG ? `lokalni fotonapon ${f1(R.pvG[i])} GWh = ${f0(R.pvS[i])} %` : '', hl ? `hlađenje ${f1(R.el_hl[i])} GWh` : '', ek && R.el_ek[i] > 0.01 ? `${ek} ${f1(R.el_ek[i])} GWh` : ''].filter(Boolean).join(' · ') || 'grijanje, godišnja energija'}
  ];
  if (hl) tiles.push({k: `Hlađenje — ${hl} ${MJ[hl].kratko}`, v: f1(R.hl[i]), u: 'GWh', d: `${f0(R.hl_p[i])} % potrebe od ${f1(R.cool[i])} GWh · ${f0(R.mw_hl[i])} MWc`});
  (SU.plocice || []).forEach(p => {
    const v = (p.zbroj || []).reduce((s, k) => s + (R[k] ? R[k][i] : 0), 0);
    tiles.push({k: p.naziv, v: f1(v), u: p.jedinica || '', d: String(p.opis || '').replace(/\{([A-Za-z0-9_]+)\}/g, (q, k) => R[k] ? f2(R[k][i]) : '—')});
  });
  if (ind) tiles.push({k: `Industrija — ${ind} ${MJ[ind].kratko}`, v: f1(R.h_ind[i]), u: 'GWh', d: `toplina za industriju, izvan bilance centraliziranog sustava · el. ${f1(R.el_ind[i])} GWh · ${f1(R.mw_ind[i])} MWth`});
  $('tiles').innerHTML = tiles.map(t => `<div class="tile${t.crit ? ' crit' : ''}"><div class="k">${esc(t.k)}</div><div class="v">${t.v}<small>${t.u}</small></div>${t.meter ? `<div class="meter" aria-hidden="true"><i style="width:${Math.min(100, t.meter[0] / Math.max(t.meter[0], t.meter[1], 1) * 100)}%"></i><b style="left:${Math.min(99, t.meter[1] / Math.max(t.meter[0], t.meter[1], 1) * 100 - 1)}%"></b></div>` : ''}<div class="d">${esc(t.d)}</div></div>`).join('');
  const tot = R.c_tot[i], jav = javneKlase().reduce((s, k) => s + cK(k, i), 0), bld = cK('grad', i) + cK('privatno_zgrade', i), oie = tot - bld;
  $('cx-heads').innerHTML = [['Grad i javne tvrtke', jav], ['Zgradarstvo (obnova)', bld], ['OIE (centralizirano, dec., fotonapon, industrija)', oie]].map(([k, v]) => `<div class="head3"><div class="k">${k}</div><div class="v">${f1(v)}</div></div>`).join('');
  let html = RED_NOSITELJA.filter(k => NOS.some(x => x.kljuc === k)).map(k => {
    const no = NOS.find(x => x.kljuc === k), c = BOJA_NOSITELJA[k], v = cK(k, i);
    const s = k === 'operator' ? `izvori ${f1(v - R.k_net[i])} · mreža ${f1(R.k_net[i])}` : '';
    return `<div class="orow"><i class="lsq" style="${c ? `background:var(${c})` : 'border:1px dashed var(--ink-3)'}"></i><span>${esc(no.naziv)}</span><span class="n">${f1(v)}</span>${s ? `<span class="s">${s}</span>` : ''}</div>`;
  }).join('');
  html += `<div class="bar" aria-hidden="true"><i style="width:${jav / (tot || 1) * 100}%;background:var(--o2)"></i><i style="width:${(tot - jav) / (tot || 1) * 100}%;background:var(--o5)"></i></div>`;
  html += `<div class="orow" style="border-top:1px solid var(--line);margin-top:4px;padding-top:6px"><i></i><span><b>Ukupno</b> · javno ${f0(jav / (tot || 1) * 100)} % / privatno ${f0((tot - jav) / (tot || 1) * 100)} %</span><span class="n">${f1(tot)}</span></div>`;
  html += `<div class="orow"><i></i><span>od toga potpore (sloj potpora)</span><span class="n">${f1(R.s_tot[i])}</span></div>`;
  const rz = M.rizik;
  if (rz && rz.mjera && MJ[rz.mjera] && Math.max(...(R[MJ[rz.mjera].kljucevi.a] || [0])) > 0.01)
    html += `<div class="risk">${esc(String(rz.tekst || rz.naziv).replace(/\{(trosak_min|trosak_max|gubitak_min|gubitak_max)\}/g, (q, k) => f1(P['rz_' + k])))}</div>`;
  $('cx-owners').innerHTML = html;
}

/* ---------------- karta ---------------- */
function el(tag, attrs, parent) { const e = document.createElementNS('http://www.w3.org/2000/svg', tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (parent) parent.appendChild(e); return e; }
let mapRefs = {};
/* zone širenja i redoslijed priključenja: iz definicije grada (SUCELJE.zone) ili, ako ih ondje nema, iz karte (zone s toplinom g) */
const ZONE = () => (SU.zone && SU.zone.length) ? SU.zone : [...((MAP && MAP.zones) || []), ...((MAP && MAP.zones_s4) || [])].filter(zn => typeof zn.g === 'number' && zn.g > 0).map(zn => ({id: zn.id, g: zn.g, uvjet: zn.uvjet || null}));
const mjereTocke = pt => (pt.mjere || String(pt.id || '').split('+').map(s => s.trim())).filter(c => MJ[c]);
function buildMap() {
  const svg = $('map'); svg.innerHTML = ''; svg.setAttribute('viewBox', `0 0 ${MAP.W} ${MAP.H}`);
  const defs = el('defs', {}, svg), nss = {'vector-effect': 'non-scaling-stroke'};
  [['hN', '--natura'], ['hH', '--herit'], ['hM', '--mil']].forEach(([id, c]) => { const p = el('pattern', {id, width: 7, height: 7, patternUnits: 'userSpaceOnUse', patternTransform: 'rotate(45)', 'data-rot': 45}, defs); el('line', {x1: 0, y1: 0, x2: 0, y2: 7, stroke: `var(${c})`, 'stroke-width': 2, 'stroke-opacity': .55}, p); });
  // #mz se zumira i pomiče (karta_pp.js); #hud (mjerilo, sjever) ostaje na mjestu
  const mz = el('g', {id: 'mz'}, svg), gPod = el('g', {id: 'g-pod'}, mz), gOsm = el('g', {id: 'g-osm'}, mz);
  if (MAP.roads) el('path', {d: MAP.roads, fill: 'none', stroke: 'var(--road)', 'stroke-width': 1.6, 'stroke-linejoin': 'round', ...nss}, gOsm);
  (MAP.rivers || []).forEach(r => el('path', {d: r.d, fill: 'none', stroke: 'var(--river)', 'stroke-width': r.w || 5, 'stroke-linecap': 'round', 'stroke-linejoin': 'round', ...nss}, gOsm));
  const gPP = el('g', {id: 'g-pp'}, mz), gL5 = el('g', {id: 'g-l5'}, mz);
  const vrsta = c => c.vrsta || (/natura|priroda/i.test(c.id) ? 'priroda' : /vojn/i.test(c.id) ? 'vojno' : 'bastina');
  const uzorak = {priroda: ['hN', '--natura'], vojno: ['hM', '--mil'], bastina: ['hH', '--herit']};
  (MAP.constr || []).forEach(c => { const [pid, col] = uzorak[vrsta(c)] || uzorak.bastina; const p = el('path', {d: c.d, fill: `url(#${pid})`, stroke: `var(${col})`, 'stroke-width': 1, 'stroke-opacity': .6, 'fill-rule': 'evenodd', ...nss}, gL5); p.dataset.tip = `<b>${esc(c.id)}</b><br>${esc(c.opis || 'Pojednostavljeni sloj ograničenja')}`; });
  mapRefs.zones = {};
  const gZone = el('g', {id: 'g-zone'}, mz);
  [...(MAP.zones || []), ...(MAP.zones_s4 || [])].forEach(zn => { const p = el('path', {d: zn.d, 'fill-rule': 'evenodd', stroke: 'var(--zone)', 'stroke-width': 1.4, fill: 'var(--zone)', ...nss}, gZone); mapRefs.zones[zn.id] = {p, ha: zn.ha}; });
  const gOgr = el('g', {id: 'g-ogr'}, mz);
  const src = (MAP.izvor && MAP.izvor.slojevi) || {};
  if (MAP.net) el('path', {d: MAP.net, fill: 'none', stroke: 'var(--net)', 'stroke-width': 1.7, 'stroke-linecap': 'round', 'stroke-linejoin': 'round', ...nss}, el('g', {id: 'g-net'}, mz)).dataset.tip = `<b>Postojeća toplinska mreža</b><br>trasa ${f1(MAP.net_km || 0)} km · izvor: ${src.net === 'GIS' ? 'GIS poslužitelj' : 'lokalni sloj'}`;
  else el('g', {id: 'g-net'}, mz);
  mapRefs.routes = {};
  const gRoute = el('g', {id: 'g-route'}, mz);
  (MAP.routes || []).forEach(r => { const p = el('path', {d: r.d, fill: 'none', 'stroke-linecap': 'round', 'stroke-linejoin': 'round', ...nss}, gRoute); mapRefs.routes[r.id] = {p, km: r.km, ind: r.indikativno}; });
  mapRefs.pts = [];
  const gl = el('g', {id: 'g-pts'}, mz);
  (MAP.pts || []).forEach(pt => {
    const x = pt.x + (pt.dx || 0), y = pt.y + (pt.dy || 0), g = el('g', {}, gl);
    const c = el('circle', {cx: x, cy: y, r: 6, 'stroke-width': 2}, g);
    const t = el('text', {x: x + 10, y: y + 4, 'font-size': 13, 'font-family': 'IBM Plex Sans Condensed, Arial Narrow, sans-serif', 'font-weight': 600, fill: 'var(--ink)', stroke: 'var(--map-bg)', 'stroke-width': 3.5, 'paint-order': 'stroke'}, g);
    t.textContent = pt.oznaka != null ? pt.oznaka : String(pt.id || '').replace(/\s*\+\s*/g, '+');
    mapRefs.pts.push({g, c, t, x, y, naziv: pt.naziv || '', mjere: mjereTocke(pt), pom: pt.vrsta === 'pomocna', udio: pt.udio || 1, napomena: pt.napomena || ''});
  });
  const hud = el('g', {id: 'hud'}, svg);
  if (typeof KPP === 'undefined') {
    const sb = el('g', {transform: `translate(24 ${MAP.H - 30})`}, hud), km = 1000 / MAP.scale_m_per_px;
    el('rect', {x: 0, y: 0, width: km, height: 6, fill: 'var(--ink)'}, sb); el('rect', {x: km, y: 0, width: km, height: 6, fill: 'var(--surface)', stroke: 'var(--ink)', 'stroke-width': 1}, sb);
    [['0', 0], ['1', km], ['2 km', 2 * km]].forEach(([s, x]) => { el('text', {x, y: -5, 'font-size': 12, 'text-anchor': 'middle', fill: 'var(--ink-2)', 'font-family': 'IBM Plex Mono, monospace'}, sb).textContent = s; });
  }
  const na = el('g', {transform: `translate(${MAP.W - 36} 44)`}, hud);
  el('path', {d: 'M0,-22 L9,6 L0,0 L-9,6 Z', fill: 'var(--ink)'}, na);
  el('text', {x: 0, y: 22, 'font-size': 13, 'text-anchor': 'middle', fill: 'var(--ink)', 'font-family': 'IBM Plex Sans Condensed, sans-serif', 'font-weight': 600}, na).textContent = 'S';
  if (typeof KPP !== 'undefined') KPP.attach({svg, mz, gPod, gPP, gOgr, hud, W: MAP.W, H: MAP.H, mPoPx: MAP.scale_m_per_px, markers: () => mapRefs.pts});
}
function mapTooltips() {
  const svg = $('map'), tip = $('tip'), wrap = $('mapwrap');
  svg.addEventListener('mousemove', e => {
    let html = '';
    if (typeof KPP !== 'undefined' && KPP.stanje.overlay) {
      // u preklopu: sva ograničenja ispod pokazivača, ne samo gornje
      const seen = new Set(), tips = [];
      document.elementsFromPoint(e.clientX, e.clientY).forEach(x => { const h = x.closest && x.closest('[data-tip]'); if (h && svg.contains(h) && !seen.has(h)) { seen.add(h); tips.push(h.dataset.tip); } });
      html = tips.slice(0, 6).join('<hr>') + (tips.length > 6 ? `<hr>… i još ${tips.length - 6}` : '');
    } else { const t = e.target.closest('[data-tip]'); if (t) html = t.dataset.tip; }
    if (!html) { tip.hidden = true; return; }
    tip.innerHTML = html; tip.hidden = false;
    const b = wrap.getBoundingClientRect(), w = tip.offsetWidth || 280, h = tip.offsetHeight || 60;
    let x = e.clientX - b.left + 14, y = e.clientY - b.top + 14;
    if (x + w > b.width) x = e.clientX - b.left - w - 14;
    if (y + h > b.height) y = Math.max(4, e.clientY - b.top - h - 14);
    tip.style.left = x + 'px'; tip.style.top = y + 'px';
  });
  svg.addEventListener('mouseleave', () => tip.hidden = true);
}
function stylePt(p, on, a, col) {
  p.c.setAttribute('r', on ? (5 + 2.1 * Math.sqrt(a)).toFixed(1) : 6); p.c.setAttribute('fill', on ? `var(${col})` : 'var(--map-bg)');
  p.c.setAttribute('stroke', on ? 'var(--map-bg)' : 'var(--ink-3)'); p.c.setAttribute('stroke-dasharray', on ? 'none' : '2 2'); p.t.setAttribute('fill', on ? 'var(--ink)' : 'var(--ink-3)');
}
function redakTocke(c, i, udio) {
  const m = MJ[c], s = S.m[c], t = TT(c), off = s.mode === 'isklj', ime = `${esc(c)} ${esc(m.kratko)}`;
  if (m.uloga === 'spremnik') return off ? `${ime}: isključeno` : `${ime}: ${f0(sto2(t, s.pct, S.year))} od ${f0(s.pct / 100 * tv(t, 'F'))} ${jed(c)} u ${S.year}.`;
  if (m.uloga === 'el_kotao') return off ? '' : R.a_ek[i] > 0.01 ? `${ime}: ${fN(tv(t, 'F'))} MW · ${f1(R.a_ek[i])} GWh (nije OIE)` : R.k_ek[i] > 0 ? `${ime}: ${fN(tv(t, 'F'))} MW, bez planske topline` : '';
  if (m.uloga === 'pv_elektrana' || m.uloga === 'pv_zgrade') return off ? '' : `${ime}: ${f1(s.pct / 100 * tv(t, 'F'))} MWp`;
  if (m.uloga === 'el_grijanje') return '';
  const a = rA(c, i) * udio;
  return a > 0.01 ? `${ime}: ${f1(a)} ${m.uloga === 'hladjenje' ? jed(c) : 'GWh'}${rMW(c, i) ? ` · ${f1(rMW(c, i) * udio)} MW` : ''}` : off ? `${ime}: isključeno u scenariju` : `${ime}: raspoloživo, nije angažirano`;
}
function renderMap() {
  if (!MAP) return;
  const i = idx(S.year), exp = Math.max(0, R.D[i] - PP().d0 - 0.05);
  let cum = 0, zoneHa = 0, zoneG = 0;
  ZONE().forEach(zn => {
    const ref = mapRefs.zones[zn.id]; if (!ref) return;
    const uv = zn.uvjet && MJ[zn.uvjet] ? zn.uvjet : null;
    const eligible = !uv || rA(uv, i) > 0.01 || rCX(uv, i) > 0;
    let frac = 0; if (eligible) { frac = Math.max(0, Math.min(1, (exp - cum) / zn.g)); cum += zn.g; }
    ref.p.setAttribute('fill-opacity', frac > 0 ? (0.12 + 0.33 * frac).toFixed(2) : '0.02');
    ref.p.setAttribute('stroke-dasharray', frac > 0 ? 'none' : '5 4'); ref.p.setAttribute('stroke-opacity', frac > 0 ? '0.9' : '0.55');
    ref.p.dataset.tip = `<b>${esc(zn.id)}</b><br>${frac > 0 ? `priključeno ${f0(frac * 100)} % · ≈ ${f1(frac * zn.g)} GWh` : eligible ? 'još nije priključeno' : `uvjet: mjera ${esc(uv)}`}<br>${f1(ref.ha || 0)} ha · toplina zone indikativno ${f1(zn.g)} GWh`;
    if (frac > 0) { zoneHa += (ref.ha || 0) * frac; zoneG += frac * zn.g; }
  });
  Object.entries(mapRefs.zones).forEach(([id, ref]) => { if (!ZONE().some(zn => zn.id === id)) { ref.p.setAttribute('fill-opacity', '0.04'); ref.p.setAttribute('stroke-dasharray', '5 4'); ref.p.dataset.tip = `<b>${esc(id)}</b><br>${f1(ref.ha || 0)} ha`; } });
  let routeKm = 0;
  Object.entries(mapRefs.routes).forEach(([id, r]) => {
    const on = !!MJ[id] && rA(id, i) > 0.01;
    r.p.setAttribute('stroke', on ? `var(${colOf(id)})` : 'var(--ink-3)'); r.p.setAttribute('stroke-width', on ? 4.5 : 2);
    r.p.setAttribute('stroke-dasharray', on ? 'none' : '7 5'); r.p.setAttribute('stroke-opacity', on ? 1 : .7);
    r.p.dataset.tip = `<b>Trasa ${esc(id)}</b> · ${f2(r.km || 0)} km${r.ind ? ' (indikativno, najkraći spoj)' : ''}<br>${on ? 'aktivna u ' + S.year + '.' : 'mjera neaktivna'}`;
    if (on) routeKm += r.km || 0;
  });
  mapRefs.pts.forEach(p => {
    const prim = p.mjere.find(c => MJ[c].kljucevi.a) || p.mjere[0];
    const a = prim ? rA(prim, i) * p.udio : 0, on = a > 0.01;
    if (p.pom || !prim) {
      p.c.setAttribute('r', 4.5); p.c.setAttribute('fill', on ? `var(${colOf(prim)})` : 'var(--map-bg)'); p.c.setAttribute('stroke', on ? 'var(--map-bg)' : 'var(--ink-3)');
      p.c.setAttribute('stroke-dasharray', '2 2'); p.t.setAttribute('fill', 'var(--ink-3)'); p.t.setAttribute('font-size', 11);
    } else stylePt(p, on, a, colOf(prim));
    const redci = p.pom ? [] : p.mjere.map(c => redakTocke(c, i, p.udio)).filter(Boolean);
    p.g.dataset.tip = `<b>${esc(p.naziv)}</b>${redci.length ? '<br>' + redci.join('<br>') : ''}${p.napomena ? '<br>' + esc(p.napomena) : ''}`;
  });
  const src = (MAP.izvor && MAP.izvor.slojevi) || {};
  const nGis = Object.values(src).filter(v => v === 'GIS').length;
  $('map-stats').innerHTML = `<span>Nove trase <b>${f2(routeKm)} km</b></span><span>Priključene zone <b>${f0(zoneHa)} ha</b> · <b>${f1(zoneG)} GWh</b></span><span>Mreža do ${S.year}. <b>${f1(R.k_net[i])} mil. EUR</b></span><span>Decentralizirano <b>${f1(R.resD[i])} GWh</b></span><span>Slojevi: <b>${MAP.prazno ? 'karta grada još nije pripremljena' : nGis ? `${nGis}/6 s GIS poslužitelja${MAP.izvor.osvjezeno ? ' (' + MAP.izvor.osvjezeno + ')' : ''}` : 'lokalni'}</b></span>`;
}

/* ---------------- grafovi ---------------- */
function series(key) {
  const red = (zadani, svi) => { const o = (zadani || []).filter(c => svi.includes(c)); svi.forEach(c => { if (!o.includes(c)) o.push(c); }); return o; };
  if (key === 'cts') {
    const s = red(SU.graf_cts, CTS).map(c => [c, MJ[c].kratko, colOf(c)]);
    if (U.el_kotao) s.push([U.el_kotao, `${MJ[U.el_kotao].kratko} (nije OIE)`, colOf(U.el_kotao)]);
    return s.concat([['GAS', 'Plin (fosilni)', '--gas'], ['UN', 'Nepokriveno', null]]);
  }
  if (key === 'dec') {
    const s = red(SU.graf_dec, DEC).map(c => [c, MJ[c].kratko, colOf(c)]);
    if (U.el_grijanje) s.push(['ELC', 'El. grijanje (niskougljično)', '--gas']);
    return s.concat([['UN', 'Postojeći sustavi / jaz', null]]);
  }
  const imaMjera = kl => M.mjere.some(m => m.nositelj === kl);
  return RED_NOSITELJA.filter(k => NOS.some(x => x.kljuc === k) && BOJA_NOSITELJA[k] && (!['drugi', 'komunalno'].includes(k) || imaMjera(k)))
    .map(k => { const no = NOS.find(x => x.kljuc === k); return [k, no.kratko || no.naziv, BOJA_NOSITELJA[k]]; });
}
function sData(key, id, r = R) {
  if (key === 'cts') return id === 'GAS' ? r.gas : id === 'UN' ? r.unC : r[MJ[id].kljucevi.a];
  if (key === 'dec') return id === 'UN' ? r.unD : id === 'ELC' ? r.elC : r[MJ[id].kljucevi.a];
  return r['c_' + NOS.find(x => x.kljuc === id).kr];
}
function makeChart(key, cid) {
  const ink3 = tok('--ink-3'), grid = tok('--grid'), surf = tok('--surface');
  const ds = series(key).map(([id, label, col], k) => ({label, _id: id, data: sData(key, id).map(v => +v.toFixed(2)), borderColor: surf, borderWidth: 1.5,
    backgroundColor: col ? hexA(tok(col), 0.86) : hatch(ink3, surf), fill: k === 0 ? 'origin' : '-1', pointRadius: 0, pointHoverRadius: 0, tension: 0}));
  return new Chart($(cid), {type: 'line', data: {labels: YRS, datasets: ds},
    options: {responsive: true, maintainAspectRatio: false, animation: false, interaction: {mode: 'index', intersect: false},
      plugins: {legend: {display: false}, tooltip: {filter: it => Math.abs(it.parsed.y) > 0.05, callbacks: {title: it => it[0].label + '.', label: c => ` ${c.dataset.label}: ${f1(c.parsed.y)} ${key === 'inv' ? 'mil. EUR' : 'GWh'}`}}},
      scales: {x: {grid: {display: false}, border: {color: tok('--line-2')}, ticks: {color: ink3, maxRotation: 0, autoSkip: false, callback: (v, i) => (YRS[i] - YRS[0]) % 4 === 0 ? YRS[i] : ''}},
        y: {stacked: true, beginAtZero: true, grid: {color: grid}, border: {display: false}, ticks: {color: ink3, callback: v => f0(v)}}}}});
}
function legendHTML(key) {
  const i = idx(S.year);
  return series(key).map(([id, label, col]) => {
    const d = sData(key, id), v = d[i];
    // rezervne mjere (u ciljnom scenariju isključene) i električni kotao u legendi samo kad proizvode
    if (key !== 'inv' && MJ[id] && (PR.zadano.m[id].mode === 'isklj' || MJ[id].uloga === 'el_kotao') && Math.max(...d) < 0.01) return '';
    const sw = col ? `background:var(${col})` : 'background:repeating-linear-gradient(45deg,var(--ink-3) 0 1.5px,transparent 1.5px 4px);border:1px solid var(--ink-3)';
    return `<span><i class="lsq" style="${sw}"></i>${esc(label)} <b style="font:500 11px var(--f-mono);color:var(--ink)">${f1(v)}</b></span>`;
  }).join('');
}
function renderCharts(rebuild) {
  for (const [key, cid] of [['cts', 'ch-cts'], ['dec', 'ch-dec'], ['inv', 'ch-inv']]) {
    if (key === 'dec' && !DEC.length && !U.el_grijanje) { $('sm-dec').hidden = true; continue; }
    $('lg-' + key).innerHTML = legendHTML(key);
    if (!HAS_CHART) { $(cid).parentElement.innerHTML = '<div class="nochart">Grafovi se nisu učitali (Chart.js). Brojke su u legendi i tablicama.</div>'; continue; }
    if (rebuild || !charts[key]) { if (charts[key]) charts[key].destroy(); charts[key] = makeChart(key, cid); }
    else { charts[key].data.datasets.forEach(d => d.data = sData(key, d._id).map(v => +v.toFixed(2))); charts[key].update('none'); }
  }
}
function renderMerit() {
  const svg = $('merit'); svg.innerHTML = '';
  const i = idx(S.year), pool = S.pool, W = 640, H = 330, ml = 44, mr = 12, mt = 24, mb = 36, pw = W - ml - mr, ph = H - mt - mb, ek = U.el_kotao;
  const keys = pool === 'cts' ? CTS : DEC;
  let items = keys.map(k => ({id: k, name: MJ[k].kratko, col: colOf(k), cap: R['cap_' + MJ[k].k][i], a: rA(k, i), l: tv(TT(k), 'E'), fx: S.m[k].mode === 'fiks'})).filter(x => x.cap > 0.05);
  items.sort((a, b) => (b.fx - a.fx) || (a.l - b.l));
  if (pool === 'cts' && ek && R.a_ek[i] > 0.05) items.unshift({id: ek, name: `${MJ[ek].kratko} (nije OIE, prvi u redu)`, col: colOf(ek), cap: R.a_ek[i], a: R.a_ek[i], l: Math.max(0, tv(TT(ek), 'E')), fx: true});
  if (pool === 'cts' && R.gas[i] > 0.05) items.push({id: 'Plin', name: SU.plin_naziv || 'Plin (fosilni)', col: '--gas', cap: R.gas[i], a: R.gas[i], l: PP().trosak_plina, fx: false});
  const dem = pool === 'cts' ? R.P[i] : R.decR[i];
  const tot = items.reduce((s, x) => s + x.cap, 0), xMax = Math.max(tot, dem) * 1.06 || 10, yMax = Math.max(150, Math.ceil(Math.max(0, ...items.map(x => x.l)) / 25) * 25);
  const X = v => ml + v / xMax * pw, Y = v => mt + ph - Math.min(v, yMax) / yMax * ph;
  for (let v = 0; v <= yMax; v += (yMax > 200 ? 50 : 25)) { el('line', {x1: ml, x2: W - mr, y1: Y(v), y2: Y(v), stroke: 'var(--grid)', 'stroke-width': 1}, svg); el('text', {x: ml - 6, y: Y(v) + 4, 'text-anchor': 'end', 'font-size': 11, fill: 'var(--ink-3)', 'font-family': 'IBM Plex Mono, monospace'}, svg).textContent = v; }
  const stepX = xMax > 250 ? 50 : xMax > 120 ? 25 : xMax > 50 ? 10 : 5;
  for (let v = 0; v <= xMax; v += stepX) el('text', {x: X(v), y: H - mb + 16, 'text-anchor': 'middle', 'font-size': 11, fill: 'var(--ink-3)', 'font-family': 'IBM Plex Mono, monospace'}, svg).textContent = v;
  el('text', {x: W - mr, y: H - 4, 'text-anchor': 'end', 'font-size': 11, fill: 'var(--ink-3)'}, svg).textContent = 'kumulativno GWh/god';
  el('text', {x: 4, y: 12, 'font-size': 11, fill: 'var(--ink-3)'}, svg).textContent = '€/MWh';
  el('line', {x1: ml, x2: W - mr, y1: Y(0), y2: Y(0), stroke: 'var(--line-2)', 'stroke-width': 1}, svg);
  let cx = 0;
  items.forEach(x => {
    const x0 = X(cx), wC = X(cx + x.cap) - x0, wA = X(cx + x.a) - x0, gap = wC > 4 ? 1 : 0, g = el('g', {}, svg);
    el('rect', {x: x0 + gap, y: Y(x.l), width: Math.max(0.5, wC - 2 * gap), height: Y(0) - Y(x.l), fill: `var(${x.col})`, 'fill-opacity': 0.2, rx: 2}, g);
    if (wA > 0.3) el('rect', {x: x0 + gap, y: Y(x.l), width: Math.max(0.5, wA - 2 * gap), height: Y(0) - Y(x.l), fill: `var(${x.col})`, 'fill-opacity': 0.9, rx: 2}, g);
    el('title', {}, g).textContent = `${x.name}${x.fx ? ' (fiksirano)' : ''}: ${f1(x.a)} od ${f1(x.cap)} GWh · LCOH ${f1(x.l)} €/MWh`;
    if (wC > 30) el('text', {x: x0 + wC / 2, y: Y(x.l) - 5, 'text-anchor': 'middle', 'font-size': 11.5, 'font-weight': 600, fill: 'var(--ink)', 'font-family': 'IBM Plex Sans Condensed, sans-serif'}, g).textContent = (x.fx ? '▪ ' : '') + x.id;
    cx += x.cap;
  });
  const xd = X(dem), right = xd > W - 160;
  el('line', {x1: xd, x2: xd, y1: mt - 8, y2: Y(0), stroke: 'var(--ink)', 'stroke-width': 1.5}, svg);
  el('text', {x: xd + (right ? -6 : 6), y: mt - 10, 'text-anchor': right ? 'end' : 'start', 'font-size': 11.5, 'font-weight': 600, fill: 'var(--ink)'}, svg).textContent = `potreba ${f1(dem)} GWh`;
  if (tot < dem - 0.05) {
    el('rect', {x: X(tot), y: mt, width: xd - X(tot), height: ph, fill: 'var(--crit)', 'fill-opacity': 0.08}, svg);
    el('text', {x: (X(tot) + xd) / 2, y: mt + 16, 'text-anchor': 'middle', 'font-size': 11.5, 'font-weight': 600, fill: 'var(--crit-ink)'}, svg).textContent = `manjak ${f1(dem - tot)}`;
  }
}
function renderTable() {
  const i = idx(S.year), sp = U.spremnik;
  const rows = CODES.map(c => {
    const s = S.m[c], m = MJ[c], t = TT(c), off = s.mode === 'isklj', F = tv(t, 'F'), od = t.H ? 'od ' + t.H + '.' : 'neiskorištena';
    let amount = 0, unit = jed(c), mw = '', st, dec0 = false;
    const lc = t.E ? f1(t.E) : '';
    if (m.uloga === 'cts' || m.uloga === 'dec') {
      amount = rA(c, i); mw = f1(rMW(c, i)); unit = 'GWh';
      st = off ? ['p-off', 'isključena'] : amount > 0.01 ? ['p-on', s.mode === 'fiks' ? 'fiksirana' : 'angažirana'] : ['p-idle', m.uvjet_prekidac && S.prek !== 'da' ? 'traži prekidač' : t.H && S.year < t.H ? od : 'neiskorištena'];
    } else if (m.uloga === 'spremnik') {
      amount = off ? 0 : sto2(t, s.pct, S.year); mw = f0(R.mw_sp[i]); dec0 = true;
      const J2 = t.J != null ? t.J : t.H, dio = s.pct / 100 * F > (t.I != null ? t.I : F) && S.year < J2;
      st = off ? ['p-off', 'isključena'] : R.k_sp[i] > 0 ? ['p-on', dio ? `faza I · faza II od ${J2}.` : 'izgrađena'] : ['p-idle', od];
    } else if (m.uloga === 'el_kotao') {
      amount = R.a_ek[i]; mw = f1(R.mw_ek[i]); unit = 'GWh';
      st = off ? ['p-off', 'isključena'] : (sp && (S.m[sp].mode === 'isklj' || S.m[sp].pct <= 0)) ? ['p-idle', 'traži ' + sp] : amount > 0.01 ? ['p-on', 'proizvodi · nije OIE']
        : R.k_ek[i] > 0 ? ['p-on', 'fleksibilnost'] : ['p-idle', od];
    } else if (m.uloga === 'hladjenje') {
      amount = R.hl[i]; mw = f0(R.mw_hl[i]) + ' MWc'; st = off ? ['p-off', 'isključena'] : ['p-on', 'uključena · hlađenje'];
    } else if (m.uloga === 'industrija') {
      amount = R.h_ind[i]; mw = f1(R.mw_ind[i]); unit = 'GWh'; st = off ? ['p-off', 'isključena'] : amount > 0.01 ? ['p-on', 'uključena · izvan bilance'] : ['p-idle', od];
    } else if (m.uloga === 'el_grijanje') {
      amount = R.elT[i]; unit = 'GWh'; st = off ? ['p-off', 'isključena'] : ['p-on', S.el === 'niskougljično' ? 'uračunato' : 'ne računa se'];
    } else {
      // fotonapon na zgradama uvodi se linearno do zadnje godine, elektrana od godine pogona (isto kao u motoru)
      const prije = t.H && S.year < t.H;
      amount = (off || prije) ? 0 : m.uloga === 'pv_zgrade' ? s.pct / 100 * F * Math.min(1, (S.year - t.H + 1) / (GN() - t.H + 1)) : s.pct / 100 * F; unit = 'MWp';
      st = off ? ['p-off', 'isključena'] : prije ? ['p-idle', od] : ['p-on', 'uključena'];
    }
    return `<tr><td class="l"><span class="lsq" style="background:var(${colOf(c)});margin-right:6px"></span>${esc(c)} ${esc(m.kratko)}</td><td><span class="pill ${st[0]}">${esc(st[1])}</span></td><td>${dec0 ? f0(amount) : f1(amount)} ${esc(unit)}</td><td>${mw}</td><td>${lc}</td><td>${f1(rCX(c, i))}</td><td class="l" style="color:var(--ink-2)">${esc(t.T || '')}</td></tr>`;
  });
  const op = NOS.find(x => x.kljuc === 'operator');
  rows.push(`<tr><td class="l">Širenje i progušćivanje mreže</td><td></td><td>${f1(R.D[i])} GWh isp.</td><td></td><td></td><td>${f1(R.k_net[i])}</td><td class="l" style="color:var(--ink-2)">${esc(op ? (op.kratko || op.naziv) : '')}</td></tr>`);
  $('tbl').innerHTML = `<thead><tr><th>Mjera</th><th>Status</th><th>Količina</th><th>MW</th><th>LCOH za rang</th><th>CAPEX</th><th>Nositelj</th></tr></thead><tbody>${rows.join('')}</tbody>`;
}
async function loadCheck() {
  const box = $('check');
  const prikaz = (rows, uvod) => { box.innerHTML = (uvod || '') + rows.map(r => { const bad = r.status !== '✓'; return `<span class="ck${bad ? ' bad' : ''}" title="${esc(r.izvor)}">${esc(r.naziv)}: ${f2(r.motor)} / ${f2(r.master)}${bad ? ` (Δ ${r.razlika > 0 ? '+' : '−'}${f2(Math.abs(r.razlika))})` : ' ✓'}</span>`; }).join(''); };
  /*<<POSLUZITELJ*/
  if (ENGINE === 'excel') { try { prikaz(await api('/api/kontrola')); return; } catch (e) { /* pada na izvezenu kontrolu */ } }
  /*POSLUZITELJ>>*/
  if (PR.kontrola && PR.kontrola.length) prikaz(PR.kontrola, `<span class="ck">kontrola iz Mastera · izvoz ${esc(PR.izvezeno || '')}</span>`);
  else box.innerHTML = '<span class="ck bad">Kontrola naspram Mastera dostupna je uz Excel ili nakon izvoza parametara (skripte/dump_engine.py).</span>';
}

/*<<POSLUZITELJ*/
/* ---------------- provjera JS preslike naspram Excela (razvojna) ----------------
   Adresa ...?paritet=1 učitava engine_dump.json iz mape podataka grada (skripte/dump_engine.py nad istim Masterom iz
   kojeg su parametri) i uspoređuje run() sa SVIM redcima godišnjeg bloka motora. Prag 1e-6 razdvaja zaokruživanje
   (reda 1e-12) od stvarne razlike u pravilima. */
async function paritet() {
  let D; try { D = await loadJSON('/static/engine_dump.json'); }
  catch (e) { showBanner('Paritet: u mapi podataka grada nema engine_dump.json — pokrenite skripte/dump_engine.py.', true); return; }
  let worst = 0, where = '', n = 0, statBad = 0; const bez = new Set();
  D.cases.forEach(c => {
    const r = run(fillMissing(kopija(c.st)));
    Object.entries(c.blok).forEach(([k, arr]) => {
      if (!r[k]) { bez.add(k); return; }
      arr.forEach((v, y) => {
        if (k === 'stat') { if (String(v) !== r.stat[y]) statBad++; return; }
        const d = Math.abs(v - r[k][y]); n++; if (d > worst) { worst = d; where = `${c.naziv}, ${k}, ${YRS[y]}.`; }
      });
    });
  });
  const ok = worst < 1e-6 && !statBad && !bez.size;
  showBanner(`Paritet JS preslike i Excela: ${D.cases.length} slučajeva, ${n} vrijednosti — najveća razlika ${worst.toExponential(2)}${worst > 0 ? ' (' + where + ')' : ''}; statusi učinkovitog sustava ${statBad ? 'RAZLIČITI (' + statBad + ')' : 'jednaki'}${bez.size ? '; redci bez preslike: ' + [...bez].join(', ') : ''}. ${ok ? 'U REDU.' : 'NE POKLAPA SE — uskladiti run() u app.js s build_engine.py.'}`, !ok);
  window.__PARITET = {slucajeva: D.cases.length, vrijednosti: n, najveca: worst, gdje: where, statusi: statBad, bez: [...bez], ok};
}
async function loadMasterScenarios() {
  if (ENGINE !== 'excel') { MASTER_SCN = []; return; }
  try { MASTER_SCN = (await api('/api/scenariji')).scenariji || []; } catch (e) { MASTER_SCN = []; }
  scenarioOptions();
}
/*POSLUZITELJ>>*/

/* ---------------- scenariji ---------------- */
const LS = () => `pgh-scenariji-${M.grad.oznaka}-v4`;
const loadSaved = () => { try { return JSON.parse(localStorage.getItem(LS()) || '[]'); } catch (e) { return []; } };
const storeSaved = arr => { try { localStorage.setItem(LS(), JSON.stringify(arr)); return true; } catch (e) { return false; } };
const snapshot = () => kopija(inputsOf(S));
function scenarioOptions() {
  const saved = loadSaved();
  const opts = [['cur', 'Trenutni scenarij'], ...PRESETS.map(p => ['p:' + p.kljuc, p.naziv]), ...saved.map((s, n) => ['s:' + n, s.name]), ...MASTER_SCN.map((s, n) => ['m:' + n, s.naziv + ' (Master)'])];
  const drugi = PRESETS.find(p => !p.zadani);
  for (const id of ['cmp-a', 'cmp-b']) {
    const sel = $(id), prev = sel.value;
    sel.innerHTML = opts.map(([v, t]) => `<option value="${esc(v)}">${esc(t)}</option>`).join('');
    sel.value = opts.some(o => o[0] === prev) ? prev : (id === 'cmp-a' && drugi ? 'p:' + drugi.kljuc : 'cur');
  }
  const items = saved.map((s, n) => `<div class="scn"><span>${esc(s.name)} <small>${esc(s.when)} · preglednik</small></span><button class="btn sm" data-load="s:${n}">Učitaj</button><button class="btn sm" data-del="${n}">Obriši</button></div>`)
    .concat(MASTER_SCN.map((s, n) => `<div class="scn"><span>${esc(s.naziv)} <small>${esc(s.spremljeno)} · Master</small></span><button class="btn sm" data-load="m:${n}">Učitaj</button><span></span></div>`));
  $('scn-list').innerHTML = items.length ? items.join('') : '<div class="note">Još nema spremljenih scenarija. Upišite naziv i spremite trenutno stanje.</div>';
}
function stateFor(v) {
  const st = kopija(S);
  if (v.startsWith('p:')) applyPreset(st, v.slice(2));
  else if (v.startsWith('s:')) Object.assign(st, kopija(loadSaved()[+v.slice(2)].state));
  else if (v.startsWith('m:')) Object.assign(st, kopija(MASTER_SCN[+v.slice(2)].stanje));
  return fillMissing(st);
}
function metricsOf(r) {
  const j = JN(), g = GN(), hl = U.hladjenje, ind = U.industrija;
  const jav = javneKlase().reduce((s, k) => s + cK(k, j, r), 0), bld = cK('grad', j, r) + cK('privatno_zgrade', j, r);
  const out = [[`Potreba za grijanjem ${g}. (GWh)`, r.Q[j], 1], [`Isporuka centraliziranog sustava ${g}. (GWh)`, r.D[j], 1], [`Pokrivenost OIE-om ${g}. (%)`, r.covP[j], 1], [`Jaz ${g}. (GWh)`, r.gap[j], -1],
    [`Sistemski LCOH centraliziranog sustava ${g}. (€/MWh)`, r.lcoh[j], -1], [`Udio OIE u centraliziranom sustavu ${g}. (%)`, r.shareC[j], 1], [`Manjak čvrste snage ${g}. (MW)`, r.defMW[j], -1]];
  if (hl) out.push([`Hlađenje ${hl} ${g}. (GWh)`, r.hl[j], 0]);
  out.push(['Grad i javne tvrtke (mil. EUR)', jav, 0], ['Zgradarstvo (mil. EUR)', bld, 0], ['OIE (mil. EUR)', r.c_tot[j] - bld, 0]);
  if (ind) out.push([`od toga industrija ${ind} (mil. EUR)`, cK('industrija', j, r), 0]);
  out.push(['Ulaganja ukupno (mil. EUR)', r.c_tot[j], 0]);
  return out;
}
let cmpTimer = null;
function scheduleCompare() { clearTimeout(cmpTimer); cmpTimer = setTimeout(renderCompare, 300); }
async function renderCompare() {
  const va = $('cmp-a').value, vb = $('cmp-b').value;
  const a = metricsOf(await compute(stateFor(va))), b = metricsOf(await compute(stateFor(vb)));
  $('cmp').innerHTML = `<thead><tr><th>Pokazatelj</th><th>${esc($('cmp-a').selectedOptions[0].text)}</th><th>${esc($('cmp-b').selectedOptions[0].text)}</th><th>Razlika</th></tr></thead><tbody>${a.map((row, q) => {
    const d = b[q][1] - row[1], good = row[2] === 0 ? '' : (d * row[2] > 0.05 ? 'pos' : d * row[2] < -0.05 ? 'neg' : '');
    return `<tr><td class="l">${esc(row[0])}</td><td>${f1(row[1])}</td><td>${f1(b[q][1])}</td><td class="${good}">${d > 0.05 ? '+' : ''}${f1(d)}</td></tr>`;
  }).join('')}</tbody>`;
}
function scnMsg(ok, msg) { const e = $('scn-err'), o = $('scn-ok'); e.hidden = ok; o.hidden = !ok; (ok ? o : e).textContent = msg; }

/* ---------------- tijek ---------------- */
let busy = false, again = false;
function renderAll() { renderControls(); renderKPIs(); renderMap(); renderCharts(false); renderMerit(); renderTable(); syncPresetButtons(); updateEngineChip(); }
function requestUpdate() {
  if (busy) { again = true; return; }
  busy = true;
  (async () => {
    try {
      do { again = false; R = await compute(kopija(S)); renderAll(); } while (again);
    } catch (e) { showBanner('Prikaz se nije osvježio: ' + e.message, true); }
    finally { busy = false; }
    scheduleCompare();
  })();
}
async function loadJSON(url) { const r = await fetch(url); if (!r.ok) throw new Error(url + ': HTTP ' + r.status); return r.json(); }
const PRAZNA_KARTA = {W: 1000, H: 1000, scale_m_per_px: 10, net: '', net_km: 0, zones: [], zones_s4: [], constr: [], routes: [], pts: [], rivers: [], roads: '', prazno: true};
function pokreni() {
  buildStatic(); buildControls(); buildMap(); mapTooltips(); syncControls();
  if (typeof KPP !== 'undefined') KPP.init();
  scenarioOptions();
  requestUpdate(); loadCheck();
}
async function init() {
  if (EMBED) { setup(EMBED.params); MAP = EMBED.map || PRAZNA_KARTA; pokreni(); return; }
  /*<<POSLUZITELJ*/
  let st = await loadStatus();
  for (let n = 0; n < 30 && st && !st.excel.ok && !st.excel.err; n++) {   // Excel se otvara nekoliko sekundi
    $('txt-master').textContent = 'Master · otvaram u Excelu…';
    await new Promise(res => setTimeout(res, 700));
    st = await loadStatus();
  }
  let p = null;
  try { p = await loadJSON('/static/params_lokalno.json'); } catch (e) { p = null; }   // parametri grada možda još nisu izvezeni
  if (st && st.excel.ok) {
    try { const live = await api('/api/parametri'); p = {...(p || {}), ...live}; }
    catch (e) { setEngine('js', 'Parametri iz Mastera nisu učitani (' + e.message + '). Brojke računa JS preslika motora.'); }
  } else setEngine('js', st ? (st.excel.err || 'Excel se još otvara ili nije dostupan.') + ' Brojke računa JS preslika motora.' : 'Poslužitelj ne odgovara. Brojke računa JS preslika motora.');
  if (!p || !p.meta) {
    showBanner('Nema parametara grada. Izgradite motor u kopiji Mastera (skripte/build_engine.py --definicija …) i pokrenite dashboard s putanjom do Mastera (--master), '
      + 'ili izvezite parametre (skripte/dump_engine.py) u mapu podataka grada (--podaci). Vidi UPUTA.md, dijelovi B i C.' + (st && st.excel.err ? ' Excel: ' + st.excel.err : ''), true);
    return;
  }
  setup(p);
  $('scn-master').disabled = ENGINE !== 'excel';
  try { MAP = await api('/api/karta'); }
  catch (e) { try { MAP = await loadJSON('/static/mapdata_lokalno.json'); } catch (e2) { MAP = PRAZNA_KARTA; } }   // karta grada još nije pripremljena
  pokreni(); loadMasterScenarios();
  if (/[?&]paritet=/.test(location.search)) paritet();   // razvojna provjera JS preslike
  setInterval(loadStatus, 15000);
  /*POSLUZITELJ>>*/
}

$('in-r').addEventListener('input', e => { S.r = +e.target.value; S.preset = null; requestUpdate(); });
$('in-d').addEventListener('input', e => { S.d = +e.target.value; S.preset = null; requestUpdate(); });
$('in-y').addEventListener('input', e => { S.year = +e.target.value; if (R) renderAll(); });
$('in-res').addEventListener('change', e => { S.res = e.target.value; requestUpdate(); });
$('in-plin').addEventListener('change', e => { S.plin = +e.target.value; requestUpdate(); });
document.querySelectorAll('input[name=elob]').forEach(inp => inp.addEventListener('change', () => { S.el = inp.value; S.preset = null; requestUpdate(); }));
document.querySelectorAll('input[name=prek]').forEach(inp => inp.addEventListener('change', () => { S.prek = inp.value; S.preset = null; requestUpdate(); }));
document.querySelectorAll('input[name=prof]').forEach(inp => inp.addEventListener('change', () => { S.prof = inp.value; S.preset = null; requestUpdate(); }));
$('tab-cts').addEventListener('click', () => { S.pool = 'cts'; $('tab-cts').setAttribute('aria-pressed', 'true'); $('tab-dec').setAttribute('aria-pressed', 'false'); renderMerit(); });
$('tab-dec').addEventListener('click', () => { S.pool = 'dec'; $('tab-dec').setAttribute('aria-pressed', 'true'); $('tab-cts').setAttribute('aria-pressed', 'false'); renderMerit(); });
$('scn-save').addEventListener('click', () => {
  const name = $('scn-name').value.trim();
  if (!name) { scnMsg(false, 'Upišite naziv scenarija.'); return; }
  const saved = loadSaved(); saved.push({name, when: new Date().toLocaleString('hr-HR'), state: snapshot()});
  if (!storeSaved(saved)) { scnMsg(false, 'Preglednik ne dopušta spremanje (privatni prozor?).'); return; }
  scnMsg(true, 'Spremljeno u ovom pregledniku.'); $('scn-name').value = ''; scenarioOptions(); scheduleCompare();
});
/*<<POSLUZITELJ*/
$('btn-pip').addEventListener('click', connectGis);
$('scn-master').addEventListener('click', async () => {
  const name = $('scn-name').value.trim();
  if (!name) { scnMsg(false, 'Upišite naziv scenarija.'); return; }
  $('scn-master').disabled = true;
  try { const j = await api('/api/scenarij', {method: 'POST', body: JSON.stringify({naziv: name, ulazi: inputsOf(S)})}); scnMsg(true, `Upisano u Master (DB_Scenariji, redak ${j.redak}).`); $('scn-name').value = ''; await loadMasterScenarios(); }
  catch (e) { scnMsg(false, e.message); }
  finally { $('scn-master').disabled = ENGINE !== 'excel'; }
});
/*POSLUZITELJ>>*/
$('scn-name').addEventListener('input', () => { $('scn-err').hidden = true; $('scn-ok').hidden = true; });
$('scn-list').addEventListener('click', e => {
  const l = e.target.closest('[data-load]'), d = e.target.closest('[data-del]');
  if (l) { Object.assign(S, stateFor(l.dataset.load)); S.preset = null; syncControls(); requestUpdate(); }
  if (d) { const saved = loadSaved(); saved.splice(+d.dataset.del, 1); storeSaved(saved); scenarioOptions(); scheduleCompare(); }
});
['cmp-a', 'cmp-b'].forEach(id => $(id).addEventListener('change', renderCompare));
const rebuild = () => { if (R) renderCharts(true); };
try { matchMedia('(prefers-color-scheme: dark)').addEventListener('change', rebuild); } catch (e) { /* stariji preglednici */ }
new MutationObserver(rebuild).observe(document.documentElement, {attributes: true, attributeFilter: ['data-theme']});
init().catch(e => showBanner('Pokretanje sučelja nije uspjelo: ' + e.message, true));
