# Indicadores PE

Plataforma de análise de indicadores educacionais (INEP) e demográficos (IBGE) dos 185 municípios de
Pernambuco. Desafio técnico Tact.

A pergunta que guia o projeto: **o desempenho escolar depende da riqueza e do porte do município? Onde estão os
municípios que fazem mais com menos?**

- **ETL** em Python/pandas: baixa os arquivos oficiais, trata inconsistências e carga idempotente no PostgreSQL.
- **API REST** em Django REST Framework, com filtros, agregados regionais, ranking e Swagger.
- **Dashboard** em React com mapa coroplético, ranking, evolução no tempo e a análise educação × PIB per capita.

Indicadores: IDEB, taxas de aprovação, reprovação e abandono, distorção idade-série e docentes com curso superior
(INEP, 2005–2025); população e PIB per capita (IBGE, 2019–2025). Nenhum indicador é inventado: cada valor mostra
de onde veio e como foi calculado (página Metodologia do dashboard e [`DECISOES.md`](DECISOES.md)).

## Como rodar

Pré-requisito: [Docker](https://docs.docker.com/get-docker/) com o Compose.

```bash
git clone https://github.com/Arturrio07/desafio_tact-indicadores_PE.git
cd desafio_tact-indicadores_PE
docker compose up --build
```

Um único comando sobe o banco, a API, a carga dos dados e o dashboard:

| O quê | Endereço |
|---|---|
| Dashboard | http://localhost:8080 |
| API | http://localhost:8000/api/ |
| Documentação da API (Swagger) | http://localhost:8000/api/docs/ |
| Admin do Django (execuções do ETL, linhas rejeitadas) | http://localhost:8000/admin/ |

**Na primeira vez**, o serviço `etl` baixa cerca de 450 MB do INEP e do IBGE e leva uns 3 minutos para carregar
os 88 mil valores. O dashboard abre antes disso e se preenche conforme a carga avança. Os arquivos ficam em
`data/raw/` e o banco num volume do Docker: da segunda vez em diante, a carga vê que nada mudou e termina em
segundos.

```bash
docker compose logs -f etl                    # acompanhar a carga
docker compose run --rm etl python manage.py ingest --fonte ideb --forcar   # recarregar um conjunto
docker compose down                           # parar (os dados ficam)
docker compose down -v                        # parar e apagar o banco
```

O `.env` é opcional: os valores padrão servem para uso local. Para mudar portas, senha do banco ou ligar a
atualização automática, copie `.env.example` para `.env` e ajuste.

### Atualização automática

Com `ETL_INTERVALO_HORAS=168` no `.env`, o serviço `etl` continua rodando depois da carga inicial e, a cada
semana, baixa os arquivos de novo (`ingest --atualizar-cache`). O ETL compara o hash de cada arquivo com o da
última carga: o que não mudou na fonte é pulado, e o que mudou é atualizado sem duplicar nada. Cada execução fica
registrada na tabela `execucao_etl` e em `logs/ingestao.log`.

Em produção, o mesmo comando pode ir para um cron ou agendador da nuvem: `python manage.py ingest --atualizar-cache`.
Ele termina com erro quando alguma entrada falha, para o agendador perceber.

## Como usar

**Painel** (página inicial):

1. Escolha o **indicador**, a **etapa** (anos iniciais, anos finais, ensino médio), a **rede** e o **ano** na
   barra de filtros. A escolha fica na URL: copiar o link abre a mesma visão.
2. Os **destaques** mostram o melhor e o pior município, a média dos municípios (o total, na população) e
   quantos municípios têm dado no recorte.
3. No **mapa**, a cor mostra o valor de cada município. Passe o mouse para ver o número e clique para abrir o
   município.
4. **Por mesorregião** compara as cinco regiões do estado (média simples dos municípios, como o cartão avisa).
5. O cartão **Como é calculado** explica a fonte e a fórmula do indicador escolhido.
6. O **ranking** lista os municípios dos melhores para os piores; "Ver os 185 municípios" abre a lista completa.
7. Nos indicadores de educação, **Educação × riqueza** cruza o indicador com o PIB per capita. Mostra a
   correlação, o que ela quer dizer em palavras e os municípios que "fazem mais com menos" (pontos coloridos).

**Município** (clique no mapa, no ranking ou use a busca do topo): área, população e PIB per capita, a
evolução do indicador comparada com a média da mesorregião e a de PE, e um resumo de todos os indicadores de
educação. Clique no nome de um indicador para ver a evolução dele.

**Metodologia** (menu do topo): de onde vem cada número, como as médias regionais são calculadas e as
ressalvas de leitura (pandemia, Censo 2022, PIB não é renda).

Valores interpolados ou derivados de estimativa aparecem com o selo **estimado**, e no gráfico de evolução como
pontos vazados. A interface segue o modo claro ou escuro do sistema e funciona no celular.

## Arquitetura

```mermaid
flowchart LR
    subgraph fontes[Fontes oficiais]
        INEP[INEP<br/>IDEB, Censo Escolar]
        IBGE[IBGE<br/>localidades, SIDRA, malha]
    end
    subgraph docker[Docker Compose]
        ETL[etl<br/>manage.py ingest]
        DB[(db<br/>PostgreSQL 16)]
        API[api<br/>Django REST + gunicorn]
        WEB[dashboard<br/>React servido pelo nginx]
    end
    INEP & IBGE -->|download + cache em data/raw| ETL
    ETL -->|upsert idempotente| DB
    API -->|consulta| DB
    WEB -->|/api| API
    Navegador --> WEB
```

O ETL e a API são o mesmo projeto Django: o ETL é um *management command* que reaproveita os models e a conexão.
O nginx do dashboard repassa `/api` para a API, então o navegador fala com um endereço só.

```
backend/
  config/            settings (tudo que muda entre ambientes vem do .env) e rotas
  core/              regiões e municípios: models, API de municípios, formato único de erro (api.py)
  indicadores/       catálogo de indicadores, fatos, consultas (consultas.py) e API de indicadores/agregados/ranking
  ingestao/          ETL
    fontes.py          de onde vem cada arquivo (URL e caminho no cache)
    extract.py         download com cache e hash de cada entrada
    transform/         limpeza: inep.py, ibge.py e o que é comum aos dois (comum.py)
    load.py, sql.py    carga idempotente (upsert em SQL) e registro de cada execução
    management/commands/ingest.py   o comando `manage.py ingest`
  docker/            scripts dos containers (api.sh, etl.sh)
frontend/
  src/api/           cliente HTTP, tipos e consultas (TanStack Query)
  src/paginas/       Painel, Município, Metodologia
  src/componentes/   cartões, filtros, ranking e gráficos (ECharts)
  src/utils/         formatação de números e estatística (Spearman, mediana)
  scripts/           preparo da malha do mapa
notebooks/           exploração inicial dos dados (Dia 1)
docs/modelagem.md    diagrama do banco e explicação das tabelas
DECISOES.md          decisões de dados, modelagem, API, dashboard e infraestrutura, com o motivo de cada uma
```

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
`estimado: true`. Erros 400 e 404 seguem um formato único, documentado no Swagger (schema `Erro`) em cada rota:

```json
{"erro": {"status": 400, "codigo": "parametro_invalido", "mensagem": "Parâmetros inválidos.",
          "detalhes": {"etapa": ["informe a etapa de ideb: AF, AI, EM"]}}}
```

## Desenvolvimento sem Docker

Para mexer no código com recarga automática. Pré-requisitos: Docker (só o banco), Python 3.12+ e Node 20+.

```bash
cp .env.example .env
docker compose up -d db                      # só o PostgreSQL

cd backend
python -m venv .venv && .venv/Scripts/activate   # Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
python manage.py migrate                     # cria as tabelas e o catálogo de indicadores

# ETL: baixa os arquivos oficiais para data/raw/ (cache), limpa e carrega no banco
python manage.py ingest                      # tudo (~3 min na primeira vez, fora o download)
python manage.py ingest                      # de novo: arquivos sem mudança são pulados pelo hash
python manage.py ingest --forcar             # reprocessa tudo; dados iguais saem como "inalteradas"
python manage.py ingest --fonte rendimento --ano 2019 --dry-run   # só mostra a limpeza, sem gravar

python manage.py runserver                   # API em http://localhost:8000/api/

pytest                                       # testes de limpeza, de idempotência da carga e da API
ruff check .                                 # lint
ruff format .                                # formatação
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

Cada execução do ETL fica registrada na tabela `execucao_etl` (hash, contagens, status), as linhas rejeitadas
vão para `registro_rejeitado` com o motivo, e o detalhe vai para `logs/ingestao.log`. Ambas aparecem no admin.

O CI (GitHub Actions) roda, a cada push, a formatação, o lint e os testes do backend e do frontend, o build do
dashboard e o das imagens Docker.

## Problemas comuns

- **Porta em uso** (`port is already allocated`): outro PostgreSQL, API ou servidor já ocupa a porta. Mude
  `POSTGRES_PORT`, `API_PORT` ou `DASHBOARD_PORT` no `.env`.
- **Dashboard sem dados logo depois de subir**: a primeira carga ainda está rodando. Acompanhe com
  `docker compose logs -f etl`.
- **Falha de download** (o site do INEP ou do IBGE fora do ar): a carga continua com as outras entradas e diz
  quais falharam. Rode de novo depois: `docker compose run --rm etl`. O que já foi carregado é pulado.
- **Scripts com erro `\r` no Linux**: o `.gitattributes` mantém tudo com LF. Se o repositório foi clonado antes
  dele, rode `git add --renormalize .`.

## Documentação

- [`DECISOES.md`](DECISOES.md): pergunta central, recorte, indicadores, problemas encontrados nos dados e as
  decisões de modelagem, API, dashboard e infraestrutura.
- [`docs/modelagem.md`](docs/modelagem.md): diagrama do banco.
- [`notebooks/01_exploracao.ipynb`](notebooks/01_exploracao.ipynb): exploração inicial dos dados.
