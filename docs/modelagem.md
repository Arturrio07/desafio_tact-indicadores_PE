# Modelagem do banco de dados

PostgreSQL 16, com tabelas criadas pelas migrations do Django. O desenho segue um **esquema estrela simples**:
dimensões geográficas e um catálogo de indicadores ao redor de uma única tabela de fatos em formato longo,
mais duas tabelas de rastreabilidade da ingestão.

```mermaid
erDiagram
    REGIAO ||--o{ UF : contem
    UF ||--o{ MESORREGIAO : contem
    MESORREGIAO ||--o{ MICRORREGIAO : contem
    MICRORREGIAO ||--o{ MUNICIPIO : contem
    FONTE ||--o{ INDICADOR : publica
    MUNICIPIO ||--o{ FATO_INDICADOR : possui
    INDICADOR ||--o{ FATO_INDICADOR : mede
    FONTE ||--o{ EXECUCAO_ETL : origem
    EXECUCAO_ETL ||--o{ FATO_INDICADOR : "gravou por ultimo"
    EXECUCAO_ETL ||--o{ REGISTRO_REJEITADO : rejeitou

    REGIAO {
        smallint codigo_ibge PK "ex.: 2 = Nordeste"
        varchar sigla UK
        varchar nome
    }
    UF {
        smallint codigo_ibge PK "ex.: 26 = PE"
        char2 sigla UK
        varchar nome
        smallint regiao_id FK
    }
    MESORREGIAO {
        int codigo_ibge PK
        varchar nome
        smallint uf_id FK
    }
    MICRORREGIAO {
        int codigo_ibge PK
        varchar nome
        int mesorregiao_id FK
    }
    MUNICIPIO {
        int codigo_ibge PK "7 digitos"
        varchar nome
        int microrregiao_id FK
        numeric area_km2 "Censo 2022"
    }
    FONTE {
        serial id PK
        varchar sigla UK "INEP, IBGE"
        varchar nome
        varchar url
    }
    INDICADOR {
        serial id PK
        varchar codigo UK "slug: ideb, taxa_abandono..."
        varchar nome
        text descricao
        varchar unidade "indice, %, pessoas, R$"
        varchar categoria "educacao, demografia, economia"
        boolean maior_melhor "orienta cores e rankings"
        smallint casas_decimais
        int fonte_id FK
    }
    FATO_INDICADOR {
        bigserial id PK
        int municipio_id FK
        int indicador_id FK
        smallint ano
        varchar etapa "AI, AF, EM, GERAL"
        varchar rede "TOTAL, PUBLICA, MUNICIPAL, ESTADUAL, FEDERAL, PRIVADA"
        numeric valor "nunca nulo: ausencia = sem linha"
        boolean estimado "valor interpolado ou derivado"
        bigint execucao_id FK
        timestamptz atualizado_em
    }
    EXECUCAO_ETL {
        bigserial id PK
        int fonte_id FK
        varchar arquivo
        char64 hash_sha256 "pula arquivo sem mudanca"
        varchar status "SUCESSO, FALHA, IGNORADO"
        timestamptz iniciado_em
        timestamptz finalizado_em
        int linhas_lidas
        int linhas_inseridas
        int linhas_atualizadas
        int linhas_rejeitadas
        text mensagem_erro
    }
    REGISTRO_REJEITADO {
        bigserial id PK
        bigint execucao_id FK
        int linha_origem
        varchar motivo
        jsonb dados "linha original"
    }
```

## Restrições e índices

| Tabela | Restrição / índice | Para quê |
|---|---|---|
| `fato_indicador` | `UNIQUE (municipio_id, indicador_id, ano, etapa, rede)` | chave natural do fato; é o alvo do *upsert* (`ON CONFLICT ... DO UPDATE`) que torna a ingestão idempotente |
| `fato_indicador` | índice `(indicador_id, ano, etapa, rede)` | consultas do mapa, ranking e agregados ("todos os municípios para um indicador/ano/recorte") |
| `fato_indicador` | a chave única já cobre `(municipio_id, indicador_id, ...)` | série temporal e página de detalhe de um município |
| `fato_indicador` | `CHECK (ano BETWEEN 2000 AND 2100)`, `etapa`/`rede` restritos a valores válidos | integridade além do que o Django valida |
| `indicador` | `UNIQUE (codigo)` | o ETL e a API referenciam o indicador pelo código estável, não pelo id |
| geográficas | chave primária = código oficial do IBGE | o mesmo código liga INEP, SIDRA e a malha do mapa; recarregar não gera ids novos |

## Decisões

**Formato longo + catálogo de indicadores.** Em vez de uma coluna por indicador (`ideb`, `taxa_abandono`, ...),
cada valor é uma linha em `fato_indicador`, descrita pelo catálogo `indicador`. Um indicador novo (por exemplo,
matrículas ou IDH) entra com **uma linha no catálogo e uma função de transformação**, sem migration e sem mudar a API.
O custo são consultas com pivot quando se quer vários indicadores lado a lado (como o gráfico de dispersão),
que a API resolve com agregação condicional.

**`etapa` e `rede` com valor sentinela, não `NULL`.** Indicadores sem recorte (população, PIB per capita) usam
`etapa='GERAL'` e `rede='TOTAL'`. No PostgreSQL, `NULL` não colide em `UNIQUE`, e duas cargas do mesmo dado com
`NULL` gerariam duplicatas, quebrando a idempotência. Os valores ficam como `TextChoices` do Django em vez de
tabelas próprias: são poucos, estáveis e não têm atributos.

**Ausência não vira linha.** `-`, `--`, `ND` e `...` significam "não divulgado" e são descartados, não gravados
como zero nem como `NULL`. Assim, média e contagem nos agregados só consideram valores reais.

**`estimado`.** Marca valores que não vieram prontos da fonte: a população de 2023 (interpolada entre o Censo 2022
e a estimativa de 2024) e o PIB per capita calculado com essa população. O dashboard pode sinalizar esses pontos.

**Hierarquia geográfica normalizada.** Município → microrregião → mesorregião → UF → região. Os agregados por
mesorregião (Sertão, Agreste, Mata, RMR, São Francisco) são o principal recorte regional do dashboard, e a
hierarquia já suporta ampliar o recorte para o Nordeste sem mudar o esquema.

**Rastreabilidade da ingestão.** Cada execução grava uma linha em `execucao_etl`, com o hash do arquivo e as contagens.
Cada fato aponta para a última execução que o gravou, e linhas inválidas vão para `registro_rejeitado` com o motivo
e o conteúdo original, em vez de serem descartadas em silêncio.
