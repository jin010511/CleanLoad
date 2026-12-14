const $ = (sel) => document.querySelector(sel);
const fmt = {
  t: (v) => `${v.toFixed(1)} t`,
  kg: (v) => `${Math.round(v).toLocaleString()} kg`,
  krw: (v) => `₩${Math.round(v).toLocaleString('en-US')}`,
  pct: (v) => `${v > 0 ? '+' : ''}${v.toFixed(1)}%`,
  km: (v) => `${v.toFixed(1)} km`,
  h: (v) => `${v.toFixed(0)} h`,
};

let PLAN = null;
let showClean = true;
let showDirty = true;

async function init() {
  try {
    const embedded = window.__CLEANLOAD__;
    const [overview, plan, audits] = embedded
      ? [embedded.overview, embedded.plan, embedded.audits]
      : await Promise.all([
          fetch('/api/overview').then((r) => r.json()),
          fetch('/api/plan').then((r) => r.json()),
          fetch('/api/audits').then((r) => r.json()),
        ]);
    PLAN = plan;
    renderKpis(overview);
    renderCompare(overview);
    renderBars(overview);
    renderPlan(plan);
    renderAudits(audits.priority, audits.model);
    document.querySelector('#model-auc').textContent = `model AUC ${audits.model.auc.toFixed(2)}`;
    document.querySelector('#method-auc').textContent = audits.model.auc.toFixed(2);
    const cal = audits.model.calibration || [];
    const pick = (bin) => cal.find((c) => c.bin === bin);
    const top = pick('0.80-0.95'), mid = pick('0.50-0.80'), low = pick('0.00-0.20');
    if (top && mid && low) {
      document.querySelector('#calibration').textContent =
        `Not a black box: on the held-out weeks, ${Math.round(top.observed_rate * 100)}% of the stops scored ${top.bin} did arrive contaminated (n=${top.n}); ` +
        `${Math.round(mid.observed_rate * 100)}% in ${mid.bin} (n=${mid.n}); ${Math.round(low.observed_rate * 100)}% below 0.20 (n=${low.n}).`;
    }
    document.querySelector('#recycling-pill').textContent =
      `Recycling rate ${overview.baseline.recycling_rate_pct.toFixed(1)}% → ${overview.cleanload.recycling_rate_pct.toFixed(1)}%`;
    wireToggles();
    drawMap();
  } catch (err) {
    document.querySelector('#kpis').innerHTML = `<div class="kpi skeleton">Could not load the simulation: ${err.message}</div>`;
  }
}

function renderKpis(o) {
  const d = o.delta;
  const runs = o.runs || 1;
  const cards = [
    { label: 'Recyclables recovered', value: fmt.pct(d.recycled_t_pct), cls: 'up',
      sub: `+${d.recycled_t.toFixed(1)} t per quarter · range ${o.spread.recycled_t.min.toFixed(1)} to ${o.spread.recycled_t.max.toFixed(1)}% over ${runs} runs` },
    { label: 'Loads rejected at the facility', value: fmt.pct(d.rejected_t_pct), cls: 'down',
      sub: `${o.baseline.rejected_loads.toFixed(0)} → ${o.cleanload.rejected_loads.toFixed(0)} loads, ${o.baseline.rejected_t.toFixed(0)} → ${o.cleanload.rejected_t.toFixed(0)} t` },
    { label: 'Driver hours', value: fmt.pct(d.hours_pct), cls: 'down',
      sub: `${fmt.h(o.baseline.hours)} → ${fmt.h(o.cleanload.hours)} over the same 12 weeks` },
    { label: 'Operating cost', value: fmt.pct(d.cost_pct), cls: 'down',
      sub: `${fmt.krw(d.cost_krw)} per quarter vs today, including landfill cost` },
  ];
  $('#kpis').innerHTML = cards.map((c) => `
    <div class="kpi">
      <div class="label">${c.label}</div>
      <div class="value ${c.cls}">${c.value}</div>
      <div class="sub">${c.sub}</div>
    </div>`).join('');
}

function renderCompare(o) {
  const b = o.baseline, c = o.cleanload, d = o.delta;
  const rows = [
    ['Stops visited', b.visits.toLocaleString(), c.visits.toLocaleString(), fmt.pct((c.visits - b.visits) / b.visits * 100), 'good'],
    ['Distance driven', fmt.km(b.km), fmt.km(c.km), fmt.pct(d.km_pct), d.km_pct <= 0 ? 'good' : 'bad'],
    ['Driver hours', fmt.h(b.hours), fmt.h(c.hours), fmt.pct(d.hours_pct), 'good'],
    ['Collected', fmt.t(b.collected_t), fmt.t(c.collected_t), '—', ''],
    ['Recycled', fmt.t(b.recycled_t), fmt.t(c.recycled_t), fmt.pct(d.recycled_t_pct), 'good'],
    ['Landfilled after rejection', fmt.t(b.rejected_t), fmt.t(c.rejected_t), fmt.pct(d.rejected_t_pct), 'good'],
    ['Sent to pre-sort', fmt.t(b.presort_t), fmt.t(c.presort_t), '—', ''],
    ['Recycling rate', `${b.recycling_rate_pct.toFixed(1)}%`, `${c.recycling_rate_pct.toFixed(1)}%`,
      fmt.pct(c.recycling_rate_pct - b.recycling_rate_pct), 'good'],
    ['Cost (12 weeks)', fmt.krw(b.cost_krw), fmt.krw(c.cost_krw), fmt.pct(d.cost_pct), 'good'],
    ['CO₂ (12 weeks)', `${(b.co2_kg / 1000).toFixed(1)} t`, `${(c.co2_kg / 1000).toFixed(1)} t`, fmt.pct(d.co2_pct), 'good'],
  ];
  $('#compare-body').innerHTML = rows.map(([m, a, bb, ch, cls]) => `
    <tr><td>${m}</td><td>${a}</td><td>${bb}</td><td class="${cls}">${ch}</td></tr>`).join('');
}

function renderBars(o) {
  const b = o.baseline, c = o.cleanload;
  const maxR = Math.max(b.recycled_t, c.recycled_t);
  const maxJ = Math.max(b.rejected_t, c.rejected_t, 1);
  $('#bar-base').style.width = `${(b.recycled_t / maxR) * 100}%`;
  $('#bar-clean').style.width = `${(c.recycled_t / maxR) * 100}%`;
  $('#bar-base-v').textContent = fmt.t(b.recycled_t);
  $('#bar-clean-v').textContent = fmt.t(c.recycled_t);
  $('#bar-rej-base').style.width = `${(b.rejected_t / maxJ) * 100}%`;
  $('#bar-rej-clean').style.width = `${(c.rejected_t / maxJ) * 100}%`;
  $('#bar-rej-base-v').textContent = fmt.t(b.rejected_t);
  $('#bar-rej-clean-v').textContent = fmt.t(c.rejected_t);
  requestAnimationFrame(() => {
    document.querySelectorAll('.bar i').forEach((el) => { el.style.transition = 'width .8s ease'; });
  });
}

function renderPlan(plan) {
  const s = plan.summary;
  $('#map-summary').textContent =
    `${s.due_stops} stops due · ${s.clean_routes} clean + ${s.presort_routes} pre-sort routes · ${s.km} km`;
  $('#day-stats').innerHTML = [
    ['Stops due', s.due_stops],
    ['Clean load', `${s.clean_t} t`],
    ['Pre-sort load', `${s.presort_t} t`],
    ['Routes', `${s.clean_routes + s.presort_routes}`],
    ['Distance', `${s.km} km`],
  ].map(([k, v]) => `<dt>${k}</dt><dd>${v}</dd>`).join('');

  $('#route-list').innerHTML = plan.routes.map((r) => `
    <li>
      <span class="tag ${r.clean ? 'clean' : 'dirty'}">${r.clean ? 'MRF' : 'PRE-SORT'}</span>
      <span>${r.id} · ${r.stop_ids.length} stops</span>
      <span class="num">${(r.load_kg / 1000).toFixed(1)} t</span>
    </li>`).join('');
}

function renderAudits(list, model) {
  $('#audit-list').innerHTML = list.map((r) => {
    const why = (r.explain || []).slice(0, 2).map((e) => {
      const name = e.feature.replace(/_/g, ' ').replace('type ', 'type: ');
      return `<b>${name}</b> ${e.contribution > 0 ? 'raises' : 'lowers'} risk`;
    }).join(' · ');
    return `
      <div class="audit">
        <div class="name">${r.name}</div>
        <div class="score">${(r.risk * 100).toFixed(0)}%</div>
        <div class="meta">${r.type} · ${r.weeks_since_audit.toFixed(1)} weeks since last audit · last seen ${r.last_contamination == null ? 'no audit yet' : (r.last_contamination * 100).toFixed(0) + '% contamination'}</div>
        <div class="why-line">${why}</div>
      </div>`;
  }).join('');
}

/* ------------------------------------------------------------------ map */
const W = { x0: -150, y0: -260, x1: 2550, y1: 2320 };

function project(x, y, canvas) {
  const pad = 26;
  const w = canvas.width - pad * 2, h = canvas.height - pad * 2;
  const sx = w / (W.x1 - W.x0), sy = h / (W.y1 - W.y0);
  const s = Math.min(sx, sy);
  const ox = pad + (w - (W.x1 - W.x0) * s) / 2;
  const oy = pad + (h - (W.y1 - W.y0) * s) / 2;
  return [ox + (x - W.x0) * s, oy + (y - W.y0) * s];
}

function drawMap() {
  if (!PLAN) return;
  const canvas = $('#map');
  const ctx = canvas.getContext('2d');
  const dpr = window.devicePixelRatio || 1;
  const cssW = canvas.clientWidth || 960;
  canvas.width = Math.round(cssW * dpr);
  canvas.height = Math.round(cssW * 0.73 * dpr);
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  const cw = canvas.width / dpr, ch = canvas.height / dpr;
  canvas.dataset.cw = cw; canvas.dataset.ch = ch;

  ctx.clearRect(0, 0, cw, ch);
  // district ground
  const [dx0, dy0] = project(0, 0, { width: cw, height: ch });
  const [dx1, dy1] = project(2400, 2000, { width: cw, height: ch });
  ctx.fillStyle = '#f2f7f4';
  ctx.fillRect(dx0, dy0, dx1 - dx0, dy1 - dy0);
  ctx.strokeStyle = '#d7e3dd';
  ctx.lineWidth = 1.5;
  ctx.strokeRect(dx0, dy0, dx1 - dx0, dy1 - dy0);

  // 200 m grid
  ctx.strokeStyle = '#e6efea';
  ctx.lineWidth = 1;
  for (let x = 200; x < 2400; x += 200) {
    const [px] = project(x, 0, { width: cw, height: ch });
    ctx.beginPath(); ctx.moveTo(px, dy0); ctx.lineTo(px, dy1); ctx.stroke();
  }
  for (let y = 200; y < 2000; y += 200) {
    const [, py] = project(0, y, { width: cw, height: ch });
    ctx.beginPath(); ctx.moveTo(dx0, py); ctx.lineTo(dx1, py); ctx.stroke();
  }
  // zone dividers
  ctx.strokeStyle = '#cfe0d8'; ctx.setLineDash([6, 6]); ctx.lineWidth = 1.5;
  [800, 1600].forEach((x) => {
    const [px] = project(x, 0, { width: cw, height: ch });
    ctx.beginPath(); ctx.moveTo(px, dy0); ctx.lineTo(px, dy1); ctx.stroke();
  });
  ctx.setLineDash([]);
  ['Zone 1', 'Zone 2', 'Zone 3'].forEach((label, i) => {
    const [px] = project(400 + i * 800, 1980, { width: cw, height: ch });
    ctx.fillStyle = '#9fb5ad'; ctx.font = '600 10px Inter, sans-serif'; ctx.textAlign = 'center';
    ctx.fillText(label, px, dy1 - 8);
  });

  // routes
  PLAN.routes.forEach((r) => {
    if (r.clean && !showClean) return;
    if (!r.clean && !showDirty) return;
    ctx.beginPath();
    r.path.forEach((p, i) => {
      const [px, py] = project(p.x, p.y, { width: cw, height: ch });
      i ? ctx.lineTo(px, py) : ctx.moveTo(px, py);
    });
    ctx.strokeStyle = r.clean ? 'rgba(14,122,95,.55)' : 'rgba(194,118,26,.6)';
    ctx.lineWidth = 3.2;
    ctx.lineJoin = 'round'; ctx.lineCap = 'round';
    ctx.stroke();
  });

  // stops
  PLAN.stops.forEach((s) => {
    const [px, py] = project(s.x, s.y, { width: cw, height: ch });
    const risky = s.risk >= 0.8;
    const r = 2.6 + Math.sqrt(s.capacity_kg) / 12;
    ctx.beginPath();
    ctx.arc(px, py, r, 0, Math.PI * 2);
    if (!s.due) {
      ctx.fillStyle = '#d3ded8';
    } else if (risky) {
      ctx.fillStyle = '#c2761a';
    } else {
      ctx.fillStyle = '#0e7a5f';
    }
    ctx.fill();
    ctx.lineWidth = 1.2;
    ctx.strokeStyle = '#ffffff';
    ctx.stroke();
  });

  // facilities
  marker(ctx, project(PLAN.depot.x, PLAN.depot.y, { width: cw, height: ch }), 'MRF / yard', '#0e7a5f');
  marker(ctx, project(PLAN.presort.x, PLAN.presort.y, { width: cw, height: ch }), 'Pre-sort', '#c2761a');
}

function marker(ctx, [x, y], label, color) {
  ctx.fillStyle = color;
  ctx.beginPath();
  ctx.roundRect(x - 9, y - 9, 18, 18, 4);
  ctx.fill();
  ctx.fillStyle = '#fff';
  ctx.font = '700 9px Inter, sans-serif';
  ctx.textAlign = 'center';
  ctx.fillText('■', x, y + 3);
  ctx.fillStyle = color;
  ctx.font = '600 10.5px Inter, sans-serif';
  ctx.textAlign = 'left';
  ctx.fillText(label, x + 13, y + 4);
}

/* hover / click */
document.addEventListener('DOMContentLoaded', () => {
  const canvas = $('#map');
  canvas.addEventListener('click', (ev) => {
    if (!PLAN) return;
    const rect = canvas.getBoundingClientRect();
    const mx = ev.clientX - rect.left, my = ev.clientY - rect.top;
    let best = null, bestD = 14;
    PLAN.stops.forEach((s) => {
      const [px, py] = project(s.x, s.y, { width: rect.width, height: rect.height });
      const d = Math.hypot(px - mx, py - my);
      if (d < bestD) { best = s; bestD = d; }
    });
    if (best) showStop(best);
  });
  window.addEventListener('resize', () => { drawMap(); });
});

function showStop(s) {
  const card = $('#stop-card');
  card.hidden = false;
  $('#stop-name').textContent = s.name;
  $('#stop-meta').textContent = `${s.type} · ${s.capacity_kg} kg bin · ${Math.round(s.fill_kg)} kg waiting${s.due ? ' · due today' : ' · not due'}`;
  $('#stop-risk-fill').style.width = `${Math.min(100, s.risk * 100)}%`;
  $('#stop-risk').textContent = `${(s.risk * 100).toFixed(0)}%`;
  $('#stop-why').innerHTML = (s.explain || []).map((e) =>
    `<li><b>${e.feature.replace(/_/g, ' ')}</b> · ${e.contribution > 0 ? '+' : ''}${e.contribution.toFixed(2)} log-odds (value ${e.value})</li>`).join('');
  card.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

function wireToggles() {
  $('#toggle-clean').addEventListener('click', (ev) => {
    showClean = !showClean;
    ev.currentTarget.dataset.on = showClean ? '1' : '0';
    drawMap();
  });
  $('#toggle-dirty').addEventListener('click', (ev) => {
    showDirty = !showDirty;
    ev.currentTarget.dataset.on = showDirty ? '1' : '0';
    drawMap();
  });
}

/* Run last: the map's projection constants are declared above this line, and the embedded
   payload path has no await before the first draw, so init() must come after every
   top-level declaration. */
init();
