"""Transform dos dados do IBGE: hierarquia de localidades, área, população e PIB per capita."""

import json
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from .comum import Resultado, finalizar, normalizar_codigo_municipio, para_numero, rejeicao

VAR_POP_ESTIMADA = "9324"
VAR_POP_CENSO = "93"
VAR_AREA = "6318"
VAR_PIB = "37"  # PIB a preços correntes, em mil reais


def _ler_json(caminho: Path):
    return json.loads(Path(caminho).read_text(encoding="utf-8"))


def ler_sidra(caminho: Path) -> pd.DataFrame:
    """A 1ª linha da resposta do SIDRA é o dicionário de colunas; os dados vêm depois."""
    dados = _ler_json(caminho)
    if not isinstance(dados, list) or len(dados) < 2:
        raise ValueError(f"{Path(caminho).name}: resposta do SIDRA vazia ou inesperada")
    df = pd.DataFrame(dados[1:])
    df = df.rename(columns={"D1C": "codigo", "D1N": "nome", "D2C": "variavel", "D3C": "ano", "V": "valor"})
    df["_linha"] = df.index + 2  # posição no JSON (o dicionário é a 1ª)
    return df


# ---------------------------------------------------------------- localidades


@dataclass
class Localidades:
    regioes: pd.DataFrame
    ufs: pd.DataFrame
    mesorregioes: pd.DataFrame
    microrregioes: pd.DataFrame
    municipios: pd.DataFrame
    rejeitados: list[dict]

    @property
    def codigos(self) -> set[int]:
        return set(self.municipios["codigo_ibge"])


def transformar_localidades(caminho_municipios: Path, caminho_censo: Path) -> Localidades:
    """API de localidades → as cinco tabelas geográficas, com a área do Censo 2022 no município."""
    brutos = _ler_json(caminho_municipios)
    regioes, ufs, mesos, micros, municipios, rejeitados = {}, {}, {}, {}, [], []
    for i, m in enumerate(brutos, start=1):
        codigo = normalizar_codigo_municipio(m.get("id"))
        micro = m.get("microrregiao") or {}
        meso = micro.get("mesorregiao") or {}
        uf = meso.get("UF") or {}
        regiao = uf.get("regiao") or {}
        if codigo is None or not all(x.get("id") for x in (micro, meso, uf, regiao)):
            rejeitados.append(rejeicao(i, "município sem código válido ou sem hierarquia completa", m))
            continue
        regioes[regiao["id"]] = {"codigo_ibge": regiao["id"], "sigla": regiao["sigla"], "nome": regiao["nome"]}
        ufs[uf["id"]] = {"codigo_ibge": uf["id"], "sigla": uf["sigla"], "nome": uf["nome"], "regiao_id": regiao["id"]}
        mesos[meso["id"]] = {"codigo_ibge": meso["id"], "nome": meso["nome"], "uf_id": uf["id"]}
        micros[micro["id"]] = {"codigo_ibge": micro["id"], "nome": micro["nome"], "mesorregiao_id": meso["id"]}
        municipios.append({"codigo_ibge": codigo, "nome": m["nome"].strip(), "microrregiao_id": micro["id"]})

    mun = pd.DataFrame(municipios).drop_duplicates("codigo_ibge")
    area = _area_censo(caminho_censo)
    mun = mun.merge(area, on="codigo_ibge", how="left")
    return Localidades(
        regioes=pd.DataFrame(regioes.values()),
        ufs=pd.DataFrame(ufs.values()),
        mesorregioes=pd.DataFrame(mesos.values()),
        microrregioes=pd.DataFrame(micros.values()),
        municipios=mun,
        rejeitados=rejeitados,
    )


def _area_censo(caminho_censo: Path) -> pd.DataFrame:
    censo = ler_sidra(caminho_censo)
    area = censo[censo["variavel"] == VAR_AREA].copy()
    area["codigo_ibge"] = area["codigo"].map(normalizar_codigo_municipio)
    area["area_km2"] = area["valor"].map(lambda v: para_numero(v)[0])
    return area.dropna(subset=["codigo_ibge"]).astype({"codigo_ibge": "int64"})[["codigo_ibge", "area_km2"]]


# ---------------------------------------------------------------- população


def _registros_sidra(df: pd.DataFrame, variavel: str, indicador: str, anos: range | None):
    """Linhas de uma variável do SIDRA → registros de fato (sem validação de faixa, feita em `finalizar`)."""
    registros, rejeitados, ausentes = [], [], 0
    sel = df[df["variavel"] == variavel]
    for _, linha in sel.iterrows():
        ano = int(linha["ano"])
        if anos is not None and ano not in anos:
            continue
        dados = {
            "codigo": linha["codigo"],
            "nome": linha.get("nome"),
            "variavel": variavel,
            "ano": linha["ano"],
            "valor": linha["valor"],
        }
        codigo = normalizar_codigo_municipio(linha["codigo"])
        if codigo is None:
            rejeitados.append(rejeicao(int(linha["_linha"]), "código de município inválido", dados))
            continue
        valor, ausente = para_numero(linha["valor"])
        if valor is None:
            if ausente:
                ausentes += 1
            else:
                rejeitados.append(rejeicao(int(linha["_linha"]), "valor não numérico", dados))
            continue
        registros.append(
            {
                "municipio_id": codigo,
                "indicador": indicador,
                "ano": ano,
                "etapa": "GERAL",
                "rede": "TOTAL",
                "valor": valor,
                "estimado": False,
                "_linha": int(linha["_linha"]),
                "_dados": dados,
            }
        )
    return registros, rejeitados, ausentes


def interpolar_anos_faltantes(serie: pd.DataFrame, anos: range) -> pd.DataFrame:
    """Para cada município, preenche anos sem valor *entre* dois anos conhecidos por interpolação linear.

    Não extrapola: um ano antes do primeiro ou depois do último valor conhecido continua sem valor.
    Os valores criados vêm com `estimado=True` e arredondados para pessoas inteiras.
    """
    novos = []
    for municipio, grupo in serie.groupby("municipio_id"):
        conhecidos = grupo.set_index("ano")["valor"].sort_index()
        for ano in anos:
            if ano in conhecidos.index:
                continue
            antes = conhecidos[conhecidos.index < ano]
            depois = conhecidos[conhecidos.index > ano]
            if antes.empty or depois.empty:
                continue
            a0, v0 = antes.index[-1], antes.iloc[-1]
            a1, v1 = depois.index[0], depois.iloc[0]
            valor = round(v0 + (v1 - v0) * (ano - a0) / (a1 - a0))
            novos.append(
                {
                    "municipio_id": municipio,
                    "indicador": "populacao",
                    "ano": ano,
                    "etapa": "GERAL",
                    "rede": "TOTAL",
                    "valor": float(valor),
                    "estimado": True,
                    "_linha": None,
                    "_dados": {"interpolado_entre": [int(a0), int(a1)]},
                }
            )
    return pd.DataFrame(novos)


def transformar_populacao(
    caminho_estimada: Path,
    caminho_censo: Path,
    anos: range,
    municipios_validos: set[int] | None = None,
) -> Resultado:
    """População residente: estimativas anuais + contagem do Censo 2022 + interpolação dos anos sem dado.

    O Censo tem prioridade sobre a estimativa no mesmo ano (é contagem, não projeção).
    """
    reg_est, rej_est, aus_est = _registros_sidra(ler_sidra(caminho_estimada), VAR_POP_ESTIMADA, "populacao", anos)
    reg_cen, rej_cen, aus_cen = _registros_sidra(ler_sidra(caminho_censo), VAR_POP_CENSO, "populacao", anos)

    chaves_censo = {(r["municipio_id"], r["ano"]) for r in reg_cen}
    reg_est = [r for r in reg_est if (r["municipio_id"], r["ano"]) not in chaves_censo]
    registros = reg_cen + reg_est

    interpolados = interpolar_anos_faltantes(pd.DataFrame(registros), anos)
    registros += interpolados.to_dict("records")
    linhas_lidas = len(reg_est) + len(reg_cen) + len(rej_est) + len(rej_cen) + aus_est + aus_cen
    return finalizar(registros, rej_est + rej_cen, linhas_lidas, aus_est + aus_cen, municipios_validos)


# ---------------------------------------------------------------- PIB per capita


def transformar_pib_per_capita(
    caminho_pib: Path,
    populacao: pd.DataFrame,
    anos: range,
    municipios_validos: set[int] | None = None,
) -> Resultado:
    """PIB per capita = PIB (mil R$) × 1000 ÷ população do mesmo ano.

    `populacao` são os fatos de `transformar_populacao`. Se a população do ano foi estimada (interpolada),
    o per capita também é marcado como estimado. Ano de PIB sem população correspondente é rejeitado.
    """
    registros, rejeitados, ausentes = _registros_sidra(ler_sidra(caminho_pib), VAR_PIB, "pib_per_capita", anos)
    linhas_lidas = len(registros) + len(rejeitados) + ausentes
    pop = populacao.set_index(["municipio_id", "ano"])[["valor", "estimado"]]
    saida = []
    for r in registros:
        chave = (r["municipio_id"], r["ano"])
        if chave not in pop.index:
            rejeitados.append(rejeicao(r["_linha"], "sem população no mesmo ano para o per capita", r["_dados"]))
            continue
        habitantes, estimado = pop.loc[chave]
        saida.append({**r, "valor": round(r["valor"] * 1000 / habitantes, 2), "estimado": bool(estimado)})
    return finalizar(saida, rejeitados, linhas_lidas, ausentes, municipios_validos)
