'use strict';
/* Karta prostornih planova: podloge, slojevi, zum i pomak, preklop ograničenja s mjerama Plana.
   Podaci grada: karta/pp_index.json, pp_<list>.json, pp_ogranicenja.json, podloge.json (nastaju skriptama u
   skripte/karta_pp/ i žive u mapi podataka grada). Prostor = pikseli karte dashboarda. Bez tih datoteka modul
   daje samo zum i pomak osnovne karte. */
const KPP = (() => {
  const BASE = window.__KARTA_BASE || '/static/karta/';
  const NS = 'http://www.w3.org/2000/svg';
  const RZ = {
    zabrana: {t: 'Zabrana', c: '--z-zab', pat: 'pz'},
    uvjet: {t: 'Uvjet', c: '--z-uvj', pat: 'pu'},
    preporuka: {t: 'Preporuka', c: '--z-pre', pat: 'pp'},
    prilika: {t: 'Planski preduvjet', c: '--z-pri', pat: 'pl'},
  };
  const MJERE_SLOJEVI = [['g-net', 'Postojeća toplinska mreža', true], ['g-zone', 'Zone širenja centraliziranog sustava', true],
    ['g-route', 'Trase mjera', true], ['g-pts', 'Lokacije mjera', true], ['g-l5', 'Pojednostavljeni sloj ograničenja', false]];
  const st = {k: 1, tx: 0, ty: 0, idx: null, pod: null, ogr: null, data: {}, on: new Set(), podOn: new Set(), mjereOn: {},
    overlay: false, razine: {zabrana: true, uvjet: true, preporuka: false, prilika: true}, ppOp: 0.8, podOp: 0.6, filt: 'sve', ready: false};
  MJERE_SLOJEVI.forEach(([id, , on]) => st.mjereOn[id] = on);
  let R = null;            // reference iz buildMap: svg, mz, gPod, gPP, gOgr, hud, markers()
  let handlersOn = false;
  const $ = id => document.getElementById(id);
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  // hrvatski zapis: razmak za tisućice (ne točka), zarez za decimale
  const nf = (v, d = 0) => v == null ? '—' : new Intl.NumberFormat('hr-HR', {minimumFractionDigits: d, maximumFractionDigits: d})
    .formatToParts(Number(v)).map(p => p.type === 'group' ? ' ' : p.value).join('');
  function mk(tag, attrs, parent) { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (parent) parent.appendChild(e); return e; }
  async function getJSON(name) { const r = await fetch(BASE + name); if (!r.ok) throw new Error(`${name}: HTTP ${r.status}`); return r.json(); }
  const slojevi = () => st.idx ? st.idx.listovi.flatMap(l => l.slojevi) : [];
  const sloj = id => slojevi().find(s => s.id === id);
  const listOf = id => st.idx.listovi.find(l => l.id === id);
  const listNaziv = id => { const l = listOf(id); return l ? `${l.plan} ${l.oznaka}` : id; };

  // ---------------------------------------------------------------- crtanje
  function defs() {
    let d = R.svg.querySelector('defs');
    if (!d) d = mk('defs', {}, R.svg);
    if (d.querySelector('#pz')) return;
    const pat = (id, sz, rot, body) => { const p = mk('pattern', {id, width: sz, height: sz, patternUnits: 'userSpaceOnUse', patternTransform: `rotate(${rot})`, 'data-rot': rot}, d); body(p); };
    pat('pz', 6, 45, p => { mk('line', {x1: 0, y1: 0, x2: 0, y2: 6, stroke: 'var(--z-zab)', 'stroke-width': 1.6}, p); mk('line', {x1: 0, y1: 3, x2: 6, y2: 3, stroke: 'var(--z-zab)', 'stroke-width': 1.6}, p); });
    pat('pu', 7, 45, p => mk('line', {x1: 0, y1: 0, x2: 0, y2: 7, stroke: 'var(--z-uvj)', 'stroke-width': 1.7}, p));
    pat('pp', 8, 0, p => mk('circle', {cx: 4, cy: 4, r: 1.3, fill: 'var(--z-pre)'}, p));
    pat('pl', 11, -45, p => mk('line', {x1: 0, y1: 0, x2: 0, y2: 11, stroke: 'var(--z-pri)', 'stroke-width': 1, 'stroke-opacity': 0.8}, p));
  }
  function crtajPodloge() {
    R.gPod.innerHTML = '';
    if (!st.pod) return;
    st.pod.forEach(p => {
      const im = mk('image', {href: BASE + p.src.replace(/^karta\//, ''), x: p.x, y: p.y, width: p.w, height: p.h, preserveAspectRatio: 'none',
        class: p.foto ? 'pod-foto' : 'pod-inv', 'data-pod': p.id}, R.gPod);
      im.style.display = st.podOn.has(p.id) ? '' : 'none';
    });
    R.gPod.setAttribute('opacity', st.overlay ? Math.min(st.podOp, 0.45) : st.podOp);
    const osm = R.svg.querySelector('#g-osm');
    if (osm) osm.style.display = st.podOn.has('OSM') ? '' : 'none';
  }
  function tipSloja(s) {
    const L = listOf(s.list);
    const kol = s.ha != null ? `${nf(s.ha, 1)} ha` : s.km != null ? `${nf(s.km, 2)} km` : '';
    return `<b>${esc(s.naziv)}</b><br>${esc(L.plan)} ${esc(L.oznaka)} ${esc(L.naziv)}${kol ? ' · ' + kol : ''}` +
      (s.razina ? `<br><span class="rz rz-${s.razina}">${RZ[s.razina].t}</span> ${esc(s.obrazlozenje || '')}` : '');
  }
  function crtajSloj(s) {
    const geo = st.data[s.list] && st.data[s.list][s.id];
    if (!geo) return null;
    let g = R.gPP.querySelector(`g[data-list="${s.list}"]`);
    if (!g) {
      // PPUG ispod GUP-a; unutar plana redoslijed listova iz indeksa
      const red = st.idx.listovi.map(l => l.id);
      g = mk('g', {'data-list': s.list});
      const iza = [...R.gPP.children].find(c => red.indexOf(c.dataset.list) > red.indexOf(s.list));
      R.gPP.insertBefore(g, iza || null);
    }
    const w = mk('g', {'data-id': s.id, 'data-tip': tipSloja(s)});
    const vrRed = {p: 0, l: 1, s: 2};
    const iza = [...g.children].find(c => vrRed[sloj(c.dataset.id).vrsta] > vrRed[s.vrsta]);
    g.insertBefore(w, iza || null);
    if (geo.p) {
      const a = s.vrsta === 'p' ? {fill: s.boja, 'fill-opacity': 0.32, stroke: s.obrub, 'stroke-width': 0.9, 'stroke-opacity': 0.85}
        : {fill: s.boja, 'fill-opacity': 0.95, stroke: 'none'};
      mk('path', Object.assign({d: geo.p, 'fill-rule': 'evenodd', 'vector-effect': 'non-scaling-stroke'}, a), w);
    }
    if (geo.l) mk('path', {d: geo.l, fill: 'none', stroke: s.obrub, 'stroke-width': s.vrsta === 'p' ? 0.9 : 1.3, 'vector-effect': 'non-scaling-stroke', 'stroke-linejoin': 'round'}, w);
    return w;
  }
  async function ukljuci(id, on) {
    const s = sloj(id); if (!s) return;
    if (on) st.on.add(id); else st.on.delete(id);
    let w = R.gPP.querySelector(`g[data-id="${id}"]`);
    if (on && !w) {
      if (!st.data[s.list]) {
        status(`Učitavam ${listNaziv(s.list)}…`);
        try { st.data[s.list] = await getJSON(`pp_${s.list}.json`); } catch (e) { status(`Sloj se nije učitao: ${e.message}`, true); st.on.delete(id); syncPanel(); return; }
        status('');
      }
      if (!st.on.has(id)) return;
      w = crtajSloj(s);
    }
    if (w) w.style.display = on ? '' : 'none';
    legenda();
  }
  function crtajOgranicenja() {
    R.gOgr.innerHTML = '';
    R.gOgr.style.display = st.overlay ? '' : 'none';
    if (!st.overlay || !st.ogr) return;
    const gu = mk('g', {'data-sloj': 'unije'}, R.gOgr);
    const ispuna = {zabrana: 0.22, uvjet: 0.12, preporuka: 0.06, prilika: 0.04};
    ['preporuka', 'prilika', 'uvjet', 'zabrana'].forEach(rz => {
      if (!st.razine[rz] || !st.ogr.razine[rz]) return;
      const c = `var(${RZ[rz].c})`;
      mk('path', {d: st.ogr.razine[rz], 'fill-rule': 'evenodd', fill: c, 'fill-opacity': ispuna[rz], stroke: 'none', 'pointer-events': 'none'}, gu);
      mk('path', {d: st.ogr.razine[rz], 'fill-rule': 'evenodd', fill: `url(#${RZ[rz].pat})`, stroke: c, 'stroke-width': rz === 'zabrana' ? 1.8 : rz === 'prilika' ? 1 : 1.2,
        'stroke-dasharray': rz === 'preporuka' ? '3 3' : 'none', 'vector-effect': 'non-scaling-stroke', 'pointer-events': 'none'}, gu);
    });
    // rub lista GUP-a: slojevi s lista GUP-a ondje prestaju (podatak, ne granica zone)
    (st.ogr.okviri || []).forEach(o => {
      mk('path', {d: o.d, fill: 'none', stroke: 'var(--ink-3)', 'stroke-width': 1.2, 'stroke-dasharray': '8 5', 'vector-effect': 'non-scaling-stroke', 'pointer-events': 'stroke',
        'data-tip': `<b>${esc(o.naziv)}</b><br>${esc(o.opis)}`}, gu);
    });
    const gh = mk('g', {'data-sloj': 'lebdenje'}, R.gOgr);
    st.ogr.slojevi.forEach(o => {
      if (!st.razine[o.razina]) return;
      const s = sloj(o.id); if (!s) return;
      mk('path', {d: o.p, fill: 'none', stroke: 'none', 'pointer-events': 'all', 'data-tip': tipSloja(s), 'data-ogr': '1'}, gh);
    });
    const gs = mk('g', {'data-sloj': 'sukobi'}, R.gOgr);
    st.idx.sukobi.forEach((s, i) => {
      if (!st.razine[s.razina] || !vidljivSukob(s)) return;
      const geo = st.ogr.sukobi[i]; const c = `var(${RZ[s.razina].c})`;
      const tip = `<b>${esc(s.objekt)}</b><br><span class="rz rz-${s.razina}">${RZ[s.razina].t}</span> ${esc(s.sloj_naziv)} (${esc(listNaziv(s.list))})<br>${kolicina(s)}<br>${esc(s.napomena || '')}`;
      if (s.tip === 'trasa' && geo.d) mk('path', {d: geo.d, fill: 'none', stroke: c, 'stroke-width': 9, 'stroke-opacity': 0.75, 'stroke-linecap': 'round', 'vector-effect': 'non-scaling-stroke', 'data-tip': tip, 'data-suk': i}, gs);
      else if (s.tip === 'zona' && geo.d) mk('path', {d: geo.d, 'fill-rule': 'evenodd', fill: `url(#${RZ[s.razina].pat})`, stroke: c, 'stroke-width': 2, 'vector-effect': 'non-scaling-stroke', 'data-tip': tip, 'data-suk': i}, gs);
      else if (geo.xy) mk('circle', {cx: geo.xy[0], cy: geo.xy[1], r: 13, fill: 'none', stroke: c, 'stroke-width': 3, 'vector-effect': 'non-scaling-stroke', 'data-tip': tip, 'data-suk': i, 'data-x': geo.xy[0], 'data-y': geo.xy[1], class: 'suk-pt'}, gs);
    });
  }
  // hrvatska množina: 1 dionica, 2–4 dionice, 5+ dionica (11–14 dionica)
  const mnozina = (n, j1, j2, j5) => n % 10 === 1 && n % 100 !== 11 ? j1 : n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 12 || n % 100 > 14) ? j2 : j5;
  function kolicina(s) {
    if (s.tip === 'trasa') return `${nf(s.kolicina)} m trase (${nf(s.udio * 100, 1)} %)${s.prijelaza > 1 ? ` · ${s.prijelaza} ${mnozina(s.prijelaza, 'dionica', 'dionice', 'dionica')}` : ''}`;
    if (s.tip === 'zona') return `${nf(s.kolicina, 1)} ha zone (${nf(s.udio * 100, 1)} %)`;
    return s.jed === 'unutar' ? 'lokacija unutar područja' : `${nf(s.kolicina)} m od ruba područja`;
  }
  function vidljivSukob(s) {
    if (st.filt === 'sve') return true;
    if (st.filt === 'zone') return s.tip === 'zona';
    if (st.filt === 'lok') return s.tip === 'lokacija';
    return s.mjera === st.filt && s.tip === 'trasa';
  }

  // ---------------------------------------------------------------- zum i pomak
  function primijeni() {
    if (!R) return;
    R.mz.setAttribute('transform', `translate(${st.tx.toFixed(2)} ${st.ty.toFixed(2)}) scale(${st.k.toFixed(5)})`);
    const ik = 1 / st.k;
    (R.markers() || []).forEach(p => { if (p.g && p.x != null) p.g.setAttribute('transform', `translate(${p.x} ${p.y}) scale(${ik}) translate(${-p.x} ${-p.y})`); });
    R.mz.querySelectorAll('.suk-pt').forEach(c => c.setAttribute('r', 13 * ik));
    R.svg.querySelectorAll('pattern[data-rot]').forEach(p => p.setAttribute('patternTransform', `scale(${ik}) rotate(${p.dataset.rot})`));
    mjerilo();
  }
  function mjerilo() {
    if (!R.hud) return;
    let sb = R.hud.querySelector('#sbar'); if (sb) sb.remove();
    const pxPoM = st.k / (R.mPoPx || 10); const opts = [50, 100, 200, 500, 1000, 2000, 5000, 10000];
    const L = opts.find(v => v * pxPoM >= 70) || 10000; const w = L * pxPoM;
    sb = mk('g', {id: 'sbar', transform: `translate(24 ${R.H - 30})`}, R.hud);
    mk('rect', {x: -6, y: -20, width: 2 * w + 30, height: 32, rx: 4, fill: 'var(--map-bg)', 'fill-opacity': 0.75}, sb);
    mk('rect', {x: 0, y: 0, width: w, height: 6, fill: 'var(--ink)'}, sb);
    mk('rect', {x: w, y: 0, width: w, height: 6, fill: 'var(--surface)', stroke: 'var(--ink)', 'stroke-width': 1}, sb);
    const lab = v => v >= 1000 ? `${v / 1000} km` : `${v} m`;
    [['0', 0], [lab(L).replace(/ .*/, ''), w], [lab(2 * L), 2 * w]].forEach(([s, x]) => { mk('text', {x, y: -5, 'font-size': 12, 'text-anchor': 'middle', fill: 'var(--ink-2)', 'font-family': 'IBM Plex Mono, monospace'}, sb).textContent = s; });
  }
  function uSvg(e) { const pt = R.svg.createSVGPoint(); pt.x = e.clientX; pt.y = e.clientY; return pt.matrixTransform(R.svg.getScreenCTM().inverse()); }
  function zum(f, vx, vy) {
    const k2 = Math.max(0.2, Math.min(32, st.k * f)); f = k2 / st.k;
    if (vx == null) { vx = R.W / 2; vy = R.H / 2; }
    st.tx = vx - (vx - st.tx) * f; st.ty = vy - (vy - st.ty) * f; st.k = k2; primijeni();
  }
  function zumNa(b, pad = 0.12) {
    const w = Math.max(b[2] - b[0], 20), h = Math.max(b[3] - b[1], 20);
    const k = Math.max(0.2, Math.min(32, Math.min(R.W / (w * (1 + 2 * pad)), R.H / (h * (1 + 2 * pad)))));
    st.k = k; st.tx = R.W / 2 - (b[0] + b[2]) / 2 * k; st.ty = R.H / 2 - (b[1] + b[3]) / 2 * k; primijeni();
  }
  function rukovatelji() {
    if (handlersOn) return; handlersOn = true;
    const svg = R.svg; const ptrs = new Map(); let drag = null, pinch = null;
    svg.addEventListener('wheel', e => { e.preventDefault(); const p = uSvg(e); zum(Math.exp(-e.deltaY * (e.deltaMode ? 0.05 : 0.0016)), p.x, p.y); }, {passive: false});
    svg.addEventListener('pointerdown', e => {
      if (e.button !== 0 && e.pointerType === 'mouse') return;
      ptrs.set(e.pointerId, uSvg(e)); svg.setPointerCapture(e.pointerId);
      if (ptrs.size === 1) { const p = uSvg(e); drag = {x: p.x, y: p.y, tx: st.tx, ty: st.ty, moved: false}; }
      if (ptrs.size === 2) { const [a, b] = [...ptrs.values()]; pinch = {d: Math.hypot(a.x - b.x, a.y - b.y), k: st.k}; drag = null; }
    });
    svg.addEventListener('pointermove', e => {
      if (!ptrs.has(e.pointerId)) return;
      const p = uSvg(e); ptrs.set(e.pointerId, p);
      if (pinch && ptrs.size === 2) {
        const [a, b] = [...ptrs.values()]; const d = Math.hypot(a.x - b.x, a.y - b.y);
        zum(pinch.k * d / pinch.d / st.k, (a.x + b.x) / 2, (a.y + b.y) / 2); return;
      }
      if (drag) {
        // pomak mjeren u koordinatama prije pomaka: preračun preko trenutne matrice
        const dx = e.movementX, dy = e.movementY; const ctm = svg.getScreenCTM();
        if (Math.abs(dx) + Math.abs(dy) > 0) drag.moved = true;
        st.tx += dx / ctm.a; st.ty += dy / ctm.d; primijeni();
        $('tip').hidden = true;
      }
    });
    const end = e => { ptrs.delete(e.pointerId); if (ptrs.size < 2) pinch = null; if (!ptrs.size) drag = null; };
    svg.addEventListener('pointerup', end); svg.addEventListener('pointercancel', end);
    svg.addEventListener('dblclick', e => { const p = uSvg(e); zum(e.shiftKey ? 0.5 : 2, p.x, p.y); });
    svg.setAttribute('tabindex', '0');
    svg.addEventListener('keydown', e => {
      const m = {'+': () => zum(1.4), '=': () => zum(1.4), '-': () => zum(1 / 1.4), '0': pocetno, ArrowLeft: () => { st.tx += 60; primijeni(); },
        ArrowRight: () => { st.tx -= 60; primijeni(); }, ArrowUp: () => { st.ty += 60; primijeni(); }, ArrowDown: () => { st.ty -= 60; primijeni(); }}[e.key];
      if (m) { e.preventDefault(); m(); }
    });
  }
  function pocetno() { st.k = 1; st.tx = 0; st.ty = 0; primijeni(); }

  // ---------------------------------------------------------------- panel slojeva
  function swatch(s) {
    if (s.vrsta === 'p') return `<i class="sw2" style="background:${s.boja};opacity:.55;outline:1.5px solid ${s.obrub};outline-offset:-1.5px"></i>`;
    if (s.vrsta === 'l') return `<i class="sw2 ln" style="border-top-color:${s.obrub || s.boja}"></i>`;
    return `<i class="sw2 pt" style="background:${s.boja}"></i>`;
  }
  function gradiPanel() {
    const P = $('lpanel'); if (!P || !st.idx) return;
    const pod = (st.pod || []).map(p => `<label class="lp-l"><input type="checkbox" data-pod="${p.id}"${st.podOn.has(p.id) ? ' checked' : ''}> <span>${esc(p.naziv)} <small>${nf(p.rez_m, 1)} m/px</small></span></label>`).join('')
      + `<label class="lp-l"><input type="checkbox" data-pod="OSM"${st.podOn.has('OSM') ? ' checked' : ''}> <span>Ceste i rijeke — pojednostavljeno (OSM)</span></label>`;
    const mj = MJERE_SLOJEVI.map(([id, t]) => `<label class="lp-l"><input type="checkbox" data-mj="${id}"${st.mjereOn[id] ? ' checked' : ''}> <span>${esc(t)}</span></label>`).join('');
    const planKeys = [...new Set(st.idx.listovi.map(l => l.plan))].filter(pl => st.idx.planovi[pl]);
    const planovi = planKeys.map(pl => {
      const info = st.idx.planovi[pl];
      const listovi = st.idx.listovi.filter(l => l.plan === pl).map(l => {
        let sk = '', html = '';
        l.slojevi.forEach(s => {
          if (s.skupina !== sk) { sk = s.skupina; html += `<div class="lp-sk">${esc(sk)}</div>`; }
          html += `<label class="lp-l" data-naziv="${esc((s.naziv + ' ' + s.skupina + ' ' + s.cad).toLowerCase())}"><input type="checkbox" data-l="${s.id}"${st.on.has(s.id) ? ' checked' : ''}> ${swatch(s)}<span>${esc(s.naziv)}${s.razina ? ` <span class="rz rz-${s.razina}">${RZ[s.razina].t}</span>` : ''}</span></label>`;
        });
        return `<details class="lp-list" data-list="${l.id}"><summary><input type="checkbox" data-lall="${l.id}" aria-label="Svi slojevi lista ${esc(l.oznaka)}"> <b>${esc(l.oznaka)}</b> ${esc(l.naziv)} <small>(${l.slojevi.length})</small></summary>${html}</details>`;
      }).join('');
      return `<div class="lp-plan"><div class="lp-ph">${esc(info.kratko || pl)}${info.mjerilo ? ' · ' + esc(info.mjerilo) : ''}</div>${listovi}</div>`;
    }).join('');
    const gr = planKeys.filter(pl => st.idx.planovi[pl].georef).map(pl => { const g = st.idx.planovi[pl].georef; return `${pl}: ${esc(g.metoda)}; mjerilo ${nf(g.mjerilo_m_po_pt, 4)} m/pt, zakret ${nf(g.rotacija_deg, 3)}°, medijan odstupanja ${g.rezidual_medijan_m.map(v => nf(v, 1)).join(' / ')} m.`; }).join(' ');
    P.innerHTML = `<div class="lp-head"><b>Slojevi karte</b><button class="btn sm" type="button" id="lp-close">Zatvori</button></div>
      <div class="lp-body">
      <div class="lp-sec"><div class="lbl">Podloga</div>${pod}<label class="lp-rng">Vidljivost podloge <input type="range" id="lp-podop" min="0.1" max="1" step="0.05" value="${st.podOp}"></label></div>
      <div class="lp-sec"><div class="lbl">Mjere Plana</div>${mj}</div>
      <div class="lp-sec"><div class="lbl">Prostorni planovi</div>
        <input type="search" id="lp-q" placeholder="Traži sloj (npr. Natura, zona, toplovod)…" aria-label="Traži sloj">
        <label class="lp-rng">Vidljivost slojeva <input type="range" id="lp-ppop" min="0.15" max="1" step="0.05" value="${st.ppOp}"></label>
        <div class="lp-btns"><button class="btn sm" type="button" id="lp-none">Isključi sve</button><button class="btn sm" type="button" id="lp-ogr">Uključi slojeve s razinom</button></div>
        ${planovi}</div>
      <p class="note">${gr}<br>${(st.idx.nedostaje || []).map(n => `Nedostaje: ${esc(n.naziv)} — ${esc(n.napomena)}`).join('<br>')}</p>
      </div>`;
    P.querySelector('#lp-close').onclick = () => panel(false);
    P.addEventListener('change', async e => {
      const t = e.target;
      if (t.dataset.pod) { t.checked ? st.podOn.add(t.dataset.pod) : st.podOn.delete(t.dataset.pod); crtajPodloge(); }
      else if (t.dataset.mj) { st.mjereOn[t.dataset.mj] = t.checked; mjereVidljivost(); }
      else if (t.dataset.l) { await ukljuci(t.dataset.l, t.checked); syncPanel(); }
      else if (t.dataset.lall) { const l = listOf(t.dataset.lall); for (const s of l.slojevi) await ukljuci(s.id, t.checked); syncPanel(); }
    });
    P.querySelector('#lp-podop').oninput = e => { st.podOp = +e.target.value; crtajPodloge(); };
    P.querySelector('#lp-ppop').oninput = e => { st.ppOp = +e.target.value; R.gPP.setAttribute('opacity', st.overlay ? Math.min(st.ppOp, 0.35) : st.ppOp); };
    P.querySelector('#lp-q').oninput = e => {
      const q = e.target.value.trim().toLowerCase();
      P.querySelectorAll('.lp-list').forEach(d => {
        let n = 0; d.querySelectorAll('.lp-l').forEach(l => { const ok = !q || l.dataset.naziv.includes(q); l.hidden = !ok; if (ok) n++; });
        d.querySelectorAll('.lp-sk').forEach(h => { let x = h.nextElementSibling, vis = false; while (x && !x.classList.contains('lp-sk')) { if (!x.hidden) vis = true; x = x.nextElementSibling; } h.hidden = !vis; });
        d.hidden = q && !n; if (q && n) d.open = true;
      });
    };
    P.querySelector('#lp-none').onclick = () => { [...st.on].forEach(id => ukljuci(id, false)); syncPanel(); };
    P.querySelector('#lp-ogr').onclick = async () => { for (const s of slojevi()) if (s.razina && s.razina !== 'prilika') await ukljuci(s.id, true); syncPanel(); };
    syncPanel();
  }
  function syncPanel() {
    const P = $('lpanel'); if (!P) return;
    P.querySelectorAll('input[data-l]').forEach(i => i.checked = st.on.has(i.dataset.l));
    P.querySelectorAll('input[data-lall]').forEach(i => {
      const l = listOf(i.dataset.lall); const n = l.slojevi.filter(s => st.on.has(s.id)).length;
      i.checked = n === l.slojevi.length; i.indeterminate = n > 0 && n < l.slojevi.length;
    });
    const b = $('btn-slojevi'); if (b) b.textContent = st.on.size ? `Slojevi (${st.on.size})` : 'Slojevi';
  }
  function panel(open) {
    const P = $('lpanel'), b = $('btn-slojevi'); if (!P) return;
    if (open == null) open = P.hidden;
    P.hidden = !open; if (b) b.setAttribute('aria-expanded', open);
    if (open && !P.innerHTML) gradiPanel();
  }
  function mjereVidljivost() { Object.entries(st.mjereOn).forEach(([id, on]) => { const g = R.svg.querySelector('#' + id); if (g) g.style.display = on ? '' : 'none'; }); }
  function status(t, err) { const s = $('pp-status'); if (s) { s.textContent = t; s.hidden = !t; s.classList.toggle('e', !!err); } }

  // ---------------------------------------------------------------- legenda i preklop
  function legenda() {
    const box = $('pp-legend'); if (!box || !st.idx) return;
    const akt = slojevi().filter(s => st.on.has(s.id));
    let html = '';
    if (st.overlay) {
      html += ['zabrana', 'uvjet', 'preporuka', 'prilika'].map(rz => `<label class="rzl"><input type="checkbox" data-rz="${rz}"${st.razine[rz] ? ' checked' : ''}> <i class="rzsw rzsw-${rz}"></i>${RZ[rz].t} <small>${st.idx.razine_ha ? nf(st.idx.razine_ha[rz]) + ' ha' : ''}</small></label>`).join('');
      if (st.idx.razine_opis) html += `<span class="note">${esc(st.idx.razine_opis.zabrana || '')} Uvjet: ${esc(st.idx.razine_opis.uvjet || '')}</span>`;
    }
    if (akt.length) html += `<div class="ppl">${akt.slice(0, 40).map(s => `<span>${swatch(s)}${esc(s.naziv)} <small>${esc(listNaziv(s.list))}</small></span>`).join('')}${akt.length > 40 ? `<span>… i još ${akt.length - 40}</span>` : ''}</div>`;
    box.innerHTML = html; box.hidden = !html;
    box.querySelectorAll('input[data-rz]').forEach(i => i.onchange = () => { st.razine[i.dataset.rz] = i.checked; crtajOgranicenja(); tablica(); });
  }
  async function preklop(on) {
    if (on == null) on = !st.overlay;
    if (on && !st.ogr) {
      status('Učitavam slojeve ograničenja…');
      try { st.ogr = await getJSON('pp_ogranicenja.json'); } catch (e) { status(`Preklop se nije učitao: ${e.message}`, true); return; }
      status('');
    }
    st.overlay = on;
    const b = $('btn-preklop'); if (b) b.setAttribute('aria-pressed', on);
    R.gPP.setAttribute('opacity', on ? Math.min(st.ppOp, 0.35) : st.ppOp);
    crtajPodloge(); crtajOgranicenja(); legenda(); primijeni();
    const pnl = $('pp-panel'); if (pnl && on) pnl.classList.add('akt');
  }

  // ---------------------------------------------------------------- tablica preklopa
  function tablica() {
    const tb = $('pp-tbl'); if (!tb || !st.idx) return;
    const red = {zabrana: 0, uvjet: 1, preporuka: 2};
    const rows = st.idx.sukobi.map((s, i) => Object.assign({i}, s)).filter(s => vidljivSukob(s) && st.razine[s.razina] !== false);
    rows.sort((a, b) => (a.tip === b.tip ? 0 : a.tip === 'trasa' ? -1 : b.tip === 'trasa' ? 1 : a.tip === 'lokacija' ? 1 : -1) || a.objekt.localeCompare(b.objekt) || red[a.razina] - red[b.razina] || (b.kolicina - a.kolicina));
    let zadnji = null;
    tb.innerHTML = `<thead><tr><th>Ograničenje</th><th>Plan</th><th>Razina</th><th>Količina</th><th>Što okida</th></tr></thead><tbody>${rows.map(s => {
      const glava = s.objekt !== zadnji ? `<tr class="ppg"><td colspan="5">${esc(s.objekt)}</td></tr>` : '';
      zadnji = s.objekt;
      return glava + `<tr data-suk="${s.i}" tabindex="0" title="Klik: prikaži na karti">
      <td class="l">${esc(s.sloj_naziv)}</td><td>${esc(listNaziv(s.list))}</td>
      <td><span class="rz rz-${s.razina}">${RZ[s.razina].t}</span></td><td>${kolicina(s)}</td><td class="l">${esc(s.napomena || '')}</td></tr>`;
    }).join('')}</tbody>`;
    const ide = async tr => {
      if (!st.overlay) await preklop(true);
      const i = +tr.dataset.suk; const el = R.gOgr.querySelector(`[data-suk="${i}"]`);
      if (!el) return;
      let b;
      if (el.tagName === 'circle') { const x = +el.dataset.x, y = +el.dataset.y; b = [x - 40, y - 40, x + 40, y + 40]; }
      else { const bb = el.getBBox(); b = [bb.x, bb.y, bb.x + bb.width, bb.y + bb.height]; }
      zumNa(b, 0.35);
      el.classList.remove('bljesak'); void el.getBoundingClientRect(); el.classList.add('bljesak');
      $('mapwrap').scrollIntoView({behavior: 'smooth', block: 'center'});
    };
    tb.querySelectorAll('tr[data-suk]').forEach(tr => { tr.onclick = () => ide(tr); tr.onkeydown = e => { if (e.key === 'Enter') ide(tr); }; });
    const n = rows.length; const nz = rows.filter(s => s.razina === 'zabrana').length;
    const cnt = $('pp-count'); if (cnt) cnt.textContent = `${n} presjeka${nz ? ` · od toga ${nz} zabrana` : ''}`;
  }
  function sazetak() {
    const box = $('pp-sum'); if (!box || !st.idx) return;
    const S = st.idx.sukobi || [], dos = st.idx.dosljednost || [];
    const trase = [...new Set(S.filter(s => s.tip === 'trasa').map(s => s.mjera))];
    const tr = id => S.filter(s => s.tip === 'trasa' && s.mjera === id && s.razina !== 'preporuka');
    const top = id => tr(id).slice().sort((a, b) => b.kolicina - a.kolicina).slice(0, 3).map(s => `${esc(s.sloj_naziv)} ${nf(s.kolicina)} m`).join('; ');
    const dtxt = id => dos.filter(d => d.mjera === id && d.udio_30m != null).sort((a, b) => b.udio_30m - a.udio_30m).slice(0, 2).map(d => `${nf(d.udio_30m * 100)} % trase ≤ 30 m od sloja „${esc(d.sloj_naziv)}” (${esc(listNaziv(d.list))})`)
      .concat(dos.filter(d => d.mjera === id && d.unutar != null).map(d => `lokacija ${d.unutar ? 'unutar' : 'izvan'} područja „${esc(d.sloj_naziv)}”`)).join('; ');
    const nazivTrase = id => (st.idx.trase && st.idx.trase[id]) || `Trasa ${id}`;
    const zab = S.filter(s => s.razina === 'zabrana');
    box.innerHTML = trase.slice(0, 2).map(id => `<div class="ppc"><div class="k">${esc(nazivTrase(id))}</div><div class="v">${top(id) || 'bez presjeka razine uvjet/zabrana'}</div><div class="d">${dtxt(id)}</div></div>`).join('')
      + `<div class="ppc${zab.length ? ' crit' : ''}"><div class="k">Razina zabrana</div><div class="v">${zab.length ? zab.map(s => `${esc(s.objekt)}: ${esc(s.sloj_naziv)} ${kolicina(s)}`).join('; ') : 'nijedna mjera ne zadire u područje zabrane'}</div><div class="d">Razine su prijedlog [P] i ne zamjenjuju posebne uvjete javnopravnih tijela.</div></div>`;
    const f = $('pp-filt');
    if (f) {
      const opts = [['sve', 'Sve']].concat(trase.map(id => [id, `Trasa ${id}`]), [['zone', 'Zone širenja'], ['lok', 'Lokacije mjera']]);
      f.innerHTML = `<span class="tabs" role="group" aria-label="Filtar preklopa">${opts.map(([v, t]) => `<button type="button" data-f="${esc(v)}" aria-pressed="${st.filt === v}">${esc(t)}</button>`).join('')}</span><span class="note" id="pp-count"></span>`;
      f.querySelectorAll('button[data-f]').forEach(b => b.onclick = () => { st.filt = b.dataset.f; f.querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', x === b)); tablica(); crtajOgranicenja(); });
    }
  }

  // ---------------------------------------------------------------- javno
  function attach(refs) {
    R = refs; defs(); crtajPodloge(); mjereVidljivost();
    R.gPP.setAttribute('opacity', st.overlay ? Math.min(st.ppOp, 0.35) : st.ppOp);
    if (st.idx) [...st.on].forEach(id => { const s = sloj(id); if (s && st.data[s.list]) crtajSloj(s); });
    crtajOgranicenja(); rukovatelji(); primijeni();
  }
  async function init() {
    const b1 = $('btn-slojevi'), b2 = $('btn-preklop'), b3 = $('btn-full');
    if (b1) b1.onclick = () => panel();
    if (b2) b2.onclick = () => preklop();
    if (b3) b3.onclick = () => { const s = $('map-panel'); const on = !s.classList.contains('full'); s.classList.toggle('full', on); b3.setAttribute('aria-pressed', on); document.body.classList.toggle('nofl', on); };
    document.addEventListener('keydown', e => { if (e.key === 'Escape') { const s = $('map-panel'); if (s && s.classList.contains('full')) b3.click(); else panel(false); } });
    const sve = () => st.pod && st.pod.length && zumNa(st.pod.reduce((b, p) => [Math.min(b[0], p.x), Math.min(b[1], p.y), Math.max(b[2], p.x + p.w), Math.max(b[3], p.y + p.h)], [0, 0, R.W, R.H]), 0.02);
    [['z-in', () => zum(1.5)], ['z-out', () => zum(1 / 1.5)], ['z-fit', pocetno], ['z-grad', sve]].forEach(([id, f]) => { const b = $(id); if (b) b.onclick = f; });
    const bezPlanova = () => { [b1, b2, $('z-grad')].forEach(b => { if (b) b.hidden = true; }); const p = $('pp-panel'); if (p) p.hidden = true; };
    try {
      [st.pod, st.idx] = await Promise.all([getJSON('podloge.json'), getJSON('pp_index.json')]);
    } catch (e) { st.pod = null; st.idx = null; bezPlanova(); return; }   // karta prostornih planova grada još nije pripremljena (UPUTA.md, dio D)
    st.idx.listovi = st.idx.listovi || []; st.idx.planovi = st.idx.planovi || {}; st.idx.sukobi = st.idx.sukobi || [];
    // podloge: uključene one s oznakom zadano (ako nijedna nije označena, prva)
    const zad = st.pod.filter(p => p.zadano); (zad.length ? zad : st.pod.slice(0, 1)).forEach(p => st.podOn.add(p.id));
    // zadano uključeni slojevi (kontekst): označeni u indeksu ili granice
    slojevi().filter(s => s.zadano === true || (s.zadano == null && /^Granica /.test(s.naziv))).forEach(s => st.on.add(s.id));
    const lst = [...new Set([...st.on].map(id => sloj(id).list))];
    await Promise.all(lst.map(async l => { try { st.data[l] = await getJSON(`pp_${l}.json`); } catch (e) { /* bez granica */ } }));
    st.ready = true;
    const pnl = $('pp-panel'); if (pnl) pnl.hidden = false;
    const lb = $('pp-lbl'); if (lb) lb.textContent = `${st.idx.oznaka ? st.idx.oznaka + ' · ' : ''}razine su prijedlog [P]`;
    const nt = $('pp-note'); if (nt) nt.textContent = `${st.idx.napomena ? st.idx.napomena + ' ' : ''}Zabrana = zahvat u pravilu nije dopušten; uvjet = moguć uz posebne uvjete ili postupak; preporuka = okolnost za projektiranje; planski preduvjet = koridor ili prostor koji plan već predviđa. Razine su prijedlog [P] dok ih ne potvrdi pravna analiza; mjerodavni su posebni uvjeti javnopravnih tijela. Klik na redak prikazuje presjek na karti.`;
    if (R) attach(R);
    legenda(); sazetak(); tablica(); syncPanel();
  }
  return {init, attach, preklop, panel, zumNa, stanje: st};
})();
