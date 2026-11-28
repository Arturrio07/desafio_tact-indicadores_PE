"""Regras de limpeza compartilhadas e interpolação da população. Sem banco."""

import math

import pandas as pd
import pytest

from ingestao.transform.comum import finalizar, normalizar_codigo_municipio, normalizar_rede, para_numero
from ingestao.transform.ibge import interpolar_anos_faltantes


@pytest.mark.parametrize(
    ("bruto", "esperado"),
    [
        ("5.2", (5.2, False)),
        ("5,2", (5.2, False)),  # vírgula decimal
        ("1.234,5", (1234.5, False)),  # milhar com ponto + vírgula decimal
        (" 7 ", (7.0, False)),
        (3, (3.0, False)),
        ("-", (None, True)),  # marcadores de ausência do INEP e do SIDRA
        ("--", (None, True)),
        ("ND", (None, True)),
        ("...", (None, True)),
        ("X", (None, True)),
        ("", (None, True)),
        (None, (None, True)),
        (math.nan, (None, True)),
        ("abc", (None, False)),  # lixo: não é ausência, vira rejeição
        ("inf", (None, False)),
    ],
)
def test_para_numero(bruto, esperado):
    assert para_numero(bruto) == esperado


@pytest.mark.parametrize(
    ("bruto", "esperado"),
    [
        (2611606, 2611606),
        ("2611606", 2611606),
        (" 2611606 ", 2611606),
        ("2611606.0", 2611606),
        ("261160", None),
        ("26116060", None),
        ("26A1606", None),
        (None, None),
        (math.nan, None),
    ],
)
def test_normalizar_codigo_municipio(bruto, esperado):
    assert normalizar_codigo_municipio(bruto) == esperado


@pytest.mark.parametrize(
    ("bruto", "esperado"),
    [
        ("Pública", "PUBLICA"),
        (" pública ", "PUBLICA"),
        ("PUBLICA", "PUBLICA"),
        ("Municipal", "MUNICIPAL"),
        ("Total", "TOTAL"),
        ("Comunitária", None),
        (None, None),
    ],
)
def test_normalizar_rede(bruto, esperado):
    assert normalizar_rede(bruto) == esperado


def _registro(municipio=2611606, indicador="ideb", ano=2023, etapa="AI", rede="PUBLICA", valor=5.0, linha=1):
    return {
        "municipio_id": municipio,
        "indicador": indicador,
        "ano": ano,
        "etapa": etapa,
        "rede": rede,
        "valor": valor,
        "estimado": False,
        "_linha": linha,
        "_dados": {"linha": linha},
    }


def test_finalizar_rejeita_com_motivo_e_remove_duplicatas():
    registros = [
        _registro(linha=1),
        _registro(linha=2, valor=6.0),  # mesma chave natural: duplicata, fica a 1ª
        _registro(linha=3, municipio=3550308),  # município fora de PE
        _registro(linha=4, valor=11.0, etapa="AF"),  # IDEB acima de 10
        _registro(linha=5, etapa="EM", valor=4.1),  # válido
    ]
    r = finalizar(registros, [], linhas_lidas=5, ausentes=0, municipios_validos={2611606})

    assert len(r.fatos) == 2
    assert r.fatos.loc[r.fatos["etapa"] == "AI", "valor"].item() == 5.0  # a primeira ocorrência
    assert r.duplicatas_removidas == 1
    motivos = {rej["linha_origem"]: rej["motivo"] for rej in r.rejeitados}
    assert motivos == {
        2: "duplicata da chave natural",
        3: "município fora da tabela de municípios",
        4: "ideb fora da faixa [0, 10]",
    }
    # toda linha de entrada está em exatamente um lugar: fato ou rejeição
    assert len(r.fatos) + len(r.rejeitados) == len(registros)


def test_finalizar_sem_registros_devolve_tabela_vazia_com_colunas():
    r = finalizar([], [], linhas_lidas=0, ausentes=0, municipios_validos=None)
    assert r.fatos.empty
    assert list(r.fatos.columns) == ["municipio_id", "indicador", "ano", "etapa", "rede", "valor", "estimado"]


def test_interpolacao_preenche_so_entre_anos_conhecidos():
    serie = pd.DataFrame(
        [
            {"municipio_id": 1, "ano": 2022, "valor": 1000.0},
            {"municipio_id": 1, "ano": 2024, "valor": 1100.0},
            {"municipio_id": 2, "ano": 2021, "valor": 500.0},
            {"municipio_id": 2, "ano": 2024, "valor": 800.0},
        ]
    )
    novos = interpolar_anos_faltantes(serie, range(2019, 2026))
    valores = {(r.municipio_id, r.ano): r.valor for r in novos.itertuples()}

    assert valores == {(1, 2023): 1050.0, (2, 2022): 600.0, (2, 2023): 700.0}  # nada antes/depois: sem extrapolar
    assert novos["estimado"].all()
