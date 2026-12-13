const TZ = 'America/Sao_Paulo';
const FAV = 'FURIA';
const LIVE_HOURS = 4;
const $app = document.getElementById('app');
const cache = {};

const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const initials = n => String(n).replace(/^(Team|The)\s+/i, '').split(/[\s.-]+/).filter(Boolean).slice(0, 2).map(w => w[0]).join('').toUpperCase() || '?';
const cap = s => s ? s[0].toUpperCase() + s.slice(1) : s;

async function load(name) {
  if (cache[name]) return cache[name];
  const ctl = new AbortController();
  const t = setTimeout(() => ctl.abort(), 10000);
  try {
    const r = await fetch(`data/${name}.json`, { signal: ctl.signal, cache: 'no-cache' });
    if (!r.ok) throw new Error(`erro ${r.status}`);
    return (cache[name] = await r.json());
  } finally { clearTimeout(t); }
}

/* foto do time; sem foto, círculo com as iniciais */
function logo(team, size) {
  const name = team?.name || 'A definir';
  const st = size ? ` style="--sz:${size}px"` : '';
  if (team?.logo) return `<span class="logo"${st}><img src="${esc(team.logo)}" alt="" loading="lazy" data-ini="${esc(initials(name))}"></span>`;
  return `<span class="logo mono"${st} aria-hidden="true">${name === 'A definir' ? '?' : esc(initials(name))}</span>`;
}
document.addEventListener('error', e => {
  const img = e.target;
  if (img.tagName !== 'IMG' || !img.dataset.ini) return;
  const box = img.parentNode; box.classList.add('mono'); box.textContent = img.dataset.ini;
}, true);

const fmt = (iso, opts) => new Intl.DateTimeFormat('pt-BR', { timeZone: TZ, ...opts }).format(new Date(iso));
const hour = iso => fmt(iso, { hour: '2-digit', minute: '2-digit' });
const dayKey = iso => fmt(iso, { year: 'numeric', month: '2-digit', day: '2-digit' });
function dayLabel(iso) {
  const k = dayKey(iso), now = Date.now();
  const rel = { [dayKey(new Date(now).toISOString())]: 'Hoje', [dayKey(new Date(now + 864e5).toISOString())]: 'Amanhã', [dayKey(new Date(now - 864e5).toISOString())]: 'Ontem' }[k];
  const full = cap(fmt(iso, { weekday: 'long', day: 'numeric', month: 'long' }));
  return rel ? `${rel}<small>${esc(full)}</small>` : esc(full);
}
const STAGE = s => String(s || '').replace(/^Group/, 'Grupo').replace(/^Round/, 'Rodada');

function status(m) {
  const t = Date.parse(m.time), now = Date.now();
  if (m.score && m.score.some(x => x !== '' && x != null)) return 'done';
  if (now >= t && now - t < LIVE_HOURS * 36e5) return 'live';
  return now >= t ? 'old' : 'next';
}
function winner(m) {
  if (!m.score) return null;
  const [a, b] = m.score.map(x => x === 'W' ? 99 : x === 'FF' ? -1 : Number(x));
  return a > b ? 'a' : b > a ? 'b' : null;
}
const isFav = m => m.a.name === FAV || m.b.name === FAV;

/* linha de partida no estilo placar */
function matchRow(m) {
  const st = status(m), w = st === 'done' ? winner(m) : null;
  const left = st === 'done' ? `<div class="st ft">Fim<small>${hour(m.time)}</small></div>`
    : st === 'live' ? `<div class="st"><span class="badge live">AO VIVO</span><small>${esc(m.format)}</small></div>`
    : `<div class="st">${hour(m.time)}<small>${esc(m.format)}</small></div>`;
  const line = (t, side) => {
    const cls = t.name === 'A definir' ? 'tbd' : w ? (w === side ? 'w' : 'l') : '';
    const sc = st === 'done' ? esc(m.score[side === 'a' ? 0 : 1]) : '';
    return `<div class="tl ${cls}" title="${esc(t.name)}">${logo(t)}<span class="n">${esc(t.short && t.short.length < t.name.length && t.name.length > 16 ? t.short : t.name)}</span><span class="s">${sc}</span></div>`;
  };
  return `<div class="mr${isFav(m) ? ' fav' : ''}">${left}<div class="tms">${line(m.a, 'a')}${line(m.b, 'b')}</div></div>`;
}

/* agrupa por dia e, dentro do dia, por campeonato */
function dayBlocks(list) {
  const days = [];
  for (const m of list) {
    const k = dayKey(m.time);
    let d = days[days.length - 1];
    if (!d || d.k !== k) days.push(d = { k, iso: m.time, evs: [] });
    let e = d.evs.find(x => x.name === m.event);
    if (!e) d.evs.push(e = { name: m.event, items: [] });
    e.items.push(m);
  }
  return days.map(d => `<div class="day">${dayLabel(d.iso)}</div>` + d.evs.map(e => {
    const stages = [...new Set(e.items.map(x => STAGE(x.stage)).filter(Boolean))].join(', ');
    return `<section class="card evg"><div class="evh"><b>${esc(e.name)}</b><span>${esc(stages)}</span></div>${e.items.map(matchRow).join('')}</section>`;
  }).join('')).join('');
}

const skel = n => Array.from({ length: n }, () => '<div class="skel"></div>').join('');
const head = (t, p) => `<div class="ph"><h1>${t}</h1>${p ? `<p>${p}</p>` : ''}</div>`;
function fail(err, retry) {
  $app.innerHTML = `<div class="card empty"><b>Não deu para carregar agora</b>Confira a internet e tente de novo.<br><br><button class="more" id="retry">Tentar de novo</button></div>`;
  document.getElementById('retry').onclick = retry;
}
function setUpd(iso, label) {
  const d = new Date(iso.length === 10 ? iso + 'T12:00:00Z' : iso);
  document.getElementById('upd').textContent = `${label} ${fmt(d, { day: '2-digit', month: 'short' }).replace('.', '')}${iso.length > 10 ? ', ' + hour(d) : ''}`;
}

/* ---------- Ranking ---------- */
async function viewRank() {
  $app.innerHTML = head('Ranking mundial') + skel(8);
  const d = await load('ranking');
  setUpd(d.updatedAt, 'Ranking de');
  const max = d.teams[0].points, min = d.teams[d.teams.length - 1].points;
  const delta = t => {
    if (d.hasPrevious === false) return '';
    const p = t.previousRank;
    return p == null ? '<small class="new">NOVO</small>' : p > t.rank ? `<small class="up">▲ ${p - t.rank}</small>` : p < t.rank ? `<small class="down">▼ ${t.rank - p}</small>` : '<small class="same">—</small>';
  };
  const [a, b, c] = d.teams;
  const pd = (t, cls) => `<div class="card pd ${cls}${t.name === FAV ? ' fav' : ''}"><span class="medal">#${t.rank}</span>${logo(t)}<div class="nm">${esc(t.name)}</div><div class="pt">${t.points} pts</div></div>`;
  const rows = d.teams.slice(3).map(t => `<li class="${t.name === FAV ? 'fav' : ''}"><span class="pos">${t.rank}</span>${logo(t)}
      <div class="who"><div class="nm">${esc(t.name)}</div><div class="pl">${esc(t.players.join(' · '))}</div><div class="bar"><i style="width:${Math.max(6, Math.round((t.points - min * .9) / (max - min * .9) * 100))}%"></i></div></div>
      <div class="pts">${t.points}${delta(t)}</div></li>`).join('');
  $app.innerHTML = head('Ranking mundial', `Top 40 do ${d.source.startsWith('HLTV') ? 'ranking da HLTV' : 'ranking oficial da Valve'} · ${fmt(d.updatedAt + 'T12:00:00Z', { day: 'numeric', month: 'long', year: 'numeric' })}`) +
    `<div class="podium">${pd(b, 'p2')}${pd(a, 'p1')}${pd(c, 'p3')}</div>
    <div class="sec"><h2>Classificação</h2><small>${d.hasPrevious === false ? 'pontos' : 'pontos · variação'}</small></div>
    <ol class="card rk" start="4">${rows}</ol>
    <p class="src">Fonte: <a href="${esc(d.sourceUrl)}" target="_blank" rel="noopener">${esc(d.source)}</a>. Atualizado toda sexta-feira.</p>`;
}

/* ---------- Partidas ---------- */
const state = { tab: null, top: true, more: 0 };
async function viewPartidas() {
  $app.innerHTML = head('Partidas') + skel(6);
  const [d, r] = await Promise.all([load('partidas'), load('ranking').catch(() => ({ teams: [] }))]);
  setUpd(d.updatedAt, 'Atualizado');
  const top = new Set(r.teams.filter(t => t.rank <= 20).map(t => t.lq || t.name));
  const keep = m => !state.top || top.has(m.a.name) || top.has(m.b.name) || /major/i.test(m.event);
  const all = d.matches.filter(keep);
  const groups = {
    live: all.filter(m => status(m) === 'live'),
    next: all.filter(m => status(m) === 'next'),
    done: all.filter(m => status(m) === 'done').reverse(),
  };
  if (!state.tab) state.tab = groups.live.length ? 'live' : 'next';
  const btn = (k, label, extra = '') => `<button data-t="${k}" aria-pressed="${state.tab === k}">${extra}${label}<span class="ct">${groups[k].length}</span></button>`;
  const LIMIT = 12 + state.more * 12;
  const list = groups[state.tab];
  const shown = state.tab === 'done' ? list.slice(0, LIMIT) : list;
  const empty = { live: ['Nenhuma partida ao vivo agora', 'Veja as próximas partidas.'], next: ['Nenhuma partida marcada', 'Novas partidas entram na próxima atualização (a cada 3 horas).'], done: ['Sem resultados recentes', ''] }[state.tab];
  $app.innerHTML = head('Partidas', 'Horários de Brasília') +
    `<div class="ctl"><div class="seg" role="group" aria-label="Situação">${btn('live', 'Ao vivo', groups.live.length ? '<span class="dot"></span>' : '')}${btn('next', 'Próximas')}${btn('done', 'Resultados')}</div>
      <button class="tgl" id="tgl" aria-pressed="${state.top}"><i></i>Só top 20 e Major</button></div>
    ${shown.length ? dayBlocks(shown) : `<div class="card empty" style="margin-top:14px"><b>${empty[0]}</b>${empty[1]}</div>`}
    ${list.length > shown.length ? `<button class="more" id="more">Ver mais resultados</button>` : ''}
    <p class="src">Fonte: <a href="${esc(d.sourceUrl)}" target="_blank" rel="noopener">Liquipedia</a>. O placar é atualizado sozinho a cada 3 horas.</p>`;
  $app.querySelectorAll('[data-t]').forEach(b => b.onclick = () => { state.tab = b.dataset.t; state.more = 0; viewPartidas(); });
  document.getElementById('tgl').onclick = () => { state.top = !state.top; viewPartidas(); };
  const mb = document.getElementById('more'); if (mb) mb.onclick = () => { state.more++; viewPartidas(); };
}

/* ---------- FURIA ---------- */
async function viewFuria() {
  $app.innerHTML = skel(6);
  const [f, p, r] = await Promise.all([load('furia'), load('partidas').catch(() => ({ matches: [] })), load('ranking').catch(() => ({ teams: [] }))]);
  setUpd(f.updatedAt, 'Atualizado');
  const me = r.teams.find(t => t.name === FAV);
  const furia = { name: FAV, short: FAV, logo: f.team.logo };
  // agenda da FURIA + partidas da aba Partidas (que podem ser mais novas)
  const byKey = new Map();
  const key = m => m.time.slice(0, 10) + '|' + m.b.name;
  for (const m of f.matches) { const mm = { ...m, a: furia, b: m.opponent }; byKey.set(key(mm), mm); }
  for (const m of p.matches.filter(isFav)) {
    const mm = m.a.name === FAV ? { ...m } : { ...m, a: m.b, b: m.a, score: m.score ? [m.score[1], m.score[0]] : null };
    byKey.set(key(mm), { ...byKey.get(key(mm)), ...mm });
  }
  const list = [...byKey.values()].sort((x, y) => x.time.localeCompare(y.time));
  const year = String(new Date().getFullYear());
  const done = list.filter(m => status(m) === 'done' && m.time.startsWith(year));
  const wins = done.filter(m => winner(m) === 'a').length, losses = done.filter(m => winner(m) === 'b').length;
  const upcoming = list.filter(m => ['next', 'live'].includes(status(m)));
  const nx = upcoming[0];
  const last = [...done].reverse().slice(0, 10);

  const months = [];
  for (const m of [...done].reverse()) {
    const k = cap(fmt(m.time, { month: 'long', year: 'numeric' }));
    let g = months[months.length - 1];
    if (!g || g.k !== k) months.push(g = { k, items: [] });
    g.items.push(m);
  }
  const next = nx ? `<div class="card nx">
      <div class="evt"><b>${esc(nx.event)}</b><span>${esc(STAGE(nx.stage) || nx.format)}</span></div>
      <div class="vs"><div class="side">${logo(nx.a)}<b>${esc(nx.a.name)}</b></div>
        <div class="mid">${status(nx) === 'live' ? '<span class="badge live">AO VIVO</span>' : `<small>${esc(cap(fmt(nx.time, { weekday: 'short', day: '2-digit', month: 'short' })).replace(/\./g, ''))}</small><div class="h">${hour(nx.time)}</div><small>${esc(nx.format)}</small>`}</div>
        <div class="side">${logo(nx.b)}<b>${esc(nx.b.name)}</b></div></div>
      <div class="cd" data-cd="${esc(nx.time)}"></div></div>`
    : '<div class="card empty"><b>Nenhum jogo confirmado agora</b>Assim que sair o próximo, ele aparece aqui.</div>';
  const evs = f.events || [];
  const evRow = e => `<li><span class="dt">${esc(fmt(e.start + 'T12:00:00Z', { day: '2-digit', month: 'short' }).replace('.', ''))}</span><span class="en">${esc(e.name)}</span><span class="pl${e.placement && /^1/.test(e.placement) ? ' g' : ''}">${e.placement ? esc(e.placement) : e.status === 'live' ? '<span class="badge live">JOGANDO</span>' : e.status === 'done' ? `<span class="pill">${esc(e.record || 'encerrado')}</span>` : '<span class="pill">confirmada</span>'}</span></li>`;

  $app.innerHTML = `
    <section class="fhero"><div class="row">${logo(furia)}
      <div><h1>FURIA</h1><div class="tags">${me ? `<span class="pill ac">#${me.rank} no mundo</span><span class="pill">${me.points} pts</span>` : ''}<span class="pill">Brasil</span></div></div></div>
      <div class="roster">${(me?.players || f.team.players || []).map(n => `<span>${esc(n)}</span>`).join('')}</div></section>
    <div class="stats">
      <div class="card stat"><b>${done.length}</b><span>jogos em ${year}</span></div>
      <div class="card stat"><b class="up">${wins}</b><span>vitórias</span></div>
      <div class="card stat"><b class="down">${losses}</b><span>derrotas</span></div>
      <div class="card stat"><b>${done.length ? Math.round(wins / done.length * 100) : 0}%</b><span>de vitórias</span></div>
    </div>
    ${last.length ? `<div class="sec"><h2>Últimos ${last.length} jogos</h2><small>mais recente à esquerda</small></div><div class="form">${last.map(m => `<i class="${winner(m) === 'a' ? 'W' : 'L'}" title="${esc(m.b.name)} ${esc(m.score.join('-'))}">${winner(m) === 'a' ? 'V' : 'D'}</i>`).join('')}</div>` : ''}
    <div class="sec"><h2>${nx && status(nx) === 'live' ? 'Jogando agora' : 'Próximo jogo'}</h2></div>${next}
    ${upcoming.length > 1 ? `<div class="sec"><h2>Outros jogos confirmados</h2><small>${upcoming.length - 1}</small></div>${dayBlocks(upcoming.slice(1))}` : ''}
    ${evs.length ? `<div class="sec"><h2>Campeonatos de ${year}</h2><small>${evs.length}</small></div><ul class="card evl">${evs.map(evRow).join('')}</ul>` : ''}
    <div class="sec"><h2>Todos os jogos de ${year}</h2><small>${wins}V · ${losses}D</small></div>
    ${months.map(g => `<div class="day">${esc(g.k)}<small>${g.items.filter(m => winner(m) === 'a').length}V · ${g.items.filter(m => winner(m) === 'b').length}D</small></div><section class="card evg">${g.items.map(m => `<div class="evh"><b>${esc(m.event)}</b><span>${esc(cap(fmt(m.time, { day: '2-digit', month: 'short' })).replace('.', ''))}${m.stage ? ' · ' + esc(STAGE(m.stage)) : ''}</span></div>${matchRow(m)}`).join('')}</section>`).join('') || '<div class="card empty"><b>Sem jogos registrados ainda</b></div>'}
    <p class="src">Fonte: <a href="${esc(f.sourceUrl)}" target="_blank" rel="noopener">Liquipedia</a>. Horários de Brasília.</p>`;
  tick();
}

function tick() {
  const el = document.querySelector('[data-cd]');
  if (!el) return;
  const ms = Date.parse(el.dataset.cd) - Date.now();
  if (ms <= 0) { el.textContent = 'Começou! O placar entra na próxima atualização (a cada 3 horas).'; return; }
  const d = Math.floor(ms / 864e5), h = Math.floor(ms % 864e5 / 36e5), m = Math.floor(ms % 36e5 / 6e4);
  el.textContent = `Começa em ${d ? d + 'd ' : ''}${h}h ${String(m).padStart(2, '0')}min`;
  clearTimeout(tick.t); tick.t = setTimeout(tick, 30000);
}

/* ---------- roteador ---------- */
const VIEWS = { rank: viewRank, partidas: viewPartidas, furia: viewFuria };
async function route(keepScroll) {
  const k = location.hash.slice(1).split('/')[0];
  const key = VIEWS[k] ? k : 'rank';
  document.querySelectorAll('.tabs a').forEach(a => a.setAttribute('aria-selected', a.dataset.tab === key));
  const y = window.scrollY;
  if (keepScroll !== true) window.scrollTo(0, 0);
  try { await VIEWS[key](); if (keepScroll === true) window.scrollTo(0, y); } catch (e) { if (keepScroll !== true) fail(e, route); }
}
window.addEventListener('hashchange', () => route());
route();

/* com o site aberto, confere a cada 5 min (e ao voltar para o app) se saiu placar novo */
async function refresh() {
  let changed = false;
  for (const name of Object.keys(cache)) {
    try {
      const r = await fetch(`data/${name}.json?t=${Date.now()}`, { cache: 'no-store' });
      if (!r.ok) continue;
      const d = await r.json();
      if (d.updatedAt !== cache[name].updatedAt) { cache[name] = d; changed = true; }
    } catch { /* sem internet: fica com o que tem */ }
  }
  if (changed) route(true);
}
setInterval(refresh, 5 * 60e3);
document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') refresh(); });
if ('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js').catch(() => {});
