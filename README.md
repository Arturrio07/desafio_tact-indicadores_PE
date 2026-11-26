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
python manage.py migrate

# ETL: baixa os arquivos oficiais para data/raw/ (cache) e mostra o resultado da limpeza
python manage.py ingest --dry-run
python manage.py ingest --fonte rendimento --ano 2019 --dry-run
```

A carga no banco (upsert idempotente) entra no próximo passo. Decisões e modelagem: [`DECISOES.md`](DECISOES.md) e [`docs/modelagem.md`](docs/modelagem.md).
