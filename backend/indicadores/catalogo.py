"""Catálogo de fontes e indicadores: a fonte de verdade do que o ETL carrega e a API expõe.

É aplicado pela migration 0003 e pode ser reaplicado a qualquer momento (`aplicar_catalogo` é idempotente).
Os códigos são os mesmos que os transforms do ETL escrevem na coluna `indicador`.
"""

FONTES = [
    {
        "sigla": "INEP",
        "nome": "Instituto Nacional de Estudos e Pesquisas Educacionais Anísio Teixeira",
        "url": "https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/indicadores-educacionais",
    },
    {"sigla": "IBGE", "nome": "Instituto Brasileiro de Geografia e Estatística", "url": "https://sidra.ibge.gov.br"},
]

INDICADORES = [
    {
        "codigo": "ideb",
        "nome": "IDEB observado",
        "fonte": "INEP",
        "categoria": "educacao",
        "unidade": "índice",
        "maior_melhor": True,
        "agregacao": "MEDIA",
        "casas_decimais": 1,
        "descricao": "Índice de Desenvolvimento da Educação Básica: combina aprovação (fluxo) e desempenho no "
        "SAEB, de 0 a 10. Bienal; ensino médio municipal a partir de 2017. A edição de 2021 teve "
        "participação menor no SAEB por causa da pandemia.",
    },
    {
        "codigo": "taxa_aprovacao",
        "nome": "Taxa de aprovação",
        "fonte": "INEP",
        "categoria": "educacao",
        "unidade": "%",
        "maior_melhor": True,
        "agregacao": "MEDIA",
        "casas_decimais": 1,
        "descricao": "Percentual de matrículas aprovadas ao fim do ano letivo (Censo Escolar). Em 2020 e 2021 "
        "a progressão continuada da pandemia inflou as taxas.",
    },
    {
        "codigo": "taxa_reprovacao",
        "nome": "Taxa de reprovação",
        "fonte": "INEP",
        "categoria": "educacao",
        "unidade": "%",
        "maior_melhor": False,
        "agregacao": "MEDIA",
        "casas_decimais": 1,
        "descricao": "Percentual de matrículas reprovadas ao fim do ano letivo (Censo Escolar).",
    },
    {
        "codigo": "taxa_abandono",
        "nome": "Taxa de abandono",
        "fonte": "INEP",
        "categoria": "educacao",
        "unidade": "%",
        "maior_melhor": False,
        "agregacao": "MEDIA",
        "casas_decimais": 1,
        "descricao": "Percentual de matrículas que deixaram de frequentar a escola durante o ano letivo.",
    },
    {
        "codigo": "distorcao_idade_serie",
        "nome": "Distorção idade-série",
        "fonte": "INEP",
        "categoria": "educacao",
        "unidade": "%",
        "maior_melhor": False,
        "agregacao": "MEDIA",
        "casas_decimais": 1,
        "descricao": "Percentual de alunos com dois ou mais anos de atraso escolar em relação à idade esperada.",
    },
    {
        "codigo": "docentes_superior",
        "nome": "Docentes com curso superior",
        "fonte": "INEP",
        "categoria": "educacao",
        "unidade": "%",
        "maior_melhor": True,
        "agregacao": "MEDIA",
        "casas_decimais": 1,
        "descricao": "Percentual de docentes que têm curso superior (indicador DSU do Censo Escolar). O INEP "
        "mudou a metodologia em 2025; a média de PE não mostra quebra na série.",
    },
    {
        "codigo": "populacao",
        "nome": "População residente",
        "fonte": "IBGE",
        "categoria": "demografia",
        "unidade": "pessoas",
        "maior_melhor": None,
        "agregacao": "SOMA",
        "casas_decimais": 0,
        "descricao": "Estimativas anuais do IBGE e contagem do Censo 2022; 2023 é interpolado. A queda entre "
        "2021 e 2022 reflete a troca da projeção (base Censo 2010) pela contagem do Censo 2022.",
    },
    {
        "codigo": "pib_per_capita",
        "nome": "PIB per capita",
        "fonte": "IBGE",
        "categoria": "economia",
        "unidade": "R$",
        "maior_melhor": None,
        "agregacao": "MEDIA",
        "casas_decimais": 2,
        "descricao": "PIB municipal a preços correntes dividido pela população do mesmo ano. Mede produção, não "
        "renda das famílias: polos industriais têm valores altos sem população mais rica.",
    },
]


def aplicar_catalogo(Fonte, Indicador):
    """Cria ou atualiza fontes e indicadores pelo código. Recebe os models (reais ou da migration)."""
    fontes = {}
    for f in FONTES:
        fontes[f["sigla"]], _ = Fonte.objects.update_or_create(
            sigla=f["sigla"], defaults={"nome": f["nome"], "url": f["url"]}
        )
    for ind in INDICADORES:
        campos = {k: v for k, v in ind.items() if k not in ("codigo", "fonte")}
        Indicador.objects.update_or_create(codigo=ind["codigo"], defaults={**campos, "fonte": fontes[ind["fonte"]]})
