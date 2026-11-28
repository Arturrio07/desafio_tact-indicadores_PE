"""Transform das planilhas do INEP: IDEB, taxas de rendimento, distorção idade-série (TDI) e docentes
com curso superior (DSU).

Todas chegam em formato largo, com o ano, a etapa ou o tipo de taxa no nome da coluna. Aqui elas viram
o formato longo da tabela de fatos: município × indicador × ano × etapa × rede.
"""

import io
import re
import zipfile
from pathlib import Path

import pandas as pd

from ..fontes import UF_SIGLA
from .comum import Resultado, finalizar, normalizar_codigo_municipio, normalizar_rede, para_numero, rejeicao

COLUNAS_ID = ["SG_UF", "CO_MUNICIPIO", "NO_MUNICIPIO"]


class ErroLayout(Exception):
    """A planilha não tem a estrutura esperada. O arquivo inteiro falha (nenhum fato é gravado)."""


# Layout das taxas de rendimento, usado quando a planilha não traz a linha de nomes técnicos
# (é o caso do arquivo de 2019). Igual ao publicado de 2020 em diante: 7 colunas de identificação e,
# para cada taxa (1 aprovação, 2 reprovação, 3 abandono), 18 colunas de etapa/série.
_SERIES_RENDIMENTO = [
    "FUN",
    "FUN_AI",
    "FUN_AF",
    *[f"FUN_0{i}" for i in range(1, 10)],
    "MED",
    "MED_01",
    "MED_02",
    "MED_03",
    "MED_04",
    "MED_NS",
]
LAYOUT_RENDIMENTO = [
    "NU_ANO_CENSO",
    "NO_REGIAO",
    "SG_UF",
    "CO_MUNICIPIO",
    "NO_MUNICIPIO",
    "NO_CATEGORIA",
    "NO_DEPENDENCIA",
    *[f"{taxa}_CAT_{serie}" for taxa in (1, 2, 3) for serie in _SERIES_RENDIMENTO],
]


def ler_planilha(caminho: Path, layout_padrao: list[str] | None = None) -> pd.DataFrame:
    """Lê o .xlsx de dentro do zip do INEP e devolve só as linhas de dados, com os nomes técnicos de coluna.

    A planilha começa com título, subtítulo e cabeçalhos mesclados, e a posição da linha de nomes técnicos
    muda entre arquivos. Por isso ela é localizada pela célula `CO_MUNICIPIO`, não por número fixo.
    Se essa linha não existir, aplica `layout_padrao`, desde que o número de colunas confira.
    A coluna `_linha` guarda o número da linha na planilha (base 1), para rastrear rejeições.
    """
    with zipfile.ZipFile(caminho) as z:
        planilhas = [n for n in z.namelist() if n.lower().endswith(".xlsx")]
        if not planilhas:
            raise ErroLayout(f"{caminho.name}: nenhum .xlsx dentro do zip")
        bruto = pd.read_excel(io.BytesIO(z.read(planilhas[0])), dtype=str, header=None)

    linhas_cabecalho = bruto.index[bruto.eq("CO_MUNICIPIO").any(axis=1)]
    if len(linhas_cabecalho):
        inicio = linhas_cabecalho[0] + 1
        colunas = [str(c).strip() for c in bruto.iloc[linhas_cabecalho[0]]]
    elif layout_padrao is not None:
        if bruto.shape[1] != len(layout_padrao):
            raise ErroLayout(
                f"{caminho.name}: sem cabeçalho técnico e com {bruto.shape[1]} colunas "
                f"(o layout padrão tem {len(layout_padrao)})"
            )
        posicao_codigo = layout_padrao.index("CO_MUNICIPIO")
        e_codigo = bruto.iloc[:, posicao_codigo].astype(str).str.fullmatch(r"\d{7}")
        inicio = e_codigo.idxmax() if e_codigo.any() else len(bruto)
        colunas = layout_padrao
    else:
        raise ErroLayout(f"{caminho.name}: linha de cabeçalho com CO_MUNICIPIO não encontrada")

    dados = bruto.iloc[inicio:].copy()
    dados.columns = colunas
    dados["_linha"] = dados.index + 1
    faltando = [c for c in COLUNAS_ID if c not in dados.columns]
    if faltando:
        raise ErroLayout(f"{caminho.name}: colunas ausentes {faltando}")
    return dados.reset_index(drop=True)


def filtrar_uf(df: pd.DataFrame, uf: str = UF_SIGLA) -> pd.DataFrame:
    """Mantém as linhas da UF. Notas de rodapé e linhas de outras UFs ficam de fora (não são rejeições)."""
    return df[df["SG_UF"].astype(str).str.strip().eq(uf)]


def _dados_originais(linha: pd.Series, coluna_valor: str, extras: list[str]) -> dict:
    campos = [*COLUNAS_ID, *extras, coluna_valor]
    return {c: linha.get(c) for c in campos if c in linha.index}


def _derreter(
    df: pd.DataFrame,
    colunas_valor: dict[str, tuple[str, int, str]],
    coluna_rede: str,
    extras: list[str],
    ano_esperado_col: str | None = None,
    ano_esperado: int | None = None,
    municipios_validos: set[int] | None = None,
) -> Resultado:
    """Formato largo → longo.

    `colunas_valor` mapeia coluna da planilha → (indicador, ano, etapa). Cada célula com valor vira um fato.
    """
    faltando = [c for c in colunas_valor if c not in df.columns]
    if faltando:
        raise ErroLayout(f"colunas de valor ausentes: {faltando}")

    registros, rejeitados, ausentes = [], [], 0
    for _, linha in df.iterrows():
        numero_linha = int(linha["_linha"])
        codigo = normalizar_codigo_municipio(linha["CO_MUNICIPIO"])
        rede = normalizar_rede(linha[coluna_rede])
        base = {c: linha.get(c) for c in [*COLUNAS_ID, *extras] if c in linha.index}
        if codigo is None:
            rejeitados.append(rejeicao(numero_linha, "código de município inválido", base))
            continue
        if rede is None:
            rejeitados.append(rejeicao(numero_linha, f"rede desconhecida: {linha[coluna_rede]!r}", base))
            continue
        if ano_esperado_col is not None:
            ano_linha, _ = para_numero(linha[ano_esperado_col])
            if ano_linha != ano_esperado:
                rejeitados.append(rejeicao(numero_linha, f"ano da linha difere do arquivo ({ano_esperado})", base))
                continue

        for coluna, (indicador, ano, etapa) in colunas_valor.items():
            valor, ausente = para_numero(linha[coluna])
            if valor is None:
                if ausente:
                    ausentes += 1
                else:
                    rejeitados.append(
                        rejeicao(numero_linha, "valor não numérico", _dados_originais(linha, coluna, extras))
                    )
                continue
            registros.append(
                {
                    "municipio_id": codigo,
                    "indicador": indicador,
                    "ano": ano,
                    "etapa": etapa,
                    "rede": rede,
                    "valor": valor,
                    "estimado": False,
                    "_linha": numero_linha,
                    "_dados": _dados_originais(linha, coluna, extras),
                }
            )

    return finalizar(registros, rejeitados, len(df), ausentes, municipios_validos)


# ---------------------------------------------------------------- IDEB


def transformar_ideb(caminho: Path, etapa: str, municipios_validos: set[int] | None = None) -> Resultado:
    """IDEB observado de uma etapa (AI, AF ou EM), série completa contida no arquivo.

    Usa só `VL_OBSERVADO_<ano>`. Notas do SAEB, indicador de rendimento e projeções ficam de fora do recorte.
    """
    df = filtrar_uf(ler_planilha(caminho))
    if "REDE" not in df.columns:
        raise ErroLayout(f"{caminho.name}: coluna REDE ausente")
    colunas = {
        c: ("ideb", int(m.group(1)), etapa) for c in df.columns if (m := re.fullmatch(r"VL_OBSERVADO_(\d{4})", str(c)))
    }
    if not colunas:
        raise ErroLayout(f"{caminho.name}: nenhuma coluna VL_OBSERVADO_<ano>")
    return _derreter(df, colunas, "REDE", ["REDE"], municipios_validos=municipios_validos)


# ---------------------------------------------------------------- Censo Escolar (um arquivo por ano)

ETAPAS_RENDIMENTO = {"FUN_AI": "AI", "FUN_AF": "AF", "MED": "EM"}
TAXAS_RENDIMENTO = {"1": "taxa_aprovacao", "2": "taxa_reprovacao", "3": "taxa_abandono"}


def _censo_escolar(df: pd.DataFrame, colunas: dict, ano: int, municipios_validos: set[int] | None) -> Resultado:
    """Taxas, TDI e DSU: fica só a localização Total (urbana/rural estão fora do recorte)."""
    for c in ("NO_CATEGORIA", "NO_DEPENDENCIA", "NU_ANO_CENSO"):
        if c not in df.columns:
            raise ErroLayout(f"coluna {c} ausente")
    total = df[df["NO_CATEGORIA"].astype(str).str.strip().eq("Total")]
    return _derreter(
        total,
        colunas,
        "NO_DEPENDENCIA",
        ["NU_ANO_CENSO", "NO_CATEGORIA", "NO_DEPENDENCIA"],
        ano_esperado_col="NU_ANO_CENSO",
        ano_esperado=ano,
        municipios_validos=municipios_validos,
    )


def transformar_rendimento(caminho: Path, ano: int, municipios_validos: set[int] | None = None) -> Resultado:
    df = filtrar_uf(ler_planilha(caminho, layout_padrao=LAYOUT_RENDIMENTO))
    colunas = {
        f"{tipo}_CAT_{sufixo}": (indicador, ano, etapa)
        for tipo, indicador in TAXAS_RENDIMENTO.items()
        for sufixo, etapa in ETAPAS_RENDIMENTO.items()
    }
    return _censo_escolar(df, colunas, ano, municipios_validos)


def _por_etapa_cat0(indicador: str, ano: int) -> dict:
    return {f"{sufixo}_CAT_0": (indicador, ano, etapa) for sufixo, etapa in ETAPAS_RENDIMENTO.items()}


def transformar_tdi(caminho: Path, ano: int, municipios_validos: set[int] | None = None) -> Resultado:
    df = filtrar_uf(ler_planilha(caminho))
    return _censo_escolar(df, _por_etapa_cat0("distorcao_idade_serie", ano), ano, municipios_validos)


def transformar_dsu(caminho: Path, ano: int, municipios_validos: set[int] | None = None) -> Resultado:
    df = filtrar_uf(ler_planilha(caminho))
    return _censo_escolar(df, _por_etapa_cat0("docentes_superior", ano), ano, municipios_validos)
