const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const FAKE = '#e11d48', REAL = '#059669', ACC = '#6366f1';
const fmt = n => Number(n).toLocaleString();
const pct = (x, d = 1) => (x * 100).toFixed(d) + '%';
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
const api = async (u, o) => { const r = await fetch(u, o); const j = await r.json().catch(() => ({})); if (!r.ok) throw new Error(j.error || r.statusText); return j; };
const toast = m => { const t = $('#toast'); t.textContent = m; t.classList.add('show'); setTimeout(() => t.classList.remove('show'), 2400); };
const charts = {};
function chart(id, cfg) { charts[id]?.destroy(); charts[id] = new Chart($('#' + id), cfg); }
const kpi = (l, v, s = '', c = 'var(--accent)') => `<div class="kpi" style="--c:${c}"><span>${l}</span><b>${v}</b><small>${s}</small></div>`;
const verdictTag = l => `<span class="tag ${l.toLowerCase()}">${l.toUpperCase()}</span>`;

/* ---------- theme / nav ---------- */
function applyTheme(t) {
  document.documentElement.dataset.theme = t; localStorage.setItem('theme', t);
  const dark = t === 'dark';
  Chart.defaults.color = dark ? '#8b97b3' : '#64748b';
  Chart.defaults.borderColor = dark ? '#243050' : '#e2e8f0';
  Chart.defaults.font.family = 'Inter, system-ui, sans-serif';
}
applyTheme(localStorage.getItem('theme') || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'));
$('#themeBtn').onclick = () => { applyTheme(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark'); renderOverview(); renderModel(); if ($('#view-history').classList.contains('active')) loadHistory(); };
$('#menuBtn').onclick = () => $('#sidebar').classList.toggle('open');
const titles = {overview: 'Overview', analyze: 'Analyze Article', batch: 'Batch Analysis', model: 'Model Performance', history: 'History'};
function show(v) {
  if (!titles[v]) v = 'overview';
  $$('.view').forEach(e => e.classList.toggle('active', e.id === 'view-' + v));
  $$('nav a').forEach(a => a.classList.toggle('active', a.dataset.view === v));
  $('#pageTitle').textContent = titles[v]; $('#sidebar').classList.remove('open');
  if (v === 'history') loadHistory(); if (v === 'overview') { renderOverview(); } if (v === 'model') renderModel();
}
addEventListener('hashchange', () => show(location.hash.slice(1)));
let STATS, METRICS;

/* ---------- overview ---------- */
async function renderOverview() {
  STATS = STATS || await api('/api/stats'); METRICS = METRICS || await api('/api/metrics');
  const h = await api('/api/history').catch(() => ({summary: {total: 0}}));
  $('#kpis').innerHTML = kpi('Articles in dataset', fmt(STATS.total), 'training corpus') +
    kpi('Fake articles', fmt(STATS.fake), pct(STATS.fake / STATS.total) + ' of data', FAKE) +
    kpi('Real articles', fmt(STATS.real), pct(STATS.real / STATS.total) + ' of data', REAL) +
    kpi('Model accuracy', pct(METRICS.accuracy, 2), 'held-out test set', '#0ea5e9') +
    kpi('Your analyses', fmt(h.summary.total), 'run in this dashboard', '#a855f7');
  chart('chClass', {type: 'doughnut', data: {labels: ['Fake', 'Real'], datasets: [{data: [STATS.fake, STATS.real], backgroundColor: [FAKE, REAL], borderWidth: 0}]}, options: {maintainAspectRatio: false, cutout: '68%', plugins: {legend: {position: 'bottom'}}}});
  const subs = Object.keys(STATS.subjects);
  chart('chSubject', {type: 'bar', data: {labels: subs, datasets: [{label: 'Fake', data: subs.map(s => STATS.subjects[s].fake), backgroundColor: FAKE, borderRadius: 4}, {label: 'Real', data: subs.map(s => STATS.subjects[s].real), backgroundColor: REAL, borderRadius: 4}]}, options: {maintainAspectRatio: false, scales: {x: {stacked: true, grid: {display: false}}, y: {stacked: true}}, plugins: {legend: {position: 'bottom'}}}});
  const T = STATS.timeline;
  chart('chTimeline', {type: 'line', data: {labels: T.labels, datasets: [{label: 'Fake', data: T.fake, borderColor: FAKE, backgroundColor: FAKE + '22', fill: true, tension: .35, pointRadius: 0}, {label: 'Real', data: T.real, borderColor: REAL, backgroundColor: REAL + '22', fill: true, tension: .35, pointRadius: 0}]}, options: {maintainAspectRatio: false, interaction: {mode: 'index', intersect: false}, plugins: {legend: {position: 'bottom'}}, scales: {x: {ticks: {maxTicksLimit: 8}, grid: {display: false}}}}});
  const W = STATS.word_hist;
  chart('chWords', {type: 'bar', data: {labels: W.labels, datasets: [{label: 'Fake', data: W.fake, backgroundColor: FAKE, borderRadius: 4}, {label: 'Real', data: W.real, backgroundColor: REAL, borderRadius: 4}]}, options: {maintainAspectRatio: false, plugins: {legend: {position: 'bottom'}}, scales: {x: {grid: {display: false}}}}});
  for (const [k, id, col] of [['fake', 'chTopFake', FAKE], ['real', 'chTopReal', REAL]]) {
    const tw = STATS.top_words[k];
    chart(id, {type: 'bar', data: {labels: tw.map(w => w.word), datasets: [{data: tw.map(w => w.count), backgroundColor: col, borderRadius: 4}]}, options: {indexAxis: 'y', maintainAspectRatio: false, plugins: {legend: {display: false}}, scales: {y: {grid: {display: false}}}}});
  }
}

/* ---------- analyze ---------- */
const inText = $('#inText');
inText.oninput = () => { const n = inText.value.trim() ? inText.value.trim().split(/\s+/).length : 0; $('#wc').textContent = fmt(n) + ' words'; };
$('#btnClear').onclick = () => { inText.value = ''; $('#inTitle').value = ''; inText.oninput(); $('#anErr').textContent = ''; $('#resEmpty').hidden = false; $('#resBody').hidden = true; };
async function loadSamples() {
  const s = await api('/api/samples');
  $('#samples').innerHTML = s.map((x, i) => `<button class="sample" data-i="${i}">${verdictTag(x.label)}<span>${esc(x.title)}</span></button>`).join('');
  $$('.sample').forEach(b => b.onclick = () => { const x = s[b.dataset.i]; $('#inTitle').value = x.title; inText.value = x.text; inText.oninput(); toast('Sample loaded — actual label: ' + x.label); });
}
$('#btnReload').onclick = loadSamples;
$('#btnAnalyze').onclick = async () => {
  const b = $('#btnAnalyze'); $('#anErr').textContent = '';
  b.disabled = true; b.innerHTML = '<span class="spin"></span>Analyzing';
  try { renderResult(await api('/api/predict', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({title: $('#inTitle').value, text: inText.value})})); }
  catch (e) { $('#anErr').textContent = e.message; }
  b.disabled = false; b.textContent = 'Analyze article';
};
function renderResult(r) {
  $('#resEmpty').hidden = true; $('#resBody').hidden = false;
  const fake = r.label === 'Fake', col = fake ? FAKE : REAL;
  const arc = $('#gArc'); arc.style.stroke = col; requestAnimationFrame(() => arc.style.strokeDasharray = `${r.fake_probability * 100} 100`);
  $('#gPct').textContent = pct(r.fake_probability, 0);
  $('#vBadge').className = 'badge ' + r.label.toLowerCase(); $('#vBadge').textContent = fake ? '⚠ Likely FAKE' : '✓ Likely REAL';
  $('#vConf').textContent = `${pct(r.confidence, 0)} confidence · ${r.confidence_band} certainty`;
  $('#vChips').innerHTML = [`${fmt(r.word_count)} words`, `${r.known_terms} model terms matched`, `margin ${r.margin}`].map(c => `<span class="chip">${c}</span>`).join('');
  $('#vWarn').innerHTML = r.warnings.map(w => `<div class="warn">⚠ ${esc(w)}</div>`).join('');
  const max = Math.max(.001, ...[...r.toward_fake, ...r.toward_real].map(t => Math.abs(t.weight)));
  const list = (a, c) => a.length ? a.map(t => `<div class="term"><span title="${esc(t.term)}">${esc(t.term)}</span><div class="bar"><i style="width:${Math.abs(t.weight) / max * 100}%;background:${c}"></i></div></div>`).join('') : '<span class="muted">none</span>';
  $('#tFake').innerHTML = list(r.toward_fake, FAKE); $('#tReal').innerHTML = list(r.toward_real, REAL);
  const m = Math.max(.001, ...r.tokens.map(t => Math.abs(t[1])));
  $('#annot').innerHTML = r.tokens.map(([w, s]) => {
    if (!s || Math.abs(s) < m * .12) return esc(w);
    const a = Math.min(.55, .12 + Math.abs(s) / m * .45), c = s > 0 ? '225,29,72' : '5,150,105';
    return `<mark style="background:rgba(${c},${a})" title="${s > 0 ? 'fake' : 'real'} signal ${s}">${esc(w)}</mark>`;
  }).join('');
  $('#resultCard').scrollIntoView({behavior: 'smooth', block: 'nearest'});
}

/* ---------- batch ---------- */
let batchFile = null, jobId = null, bPage = 0, bTotal = 0, timer = null;
const B_SIZE = 50;
const drop = $('#drop');
const setFile = f => { batchFile = f; $('#fileName').textContent = f ? `${f.name} (${(f.size / 1048576).toFixed(1)} MB)` : ''; $('#btnBatch').disabled = !f; };
drop.onclick = () => $('#file').click(); $('#file').onchange = e => setFile(e.target.files[0]);
drop.ondragover = e => { e.preventDefault(); drop.classList.add('over'); }; drop.ondragleave = () => drop.classList.remove('over');
drop.ondrop = e => { e.preventDefault(); drop.classList.remove('over'); setFile(e.dataTransfer.files[0]); };
const dl = (name, content) => { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([content], {type: 'text/csv'})); a.download = name; a.click(); };
$('#btnTpl').onclick = () => dl('template.csv', 'title,text\n"Example headline","Paste the full article body here..."\n');
$('#btnBatch').onclick = async () => {
  const b = $('#btnBatch'); $('#bErr').textContent = ''; b.disabled = true; b.innerHTML = '<span class="spin"></span>Uploading';
  $('#batchOut').hidden = true; $('#btnDl').hidden = true; clearInterval(timer);
  try {
    const fd = new FormData(); fd.append('file', batchFile);
    const r = await api('/api/batch', {method: 'POST', body: fd});
    jobId = r.job; $('#progCard').hidden = false; updateProgress(r);
    timer = setInterval(pollJob, 800);
  } catch (e) { $('#bErr').textContent = e.message; b.disabled = false; b.textContent = 'Run analysis'; }
};
function updateProgress(s) {
  const p = s.total ? s.processed / s.total : 0;
  $('#progBar').style.width = (p * 100) + '%'; $('#progPct').textContent = (p * 100).toFixed(0) + '%';
  $('#progTxt').textContent = `Analyzing ${fmt(s.processed)} / ${fmt(s.total)} articles…`;
  $('#bKpis').innerHTML = kpi('Analyzed', fmt(s.processed), `of ${fmt(s.total)} rows`) + kpi('Flagged fake', fmt(s.fake), s.processed ? pct(s.fake / s.processed) : '', FAKE) + kpi('Looks real', fmt(s.real), s.processed ? pct(s.real / s.processed) : '', REAL);
  $('#batchOut').hidden = false;
}
async function pollJob() {
  try {
    const s = await api('/api/batch/' + jobId); updateProgress(s);
    if (s.status === 'done' || s.status === 'error') {
      clearInterval(timer); const b = $('#btnBatch'); b.disabled = false; b.textContent = 'Run analysis';
      if (s.status === 'error') { $('#bErr').textContent = s.error; return; }
      $('#progTxt').textContent = `Done — ${fmt(s.total)} articles analyzed`;
      $('#btnDl').hidden = false; $('#btnDl').href = `/api/batch/${jobId}/download`; toast('Batch complete'); bPage = 0; loadBatchPage();
    } else if (s.processed && $('#bTable tbody').children.length === 0) loadBatchPage();
  } catch (e) { clearInterval(timer); $('#bErr').textContent = e.message; $('#btnBatch').disabled = false; $('#btnBatch').textContent = 'Run analysis'; }
}
async function loadBatchPage() {
  const f = $('#bFilter').value, r = await api(`/api/batch/${jobId}/rows?page=${bPage}&size=${B_SIZE}` + (f ? `&label=${f}` : ''));
  bTotal = r.total; const pages = Math.max(1, Math.ceil(bTotal / B_SIZE));
  $('#bPage').textContent = `Page ${bPage + 1} of ${fmt(pages)} · ${fmt(bTotal)} rows`;
  $('#bPrev').disabled = bPage === 0; $('#bNext').disabled = bPage + 1 >= pages;
  $('#bTable tbody').innerHTML = r.rows.map(x => `<tr><td>${x.row}</td><td class="snip"><b>${esc(x.title)}</b>${esc(x.snippet)}…</td><td>${verdictTag(x.label)}</td><td>${pct(x.fake_probability, 0)}</td><td>${pct(x.confidence, 0)}</td></tr>`).join('');
}
$('#bPrev').onclick = () => { bPage--; loadBatchPage(); }; $('#bNext').onclick = () => { bPage++; loadBatchPage(); };
$('#bFilter').onchange = () => { bPage = 0; loadBatchPage(); };

/* ---------- model ---------- */
async function renderModel() {
  METRICS = METRICS || await api('/api/metrics'); const M = METRICS;
  $('#mKpis').innerHTML = kpi('Accuracy', pct(M.accuracy, 2), `${fmt(M.test_size)} test articles`, '#0ea5e9') + kpi('Precision', pct(M.precision, 2), '', ACC) + kpi('Recall', pct(M.recall, 2), '', '#a855f7') + kpi('F1 score', pct(M.f1, 2), '', '#f59e0b') + kpi('ROC AUC', M.auc.toFixed(4), '', REAL);
  const [[tn, fp], [fn, tp]] = M.confusion;
  $('#cm').innerHTML = `<div class="cm"><div></div><div class="h">Pred. Real</div><div class="h">Pred. Fake</div>
    <div class="h">Actual<br>Real</div><div class="c" style="background:var(--real-bg);color:var(--real)"><b>${fmt(tn)}</b><small>true negative</small></div><div class="c" style="background:var(--warn-bg);color:var(--warn)"><b>${fmt(fp)}</b><small>false positive</small></div>
    <div class="h">Actual<br>Fake</div><div class="c" style="background:var(--warn-bg);color:var(--warn)"><b>${fmt(fn)}</b><small>false negative</small></div><div class="c" style="background:var(--real-bg);color:var(--real)"><b>${fmt(tp)}</b><small>true positive</small></div></div>
    <p class="muted" style="margin-top:14px">${M.best_model}</p>`;
  chart('chRoc', {type: 'line', data: {labels: M.roc.fpr, datasets: [{label: 'ROC (AUC ' + M.auc.toFixed(4) + ')', data: M.roc.tpr, borderColor: ACC, backgroundColor: ACC + '22', fill: true, pointRadius: 0, tension: .1}, {label: 'Chance', data: M.roc.fpr, borderColor: '#94a3b8', borderDash: [5, 5], pointRadius: 0}]}, options: {maintainAspectRatio: false, scales: {x: {title: {display: true, text: 'False positive rate'}, ticks: {maxTicksLimit: 6}}, y: {title: {display: true, text: 'True positive rate'}, min: 0, max: 1}}, plugins: {legend: {position: 'bottom'}}}});
  const C = M.comparison, cols = [ACC, '#0ea5e9', '#f59e0b', '#a855f7'];
  chart('chCmp', {type: 'bar', data: {labels: ['Accuracy', 'Precision', 'Recall', 'F1'], datasets: C.map((c, i) => ({label: c.name, data: [c.accuracy, c.precision, c.recall, c.f1].map(v => +(v * 100).toFixed(2)), backgroundColor: cols[i], borderRadius: 4}))}, options: {maintainAspectRatio: false, scales: {y: {min: 90, max: 100, ticks: {callback: v => v + '%'}}, x: {grid: {display: false}}}, plugins: {legend: {position: 'bottom'}}}});
  $('#cmpTable').innerHTML = '<thead><tr><th>Model</th><th>Acc</th><th>Prec</th><th>Recall</th><th>F1</th></tr></thead><tbody>' + C.map((c, i) => `<tr><td><b>${c.name}</b>${i === 0 ? ' <span class="tag real">BEST</span>' : ''}</td><td>${pct(c.accuracy, 2)}</td><td>${pct(c.precision, 2)}</td><td>${pct(c.recall, 2)}</td><td>${pct(c.f1, 2)}</td></tr>`).join('') + '</tbody>';
}

/* ---------- history ---------- */
async function loadHistory() {
  const {items, summary: s} = await api('/api/history');
  $('#hKpis').innerHTML = kpi('Total analyses', fmt(s.total)) + kpi('Flagged fake', fmt(s.fake), s.total ? pct(s.fake / s.total, 0) : '', FAKE) + kpi('Flagged real', fmt(s.real), s.total ? pct(s.real / s.total, 0) : '', REAL) + kpi('Avg confidence', pct(s.avg_confidence, 0), '', '#a855f7');
  chart('chHistSplit', {type: 'doughnut', data: {labels: ['Fake', 'Real'], datasets: [{data: [s.fake, s.real], backgroundColor: [FAKE, REAL], borderWidth: 0}]}, options: {maintainAspectRatio: false, cutout: '68%', plugins: {legend: {position: 'bottom'}}}});
  chart('chHistDay', {type: 'bar', data: {labels: s.daily.map(d => d.d), datasets: [{label: 'Fake', data: s.daily.map(d => d.fake), backgroundColor: FAKE, borderRadius: 4}, {label: 'Real', data: s.daily.map(d => d.real), backgroundColor: REAL, borderRadius: 4}]}, options: {maintainAspectRatio: false, scales: {x: {stacked: true, grid: {display: false}}, y: {stacked: true, ticks: {precision: 0}}}, plugins: {legend: {position: 'bottom'}}}});
  $('#hTable tbody').innerHTML = items.length ? items.map(x => `<tr><td>${new Date(x.ts * 1000).toLocaleString()}</td><td class="snip"><b>${esc(x.title || '(no title)')}</b>${esc(x.snippet)}…</td><td>${x.source}</td><td>${verdictTag(x.label)}</td><td>${pct(x.confidence, 0)}</td></tr>`).join('') : '<tr><td colspan="5" class="muted" style="text-align:center;padding:30px">No analyses yet — try the Analyze Article page.</td></tr>';
}
$('#btnWipe').onclick = async () => { if (confirm('Delete all prediction history?')) { await api('/api/history', {method: 'DELETE'}); loadHistory(); toast('History cleared'); } };

/* ---------- boot ---------- */
api('/api/health').then(h => { $('#healthPill').classList.add('ok'); $('#healthTxt').textContent = 'Model online'; }).catch(() => { $('#healthPill').classList.add('bad'); $('#healthTxt').textContent = 'Backend offline'; });
loadSamples(); show(location.hash.slice(1) || 'overview');
