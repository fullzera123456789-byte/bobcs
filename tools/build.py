#!/usr/bin/env python3
"""Monta os JSON do site a partir de arquivos já baixados.

Uso:
  python3 -I tools/build.py ranking <standings_atual.md> <standings_anterior.md>
  python3 -I tools/build.py partidas <Liquipedia_Matches.html>
  python3 -I tools/build.py furia <FURIA_Matches.html>
  python3 -I tools/build.py logos <arquivo_com_icones.html>   (saída do {{TeamIcon}} do Liquipedia)

Os arquivos de entrada ficam fora do repositório. Este script só lê arquivos locais;
quem baixa é a rotina descrita no CLAUDE.md.
"""
import sys, json, re, os, datetime
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')

# Nome no ranking da Valve -> nome da página no Liquipedia (usado também para achar a foto)
VRS_TO_LQ = {
    'BETBOOM': 'BetBoom Team', 'Spirit': 'Team Spirit', 'Vitality': 'Team Vitality',
    'Falcons': 'Team Falcons', 'Aurora': 'Aurora Gaming', 'G2': 'G2 Esports', 'FUT': 'FUT Esports',
    'Nemiga': 'Nemiga Gaming', '1win': 'The One', 'Liquid': 'Team Liquid', 'magic': 'Magic',
    'fnatic': 'Fnatic', 'SINNERS': 'SINNERS Esports', 'Luminosity': 'Luminosity Gaming',
    'FaZe': 'FaZe Clan', 'DENDELE': 'DENDELE CS', 'Sangal': 'Sangal Esports', 'Envy': 'ENVY',
    'Imperial': 'Imperial Esports', 'HOTU': 'HOTU', 'K27': 'K27', 'JiJieHao': 'JiJieHao',
    'Natus Vincere': 'Natus Vincere', 'Ninjas in Pyjamas': 'Ninjas in Pyjamas',
}


# Nome na HLTV -> nome no Liquipedia (chave das fotos e das partidas)
HLTV_TO_LQ = {
    'Spirit': 'Team Spirit', 'Vitality': 'Team Vitality', 'Falcons': 'Team Falcons', 'Aurora': 'Aurora Gaming',
    'BETBOOM': 'BetBoom Team', 'BetBoom': 'BetBoom Team', 'FUT': 'FUT Esports', 'Nemiga': 'Nemiga Gaming',
    'G2': 'G2 Esports', '1win': 'The One', 'Liquid': 'Team Liquid', '9z': '9z Team', 'magic': 'Magic',
    'fnatic': 'Fnatic', 'Lynn Vision': 'Lynn Vision Gaming', 'Envy': 'ENVY', 'SINNERS': 'SINNERS Esports',
    'Luminosity': 'Luminosity Gaming', 'DENDELE': 'DENDELE CS', 'Sangal': 'Sangal Esports', 'FaZe': 'FaZe Clan',
    'Imperial': 'Imperial Esports', 'paiN': 'paiN Gaming', 'Nexus': 'Nexus Gaming', 'Nemesis': 'Team Nemesis',
}
DISPLAY = {'BETBOOM': 'BetBoom', 'magic': 'Magic', 'fnatic': 'Fnatic'}


def slug(name):
    s = re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')
    return s or 'tbd'


def clean_team(name):
    return re.sub(r'\s*\(page does not exist\)', '', name or '').strip()


def load(name, default):
    p = os.path.join(DATA, name)
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else default


def save(name, obj):
    with open(os.path.join(DATA, name), 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
        f.write('\n')


def parse_vrs(path):
    rows = []
    for line in open(path, encoding='utf-8'):
        m = re.match(r'\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*([^|]+?)\s*\|\s*([^|]*?)\s*\|', line)
        if m:
            rows.append({'rank': int(m[1]), 'points': int(m[2]), 'vrs': m[3], 'roster': [p.strip() for p in m[4].split(',') if p.strip()]})
    date = re.search(r'(\d{4})_(\d{2})_(\d{2})', os.path.basename(path))
    return rows, f'{date[1]}-{date[2]}-{date[3]}'


def cmd_ranking(cur, prev):
    rows, date = parse_vrs(cur)
    prows, pdate = parse_vrs(prev)
    prev_rank = {r['vrs']: r['rank'] for r in prows}
    teams = []
    for r in rows[:40]:
        lq = VRS_TO_LQ.get(r['vrs'], r['vrs'])
        teams.append({'rank': r['rank'], 'name': 'BetBoom' if r['vrs'] == 'BETBOOM' else lq, 'lq': lq,
                      'points': r['points'], 'previousRank': prev_rank.get(r['vrs']), 'players': r['roster'],
                      'logo': f'assets/teams/{slug(lq)}.webp'})
    save('ranking.json', {'source': 'Valve Regional Standings (ranking oficial da Valve)',
                          'sourceUrl': 'https://github.com/ValveSoftware/counter-strike_regional_standings',
                          'updatedAt': date, 'previousEdition': pdate, 'teams': teams})
    print('ranking', date, len(teams))


def page_text(path):
    import html as H
    t = open(path, encoding='utf-8').read()
    t = re.sub(r'<script.*?</script>|<style.*?</style>', ' ', t, flags=re.S)
    return H.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', t)))


def cmd_hltv(top100_html, top30_html, vrs_md=None):
    """Ranking da HLTV: nomes/pontos do csdailygame.com/rankings (top 100),
    elencos do cs2predict.gg/ranking (top 30) e, do 31 ao 40, do ranking da Valve."""
    x = page_text(top100_html)
    m = re.search(r"HLTV's table of (\d+) (\w+) (\d{4})", x)
    meses = ['january','february','march','april','may','june','july','august','september','october','november','december']
    date = f"{m[3]}-{meses.index(m[2].lower())+1:02d}-{int(m[1]):02d}"
    part = x[m.end():x.find('Valve Regional Standings', m.end())]
    rows = [(n.strip(' .'), int(p.replace(',', ''))) for n, p in re.findall(r'([^—]+?) — ([\d,]+) points', part)]
    y = page_text(top30_html)
    rosters = {}
    for rk, name, pts, pl in re.findall(r'#(\d+) (.+?) (\d+) pts (.+?)(?= #\d+ |CS2PREDICT)', y):
        rosters[name] = [w for w in pl.replace(' history', '').split() if w][:5]
    if vrs_md:
        for r in parse_vrs(vrs_md)[0]:
            rosters.setdefault(r['vrs'], r['roster'])
            rosters.setdefault(DISPLAY.get(r['vrs'], r['vrs']), r['roster'])
    old = load('ranking.json', {})
    prev = {t['name']: t['rank'] for t in old.get('teams', [])} if old.get('source', '').startswith('HLTV') and old.get('updatedAt') != date else None
    if old.get('source', '').startswith('HLTV') and old.get('updatedAt') == date:
        prev = {t['name']: t.get('previousRank') for t in old['teams']}
    teams = []
    for i, (name, pts) in enumerate(rows[:40], 1):
        lq = HLTV_TO_LQ.get(name, name)
        disp = DISPLAY.get(name, name)
        teams.append({'rank': i, 'name': disp, 'lq': lq, 'points': pts,
                      'previousRank': (prev.get(disp) if prev else None),
                      'players': rosters.get(name) or rosters.get(disp) or [], 'logo': logo_path(lq, {})})
    save('ranking.json', {'source': 'HLTV World Ranking', 'sourceUrl': 'https://www.hltv.org/ranking/teams',
                          'updatedAt': date, 'hasPrevious': prev is not None, 'teams': teams})
    print('hltv', date, len(teams), 'sem elenco:', [t['name'] for t in teams if not t['players']])


class Soup:
    """Mini parser de árvore para não depender de bibliotecas externas."""
    def __init__(self, html):
        self.root = {'tag': 'root', 'attrs': {}, 'children': [], 'parent': None}
        cur = [self.root]
        void = {'img', 'br', 'hr', 'meta', 'link', 'input', 'source', 'wbr'}

        class P(HTMLParser):
            def handle_starttag(s, tag, attrs):
                node = {'tag': tag, 'attrs': dict(attrs), 'children': [], 'parent': cur[-1]}
                cur[-1]['children'].append(node)
                if tag not in void:
                    cur.append(node)

            def handle_endtag(s, tag):
                for i in range(len(cur) - 1, 0, -1):
                    if cur[i]['tag'] == tag:
                        del cur[i:]
                        break

            def handle_data(s, data):
                cur[-1]['children'].append(data)
        P(convert_charrefs=True).feed(html)


def walk(n):
    for c in n['children']:
        if isinstance(c, dict):
            yield c
            yield from walk(c)


def has(n, cls):
    return cls in n['attrs'].get('class', '').split()


def find_all(n, cls=None, tag=None):
    return [x for x in walk(n) if (cls is None or has(x, cls)) and (tag is None or x['tag'] == tag)]


def text(n):
    out = []
    for c in n['children']:
        out.append(c if isinstance(c, str) else text(c))
    return ''.join(out)


def team_of(op):
    link = next((x for x in walk(op) if x['tag'] == 'a' and x['attrs'].get('title')), None)
    name = clean_team(link['attrs']['title']) if link else ''
    short = next((text(x).strip() for x in find_all(op, 'team-shortname')), name)
    logo = None
    for sp in find_all(op, 'team-template-image-icon'):
        if has(sp, 'team-template-lightmode'):
            continue
        img = next((x for x in walk(sp) if x['tag'] == 'img'), None)
        if img:
            logo = img['attrs'].get('src')
            break
    if name.upper().startswith('TBD') or not name:
        name, short = 'A definir', 'A definir'
    return {'name': name, 'short': clean_team(short), 'logoSrc': logo}


def logo_path(name, src_map):
    s = slug(name)
    for ext in ('webp', 'png', 'svg'):
        if os.path.exists(os.path.join(ROOT, 'assets', 'teams', f'{s}.{ext}')):
            return f'assets/teams/{s}.{ext}'
    return None


def cmd_partidas(path):
    soup = Soup(open(path, encoding='utf-8').read()).root
    srcs = load('_logo_sources.json', {})
    out, seen = [], set()
    for c in find_all(soup, 'match-ticker-card'):
        ts = int(c['attrs'].get('data-match-timestamp') or 0)
        ops = find_all(c, 'match-ticker-card__opponent')
        if len(ops) < 2 or not ts:
            continue
        a, b = team_of(ops[0]), team_of(ops[1])
        sc = [text(x).strip() for x in find_all(c, 'match-ticker-card__opponent-score')]
        hdr = next(iter(find_all(c, 'match-ticker-card__header')), None)
        htxt = re.sub(r'\s+', ' ', text(hdr)).strip() if hdr else ''
        fmt = (re.search(r'Bo\d', htxt) or [''])[0]
        stage = re.sub(r'\s*-?\s*Bo\d.*$', '', re.sub(r'^\d{1,2}:\d{2}\s*[A-Z]{2,5}(?=[A-Z][a-z]|\s|$)\s*', '', htxt)).strip()
        ev = next(iter(find_all(c, 'match-ticker-card-tournament-name')), None)
        key = (ts, a['name'], b['name'])
        if key in seen:
            continue
        seen.add(key)
        for t in (a, b):
            if t['logoSrc'] and t['name'] != 'A definir':
                srcs.setdefault(t['name'], t['logoSrc'])
        score = [x for x in sc] if any(sc) else None
        out.append({'id': f'{ts}-{slug(a["name"])}-{slug(b["name"])}', 'time': datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
                    'format': fmt, 'stage': stage, 'event': text(ev).strip() if ev else '',
                    'a': {'name': a['name'], 'short': a['short'], 'logo': logo_path(a['name'], srcs)},
                    'b': {'name': b['name'], 'short': b['short'], 'logo': logo_path(b['name'], srcs)},
                    'score': score})
    out = merge_partidas(load('partidas.json', {'matches': []}).get('matches', []), out)
    out.sort(key=lambda m: m['time'])
    save('_logo_sources.json', srcs)
    save('partidas.json', {'source': 'Liquipedia', 'sourceUrl': 'https://liquipedia.net/counterstrike/Liquipedia:Matches',
                           'updatedAt': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'matches': out})
    print('partidas', len(out))


def _now():
    return datetime.datetime.now(datetime.timezone.utc)


def _iso(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _has_score(m):
    return bool(m.get('score')) and any(x not in ('', None) for x in m['score'])


def _top_names():
    r = load('ranking.json', {'teams': []})
    return {t.get('lq') or t['name'] for t in r['teams']} | {'FURIA'}


def merge_partidas(old, new):
    """Junta a lista nova do Liquipedia com o histórico já salvo.
    - O que veio agora vale mais (placar novo).
    - Jogos futuros que sumiram da lista nova (remarcados/cancelados) saem.
    - Resultados do ano ficam guardados para times do top 40, FURIA e Majors;
      os demais ficam 7 dias."""
    now = _now()
    year = str(now.year)
    top = _top_names()
    by = {m['id']: m for m in new}
    for m in old:
        if m['id'] in by or not m['time'].startswith(year):
            continue
        t = datetime.datetime.fromisoformat(m['time'].replace('Z', '+00:00'))
        if t > now:
            continue                       # futuro que não está mais na agenda
        if not _has_score(m) and now - t > datetime.timedelta(hours=12):
            continue                       # jogo antigo que ficou sem placar
        important = m['a']['name'] in top or m['b']['name'] in top or re.search(r'major', m.get('event', ''), re.I)
        if not important and now - t > datetime.timedelta(days=7):
            continue
        by[m['id']] = m
    return list(by.values())


def _cell_text(n):
    return re.sub(r'\s+', ' ', text(n)).strip()


def _row_cells(tr):
    """Células da linha, repetindo as mescladas (colspan) para os índices baterem com o cabeçalho."""
    out = []
    for c in tr['children']:
        if isinstance(c, dict) and c['tag'] in ('td', 'th'):
            n = c['attrs'].get('colspan') or '1'
            out.extend([c] * (int(n) if str(n).isdigit() else 1))
    return out


def _timestamp(cell):
    for x in [cell] + list(walk(cell)):
        v = x['attrs'].get('data-timestamp')
        if v and v.isdigit():
            return int(v)
    t = _cell_text(cell)
    t = re.sub(r'\s*[A-Z]{2,5}$', '', t.replace(' - ', ' ')).strip()
    for f in ('%B %d, %Y %H:%M', '%b %d, %Y %H:%M', '%Y-%m-%d %H:%M', '%B %d, %Y', '%b %d, %Y', '%Y-%m-%d'):
        try:
            return int(datetime.datetime.strptime(t, f).replace(tzinfo=datetime.timezone.utc).timestamp())
        except ValueError:
            pass
    return None


def parse_team_matches(path, team='FURIA'):
    """Lê a tabela de partidas de uma página <Time>/Matches do Liquipedia.
    Acha as colunas pelo título (Date, Tournament, Score, Opponent...), então
    aguenta mudanças pequenas no layout da página."""
    soup = Soup(open(path, encoding='utf-8').read()).root
    srcs = load('_logo_sources.json', {})
    out = []
    for tb in find_all(soup, tag='table'):
        rows = [x for x in walk(tb) if x['tag'] == 'tr']
        hdr = next((r for r in rows if any(c['tag'] == 'th' for c in _row_cells(r))), None)
        if not hdr:
            continue
        names = [_cell_text(c).lower() for c in _row_cells(hdr)]
        def col(*keys):
            return next((i for i, n in enumerate(names) if any(k in n for k in keys)), None)
        ci_date, ci_opp = col('date'), col('opponent', 'vs')
        ci_ev, ci_sc = col('tournament', 'event'), col('score', 'result')
        if ci_date is None or ci_opp is None:
            continue
        if os.environ.get('CSPLACAR_DEBUG'):
            print('  colunas:', names)
            for r in [r for r in rows if r is not hdr][:3]:
                print('  linha:', [(_cell_text(c)[:40], c['attrs'].get('class', '')) for c in _row_cells(r)])
        for r in rows:
            cells = _row_cells(r)
            if r is hdr or len(cells) != len(names) or all(c['tag'] == 'th' for c in cells):
                continue
            ts = _timestamp(cells[ci_date])
            if not ts:
                continue
            op = team_of(cells[ci_opp])
            if not op['name'] or op['name'] == team:
                continue
            if op['logoSrc'] and op['name'] != 'A definir':
                srcs.setdefault(op['name'], op['logoSrc'])
            ev = ''
            for i in [i for i, n in enumerate(names) if 'tournament' in n or 'event' in n]:
                a = next((x for x in walk(cells[i]) if x['tag'] == 'a' and x['attrs'].get('title')), None)
                ev = clean_team(a['attrs']['title']) if a else _cell_text(cells[i])
                if ev:
                    break
            score = None
            if ci_sc is not None:
                m = re.search(r'(\d+|W|FF|L|D)\s*[:\-–]\s*(\d+|W|FF|L|D)', _cell_text(cells[ci_sc]))
                if m:
                    score = [m[1], m[2]]
            fmt = (re.search(r'\bBo\d\b', _cell_text(r)) or [''])[0]
            out.append({'time': _iso(ts), 'format': fmt, 'stage': '', 'event': ev,
                        'opponent': {'name': op['name'], 'short': op['short'] or op['name'], 'logo': logo_path(op['name'], srcs)},
                        'score': score})
    save('_logo_sources.json', srcs)
    return out


def cmd_furia(path=None):
    """Monta furia.json: todos os jogos da FURIA no ano + próximos confirmados.
    Junta 3 fontes: a página FURIA/Matches (se veio), a lista geral de partidas
    e o que já estava salvo (nada do ano é perdido se uma fonte falhar)."""
    now = _now()
    year = str(now.year)
    old = load('furia.json', {'source': 'Liquipedia', 'sourceUrl': 'https://liquipedia.net/counterstrike/FURIA/Matches',
                              'team': {'name': 'FURIA', 'logo': 'assets/teams/furia.webp', 'players': []}, 'events': [], 'matches': []})
    key = lambda m: m['time'][:10] + '|' + m['opponent']['name']
    parsed = parse_team_matches(path) if path and os.path.exists(path) else []
    fresh = {}
    for m in parsed:
        fresh[key(m)] = m
    for m in load('partidas.json', {'matches': []})['matches']:
        if 'FURIA' not in (m['a']['name'], m['b']['name']):
            continue
        us, them = (m['a'], m['b']) if m['a']['name'] == 'FURIA' else (m['b'], m['a'])
        sc = m['score'] if m['a']['name'] == 'FURIA' or not m['score'] else [m['score'][1], m['score'][0]]
        mm = {'time': m['time'], 'format': m['format'], 'stage': m['stage'], 'event': m['event'],
              'opponent': {'name': them['name'], 'short': them['short'], 'logo': them['logo']}, 'score': sc}
        k = key(mm)
        prev = fresh.get(k)
        if prev:   # a página da FURIA e a lista geral falam do mesmo jogo: completa um com o outro
            mm = {**prev, **{x: v for x, v in mm.items() if v not in ('', None)}}
            if not _has_score(mm) and _has_score(prev):
                mm['score'] = prev['score']
        fresh[k] = mm
    by = {}
    for m in old.get('matches', []):
        if m['time'].startswith(year):
            by[key(m)] = m
    for k, m in fresh.items():
        if m['time'][:4] >= year:
            by[k] = m
    # jogo futuro que estava salvo mas não aparece em nenhuma fonte nova: foi remarcado/cancelado
    if fresh:
        for k in list(by):
            m = by[k]
            if k not in fresh and m['time'] > now.strftime('%Y-%m-%dT%H:%M:%SZ') and not _has_score(m):
                del by[k]
    matches = sorted(by.values(), key=lambda m: m['time'])

    evs = {}
    for m in matches:
        if not m['event']:
            continue
        e = evs.setdefault(m['event'], {'name': m['event'], 'start': m['time'][:10], 'end': m['time'][:10], 'w': 0, 'l': 0, 'open': 0})
        e['start'], e['end'] = min(e['start'], m['time'][:10]), max(e['end'], m['time'][:10])
        if _has_score(m):
            a, b = [99 if x == 'W' else -1 if x in ('FF', 'L') else int(x) if str(x).isdigit() else 0 for x in m['score']]
            e['w' if a > b else 'l'] += 1
        else:
            e['open'] += 1
    oldev = {e['name']: e for e in old.get('events', [])}
    events = []
    today = now.strftime('%Y-%m-%d')
    for e in sorted(evs.values(), key=lambda e: e['start']):
        st = 'upcoming' if e['start'] > today else 'live' if e['open'] else 'done'
        events.append({'name': e['name'], 'start': e['start'], 'end': e['end'],
                       'placement': (oldev.get(e['name']) or {}).get('placement'), 'status': st,
                       'record': f"{e['w']}V · {e['l']}D"})
    old.update({'updatedAt': now.strftime('%Y-%m-%dT%H:%M:%SZ'), 'events': events, 'matches': matches})
    save('furia.json', old)
    print('furia', len(matches), 'jogos', '(página FURIA/Matches: %d)' % len(parsed))


def cmd_relink():
    """Reaplica caminhos de foto em partidas.json/furia.json depois de baixar logos novos."""
    for f, keys in (('partidas.json', 'matches'), ('furia.json', 'matches')):
        d = load(f, None)
        if not d:
            continue
        for m in d.get(keys, []):
            for side in ('a', 'b', 'opponent'):
                if side in m and isinstance(m[side], dict):
                    m[side]['logo'] = logo_path(m[side]['name'], {})
        save(f, d)
    r = load('ranking.json', None)
    if r:
        for t in r['teams']:
            t['logo'] = logo_path(t['lq'], {})
        save('ranking.json', r)
    print('relink ok')


def all_teams():
    names = set()
    r = load('ranking.json', {'teams': []})
    names |= {t['lq'] for t in r['teams']}
    for m in load('partidas.json', {'matches': []})['matches']:
        names |= {m['a']['name'], m['b']['name']}
    for m in load('furia.json', {'matches': []})['matches']:
        names.add(m['opponent']['name'])
    names.add('FURIA')
    names.discard('A definir')
    return names


def cmd_missing():
    srcs = load('_logo_sources.json', {})
    miss = sorted(n for n in all_teams() if not logo_path(n, {}))
    for n in miss:
        print(f'{n}\t{srcs.get(n, "")}')
    print(len(miss), 'sem foto', file=sys.stderr)


if __name__ == '__main__':
    cmd, *args = sys.argv[1:]
    {'ranking': cmd_ranking, 'hltv': cmd_hltv, 'partidas': cmd_partidas, 'relink': cmd_relink, 'missing': cmd_missing, 'furia': cmd_furia}[cmd](*args)
