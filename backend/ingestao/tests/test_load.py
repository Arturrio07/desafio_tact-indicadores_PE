"""Carga no PostgreSQL: idempotência, atualização, remoção do que sumiu da fonte e registro das execuções.

Roda no banco de teste criado pelo pytest-django; o catálogo de indicadores vem da migration 0003.
"""

from decimal import Decimal

import pandas as pd
import pytest

from core.models import Municipio
from indicadores.models import FatoIndicador
from ingestao import load
from ingestao.models import ExecucaoETL, RegistroRejeitado
from ingestao.sql import Contagem
from ingestao.transform.comum import Resultado
from ingestao.transform.ibge import Localidades

pytestmark = pytest.mark.django_db

RECIFE, OLINDA = 2611606, 2609600


def _localidades(nome_recife="Recife"):
    return Localidades(
        regioes=pd.DataFrame([{"codigo_ibge": 2, "sigla": "NE", "nome": "Nordeste"}]),
        ufs=pd.DataFrame([{"codigo_ibge": 26, "sigla": "PE", "nome": "Pernambuco", "regiao_id": 2}]),
        mesorregioes=pd.DataFrame([{"codigo_ibge": 2605, "nome": "Metropolitana de Recife", "uf_id": 26}]),
        microrregioes=pd.DataFrame([{"codigo_ibge": 26017, "nome": "Recife", "mesorregiao_id": 2605}]),
        municipios=pd.DataFrame(
            [
                {"codigo_ibge": RECIFE, "nome": nome_recife, "microrregiao_id": 26017, "area_km2": 218.843},
                {"codigo_ibge": OLINDA, "nome": "Olinda", "microrregiao_id": 26017, "area_km2": float("nan")},
            ]
        ),
        rejeitados=[],
    )


def _carregar_localidades(localidades, hash_="h0"):
    with load.execucao_registrada("IBGE", "localidades_teste", hash_) as execucao:
        load.carregar_localidades(execucao, localidades)
    return execucao


@pytest.fixture
def municipios():
    _carregar_localidades(_localidades())


def _resultado(linhas, rejeitados=None):
    fatos = pd.DataFrame(
        [{"etapa": "AI", "rede": "PUBLICA", "estimado": False, **linha} for linha in linhas],
        columns=["municipio_id", "indicador", "ano", "etapa", "rede", "valor", "estimado"],
    )
    return Resultado(fatos=fatos, rejeitados=rejeitados or [], linhas_lidas=len(linhas) + len(rejeitados or []))


IDEB = [
    {"municipio_id": RECIFE, "indicador": "ideb", "ano": 2021, "valor": 4.9},
    {"municipio_id": RECIFE, "indicador": "ideb", "ano": 2023, "valor": 5.2},
    {"municipio_id": OLINDA, "indicador": "ideb", "ano": 2023, "valor": 4.7},
]


def _carregar(resultado, hash_="h1", arquivo="ideb_teste", fonte="INEP", anos_escopo=None):
    """Mesmo fluxo do comando `ingest`: abre a execução, carrega os fatos, fecha a execução."""
    with load.execucao_registrada(fonte, arquivo, hash_) as execucao:
        load.carregar_fatos(execucao, resultado, anos_escopo)
    return execucao


def _contagens(ex):
    return (ex.linhas_inseridas, ex.linhas_atualizadas, ex.linhas_inalteradas, ex.linhas_removidas)


def test_localidades_idempotente_e_atualiza_so_o_que_mudou(municipios):
    assert Municipio.objects.get(pk=RECIFE).area_km2 == Decimal("218.843")
    assert Municipio.objects.get(pk=OLINDA).area_km2 is None  # NaN do pandas vira NULL

    igual = _carregar_localidades(_localidades())
    assert (igual.linhas_inseridas, igual.linhas_atualizadas, igual.linhas_inalteradas) == (0, 0, 6)

    renomeado = _carregar_localidades(_localidades("Recife (PE)"), hash_="h0b")
    assert (renomeado.linhas_inseridas, renomeado.linhas_atualizadas) == (0, 1)
    assert Municipio.objects.get(pk=RECIFE).nome == "Recife (PE)"


def test_localidades_informa_a_contagem_de_cada_tabela(municipios):
    with load.execucao_registrada("IBGE", "localidades_teste", "h0c") as execucao:
        contagens = load.carregar_localidades(execucao, _localidades("Recife (PE)"))

    assert list(contagens) == ["regiao", "uf", "mesorregiao", "microrregiao", "municipio"]
    assert contagens["municipio"] == Contagem(inseridas=0, atualizadas=1, inalteradas=1)
    assert contagens["regiao"] == Contagem(inalteradas=1)


def test_contagem_soma_campo_a_campo():
    total = Contagem(1, 2, 3, 4) + Contagem(10, 20, 30, 40)
    assert total == Contagem(11, 22, 33, 44)
    assert str(total) == "11 inseridas, 22 atualizadas, 33 inalteradas, 44 removidas"


def test_mesma_carga_duas_vezes_nao_altera_nada(municipios):
    primeira = _carregar(_resultado(IDEB))
    segunda = _carregar(_resultado(IDEB))

    assert _contagens(primeira) == (3, 0, 0, 0)
    assert _contagens(segunda) == (0, 0, 3, 0)
    assert FatoIndicador.objects.count() == 3
    # reprocessar sem mudança não reescreve a linha: o fato continua apontando para a 1ª execução
    assert set(FatoIndicador.objects.values_list("execucao_id", flat=True)) == {primeira.pk}


def test_valor_alterado_na_fonte_atualiza_so_a_linha(municipios):
    _carregar(_resultado(IDEB))
    corrigido = [dict(IDEB[0]), dict(IDEB[1], valor=5.3), dict(IDEB[2])]
    ex = _carregar(_resultado(corrigido), hash_="h2")

    assert _contagens(ex) == (0, 1, 2, 0)
    fato = FatoIndicador.objects.get(municipio_id=RECIFE, ano=2023)
    assert fato.valor == Decimal("5.3000")
    assert fato.execucao_id == ex.pk


def test_diferenca_abaixo_da_precisao_da_coluna_nao_conta_como_mudanca(municipios):
    _carregar(_resultado(IDEB))
    quase_igual = [dict(IDEB[0], valor=4.90000001), *IDEB[1:]]  # numeric(16,4) arredonda para 4,9000
    assert _contagens(_carregar(_resultado(quase_igual), hash_="h2")) == (0, 0, 3, 0)


def test_valor_que_sumiu_da_fonte_e_removido_no_escopo_da_entrada(municipios):
    _carregar(_resultado(IDEB))
    populacao = {
        "municipio_id": RECIFE,
        "indicador": "populacao",
        "ano": 2023,
        "valor": 1_500_000,
        "etapa": "GERAL",
        "rede": "TOTAL",
    }
    assert _carregar(_resultado([populacao]), arquivo="pop_teste", fonte="IBGE").linhas_inseridas == 1

    ex = _carregar(_resultado(IDEB[1:]), hash_="h2")  # Recife 2021 não veio mais

    assert _contagens(ex) == (0, 0, 2, 1)
    assert not FatoIndicador.objects.filter(municipio_id=RECIFE, ano=2021).exists()
    # outro indicador, fora do escopo da entrada do IDEB, não é tocado
    assert FatoIndicador.objects.filter(indicador__codigo="populacao").count() == 1


def _taxa(municipio, ano, valor):
    return {"municipio_id": municipio, "indicador": "taxa_abandono", "ano": ano, "valor": valor}


def _carregar_anual(linhas, ano, hash_):
    return _carregar(_resultado(linhas), hash_, arquivo=f"rend_{ano}", anos_escopo=[ano])


def test_arquivo_anual_so_remove_dentro_do_proprio_ano(municipios):
    _carregar_anual([_taxa(RECIFE, 2022, 2.0), _taxa(OLINDA, 2022, 3.0)], 2022, "a22")
    _carregar_anual([_taxa(RECIFE, 2023, 1.5), _taxa(OLINDA, 2023, 2.5)], 2023, "a23")

    ex = _carregar_anual([_taxa(RECIFE, 2023, 1.5)], 2023, "a23b")  # Olinda 2023 sumiu do arquivo de 2023

    assert _contagens(ex) == (0, 0, 1, 1)
    assert set(FatoIndicador.objects.values_list("municipio_id", "ano")) == {
        (RECIFE, 2022),
        (OLINDA, 2022),
        (RECIFE, 2023),  # o arquivo de 2023 não apaga 2022
    }


def test_arquivo_anual_com_ano_de_fora_e_recusado(municipios):
    with pytest.raises(load.ErroCarga, match="fora do escopo"):
        _carregar_anual([_taxa(RECIFE, 2022, 2.0)], 2023, "errado")
    assert FatoIndicador.objects.count() == 0


def test_entrada_sem_fatos_e_recusada_para_nao_apagar_dados(municipios):
    _carregar(_resultado(IDEB))
    with pytest.raises(load.ErroCarga, match="nenhum fato válido"):
        _carregar(_resultado([]), hash_="vazio")
    assert FatoIndicador.objects.count() == 3
    assert ExecucaoETL.objects.get(hash_sha256="vazio").status == ExecucaoETL.Status.FALHA


def test_falha_desfaz_tudo_e_fica_registrada(municipios):
    rejeitado = {"linha_origem": 7, "motivo": "valor não numérico", "dados": {"VL": "abc"}}
    ruim = _resultado(
        [*IDEB, {"municipio_id": RECIFE, "indicador": "nao_existe", "ano": 2023, "valor": 1}], rejeitados=[rejeitado]
    )

    with pytest.raises(load.ErroCarga, match="fora do catálogo: nao_existe"):
        _carregar(ruim)

    assert FatoIndicador.objects.count() == 0
    assert RegistroRejeitado.objects.count() == 0
    ex = ExecucaoETL.objects.get(arquivo="ideb_teste")
    assert ex.status == ExecucaoETL.Status.FALHA
    assert "nao_existe" in ex.mensagem_erro
    assert ex.finalizado_em is not None


def test_rejeitados_sao_gravados_com_motivo_e_linha_original(municipios):
    rejeitados = [{"linha_origem": 12, "motivo": "valor não numérico", "dados": {"VL": "abc", "x": float("nan")}}]
    ex = _carregar(_resultado(IDEB, rejeitados=rejeitados))

    assert ex.linhas_rejeitadas == 1 and ex.linhas_lidas == 4
    registro = RegistroRejeitado.objects.get()
    assert (registro.linha_origem, registro.motivo) == (12, "valor não numérico")
    assert registro.dados == {"VL": "abc", "x": None}  # NaN não é JSON válido


def test_hash_ja_carregado(municipios):
    assert not load.ja_carregado("ideb_teste", "h1")
    _carregar(_resultado(IDEB))
    assert load.ja_carregado("ideb_teste", "h1")
    assert not load.ja_carregado("ideb_teste", "outro_hash")  # arquivo mudou: carrega de novo
