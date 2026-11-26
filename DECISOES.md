# Decisões do projeto

Registro das escolhas feitas ao longo do desenvolvimento e do motivo de cada uma.
A exploração que embasa as decisões de dados está em [`notebooks/01_exploracao.ipynb`](notebooks/01_exploracao.ipynb),
e a modelagem completa em [`docs/modelagem.md`](docs/modelagem.md).

## 1. Pergunta central

> **O desempenho escolar em Pernambuco depende da riqueza e do porte do município?
> Onde estão os municípios que fazem mais com menos?**

A exploração inicial já sugere a resposta: a correlação de Spearman entre o IDEB 2023 da rede pública e o
PIB per capita (ou a população) fica entre −0,09 e 0,06 nas três etapas. Riqueza e tamanho praticamente não
explicam o IDEB em PE, então vale a pena mostrar quais municípios se destacam apesar de terem poucos recursos.
O dashboard é organizado em torno dessa pergunta: mapa, ranking, evolução no tempo e dispersão educação × economia.

## 2. Recorte

| Dimensão | Escolha | Motivo |
|---|---|---|
| Território | Pernambuco, 185 municípios | recorte regional com variação interna (RMR ↔ Sertão) e volume adequado para o prazo; a hierarquia do banco permite expandir para o Nordeste |
| Agrupamento regional | mesorregião e microrregião do IBGE | divisões conhecidas em PE (Sertão, Agreste, Mata, RMR, São Francisco) e já presentes na API de localidades |
| Anos (IDEB) | 2005–2025, bienal (ensino médio a partir de 2017) | a série completa vem em um único arquivo e mostra a evolução de longo prazo |
| Anos (demais) | 2019–2025, anual (PIB até 2023, último ano publicado) | cobre antes e depois da pandemia e se sobrepõe a quatro edições do IDEB |
| Etapas | anos iniciais (AI), anos finais (AF), ensino médio (EM) | são as etapas avaliadas pelo IDEB e as que o INEP publica prontas nos indicadores |
| Redes | total, pública, municipal, estadual, federal, privada | a rede **pública** é a comum a todas as fontes (o IDEB municipal não tem rede privada) e é o padrão do dashboard |
| Localização | apenas "Total" | urbana/rural dobraria o volume com pouco ganho para a pergunta central; fica como melhoria futura |

## 3. Indicadores

| Código | Indicador | Fonte | Unidade | Recortes | Melhor quando |
|---|---|---|---|---|---|
| `ideb` | IDEB observado | INEP | índice 0–10 | etapa × rede | maior |
| `taxa_aprovacao` | Taxa de aprovação | INEP (Censo Escolar) | % | etapa × rede | maior |
| `taxa_reprovacao` | Taxa de reprovação | INEP (Censo Escolar) | % | etapa × rede | menor |
| `taxa_abandono` | Taxa de abandono | INEP (Censo Escolar) | % | etapa × rede | menor |
| `distorcao_idade_serie` | Taxa de distorção idade-série | INEP (Censo Escolar) | % | etapa × rede | menor |
| `docentes_superior` | Docentes com curso superior | INEP (Censo Escolar) | % | etapa × rede | maior |
| `populacao` | População residente | IBGE (estimativas + Censo 2022) | pessoas | — | — |
| `pib_per_capita` | PIB per capita | IBGE (PIB dos Municípios) ÷ população | R$ | — | — |

Área (km²) e densidade demográfica do Censo 2022 entram como **atributos do município**, não como série,
porque só existem para um ano.

## 4. Fontes e problemas encontrados nos dados

| Problema | Onde | Tratamento no ETL |
|---|---|---|
| Cabeçalho técnico em linhas diferentes, com títulos mesclados acima | xlsx do INEP | localizar a linha que contém `CO_MUNICIPIO` em vez de fixar o número da linha |
| Notas de rodapé lidas como linhas de dados | xlsx do INEP | manter só linhas com UF de 2 letras e código de 7 dígitos |
| Marcadores de ausência diferentes: `-`, `--`, `ND`, `...` | INEP e SIDRA | todos viram nulo e o nulo não é gravado (ausência ≠ zero) |
| Formato largo, com ano/etapa/tipo no nome da coluna (`VL_OBSERVADO_2023`, `3_CAT_MED`) | INEP | `melt` para o formato longo com mapeamentos explícitos coluna → (indicador, etapa) |
| Mesma rede com nomes diferentes (`REDE` no IDEB, `NO_DEPENDENCIA` nas taxas) | INEP | mapeamento para códigos únicos (`PUBLICA`, `MUNICIPAL`, ...) |
| População estimada sem 2022 e 2023 | SIDRA 6579 | 2022 do Censo (SIDRA 4714); 2023 interpolado linearmente entre 2022 e 2024, com `estimado=True` |
| PIB em mil R$ e sem valor per capita | SIDRA 5938 | `PIB × 1000 ÷ população do mesmo ano`; herda `estimado` da população |
| Mudança de metodologia do indicador de docentes em 2025 (o INEP avisa que os anos anteriores serão harmonizados) | INEP DSU | **a verificar no Dia 2**: se a série 2019–2024 não for comparável, o indicador usa só 2025 e a limitação fica documentada |
| Duplicatas | todas | nenhuma encontrada na exploração; o ETL aplica `drop_duplicates` na chave natural e registra quantas removeu |
| Código do município | todas | já é o código IBGE de 7 dígitos nas quatro fontes (verificado: 185 = 185 = 185 = 185); mesmo assim é normalizado e validado contra a tabela de municípios, e códigos desconhecidos são rejeitados com motivo |

Os arquivos são baixados das URLs oficiais pelo próprio ETL e guardados em `data/raw/` (fora do git) como cache.

## 5. Modelagem

Resumo das decisões. O diagrama e os detalhes estão em [`docs/modelagem.md`](docs/modelagem.md).

- **Formato longo + catálogo de indicadores** (`fato_indicador` + `indicador`): um indicador novo é uma linha no
  catálogo e uma função de transformação, sem migration e sem mudar a API.
- **Chave natural única** `(municipio, indicador, ano, etapa, rede)`, que é o alvo do upsert idempotente.
- **Sentinelas em vez de `NULL`** em `etapa`/`rede` (`GERAL`/`TOTAL`), porque `NULL` não colide em `UNIQUE` no PostgreSQL.
- **Códigos oficiais do IBGE como chave primária** das tabelas geográficas.
- **Rastreabilidade**: `execucao_etl` (hash do arquivo, contagens, status) e `registro_rejeitado` (linha + motivo).

## 6. Stack

| Camada | Escolha | Motivo |
|---|---|---|
| Banco | PostgreSQL 16 | integridade (FKs, `UNIQUE`, `CHECK`), `ON CONFLICT` para upsert, `jsonb` para rejeitados |
| ETL | Python 3.12 + pandas, como *management command* do Django | o ETL reutiliza os models e a conexão do backend, e a carga roda com `python manage.py ingest` |
| API | Django 5 + DRF + django-filter + drf-spectacular | filtros e paginação prontos, validação por serializers, documentação OpenAPI/Swagger automática |
| Front | React + Vite + TypeScript + TanStack Query + ECharts + Tailwind | ECharts faz o mapa coroplético e os gráficos com uma só biblioteca; o TanStack Query cuida de cache e estados de carregamento |
| Infra | Docker Compose | o avaliador sobe tudo com um comando |
| Qualidade | pytest-django, Ruff, ESLint | testes de limpeza e de idempotência; lint no CI |
