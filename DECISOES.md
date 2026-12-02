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

Ressalvas dessa leitura:
- PIB per capita mede **produção**, não renda das famílias. Municípios com polos industriais (Ipojuca, Goiana)
  têm PIB per capita alto sem que a população seja proporcionalmente mais rica. O Spearman reduz o efeito
  desses extremos, mas o indicador continua sendo uma aproximação de "riqueza".
- A exploração cruzou IDEB 2023 com PIB per capita 2021 (faltava a população de 2023). Refeito no Dia 2 com
  a saída do ETL e anos iguais (2023 × 2023, população interpolada), o resultado se mantém: ρ entre IDEB e
  PIB per capita = −0,04 (AI), 0,03 (AF), −0,05 (EM); entre IDEB e população = −0,09, −0,06, −0,02.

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

## 3.1. Nenhum indicador inventado; todo valor calculado mostra a conta

Orientação da avaliação (29/11): não criar indicadores próprios, porque essa definição cabe à estatística
oficial, e, quando algum valor for calculado no projeto, indicar como o cálculo é feito.

- Os 8 indicadores são **oficiais** (INEP e IBGE). Os seis do INEP são gravados como publicados: o ETL limpa e
  reorganiza, mas não recalcula nada.
- Só dois valores são **calculados no ETL**, e os dois saem com `estimado` quando dependem de estimativa:
  - **PIB per capita** = PIB a preços correntes (SIDRA 5938, mil R$) × 1000 ÷ população do mesmo ano. O SIDRA
    publica o PIB municipal, não o per capita; a fórmula é a mesma que o IBGE usa.
  - **População de 2023**, ano em que o IBGE não publicou população municipal: interpolação linear entre o
    Censo 2022 e a estimativa de 2024 (`pop2022 + (pop2024 − pop2022) ÷ 2`), com `estimado=True`. Foi mantida
    porque permite cruzar IDEB 2023 com PIB per capita 2023 no mesmo ano. Fica sinalizada em todo lugar, e
    remover a interpolação deixaria esses dois valores vazios em 2023, sem quebrar mais nada.
- Os **agregados regionais** (seção 4.1) também são cálculo do projeto.
- **Onde a conta aparece:**
  - o campo `calculo` do catálogo (`indicadores/catalogo.py`), exposto em `/api/indicadores/`;
  - o `estimado` de cada valor na série, no ranking e no detalhe do município;
  - nos agregados, o `metodo`, a `descricao_metodo` e a cobertura (`municipios_com_dado` / `municipios_total`).
- **Garantia por teste:** um teste falha se algum indicador do catálogo ficar sem `calculo`.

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
| Mudança de metodologia do indicador de docentes em 2025 (o INEP avisa que os anos anteriores serão harmonizados) | INEP DSU | verificado no Dia 2: a média dos municípios (rede pública) não mostra quebra em 2025 (AI 77,4 → 77,0; AF 87,5 → 86,5; EM 98,3 → 98,1), então a série 2019–2025 é usada inteira, com nota sobre a mudança |
| Quebra na série de população entre 2021 e 2022: as estimativas de 2019–2021 projetam o Censo 2010, e o Censo 2022 contou menos pessoas que o projetado (soma de PE: 9,67 mi em 2021 → 9,06 mi em 2022, −6,4%) | SIDRA 6579 × 4714 | os valores são mantidos como publicados (não "corrigimos" o IBGE); a quebra é documentada e o dashboard mostra um aviso nas séries de população e PIB per capita que cruzam 2022 |
| Anos de pandemia (2020–2021): aprovação inflada por progressão continuada e IDEB 2021 com participação menor no SAEB, como o próprio INEP alerta | INEP | dados mantidos; nota no dashboard e no README de que esses anos não são diretamente comparáveis aos demais |
| Taxas de rendimento, TDI e DSU de 2019–2024 | INEP | verificado no Dia 2: todos os anos seguem o mesmo padrão de URL e de layout |
| Arquivo de taxas de rendimento de 2019 **sem a linha de nomes técnicos** (os títulos legíveis existem, a linha com `CO_MUNICIPIO` vem vazia) | INEP | o leitor aplica o layout padrão de 2020–2025, só depois de conferir que o número de colunas (61) bate; se não bater, o arquivo falha inteiro com erro de layout |
| Duplicatas | todas | nenhuma encontrada na exploração; o ETL aplica `drop_duplicates` na chave natural e registra quantas removeu |
| Código do município | todas | já é o código IBGE de 7 dígitos nas quatro fontes (verificado: 185 = 185 = 185 = 185); mesmo assim é normalizado e validado contra a tabela de municípios, e códigos desconhecidos são rejeitados com motivo |

Os arquivos são baixados das URLs oficiais pelo próprio ETL e guardados em `data/raw/` (fora do git) como cache.

A malha municipal (API de malhas do IBGE, 185 feições, `codarea` = código de 7 dígitos) não vai para o banco:
ela é simplificada uma vez e servida como arquivo estático do frontend, porque não muda entre cargas e o mapa
só precisa juntá-la aos valores pelo código do município.

## 4.1. Agregados regionais

Os agregados por mesorregião, microrregião e estado são **médias simples dos valores municipais**
(cada município pesa 1), acompanhadas de mínimo, máximo e quantidade de municípios com valor.

- A pergunta do projeto é sobre municípios ("o município típico do Sertão"), e a média simples responde
  exatamente isso.
- Uma média ponderada pela população não reproduziria o indicador oficial da região de qualquer forma:
  o IDEB e as taxas regionais do INEP são calculados a partir de alunos e matrículas, não da população.
- Consequência, que a API e o dashboard deixam explícita: **o valor agregado não é o IDEB oficial de PE**
  nem da mesorregião, e Recife pesa o mesmo que um município de 5 mil habitantes.
- Para `populacao`, o agregado útil é a **soma**; o catálogo de indicadores define a função de agregação
  de cada indicador (`MEDIA` ou `SOMA`).

## 5. Modelagem

Resumo das decisões. O diagrama e os detalhes estão em [`docs/modelagem.md`](docs/modelagem.md).

- **Formato longo + catálogo de indicadores** (`fato_indicador` + `indicador`): um indicador novo é uma linha no
  catálogo e uma função de transformação, sem mudar o schema nem a API (o `ingest` grava o catálogo no banco
  ao começar).
- **Chave natural única** `(municipio, indicador, ano, etapa, rede)`, que é o alvo do upsert idempotente.
- **Sentinelas em vez de `NULL`** em `etapa`/`rede` (`GERAL`/`TOTAL`), porque `NULL` não colide em `UNIQUE` no PostgreSQL.
- **Códigos oficiais do IBGE como chave primária** das tabelas geográficas.
- **Rastreabilidade**: `execucao_etl` (hash do arquivo, contagens, status) e `registro_rejeitado` (linha + motivo).
- **Upsert em SQL puro** (`INSERT ... ON CONFLICT ... DO UPDATE ... WHERE valor IS DISTINCT FROM EXCLUDED.valor
  RETURNING (xmax = 0)`), em vez de `bulk_create(update_conflicts=True)`. O ORM não informa quais linhas foram
  inseridas e quais atualizadas, e atualizaria todas mesmo sem mudança. Com SQL puro, a execução registra
  inseridas / atualizadas / inalteradas corretamente, e uma reexecução com o mesmo arquivo não altera nada.
- **Valores que somem da fonte** são apagados: após o upsert, no escopo do arquivo, saem as linhas cuja chave
  não veio no arquivo. Sem isso, um dado retirado pelo INEP ficaria no banco. O escopo é definido pela entrada,
  não pelos anos que aparecem nos dados: um arquivo anual (taxas, TDI, DSU) cobre só o seu ano, e um arquivo
  de série (IDEB, população, PIB) cobre todos os anos do indicador. Assim, um ano que some inteiro da fonte
  também sai do banco. Uma entrada sem nenhum fato válido é recusada, porque aí o mais provável é erro de
  leitura, não uma retirada de dados pela fonte.
- **Hierarquia geográfica não é apagada** pela carga: um município removido levaria junto os fatos (CASCADE),
  e isso fica como decisão manual.
- **Catálogo de indicadores versionado no código** (`indicadores/catalogo.py`) e aplicado por data migration.
  O banco já sobe com fontes e indicadores após o `migrate`, e a descrição de cada indicador traz as ressalvas
  de leitura (pandemia, quebra do Censo 2022, PIB ≠ renda) que a API vai expor.
- **Hash do arquivo** pula arquivos já carregados; `--forcar` reprocessa mesmo assim (necessário quando a
  regra de transformação muda e o arquivo não).

## 6. Stack

| Camada | Escolha | Motivo |
|---|---|---|
| Banco | PostgreSQL 16 | integridade (FKs, `UNIQUE`, `CHECK`), `ON CONFLICT` para upsert, `jsonb` para rejeitados |
| ETL | Python 3.12 + pandas, como *management command* do Django | o ETL reutiliza os models e a conexão do backend, e a carga roda com `python manage.py ingest` |
| API | Django 5 + DRF + django-filter + drf-spectacular | filtros e paginação prontos, validação por serializers, documentação OpenAPI/Swagger automática |
| Front | React + Vite + TypeScript + TanStack Query + ECharts + Tailwind | ECharts faz o mapa coroplético e os gráficos com uma só biblioteca; o TanStack Query cuida de cache e estados de carregamento |
| Infra | Docker Compose | o avaliador sobe tudo com um comando |
| Qualidade | pytest-django, Ruff, Vitest, oxlint, Prettier | testes de limpeza, idempotência, API e regras do front; lint no CI. O template atual do Vite traz o oxlint no lugar do ESLint (mesmas regras de React, mais rápido) |

## 7. API

Rotas e exemplos no [README](README.md#api); documentação interativa em `/api/docs/` (Swagger).

- **Indicador identificado pelo código** (`/api/indicadores/ideb/serie/`), não pelo id: o código é estável entre
  cargas e é o mesmo usado pelo ETL; o id é detalhe do banco.
- **Recorte padrão.** Sem `rede`, a API usa `PUBLICA` (a única comum a todos os indicadores do INEP) ou a única
  rede do indicador (`TOTAL` no IBGE). Sem `etapa`, usa a única etapa do indicador; se houver várias, responde
  400 dizendo quais existem, em vez de escolher uma em silêncio.
- **Ranking com os melhores primeiro**, conforme `maior_melhor` do catálogo (abandono e distorção em ordem
  crescente). Empates dividem a posição (`RANK()` do PostgreSQL). Sem `ano`, usa o último ano com dado.
- **Agregados sem `ano`** devolvem a série de todos os anos, para o gráfico de evolução regional.
- **Erros num formato único**: `{"erro": {"status", "codigo", "mensagem", "detalhes"}}` para 400 e 404,
  inclusive rota inexistente em `/api/`. Os parâmetros são validados por serializers, que também geram a
  documentação dos parâmetros no Swagger.
- **Somente leitura e sem autenticação**: os dados são abertos. CORS liberado só para a origem do front.
- **Consultas fora das views** (`indicadores/consultas.py`): funções sem HTTP, testáveis e reaproveitáveis. Cada
  rota faz de 2 a 5 consultas ao banco, sem N+1, e responde em menos de 50 ms com os 88 mil fatos.

## 8. Dashboard

- **Organizado pela pergunta central** (seção 1). A análise **educação × PIB per capita** traz:
  - a dispersão dos municípios;
  - a correlação de Spearman, com a leitura em palavras e o sentido (no abandono, subir é piorar);
  - os municípios que "fazem mais com menos": PIB per capita abaixo da mediana e resultado melhor que a mediana.

  Spearman, e não Pearson, porque o PIB per capita tem extremos (polos industriais) que dominariam uma
  correlação linear. O eixo do PIB é logarítmico pelo mesmo motivo. Quando o ano do indicador não tem PIB
  publicado (o último é 2023), a análise usa o ano mais recente até ele e diz isso na tela.
- **A conta sempre visível.** A orientação da seção 3.1 aparece em quatro lugares:
  - o cartão "Como é calculado" acompanha o indicador em todas as telas;
  - as médias regionais dizem que são média simples, e não o índice oficial;
  - os valores estimados têm selo próprio, e no gráfico de evolução aparecem como pontos vazados;
  - a página Metodologia reúne tudo.
- **Uma consulta alimenta quatro blocos.** O ranking completo do recorte (`limite=500`) é o dado do mapa, da
  tabela, dos destaques e da dispersão. Assim os números batem entre si, e a tela faz poucas chamadas.
- **Filtros na URL.** Uma visão pode ser compartilhada por link. A regra que transforma a URL numa combinação
  com dados (`resolverFiltros`) é uma função pura, testada à parte. Quando a URL pede algo que não existe,
  ela cai no padrão (IDEB, anos iniciais, rede pública, último ano), em vez de mostrar uma tela vazia.
- **Cores com função.**
  - O mapa usa um só tom (índigo), do claro ao escuro: é magnitude, e não categoria. A escala foi gerada em
    OKLCH com passos iguais de luminosidade, uma para cada modo.
  - A dispersão usa a forma "ênfase": o grupo em destaque em cor, os demais em cinza.
  - A série temporal tem no máximo 3 linhas, com legenda e o nome no fim de cada linha.
  - A paleta foi validada para daltonismo nos modos claro e escuro (separação entre cores vizinhas, contraste
    com o fundo e, no mapa, luminosidade crescente com passos visíveis).
  - No escuro, a escala do mapa inverte: o maior valor fica mais claro.
- **Malha simplificada uma vez** (`frontend/scripts/preparar-malha.mjs`): as coordenadas são arredondadas em
  3 casas (~100 m) e o arquivo cai de 223 KB para 184 KB. Fernando de Noronha, a ~350 km da costa, é deslocado
  e ampliado para perto do litoral, como nos mapas oficiais de PE; o mapa avisa isso.
- **Estados de carregamento sem piscar.** Ao trocar de filtro, a tela anterior continua visível, esmaecida,
  até os dados novos chegarem (`placeholderData` do TanStack Query).
- **ECharts em pacote separado** (só os módulos usados). O código do app tem 36 KB, e o ECharts fica no cache
  do navegador entre versões.
- **Visual de painel de BI**, seguindo os exemplos indicados no desafio:
  - uma faixa índigo escura no topo, com o título, as abas e os filtros, e os cartões de KPI "subindo" sobre
    ela;
  - o número que mais importa em destaque: a média de PE no ano, em tamanho grande, com a variação desde a
    edição anterior ("▲ +0,6 desde 2023 · melhora") e a tendência da série. A cor de melhora/piora vem sempre
    com seta e palavra, e depende do indicador (no abandono, cair é melhorar); população e PIB, que não têm
    lado bom, mostram só a direção;
  - KPIs secundários (melhor e pior município) com rótulo, número, divisória e o detalhe embaixo;
  - uma cor dominante (índigo) nos gráficos, e barras de proporção no ranking;
  - no modo escuro, azul-marinho em vez de preto.

  O conteúdo e as regras de cor (uma cor por função, paleta validada) não mudaram: só a identidade visual.

## 9. Execução, automação e CI

- **Um comando, sem `.env` obrigatório.** `docker compose up --build` sobe banco → API → ETL e dashboard, nessa
  ordem: a API só fica "saudável" depois de aplicar as migrações, e o ETL espera por isso. Assim só um
  serviço migra o banco, e o ETL nunca encontra tabela faltando. Os valores padrão ficam no próprio Compose.
- **Uma imagem para API e ETL.** Os dois são o mesmo projeto Django: muda só o comando (`gunicorn` ou
  `manage.py ingest`). A API roda com gunicorn, e não com o `runserver` de desenvolvimento. O WhiteNoise serve
  o CSS do admin.
- **Dashboard servido pelo nginx**, que também repassa `/api` para a API. O navegador fala com uma origem só
  (sem CORS), e a imagem final não leva Node.
- **Cache e logs fora do container** (`data/raw/` e `logs/` montados da pasta do projeto). Apagar ou recriar
  um container não obriga a baixar de novo os ~450 MB. A carga a partir do banco vazio foi testada e chega aos
  mesmos 88.282 fatos da carga local.
- **Atualização automática no próprio Compose** (`ETL_INTERVALO_HORAS`, desligada por padrão). A cada intervalo,
  o ETL baixa os arquivos de novo e reaproveita a idempotência que já existia: o hash igual pula a entrada, e o
  hash diferente faz upsert e remove o que sumiu da fonte. Um laço com `sleep` num serviço do Compose, e não
  cron ou Celery, porque as fontes mudam poucas vezes por ano e não justificam outra peça na infraestrutura. Em
  produção, o mesmo comando vai para o agendador da nuvem.
  - O padrão sugerido é semanal (168 h): o INEP e o IBGE publicam no máximo algumas vezes por ano, e baixar
    tudo de novo custa ~450 MB.
  - Ano novo (por exemplo, o Censo Escolar de 2026) exige ajustar `ingestao/fontes.py`, porque o nome do
    arquivo do INEP muda a cada ano. A automação cobre revisões e atualizações dos arquivos já mapeados (o
    SIDRA acrescenta anos no mesmo endereço).
- **CI no GitHub Actions** com três jobs:
  - backend contra um PostgreSQL de verdade, porque os testes usam `unaccent` e `ON CONFLICT`. Roda
    `ruff format --check`, `ruff check`, migração faltando (`makemigrations --check`) e pytest;
  - frontend: Prettier, oxlint, Vitest e o build com checagem de tipos;
  - build das imagens Docker.
- **`.gitattributes` com LF em tudo.** O projeto é feito no Windows e roda em containers Linux, onde um `.sh`
  com CRLF quebra.
- **Snapshot como plano B** (`data/snapshot/`, 400 KB). A primeira carga depende de baixar ~450 MB de sites
  oficiais. Se um deles estiver fora do ar, o dashboard ficaria vazio na frente do avaliador. O snapshot guarda
  o resultado de uma carga completa em CSV e entra depois do `ingest`, só para os indicadores que ficaram sem
  dados.
  - A restauração passa pela mesma carga idempotente do ETL, e não pelo `loaddata` do Django. O `loaddata`
    grava por chave primária: colidiria com execuções já registradas e sobrescreveria o que veio da fonte.
  - Cada restauração vira uma execução (`snapshot_INEP`, `snapshot_IBGE`), então a origem de cada valor
    continua rastreável.
  - A ida e volta foi conferida com os dados reais: restaurar o snapshot sobre o banco que o gerou deu 88.282
    linhas inalteradas.
- **Falha de download registrada como as demais**: uma execução `FALHA` em `execucao_etl` (sem hash, porque
  não há arquivo) e uma linha de erro em `logs/ingestao.log`.
- **O `ingest` reaplica o catálogo ao começar.** Um indicador novo em `indicadores/catalogo.py` chega ao banco
  sem migration de dados. As migrations 0003/0004 continuam criando o catálogo num banco novo.
- **Dashboard durante a carga.** Enquanto algum indicador está sem dados, a lista de indicadores é consultada
  de novo a cada 10 segundos. Quando ela muda, os demais dados da tela são buscados de novo.
  - Os indicadores ainda vazios aparecem desabilitados no seletor.
  - Um link para um indicador sem dados cai no IDEB, em vez de mostrar uma tela sem saída.
  - O cartão educação × PIB diz que o PIB ainda não chegou, em vez de ficar carregando.
- **Versões fixas no backend** (`==` em `requirements.txt`, inclusive as dependências indiretas, tiradas do
  `pip freeze` da imagem Docker). Assim todo build instala o que foi testado. O frontend já tinha isso pelo
  `package-lock.json`.
