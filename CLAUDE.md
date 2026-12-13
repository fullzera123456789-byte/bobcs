# CLAUDE.md — CS Placar

Site estático (celular primeiro, instalável como app) com 3 abas:
1. **Ranking**: top 40 da HLTV, todos com foto do time.
2. **Partidas**: ao vivo, próximas e resultados, com foto dos times e placar.
3. **FURIA**: time favorito do dono. Todos os jogos do ano, próximos jogos confirmados e campeonatos.

Stack: HTML + CSS + JavaScript puro (ES module), sem build. Caminhos sempre relativos (GitHub Pages).
Dados em `data/*.json`; fotos dos times em `assets/teams/<slug>.webp` (slug = nome do Liquipedia em minúsculas com hífens, ex.: `team-spirit`).

## Regras do dono

- **Sempre foto.** Todo time que aparecer no Ranking, nas Partidas ou na aba FURIA tem que ter foto. Ao atualizar, baixe as fotos que faltarem (`tools/logo.py`). Só fica com iniciais o time que não tem logo em lugar nenhum.
- Horários sempre de Brasília (o JS converte).
- Ranking atualiza **toda sexta-feira**. Partidas e FURIA: **sozinhas a cada 3 horas** pelo GitHub Actions (`.github/workflows/atualiza-placar.yml`, que roda `tools/update.py`), e também em toda atualização manual.
- A aba FURIA mostra **todos os jogos do ano** e todos os próximos confirmados. `partidas.json` e `furia.json` guardam o histórico do ano: nunca zerar esses arquivos.
- Depois de atualizar: testar (sem erro no console, sem rolagem lateral em 375px), commit e `git push` na `main`.

## Fontes

- **Ranking (o dono prefere o da HLTV):** a HLTV bloqueia acesso automático (site e CDN de imagens); não tentar contornar. Usar os espelhos do ranking da HLTV:
  - `https://csdailygame.com/rankings`: top 100 com nome e pontos e a data da edição ("HLTV's table of 7 December 2026").
  - `https://cs2predict.gg/ranking/`: top 30 com elencos.
  - Elencos do 31 ao 40: do ranking da Valve (`ValveSoftware/counter-strike_regional_standings`, `live/<ano>/standings_global_<data>.md`).
  - A HLTV publica toda segunda; a atualização de sexta pega a edição mais recente. As setas comparam com o `ranking.json` anterior (por isso não apagar o arquivo).
  - Reserva: se os espelhos falharem, usar o ranking da Valve (`tools/build.py ranking`).
- **Partidas:** página `Liquipedia:Matches` pela API do Liquipedia.
- **FURIA:** página `FURIA/Matches` pela API do Liquipedia.
- **Fotos:** ícones dos times no Liquipedia (`/commons/images/...`), versão darkmode quando houver.

Regras da API do Liquipedia (senão o IP é bloqueado): User-Agent descritivo, `Accept-Encoding: gzip` (`curl --compressed`), **no máximo 1 `action=parse` a cada 30 s** e 1 requisição de outro tipo a cada 2 s. Nunca repetir em laço quando vier 429: esperar.

## Rotina: "atualiza o CS" (ou a tarefa agendada de sexta)

```bash
S=<pasta temporária fora do repositório>
UA="CS-fan-site-personal/1.0 (personal non-commercial)"
API="https://liquipedia.net/counterstrike/api.php"
# 1. Ranking da HLTV (via espelhos) + elencos 31-40 da Valve
curl -s -A "Mozilla/5.0 (personal fan site)" https://csdailygame.com/rankings -o $S/top100.html; sleep 2
curl -s -A "Mozilla/5.0 (personal fan site)" https://cs2predict.gg/ranking/ -o $S/top30.html
git clone --depth 1 https://github.com/ValveSoftware/counter-strike_regional_standings.git $S/vrs
python3 -I tools/build.py hltv $S/top100.html $S/top30.html $(ls $S/vrs/live/$(date +%Y)/standings_global_*.md | sort | tail -1)
# 2. Partidas
curl -s --compressed -A "$UA" "$API?action=parse&page=Liquipedia:Matches&format=json&prop=text" -o $S/m.json
python3 -c "import json;open('$S/m.html','w').write(json.load(open('$S/m.json'))['parse']['text']['*'])"
python3 -I tools/build.py partidas $S/m.html
sleep 31
# 3. FURIA
curl -s --compressed -A "$UA" "$API?action=parse&page=FURIA/Matches&format=json&prop=text" -o $S/f.json
python3 -c "import json;open('$S/f.html','w').write(json.load(open('$S/f.json'))['parse']['text']['*'])"
python3 -I tools/build.py furia $S/f.html   # (o mesmo que o tools/update.py faz sozinho a cada 3 h)
# 4. Fotos que faltam: lista os times sem foto, baixa o ícone (1 por vez, 2 s entre cada) e converte
python3 -I tools/build.py missing
python3 -I tools/logo.py <imagem> "<Nome do time>" ...
python3 -I tools/build.py relink
# 5. Validar e testar
for f in data/*.json; do python3 -m json.tool "$f" >/dev/null || echo "ERRO $f"; done
```

Commit: `Atualiza CS - DD/MM/AAAA`.

## Estrutura

- `index.html`: casca + barra de abas (`#rank`, `#partidas`, `#furia`).
- `js/app.js`: carrega os JSON, calcula "ao vivo" (começou há menos de 4 h e sem placar final), agrupa por dia, junta a agenda da FURIA com as partidas da aba Partidas.
- `css/style.css`: tema escuro, destaque amarelo (`--ac`). Breakpoints 640px e 1024px (no desktop a barra de abas vai para o topo).
- `sw.js` + `manifest.webmanifest`: app instalável; dados sempre da rede primeiro.
- `tools/build.py`: gera `ranking.json`, `partidas.json`, `furia.json` a partir dos arquivos baixados. `partidas` junta com o histórico (resultados do ano de times do top 40, FURIA e Majors; os outros ficam 7 dias). `furia` junta a página FURIA/Matches, a lista geral e o que já estava salvo.
- `tools/update.py`: atualização automática (partidas, FURIA e fotos que faltam), usada pelo GitHub Actions a cada 3 horas. Respeita as regras da API do Liquipedia; se uma fonte falhar, mantém os dados.
- `tools/logo.py`: converte foto baixada em `assets/teams/<slug>.webp` 96x96.

### Schemas

- `ranking.json`: `{source, sourceUrl, updatedAt:"AAAA-MM-DD", hasPrevious, teams:[{rank, name (como na HLTV), lq (nome no Liquipedia, chave da foto), points, previousRank|null, players:[], logo}]}`
- `partidas.json`: `{source, sourceUrl, updatedAt(ISO), matches:[{id, time(ISO UTC), format, stage, event, a:{name, short, logo|null}, b:{...}, score:[a,b]|null}]}`
- `furia.json`: `{source, sourceUrl, updatedAt, team:{name, logo, players}, events:[{name, start:"AAAA-MM-DD", end, placement|null, status:"done"|"live"|"upcoming"}], matches:[{time, format, stage, event, opponent:{name, short, logo}, score:[furia, adversário]|null}]}`
