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
        text calculo "como o valor e obtido: publicado pela fonte ou formula do ETL"
        varchar unidade "indice, %, pessoas, R$"
        varchar categoria "educacao, demografia, economia"
        boolean maior_melhor "nulo = neutro (populacao, PIB); orienta cores e rankings"
        varchar agregacao "MEDIA ou SOMA nos agregados regionais"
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
        bigint execucao_id FK "ultima execucao que inseriu ou alterou o valor"
        timestamptz atualizado_em
    }
    EXECUCAO_ETL {
        bigserial id PK
        int fonte_id FK
        varchar arquivo
        char64 hash_sha256 "pula arquivo sem mudanca"
        varchar status "EM_ANDAMENTO, SUCESSO, FALHA, IGNORADO"
        timestamptz iniciado_em
        timestamptz finalizado_em
        int linhas_lidas
        int linhas_inseridas
        int linhas_atualizadas
        int linhas_inalteradas
        int linhas_removidas "sumiram da fonte"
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
| `indicador` | `CHECK (agregacao IN ('MEDIA', 'SOMA'))` | a API escolhe a função do agregado regional pelo catálogo |
| `fato_indicador` | índice `(indicador_id, ano, etapa, rede)` | consultas do mapa, ranking e agregados ("todos os municípios para um indicador/ano/recorte") |
| `fato_indicador` | a chave única já cobre `(municipio_id, indicador_id, ...)` | série temporal e página de detalhe de um município |
| `fato_indicador` | `CHECK (ano BETWEEN 2000 AND 2100)`, `etapa`/`rede` restritos a valores válidos | integridade além do que o Django valida |
| `indicador` | `UNIQUE (codigo)` | o ETL e a API referenciam o indicador pelo código estável, não pelo id |
| geográficas | chave primária = código oficial do IBGE | o mesmo código liga INEP, SIDRA e a malha do mapa; recarregar não gera ids novos |

## Decisões

**Formato longo + catálogo de indicadores.** Em vez de uma coluna por indicador (`ideb`, `taxa_abandono`, ...),
cada valor é uma linha em `fato_indicador`, descrita pelo catálogo `indicador`. Um indicador novo (por exemplo,
matrículas ou IDH) entra com **uma linha no catálogo e uma função de transformação**, sem mudar o schema nem a API:
o `ingest` reaplica o catálogo (`indicadores/catalogo.py`) no banco ao começar, então nem uma migration de dados é
necessária.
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

**Carga em SQL puro, dentro de uma transação por arquivo.** O ETL grava os fatos limpos numa tabela temporária
e executa, em `transaction.atomic`:

```sql
-- 1. upsert: insere o que é novo e só reescreve o que mudou
INSERT INTO fato_indicador
       (municipio_id, indicador_id, ano, etapa, rede, valor, estimado, execucao_id, atualizado_em)
SELECT  municipio_id, indicador_id, ano, etapa, rede, valor, estimado, %(execucao)s, now()
  FROM tmp_fatos
ON CONFLICT (municipio_id, indicador_id, ano, etapa, rede) DO UPDATE
   SET valor = EXCLUDED.valor,
       estimado = EXCLUDED.estimado,
       execucao_id = EXCLUDED.execucao_id,
       atualizado_em = EXCLUDED.atualizado_em
 WHERE (fato_indicador.valor, fato_indicador.estimado)
       IS DISTINCT FROM (EXCLUDED.valor, EXCLUDED.estimado)
RETURNING (xmax = 0);

-- 2. remoção: no escopo do arquivo, apaga o que não veio mais na fonte
--    anos = [ano] num arquivo anual; NULL (todos os anos) num arquivo que traz a série inteira
DELETE FROM fato_indicador f
 WHERE f.indicador_id = ANY(%(indicadores)s)
   AND (%(anos)s::smallint[] IS NULL OR f.ano = ANY(%(anos)s::smallint[]))
   AND NOT EXISTS (
       SELECT 1 FROM tmp_fatos t
        WHERE (t.municipio_id, t.indicador_id, t.ano, t.etapa, t.rede)
            = (f.municipio_id, f.indicador_id, f.ano, f.etapa, f.rede)
   );
```

Implementação:
- [`backend/ingestao/load.py`](../backend/ingestao/load.py) tem esses dois comandos, exatamente como acima, e
  o `execucao_registrada`, que abre a transação e registra a execução como SUCESSO ou FALHA.
- [`backend/ingestao/sql.py`](../backend/ingestao/sql.py) tem as operações genéricas, que servem para qualquer
  tabela: criar a tabela temporária (`CREATE TEMP TABLE ... AS SELECT <colunas> FROM <tabela> WITH NO DATA`,
  com os mesmos tipos e sem restrições), enviar um DataFrame por `COPY`, ler o `RETURNING (xmax = 0)` e fazer
  o upsert por chave usado nas tabelas geográficas.

Como a comparação usa `EXCLUDED`, que já vem convertido para `numeric(16,4)`, uma diferença abaixo da 4ª
casa decimal não conta como mudança.

- `RETURNING (xmax = 0)` diz, linha a linha, se o PostgreSQL inseriu (`true`) ou atualizou (`false`); as linhas
  barradas pelo `WHERE` não retornam e contam como **inalteradas** (= lidas válidas − inseridas − atualizadas).
- O `bulk_create(update_conflicts=True)` do Django foi descartado porque não distingue inserção de atualização
  e reescreveria todas as linhas, inclusive as idênticas, a cada carga.
- Rodar duas vezes o mesmo arquivo resulta em 0 inseridas, 0 atualizadas e 0 removidas. Isso está coberto
  por `ingestao/tests/test_load.py` e foi conferido com os dados reais: `ingest --forcar` sobre as 25 entradas
  já carregadas devolveu só linhas inalteradas.
- O arquivo com hash já carregado com `SUCESSO` é pulado (status `IGNORADO`). `ingest --forcar` reprocessa
  mesmo assim, para quando a regra de transformação muda e o arquivo não.
- Download que falha (site da fonte fora do ar) também vira uma execução `FALHA`, com a mensagem e o hash vazio
  (não há arquivo para calcular), e uma linha de erro em `logs/ingestao.log`.
