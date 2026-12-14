/* Pustaka UI kecil tanpa dependensi: tema, toast, modal, tabel (cari/urut/CSV), grafik SVG */
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const rp = n => 'Rp' + Math.round(n || 0).toLocaleString('id-ID');
const SVGNS = 'http://www.w3.org/2000/svg';
const el = (tag, attrs = {}, parent) => { const e = document.createElementNS(SVGNS, tag); for (const k in attrs) { const v = attrs[k]; if (String(v).startsWith('var(')) e.style[k] = v; else e.setAttribute(k, v); } if (parent) parent.appendChild(e); return e; };

/* ---------- tema & sidebar ---------- */
$('#theme')?.addEventListener('click', () => {
  const t = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
  document.documentElement.dataset.theme = t; localStorage.setItem('theme', t);
});
$('#menu')?.addEventListener('click', () => $('aside').classList.toggle('open'));

/* ---------- toast ---------- */
function toast(msg, type = 'ok') {
  const t = document.createElement('div'); t.className = 'toast ' + (type === 'err' ? 'err' : '');
  t.textContent = msg; $('#toasts').appendChild(t);
  setTimeout(() => t.classList.add('hide'), 4500); setTimeout(() => t.remove(), 5000);
}
(window.FLASH || []).forEach(([c, m]) => toast(m, c));

/* ---------- modal ---------- */
function openModal(html, wide = false) {
  const ov = document.createElement('div'); ov.className = 'ov';
  ov.innerHTML = `<div class="modal ${wide ? 'wide' : ''}">${html}</div>`; document.body.appendChild(ov);
  const close = () => ov.remove();
  ov.addEventListener('click', e => { if (e.target === ov) close(); });
  document.addEventListener('keydown', function esc(e) { if (e.key === 'Escape') { close(); document.removeEventListener('keydown', esc); } });
  return { ov, box: $('.modal', ov), close };
}
function confirmDialog(msg, okText = 'Ya, lanjutkan') {
  return new Promise(res => {
    const m = openModal(`<h3>Konfirmasi</h3><p class="muted"></p><div class="acts">
      <button class="btn" data-x="0">Batal</button><button class="btn pri" data-x="1">${okText}</button></div>`);
    $('p', m.box).textContent = msg;
    m.box.addEventListener('click', e => { const b = e.target.closest('[data-x]'); if (b) { m.close(); res(b.dataset.x === '1'); } });
    m.ov.addEventListener('click', e => { if (e.target === m.ov) res(false); });
  });
}
/* tombol/form dengan data-confirm meminta konfirmasi dulu */
document.addEventListener('submit', async e => {
  const f = e.target, s = e.submitter, msg = (s && s.dataset.confirm) || f.dataset.confirm;
  if (!msg || f.dataset.ok) return;
  e.preventDefault();
  if (await confirmDialog(msg)) { f.dataset.ok = '1'; f.requestSubmit(s || undefined); }
});

/* ---------- form mode "lihat": terkunci, EDIT membuka kunci ---------- */
(function () {
  const f = $('form[data-view="1"]'); if (!f) return;
  const lock = on => $$('.lk', f).forEach(e => {
    if (!on && e.dataset.fixed === '1') return;
    if (e.tagName === 'SELECT') e.classList.toggle('locked', on); else { e.readOnly = on; e.classList.toggle('locked', on); }
  });
  lock(true);
  $('#b-edit').onclick = () => { lock(false); $('#b-save').disabled = false; $('#b-edit').disabled = true; f.dispatchEvent(new Event('input', { bubbles: true })); };
})();

/* ---------- tabel: cari, urut, export CSV ---------- */
function renumber(t) { let n = 0; $$('tbody tr[data-row]', t).forEach(r => { if (!r.classList.contains('hide-row')) { const c = $('.no', r); if (c) c.textContent = ++n; } }); return n; }
function applyFilter(t) {
  const q = ($(`[data-filter-for="${t.id}"]`)?.value || '').toLowerCase(), showAll = $(`[data-toggle-all="${t.id}"]`)?.checked;
  let vis = 0;
  $$('tbody tr[data-row]', t).forEach(r => {
    const hide = (q && !r.textContent.toLowerCase().includes(q)) || (r.dataset.layak === '0' && !showAll);
    r.classList.toggle('hide-row', hide); r.style.display = hide ? 'none' : ''; if (!hide) vis++;
    r.classList.toggle('dim', r.dataset.layak === '0');
  });
  renumber(t); const e = $('.empty-row', t); if (e) e.style.display = vis ? 'none' : '';
  const c = $(`[data-count-for="${t.id}"]`); if (c) c.textContent = vis;
}
$$('table[id]').forEach(t => {
  applyFilter(t);
  $(`[data-filter-for="${t.id}"]`)?.addEventListener('input', () => applyFilter(t));
  $(`[data-toggle-all="${t.id}"]`)?.addEventListener('change', () => applyFilter(t));
  $$('th[data-sort]', t).forEach((th, i) => th.addEventListener('click', () => {
    const dir = th.classList.contains('asc') ? -1 : 1, idx = th.cellIndex, num = th.dataset.sort === 'n';
    $$('th', t).forEach(x => x.classList.remove('asc', 'desc')); th.classList.add(dir === 1 ? 'asc' : 'desc');
    const tb = $('tbody', t), rows = $$('tr[data-row]', tb), val = r => { const c = r.cells[idx], v = c.dataset.v ?? c.textContent.trim(); return num ? parseFloat(String(v).replace(/[^\d.-]/g, '')) || 0 : v.toLowerCase(); };
    rows.sort((a, b) => (val(a) > val(b) ? 1 : val(a) < val(b) ? -1 : 0) * dir).forEach(r => tb.insertBefore(r, $('.empty-row', tb)));
    renumber(t);
  }));
});
$$('[data-export]').forEach(b => b.addEventListener('click', () => {
  const t = document.getElementById(b.dataset.export), lines = [];
  $$('tr', t).forEach(r => { if (r.classList.contains('hide-row') || r.classList.contains('empty-row')) return;
    lines.push($$('th,td', r).map(c => '"' + c.textContent.trim().replace(/\s+/g, ' ').replace(/"/g, '""') + '"').join(',')); });
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob(['\ufeff' + lines.join('\n')], { type: 'text/csv' }));
  a.download = (b.dataset.file || 'laporan') + '.csv'; a.click(); toast('File CSV diunduh.');
}));

/* ---------- angka naik (dashboard) ---------- */
$$('[data-count]').forEach(e => {
  const to = +e.dataset.count, rpf = e.dataset.fmt === 'rp', t0 = performance.now();
  const f = n => rpf ? rp(n) : Math.round(n).toLocaleString('id-ID');
  (function tick(t) { const p = Math.min((t - t0) / 700, 1); e.textContent = f(to * (1 - Math.pow(1 - p, 3))); if (p < 1) requestAnimationFrame(tick); })(t0);
});

/* ---------- grafik ---------- */
function donut(box, parts, centerTop, centerSub) {
  box.innerHTML = ''; const R = 52, C = 2 * Math.PI * R, tot = parts.reduce((a, p) => a + p.v, 0) || 1;
  const s = el('svg', { viewBox: '0 0 140 140', width: 140, height: 140 }, box);
  el('circle', { cx: 70, cy: 70, r: R, fill: 'none', stroke: 'var(--soft)', 'stroke-width': 18 }, s);
  let off = 0;
  parts.forEach(p => { const len = C * p.v / tot;
    const c = el('circle', { cx: 70, cy: 70, r: R, fill: 'none', stroke: p.c, 'stroke-width': 18, 'stroke-dasharray': `${len} ${C - len}`, 'stroke-dashoffset': -off, transform: 'rotate(-90 70 70)' }, s);
    el('title', {}, c).textContent = `${p.l}: ${rp(p.v)}`; off += len; });
  const t1 = el('text', { x: 70, y: 68, 'text-anchor': 'middle', 'font-size': 15, 'font-weight': 700, fill: 'var(--text)' }, s); t1.textContent = centerTop;
  const t2 = el('text', { x: 70, y: 84, 'text-anchor': 'middle', 'font-size': 9, fill: 'var(--muted)' }, s); t2.textContent = centerSub;
}
function stacked(box, items, colors, names) {
  box.innerHTML = ''; const W = 720, H = +(box.dataset.h || 220), p = { l: 62, r: 8, t: 12, b: 30 };
  const s = el('svg', { viewBox: `0 0 ${W} ${H}` }, box), max = Math.max(...items.map(i => i.a + i.b), 1);
  const nice = Math.pow(10, Math.floor(Math.log10(max))), top = Math.ceil(max / nice) * nice, bw = (W - p.l - p.r) / items.length;
  for (let i = 0; i <= 4; i++) { const y = p.t + (H - p.t - p.b) * (1 - i / 4);
    el('line', { x1: p.l, x2: W - p.r, y1: y, y2: y, stroke: 'var(--line)' }, s);
    const t = el('text', { x: p.l - 6, y: y + 3, 'text-anchor': 'end', 'font-size': 9.5, fill: 'var(--muted)' }, s); t.textContent = top * i / 4 >= 1e6 ? (top * i / 4 / 1e6).toFixed(0) + ' jt' : Math.round(top * i / 4); }
  const step = Math.ceil(items.length / 12);
  items.forEach((it, i) => {
    const x = p.l + i * bw + bw * .16, w = bw * .68, hA = (H - p.t - p.b) * it.a / top, hB = (H - p.t - p.b) * it.b / top, y0 = H - p.b;
    const g = el('g', {}, s);
    el('rect', { x, y: y0 - hA, width: w, height: hA, fill: colors[0], rx: 2 }, g);
    el('rect', { x, y: y0 - hA - hB, width: w, height: hB, fill: colors[1], rx: 2 }, g);
    el('title', {}, g).textContent = `${it.l}\n${names[0]}: ${rp(it.a)}\n${names[1]}: ${rp(it.b)}`;
    if (i % step === 0) { const t = el('text', { x: x + w / 2, y: H - 10, 'text-anchor': 'middle', 'font-size': 9.5, fill: 'var(--muted)' }, s); t.textContent = it.l; }
  });
}
$$('[data-stacked]').forEach(b => stacked(b, JSON.parse(b.dataset.json), JSON.parse(b.dataset.colors), JSON.parse(b.dataset.names)));
$$('[data-donut]').forEach(b => { const d = JSON.parse(b.dataset.parts); donut(b, d, b.dataset.top || '', b.dataset.sub || ''); });