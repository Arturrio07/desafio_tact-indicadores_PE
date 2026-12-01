"""Snapshot (plano B): a ida e volta preserva os dados, e a restauração só completa o que falta."""

import pandas as pd
import pytest

from core.models import UF, Mesorregiao, Microrregiao, Municipio, Regiao
from indicadores.models import FatoIndicador
from ingestao import load, snapshot
from ingestao.models import ExecucaoETL
from ingestao.transform.comum import Resultado

pytestmark = pytest.mark.django_db

RECIFE, OLINDA = 2611606, 2609600


def _localidades():
    Regiao.objects.create(codigo_ibge=2, sigla="NE", nome="Nordeste")
    UF.objects.create(codigo_ibge=26, sigla="PE", nome="Pernambuco", regiao_id=2)
    Mesorregiao.objects.create(codigo_ibge=2605, nome="Metropolitana de Recife", uf_id=26)
    Microrregiao.objects.create(codigo_ibge=26017, nome="Recife", mesorregiao_id=2605)
    Municipio.objects.create(codigo_ibge=RECIFE, nome="Recife", microrregiao_id=26017, area_km2=218.843)
    Municipio.objects.create(codigo_ibge=OLINDA, nome="Olinda", microrregiao_id=26017)


def _carregar(fonte, linhas):
    fatos = pd.DataFrame([{"etapa": "GERAL", "rede": "TOTAL", "estimado": False, **linha} for linha in linhas])
    with load.execucao_registrada(fonte, f"teste_{fonte}", "h") as execucao:
        load.carregar_fatos(execucao, Resultado(fatos=fatos, linhas_lidas=len(fatos)))


@pytest.fixture
def banco_completo():
    _localidades()
    _carregar(
        "INEP",
        [{"municipio_id": RECIFE, "indicador": "ideb", "ano": 2023, "valor": 5.2, "etapa": "AI", "rede": "PUBLICA"}],
    )
    _carregar(
        "IBGE",
        [
            {"municipio_id": RECIFE, "indicador": "populacao", "ano": 2023, "valor": 1_587_707, "estimado": True},
            {"municipio_id": OLINDA, "indicador": "pib_per_capita", "ano": 2021, "valor": 18250.4012},
        ],
    )


def _fatos():
    return set(
        FatoIndicador.objects.values_list(
            "municipio_id", "indicador__codigo", "ano", "etapa", "rede", "valor", "estimado"
        )
    )


def test_banco_vazio_volta_igual_ao_que_foi_gravado(banco_completo, tmp_path):
    antes = _fatos()
    snapshot.gerar(tmp_path)
    FatoIndicador.objects.all().delete()
    Municipio.objects.all().delete()

    enviados = snapshot.restaurar(tmp_path)

    assert enviados == {"INEP": 1, "IBGE": 2}
    assert _fatos() == antes
    assert float(Municipio.objects.get(codigo_ibge=RECIFE).area_km2) == pytest.approx(218.843)
    assert ExecucaoETL.objects.filter(arquivo__startswith="snapshot_", status="SUCESSO").count() == 3


def test_so_completa_os_indicadores_que_estao_sem_dados(banco_completo, tmp_path):
    snapshot.gerar(tmp_path)
    FatoIndicador.objects.filter(indicador__codigo="ideb").delete()  # como se o download do INEP tivesse falhado
    FatoIndicador.objects.filter(indicador__codigo="populacao").update(valor=1)  # valor que o ETL acabou de gravar

    enviados = snapshot.restaurar(tmp_path)

    assert enviados == {"INEP": 1}
    assert FatoIndicador.objects.filter(indicador__codigo="ideb").exists()
    assert FatoIndicador.objects.get(indicador__codigo="populacao").valor == 1  # o dado do ETL não é sobrescrito


def test_banco_completo_nao_restaura_nada(banco_completo, tmp_path):
    snapshot.gerar(tmp_path)
    assert snapshot.restaurar(tmp_path) == {}


def test_sem_snapshot_avisa(tmp_path):
    with pytest.raises(FileNotFoundError):
        snapshot.restaurar(tmp_path)
