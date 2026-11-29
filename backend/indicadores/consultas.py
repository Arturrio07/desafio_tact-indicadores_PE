"""Consultas da API sobre a tabela de fatos: série, agregados regionais, ranking e recortes disponíveis.

São funções sem HTTP: recebem objetos já validados (as views validam os parâmetros com os serializers de
`indicadores/serializers.py`) e devolvem querysets ou listas de dicionários.
"""

from dataclasses import dataclass

from django.contrib.postgres.aggregates import ArrayAgg
from django.db.models import Avg, Count, F, Max, Min, Q, Sum, Window
from django.db.models.functions import Rank

from core.models import Municipio

from .models import FatoIndicador, Indicador


@dataclass(frozen=True)
class Recorte:
    """Um recorte de etapa × rede. Agregados e ranking sempre trabalham com um só recorte."""

    etapa: str
    rede: str


# ---------------------------------------------------------------- recortes


def recortes_por_indicador() -> dict[int, list[dict]]:
    """Para cada indicador (por id), os recortes que têm dados e os anos de cada um. Uma consulta só."""
    linhas = (
        FatoIndicador.objects.values("indicador_id", "etapa", "rede")
        .annotate(anos=ArrayAgg("ano", distinct=True, order_by="ano"))
        .order_by("indicador_id", "etapa", "rede")
    )
    recortes: dict[int, list[dict]] = {}
    for linha in linhas:
        recortes.setdefault(linha["indicador_id"], []).append(
            {"etapa": linha["etapa"], "rede": linha["rede"], "anos": linha["anos"]}
        )
    return recortes


def etapas_e_redes(indicador: Indicador) -> tuple[set[str], set[str]]:
    """Etapas e redes que têm algum dado para o indicador."""
    pares = FatoIndicador.objects.filter(indicador=indicador).values_list("etapa", "rede").distinct()
    return {etapa for etapa, _ in pares}, {rede for _, rede in pares}


# ---------------------------------------------------------------- série e valores de um município


def serie(indicador: Indicador, municipio_id: int, etapa: str | None = None, rede: str | None = None):
    """Valores do indicador no tempo para um município, em todos os recortes ou só nos pedidos."""
    fatos = FatoIndicador.objects.filter(indicador=indicador, municipio_id=municipio_id)
    if etapa:
        fatos = fatos.filter(etapa=etapa)
    if rede:
        fatos = fatos.filter(rede=rede)
    return fatos.order_by("etapa", "rede", "ano")


def ultimos_valores(municipio_id: int):
    """O valor mais recente de cada indicador × recorte do município (DISTINCT ON do PostgreSQL)."""
    return (
        FatoIndicador.objects.filter(municipio_id=municipio_id)
        .select_related("indicador")
        .order_by("indicador_id", "etapa", "rede", "-ano")
        .distinct("indicador_id", "etapa", "rede")
    )


# ---------------------------------------------------------------- agregados regionais

# Caminho, a partir de Municipio, do código e do nome de cada nível regional.
NIVEIS = {
    "microrregiao": ("microrregiao_id", "microrregiao__nome"),
    "mesorregiao": ("microrregiao__mesorregiao_id", "microrregiao__mesorregiao__nome"),
    "uf": ("microrregiao__mesorregiao__uf_id", "microrregiao__mesorregiao__uf__nome"),
}

# Como o agregado é calculado, dito na própria resposta (ver DECISOES.md, seção 4.1).
DESCRICAO_METODO = {
    Indicador.Agregacao.MEDIA: (
        "Média simples dos valores dos municípios que têm dado no recorte: cada município pesa 1, "
        "independentemente do tamanho. Não é o valor oficial que a fonte publica para a região."
    ),
    Indicador.Agregacao.SOMA: "Soma dos valores dos municípios que têm dado no recorte.",
}


def agregar(indicador: Indicador, nivel: str, recorte: Recorte, ano: int | None = None) -> list[dict]:
    """Agrega os valores municipais por região, com a função do catálogo (MEDIA ou SOMA).

    Sem `ano`, devolve todos os anos (a série regional). Cada linha traz quantos municípios entraram na conta
    e quantos a região tem, para que a cobertura do agregado fique visível.
    """
    campo_codigo, campo_nome = NIVEIS[nivel]
    funcao = Sum if indicador.agregacao == Indicador.Agregacao.SOMA else Avg

    fatos = FatoIndicador.objects.filter(indicador=indicador, etapa=recorte.etapa, rede=recorte.rede)
    if ano is not None:
        fatos = fatos.filter(ano=ano)
    linhas = (
        fatos.values("ano", codigo_ibge=F(f"municipio__{campo_codigo}"), nome=F(f"municipio__{campo_nome}"))
        .annotate(
            agregado=funcao("valor"),  # `valor` já é o campo da tabela; sai como `valor` pelo serializer
            minimo=Min("valor"),
            maximo=Max("valor"),
            municipios_com_dado=Count("municipio_id"),
            estimados=Count("id", filter=Q(estimado=True)),
        )
        .order_by("ano", "nome")
    )

    contagem = Municipio.objects.values(campo_codigo).annotate(total=Count("codigo_ibge"))
    total_por_regiao = {linha[campo_codigo]: linha["total"] for linha in contagem}
    return [{**linha, "municipios_total": total_por_regiao[linha["codigo_ibge"]]} for linha in linhas]


# ---------------------------------------------------------------- ranking


def ordem_padrao(indicador: Indicador) -> str:
    """Melhores primeiro: crescente quando menor é melhor (abandono); decrescente nos demais (inclusive neutros)."""
    return "asc" if indicador.maior_melhor is False else "desc"


def ultimo_ano(indicador: Indicador, recorte: Recorte) -> int | None:
    fatos = FatoIndicador.objects.filter(indicador=indicador, etapa=recorte.etapa, rede=recorte.rede)
    return fatos.aggregate(ano=Max("ano"))["ano"]


def ranking(
    indicador: Indicador,
    recorte: Recorte,
    ano: int,
    ordem: str,
    limite: int,
    mesorregiao: int | None = None,
) -> tuple[list[FatoIndicador], int]:
    """Municípios ordenados pelo valor, com a posição (empates dividem a posição). Devolve (itens, total).

    Com `mesorregiao`, a posição é dentro da mesorregião.
    """
    fatos = FatoIndicador.objects.filter(indicador=indicador, etapa=recorte.etapa, rede=recorte.rede, ano=ano)
    if mesorregiao is not None:
        fatos = fatos.filter(municipio__microrregiao__mesorregiao_id=mesorregiao)

    ordenacao = F("valor").asc() if ordem == "asc" else F("valor").desc()
    itens = (
        fatos.select_related("municipio__microrregiao__mesorregiao")
        .annotate(posicao=Window(Rank(), order_by=ordenacao))
        .order_by("posicao", "municipio__nome")[:limite]
    )
    return list(itens), fatos.count()
