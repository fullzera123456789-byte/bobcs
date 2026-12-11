const TZ = 'America/Sao_Paulo';
const FAV = 'FURIA';
const LIVE_HOURS = 4;
const $app = document.getElementById('app');
const cache = {};

const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const hue = s => { let h = 0; for (const c of String(s)) h = (h * 31 + c.charCodeAt(0)) % 360; return h; };
const initials = n => String(n).replace(/^(Team|The)\s+/i, '').split(/[\s.-]+/).filter(Boolean).slice(0, 2).map(w => w[0]).join('').toUpperCase() || '?';

async function load(name) {
  if (cache[name]) return cache[name];
  const ctl = new AbortController();
  const t = setTimeout(() => ctl.abort(), 10000);
  try {
    const r = await fetch(`data/${name}.json`, { signal: ctl.signal, cache: 'no-cache' });
    if (!r.ok) throw new Error(r.status);
    return (cache[name] = await r.json());
  } finally { clearTimeout(t); }
}

function logo(team, size = 36) {
  const name = team?.name || 'A definir';
  if (team?.logo) return `<span class="logo" style="--sz:${size}px"><img src="${esc(team.logo)}" alt="" loading="lazy" width="${size}" height="${size}" onerror="this.parentNode.classList.add('mono');this.parentNode.style.setProperty('--h',${hue(name)});this.replaceWith(document.createTextNode('${esc(initials(name))}'))"></span>`;
  return `<span class="logo mono" style="--sz:${size}px;--h:${hue(name)}" aria-hidden="true">${esc(initials(name))}</span>`;
}

const fmt = (iso, opts) => new Intl.DateTimeFormat('pt-BR', { timeZone: TZ, ...opts }).format(new Date(iso));
const hour = iso => fmt(iso, { hour: '2-digit', minute: '2-digit' });
const dayKey = iso => fmt(iso, { year: 'numeric', month: '2-digit', day: '2-digit' });
function dayLabel(iso) {
  const k = dayKey(iso), now = Date.now();
  if (k === dayKey(new Date(now).toISOString())) return 'Hoje';
  if (k === dayKey(new Date(now + 864e5).toISOString())) return 'Amanhã';
  if (k === dayKey(new Date(now - 864e5).toISOString())) return 'Ontem';
  const t = fmt(iso, { weekday: 'long', day: 'numeric', month: 'long' });
  return t[0].toUpperCase() + t.slice(1);
}
const STAGE = s => String(s || '').replace(/^Group/, 'Grupo').replace(/^Round/, 'Rodada').replace(/^Playoffs/, 'Playoffs');

function status(m) {
  if (m.score && m.score.some(x => x !== '' && x != null)) {
    const t = Date.parse(m.time);
    if (m.finished === false && Date.now() - t < LIVE_HOURS * 36e5) return 'live';
    return 'done';
  }
  const t = Date.parse(m.time), now = Date.now();
  if (now >= t && now - t < LIVE_HOURS * 36e5) return 'live';
  if (now >= t) return 'old';
  return 'next';
}

function winner(m) {
  if (!m.score) return null;
  const [a, b] = m.score.map(x => x === 'W' ? 99 : x === 'FF' ? -1 : Number(x));
  return a > b ? 'a' : b > a ? 'b' : null;
}

function matchCard(m) {
  const st = status(m), w = st === 'done' ? winner(m) : null;
  const sc = st === 'done'
    ? `<span class="${w === 'a' ? 'w' : 'l'}">${esc(m.score[0])}</span><span class="l">:</span><span class="${w === 'b' ? 'w' : 'l'}">${esc(m.score[1])}</span>`
    : st === 'live' ? `<span class="badge live">AO VIVO</span><span class="vs">${esc(m.format || '')}</span>`
    : `<span class="t">${hour(m.time)}</span><span class="vs">${esc(m.format || 'vs')}</span>`;
  const meta = [STAGE(m.stage), st === 'done' ? hour(m.time) : ''].filter(Boolean).join(' · ');
  return `<article class="mt${st === 'live' ? ' live' : ''}">
    <div class="hd"><span class="ev">${esc(m.event)}</span><b>${esc(meta || m.format || '')}</b></div>
    <div class="row">
      <div class="tm${w === 'b' ? ' lose' : ''}" title="${esc(m.a.name)}">${logo(m.a)}<span class="tn">${esc(m.a.short || m.a.name)}</span></div>
      <div class="sc" aria-label="${st === 'done' ? `Placar ${esc(m.score[0])} a ${esc(m.score[1])}` : ''}">${sc}</div>
      <div class="tm r${w === 'a' ? ' lose' : ''}" title="${esc(m.b.name)}">${logo(m.b)}<span class="tn">${esc(m.b.short || m.b.name)}</span></div>
    </div></article>`;
}

function groupByDay(list) {
  const out = [];
  for (const m of list) {
    const k = dayKey(m.time);
    if (!out.length || out[out.length - 1].k !== k) out.push({ k, label: dayLabel(m.time), items: [] });
    out[out.length - 1].items.push(m);
  }
  return out;
}

const skel = n => Array.from({ length: n }, () => '<div class="skel"></div>').join('');
function fail(err, retry) {
  $app.innerHTML = `<div class="empty">Não deu para carregar os dados agora.<br><small>${esc(err.message || err)}</small><br><br><button class="chip" id="retry">Tentar de novo</button></div>`;
  document.getElementById('retry').onclick = retry;
}
function setUpd(iso, label) {
  document.getElementById('upd').textContent = iso ? `${label} ${fmt(iso.length === 10 ? iso + 'T12:00:00Z' : iso, { day: '2-digit', month: '2-digit' })}${iso.length > 10 ? ' ' + hour(iso) : ''}` : '';
}

/* ---------- Ranking ---------- */
async function viewRank() {
  $app.innerHTML = `<h1>Ranking mundial</h1><p class="sub">Top 40 de CS2</p>${skel(8)}`;
  const d = await load('ranking');
  setUpd(d.updatedAt, 'Ranking de');
  const rows = d.teams.map(t => {
    const p = t.previousRank;
    const delta = p == null ? '<small class="new">NOVO</small>' : p > t.rank ? `<small class="up">▲ ${p - t.rank}</small>` : p < t.rank ? `<small class="down">▼ ${t.rank - p}</small>` : '<small class="same">=</small>';
    return `<li class="${t.name === FAV ? 'fav' : ''}"><span class="pos">${t.rank}</span>${logo({ name: t.name, logo: t.logo }, 40)}
      <div class="who"><div class="nm">${esc(t.name)}</div><div class="pl">${esc(t.players.join(' · '))}</div></div>
      <div class="pts">${t.points}${delta}</div></li>`;
  }).join('');
  $app.innerHTML = `<h1>Ranking mundial</h1>
    <p class="sub">Top 40 do ranking oficial da Valve, edição de ${fmt(d.updatedAt + 'T12:00:00Z', { day: 'numeric', month: 'long', year: 'numeric' })}. A seta compara com a edição anterior.</p>
    <ol class="rk">${rows}</ol>
    <p class="src">Fonte: <a href="${esc(d.sourceUrl)}" target="_blank" rel="noopener">${esc(d.source)}</a>. Atualizado toda sexta-feira.</p>`;
}

/* ---------- Partidas ---------- */
let filter = 'top';
async function viewPartidas() {
  $app.innerHTML = `<h1>Partidas</h1><p class="sub">Ao vivo, próximas e resultados</p>${skel(6)}`;
  const [d, r] = await Promise.all([load('partidas'), load('ranking').catch(() => ({ teams: [] }))]);
  setUpd(d.updatedAt, 'Partidas de');
  const top = new Set(r.teams.filter(t => t.rank <= 20).map(t => t.lq || t.name));
  const isTop = m => top.has(m.a.name) || top.has(m.b.name) || /major/i.test(m.event);
  const all = d.matches.filter(m => filter === 'all' || isTop(m));
  const live = all.filter(m => status(m) === 'live');
  const next = all.filter(m => status(m) === 'next');
  const done = all.filter(m => status(m) === 'done').reverse();
  const section = (title, list, empty) => `<h2>${title} <span class="n">${list.length}</span></h2>` +
    (list.length ? groupByDay(list).map(g => `<div class="day">${esc(g.label)}</div>${g.items.map(matchCard).join('')}`).join('') : `<div class="empty">${empty}</div>`);
  const DONE_MAX = 30;
  $app.innerHTML = `<h1>Partidas</h1>
    <p class="sub">Horários de Brasília. O placar das partidas ao vivo aparece na próxima atualização do site.</p>
    <div class="chips" role="group" aria-label="Filtro">
      <button class="chip" data-f="top" aria-pressed="${filter === 'top'}">Top 20 e Major</button>
      <button class="chip" data-f="all" aria-pressed="${filter === 'all'}">Todas</button>
    </div>
    ${live.length ? section('Ao vivo agora', live, '') : ''}
    ${section('Próximas', next, 'Nenhuma partida marcada por enquanto.')}
    ${section('Resultados', done.slice(0, DONE_MAX), 'Sem resultados recentes.')}
    <p class="src">Fonte: <a href="${esc(d.sourceUrl)}" target="_blank" rel="noopener">Liquipedia</a>.</p>`;
  $app.querySelectorAll('[data-f]').forEach(b => b.onclick = () => { filter = b.dataset.f; viewPartidas(); });
}

/* ---------- FURIA ---------- */
async function viewFuria() {
  $app.innerHTML = skel(6);
  const [f, p, r] = await Promise.all([load('furia'), load('partidas').catch(() => ({ matches: [] })), load('ranking').catch(() => ({ teams: [] }))]);
  setUpd(f.updatedAt, 'FURIA de');
  const me = r.teams.find(t => t.name === FAV);
  // junta a agenda da FURIA com as partidas mais recentes da aba Partidas
  const byKey = new Map();
  const norm = m => m.a ? m : { ...m, a: { name: FAV, logo: f.team.logo }, b: m.opponent, score: m.score };
  for (const m of f.matches.map(norm)) byKey.set(m.time.slice(0, 13) + (m.b?.name || ''), m);
  for (const m of p.matches.filter(m => m.a.name === FAV || m.b.name === FAV)) {
    const mm = m.a.name === FAV ? m : { ...m, a: m.b, b: m.a, score: m.score ? [m.score[1], m.score[0]] : null };
    byKey.set(mm.time.slice(0, 13) + mm.b.name, { ...byKey.get(mm.time.slice(0, 13) + mm.b.name), ...mm });
  }
  const list = [...byKey.values()].sort((x, y) => x.time.localeCompare(y.time));
  const year = String(new Date().getFullYear());
  const done = list.filter(m => status(m) === 'done' && m.time.startsWith(year));
  const wins = done.filter(m => winner(m) === 'a').length, losses = done.filter(m => winner(m) === 'b').length;
  const upcoming = list.filter(m => ['next', 'live'].includes(status(m)));
  const nx = upcoming[0];
  const months = {};
  for (const m of [...done].reverse()) { const k = fmt(m.time, { month: 'long', year: 'numeric' }); (months[k[0].toUpperCase() + k.slice(1)] ??= []).push(m); }
  const evs = f.events || [];
  const evRow = e => `<li><span class="dt">${esc(fmt(e.start + 'T12:00:00Z', { day: '2-digit', month: 'short' }))}</span><span class="en">${esc(e.name)}</span><span class="pl">${e.placement ? esc(e.placement) : e.status === 'live' ? '<span class="badge live">JOGANDO</span>' : 'confirmada'}</span></li>`;
  $app.innerHTML = `
    <section class="hero">${logo({ name: FAV, logo: f.team.logo }, 76)}
      <div><h1>FURIA</h1>
        <div class="meta">${me ? `<b>#${me.rank}</b> no ranking da Valve · ${me.points} pts` : 'Brasil'}</div>
        <div class="roster">${(me?.players || f.team.players || []).map(n => `<span>${esc(n)}</span>`).join('')}</div>
      </div></section>
    <div class="stats">
      <div class="stat"><b>${done.length}</b><span>jogos em ${year}</span></div>
      <div class="stat"><b class="up">${wins}</b><span>vitórias</span></div>
      <div class="stat"><b class="down">${losses}</b><span>derrotas</span></div>
      <div class="stat"><b>${done.length ? Math.round(wins / done.length * 100) : 0}%</b><span>aproveit.</span></div>
    </div>
    <h2>${nx && status(nx) === 'live' ? 'Jogando agora' : 'Próximo jogo'}</h2>
    ${nx ? `<div class="next">${matchCard(nx)}<div class="cd" data-cd="${esc(nx.time)}"></div></div>` : '<div class="empty">Nenhum jogo confirmado no momento.</div>'}
    ${upcoming.length > 1 ? `<h2>Próximos jogos confirmados <span class="n">${upcoming.length - 1}</span></h2>${groupByDay(upcoming.slice(1)).map(g => `<div class="day">${esc(g.label)}</div>${g.items.map(matchCard).join('')}`).join('')}` : ''}
    ${evs.length ? `<h2>Campeonatos de ${year} <span class="n">${evs.length}</span></h2><ul class="evl">${evs.map(evRow).join('')}</ul>` : ''}
    <h2>Todos os jogos de ${year} <span class="n">${done.length}</span></h2>
    ${Object.entries(months).map(([mo, ms]) => `<div class="day">${esc(mo)} · ${ms.filter(m => winner(m) === 'a').length}V ${ms.filter(m => winner(m) === 'b').length}D</div>${ms.map(matchCard).join('')}`).join('') || '<div class="empty">Sem jogos registrados.</div>'}
    <p class="src">Fonte: <a href="${esc(f.sourceUrl)}" target="_blank" rel="noopener">Liquipedia</a>. Horários de Brasília.</p>`;
  tick();
}

function tick() {
  const el = document.querySelector('[data-cd]');
  if (!el) return;
  const ms = Date.parse(el.dataset.cd) - Date.now();
  if (ms <= 0) { el.textContent = 'Começou! Placar na próxima atualização.'; return; }
  const d = Math.floor(ms / 864e5), h = Math.floor(ms % 864e5 / 36e5), m = Math.floor(ms % 36e5 / 6e4);
  el.textContent = `Começa em ${d ? d + 'd ' : ''}${h}h ${String(m).padStart(2, '0')}min · ${fmt(el.dataset.cd, { weekday: 'short', day: '2-digit', month: '2-digit' })} às ${hour(el.dataset.cd)}`;
  clearTimeout(tick.t); tick.t = setTimeout(tick, 30000);
}

/* ---------- roteador ---------- */
const VIEWS = { rank: viewRank, partidas: viewPartidas, furia: viewFuria };
async function route() {
  const k = (location.hash.slice(1) || 'rank').split('/')[0];
  const key = VIEWS[k] ? k : 'rank';
  document.querySelectorAll('.tabs a').forEach(a => a.setAttribute('aria-selected', a.dataset.tab === key));
  window.scrollTo(0, 0);
  try { await VIEWS[key](); } catch (e) { fail(e, route); }
}
window.addEventListener('hashchange', route);
route();
if ('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js').catch(() => {});
