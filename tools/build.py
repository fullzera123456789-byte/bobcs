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
    if os.path.exists(os.path.join(ROOT, 'assets', 'teams', s + '.webp')):
        return f'assets/teams/{s}.webp'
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
    out.sort(key=lambda m: m['time'])
    save('_logo_sources.json', srcs)
    save('partidas.json', {'source': 'Liquipedia', 'sourceUrl': 'https://liquipedia.net/counterstrike/Liquipedia:Matches',
                           'updatedAt': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'matches': out})
    print('partidas', len(out))


def cmd_furia(path):
    raise SystemExit('furia: parser ainda não escrito')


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
    {'ranking': cmd_ranking, 'partidas': cmd_partidas, 'relink': cmd_relink, 'missing': cmd_missing, 'furia': cmd_furia}[cmd](*args)
