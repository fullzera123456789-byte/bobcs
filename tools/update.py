#!/usr/bin/env python3
"""Atualização automática do placar (roda no GitHub Actions a cada 3 horas).

1. Baixa Liquipedia:Matches (ao vivo, próximas e resultados) e monta partidas.json.
2. Espera 31 s (regra do Liquipedia: no máximo 1 action=parse a cada 30 s).
3. Baixa FURIA/Matches e monta furia.json (todos os jogos do ano + próximos).
4. Baixa as fotos de times que ainda não têm (1 a cada 2 s, no máximo 15 por vez).
5. Confere se todos os JSON estão válidos.

Se uma fonte falhar, o arquivo daquela parte fica como estava: nada é apagado.
Nunca repete pedido em laço quando vier 429.
"""
import gzip, io, json, os, sys, tempfile, time, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build  # noqa: E402

UA = 'CS-fan-site-personal/1.0 (personal non-commercial; GitHub Actions; https://github.com/fullzera123456789-byte/bobcs)'
API = 'https://liquipedia.net/counterstrike/api.php'
BASE = 'https://liquipedia.net'
MAX_LOGOS = 15


def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Encoding': 'gzip'})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read()
            if r.headers.get('Content-Encoding') == 'gzip':
                data = gzip.decompress(data)
            return data
    except urllib.error.HTTPError as e:
        print(f'  falhou ({e.code}) {url}' + (' — limite do Liquipedia, fica para a próxima' if e.code == 429 else ''))
    except Exception as e:
        print(f'  falhou ({e}) {url}')
    return None


def parse_page(page, tmp):
    data = get(f'{API}?action=parse&page={urllib.request.quote(page)}&format=json&prop=text')
    if not data:
        return None
    try:
        html = json.loads(data)['parse']['text']['*']
    except Exception as e:
        print(f'  resposta estranha para {page}: {e}')
        return None
    p = os.path.join(tmp, page.replace('/', '_').replace(':', '_') + '.html')
    with open(p, 'w', encoding='utf-8') as f:
        f.write(html)
    return p


def full_image(src):
    """/commons/images/thumb/3/31/X.png/54px-X.png -> /commons/images/3/31/X.png"""
    if '/thumb/' in src:
        src = src.replace('/thumb/', '/', 1).rsplit('/', 1)[0]
    return BASE + src if src.startswith('/') else src


def fetch_logos(tmp):
    srcs = build.load('_logo_sources.json', {})
    miss = sorted(n for n in build.all_teams() if not build.logo_path(n, {}) and srcs.get(n))
    if not miss:
        return 0
    try:
        from PIL import Image
    except ImportError:
        print('  Pillow não instalado: fotos ficam para depois')
        return 0
    done = 0
    for name in miss[:MAX_LOGOS]:
        time.sleep(2)
        data = get(full_image(srcs[name]))
        if not data:
            continue
        try:
            im = Image.open(io.BytesIO(data)).convert('RGBA')
            bb = im.getbbox()
            if bb:
                im = im.crop(bb)
            w, h = im.size
            s = max(w, h)
            sq = Image.new('RGBA', (s, s), (0, 0, 0, 0))
            sq.paste(im, ((s - w) // 2, (s - h) // 2))
            sq = sq.resize((96, 96), Image.LANCZOS)
            sq.save(os.path.join(build.ROOT, 'assets', 'teams', build.slug(name) + '.webp'), 'WEBP', quality=90)
            done += 1
            print('  foto nova:', name)
        except Exception as e:
            print(f'  foto de {name} não converteu: {e}')
    return done


def main():
    tmp = tempfile.mkdtemp(prefix='csplacar-')
    print('1. Partidas')
    p = parse_page('Liquipedia:Matches', tmp)
    if p:
        build.cmd_partidas(p)
    else:
        print('  partidas.json mantido')
    print('2. Esperando 31 s (regra do Liquipedia)')
    time.sleep(31)
    print('3. FURIA')
    f = parse_page('FURIA/Matches', tmp)
    build.cmd_furia(f)  # sem a página, ainda junta o que veio na lista geral
    print('4. Fotos')
    if fetch_logos(tmp):
        build.cmd_relink()
    print('5. Conferindo os JSON')
    bad = 0
    for n in os.listdir(build.DATA):
        if n.endswith('.json'):
            try:
                json.load(open(os.path.join(build.DATA, n), encoding='utf-8'))
            except Exception as e:
                print('  ERRO', n, e)
                bad += 1
    if bad:
        sys.exit(1)
    print('ok')


if __name__ == '__main__':
    main()
