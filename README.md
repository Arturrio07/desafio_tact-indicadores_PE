# desafio_tact-indicadores_PE
Plataforma de análise de indicadores educacionais (INEP) e demográficos (IBGE) dos municípios de Pernambuco: ETL idempotente com Python/pandas, PostgreSQL, API REST com Django REST Framework e dashboard interativo em React com mapa coroplético. Desafio técnico Tact.

## Desenvolvimento (estado atual)

Pré-requisitos: Docker e Python 3.12+.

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

pytest                                       # testes de limpeza e de idempotência da carga
ruff check .                                 # lint
ruff format .                                # formatação (o CI roda `ruff format --check .`)
```

Cada execução fica registrada na tabela `execucao_etl` (hash, contagens, status), as linhas rejeitadas vão para
`registro_rejeitado` com o motivo, e o detalhe vai para `logs/ingestao.log`. Ambas aparecem no admin do Django.

Decisões e modelagem: [`DECISOES.md`](DECISOES.md) e [`docs/modelagem.md`](docs/modelagem.md).
