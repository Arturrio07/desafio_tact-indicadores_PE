"""Comando `ingest`: o que ele faz em volta do extract/transform/load (catálogo e falhas de download).

O download é substituído por uma função que falha, como quando o site do INEP ou do IBGE está fora do ar.
"""

import logging

import pytest
from django.core.management import CommandError, call_command

from core.models import UF, Mesorregiao, Microrregiao, Municipio, Regiao
from indicadores.models import Indicador
from ingestao.extract import ErroDownload
from ingestao.models import ExecucaoETL

pytestmark = pytest.mark.django_db


@pytest.fixture
def recife():
    """Um município basta: os fatos só são processados com a tabela de municípios preenchida."""
    Regiao.objects.create(codigo_ibge=2, sigla="NE", nome="Nordeste")
    UF.objects.create(codigo_ibge=26, sigla="PE", nome="Pernambuco", regiao_id=2)
    Mesorregiao.objects.create(codigo_ibge=2605, nome="Metropolitana de Recife", uf_id=26)
    Microrregiao.objects.create(codigo_ibge=26017, nome="Recife", mesorregiao_id=2605)
    Municipio.objects.create(codigo_ibge=2611606, nome="Recife", microrregiao_id=26017)


@pytest.fixture
def download_fora_do_ar(monkeypatch):
    def falhar(entrada, raw_dir, atualizar=False):
        raise ErroDownload(f"falha ao baixar {entrada.nome}: 503 Service Unavailable")

    monkeypatch.setattr("ingestao.management.commands.ingest.extrair", falhar)


@pytest.fixture
def log_ingestao(caplog):
    """O logger `ingestao` não propaga para a raiz (vai para o console e o arquivo): o caplog escuta direto nele."""
    logger = logging.getLogger("ingestao")
    logger.addHandler(caplog.handler)
    yield caplog
    logger.removeHandler(caplog.handler)


def test_falha_de_download_fica_registrada_na_tabela_e_no_log(recife, download_fora_do_ar, log_ingestao):
    with pytest.raises(CommandError, match="1 entrada"):
        call_command("ingest", fonte=["pib"])

    execucao = ExecucaoETL.objects.get(arquivo="pib_pe")
    assert execucao.status == ExecucaoETL.Status.FALHA
    assert "503" in execucao.mensagem_erro
    assert execucao.finalizado_em is not None
    assert any(r.levelname == "ERROR" and "pib_pe" in r.getMessage() for r in log_ingestao.records)


def test_dry_run_nao_grava_a_falha(recife, download_fora_do_ar):
    with pytest.raises(CommandError):
        call_command("ingest", fonte=["pib"], dry_run=True)
    assert not ExecucaoETL.objects.exists()


def test_ingest_reaplica_o_catalogo_ao_comecar(recife, download_fora_do_ar):
    """Indicador novo ou alterado em catalogo.py chega ao banco sem migration de dados."""
    Indicador.objects.filter(codigo="taxa_abandono").delete()
    Indicador.objects.filter(codigo="ideb").update(nome="nome antigo")

    with pytest.raises(CommandError):
        call_command("ingest", fonte=["pib"])

    assert Indicador.objects.filter(codigo="taxa_abandono").exists()
    assert Indicador.objects.get(codigo="ideb").nome == "IDEB observado"
