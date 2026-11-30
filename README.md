# desafio_tact-indicadores_PE
Plataforma de análise de indicadores educacionais (INEP) e demográficos (IBGE) dos municípios de Pernambuco: ETL idempotente com Python/pandas, PostgreSQL, API REST com Django REST Framework e dashboard interativo em React com mapa coroplético. Desafio técnico Tact.

## Desenvolvimento (estado atual)

Pré-requisitos: Docker, Python 3.12+ e Node 20+.

```bash
cp .env.example .env
docker compose up -d db                      # PostgreSQL 16

cd backend
python -m venv .venv && .venv/Scripts/activate   # Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
python manage.py migrate                     # cria as tabelas e o catálogo de indicadores

# ETL: baixa os arquivos oficiais para data/raw/ (cache), limpa e carrega no banco
python manage.py ingest                      # tudo (~3 min na primeira vez, fora o download)
python manage.py ingest                      # de novo: arquivos sem mudança são pulados pelo hash
python manage.py ingest --forcar             # reprocessa tudo; dados iguais saem como "inalteradas"
python manage.py ingest --fonte rendimento --ano 2019 --dry-run   # só mostra a limpeza, sem gravar

python manage.py runserver                   # API em http://localhost:8000/api/ e Swagger em /api/docs/

pytest                                       # testes de limpeza, de idempotência da carga e da API
ruff check .                                 # lint
ruff format .                                # formatação (o CI roda `ruff format --check .`)
```

Dashboard, com a API rodando em outro terminal:

```bash
cd frontend
npm install
npm run dev                                  # http://localhost:5173 (o /api vai para o Django pelo proxy do Vite)

npm test                                     # testes (Vitest): estatística, formatação e filtros
npm run lint                                 # lint (oxlint)
npm run format:check                         # formatação (Prettier)
npm run build                                # versão de produção em frontend/dist
```

Cada execução fica registrada na tabela `execucao_etl` (hash, contagens, status), as linhas rejeitadas vão para
`registro_rejeitado` com o motivo, e o detalhe vai para `logs/ingestao.log`. Ambas aparecem no admin do Django.

## API

Somente leitura, em JSON. A documentação interativa (Swagger) fica em `/api/docs/`.

| Rota | Para quê | Parâmetros |
|---|---|---|
| `GET /api/municipios/` | lista paginada (50 por página, `?tamanho=` até 500) | `uf`, `mesorregiao`, `microrregiao`, `busca` (nome sem acento ou início do código IBGE) |
| `GET /api/municipios/{codigo_ibge}/` | município com área e o valor mais recente de cada indicador × recorte | — |
| `GET /api/indicadores/` | catálogo: descrição, **como cada valor é calculado** (`calculo`) e recortes com os anos disponíveis | `categoria` |
| `GET /api/indicadores/{codigo}/serie/` | série temporal de um município | `municipio` (obrigatório), `etapa`, `rede` |
| `GET /api/agregados/` | agregado por região, com o método de cálculo e a cobertura | `indicador`, `etapa`, `rede`, `nivel` (`mesorregiao`, `microrregiao`, `uf`), `ano` (sem ano: série) |
| `GET /api/ranking/` | municípios ordenados, melhores primeiro | `indicador`, `etapa`, `rede`, `ano` (padrão: o último), `ordem`, `limite`, `mesorregiao` |

```bash
curl "localhost:8000/api/agregados/?indicador=ideb&etapa=AI&ano=2023"
curl "localhost:8000/api/ranking/?indicador=taxa_abandono&etapa=EM&limite=10"
```

Os agregados regionais são **média simples dos municípios** (soma, na população) e não o valor oficial da
região; a resposta diz isso em `descricao_metodo`. Valores interpolados ou derivados de estimativa vêm com
`estimado: true`. Erros 400 e 404 seguem um formato único:

```json
{"erro": {"status": 400, "codigo": "parametro_invalido", "mensagem": "Parâmetros inválidos.",
          "detalhes": {"etapa": ["informe a etapa de ideb: AF, AI, EM"]}}}
```

## Dashboard

- **Painel:**
  - filtros de indicador, etapa, rede e ano, guardados na URL (um link copiado abre a mesma visão);
  - destaques e mapa coroplético dos 185 municípios;
  - "como é calculado" do indicador e médias por mesorregião;
  - ranking (melhores/piores, ou a lista inteira);
  - nos indicadores de educação, a análise **educação × PIB per capita**, com a correlação de Spearman e os
    municípios que "fazem mais com menos".
- **Município** (`/municipios/{codigo}`): área, população e PIB per capita, evolução do indicador comparada com
  a média da mesorregião e a de PE, e um resumo de todos os indicadores de educação.
- **Metodologia**: como cada número é obtido, como as médias regionais são calculadas e as ressalvas de
  leitura (pandemia, Censo 2022, PIB ≠ renda).

Valores interpolados ou derivados de estimativa aparecem com o selo "estimado". A interface segue o modo claro
ou escuro do sistema e se adapta a telas de celular.

Decisões e modelagem: [`DECISOES.md`](DECISOES.md) e [`docs/modelagem.md`](docs/modelagem.md).
