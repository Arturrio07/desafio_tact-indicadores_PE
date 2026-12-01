"""Snapshot: os dados já processados, guardados no repositório como plano B para quando as fontes estão fora do ar.

A primeira carga baixa ~450 MB do INEP e do IBGE. Se o site estiver fora do ar, o dashboard ficaria vazio. O
snapshot guarda o resultado de uma carga completa (tabelas geográficas e fatos) em CSV comprimido, em
`data/snapshot/`, e a restauração passa pela mesma carga idempotente do ETL (`load.py`):

- só completa o que falta: as localidades, se a tabela de municípios estiver vazia, e os indicadores sem
  nenhum valor no banco. O que o ETL já carregou das fontes oficiais não é sobrescrito;
- cada restauração vira uma execução em `execucao_etl` (arquivo `snapshot_INEP`, `snapshot_IBGE`...), então dá
  para saber de onde veio cada valor;
- a próxima carga das fontes oficiais atualiza esses valores normalmente.

Gerar de novo (depois de uma carga completa): `python manage.py snapshot --gerar`.
"""

import hashlib
import logging
from pathlib import Path

import pandas as pd
from django.db import connection

from core.models import Municipio
from indicadores.models import FatoIndicador
from ingestao import load
from ingestao.transform.comum import COLUNAS_FATO, Resultado
from ingestao.transform.ibge import Localidades

from .extract import sha256_arquivo

logger = logging.getLogger(__name__)

ARQUIVO_FATOS = "fatos.csv.gz"
SQL_FATOS = """
    SELECT f.municipio_id, i.codigo AS indicador, f.ano, f.etapa, f.rede, f.valor, f.estimado, fo.sigla AS fonte
      FROM fato_indicador f
      JOIN indicador i ON i.id = f.indicador_id
      JOIN fonte fo ON fo.id = i.fonte_id
     ORDER BY 1, 2, 3, 4, 5
"""


def _arquivo_geografico(tabela: str) -> str:
    return f"{tabela}.csv.gz"


def _ler_sql(sql: str) -> pd.DataFrame:
    with connection.cursor() as cursor:
        cursor.execute(sql)
        colunas = [c.name for c in cursor.description]
        return pd.DataFrame(cursor.fetchall(), columns=colunas)


# ---------------------------------------------------------------- gerar


def gerar(pasta: Path) -> dict[str, int]:
    """Grava as tabelas geográficas e os fatos do banco em `pasta`. Devolve o número de linhas de cada arquivo."""
    pasta.mkdir(parents=True, exist_ok=True)
    linhas = {}
    for tabela, _ in load.TABELAS_GEOGRAFICAS:
        df = _ler_sql(f"SELECT * FROM {tabela} ORDER BY codigo_ibge")
        linhas[tabela] = _gravar(df, pasta / _arquivo_geografico(tabela))
    linhas["fatos"] = _gravar(_ler_sql(SQL_FATOS), pasta / ARQUIVO_FATOS)
    return linhas


def _gravar(df: pd.DataFrame, caminho: Path) -> int:
    # mtime=0 no gzip: o mesmo conteúdo gera o mesmo arquivo, e o git não vê mudança onde não há
    df.to_csv(caminho, index=False, compression={"method": "gzip", "mtime": 0})
    return len(df)


# ---------------------------------------------------------------- restaurar


def restaurar(pasta: Path, forcar: bool = False) -> dict[str, int]:
    """Carrega do snapshot o que falta no banco (ou tudo, com `forcar`). Devolve os fatos enviados por fonte."""
    if not (pasta / ARQUIVO_FATOS).exists():
        raise FileNotFoundError(f"snapshot não encontrado em {pasta}")

    if forcar or not Municipio.objects.exists():
        _restaurar_localidades(pasta)

    fatos = pd.read_csv(pasta / ARQUIVO_FATOS)
    if not forcar:
        com_dados = set(FatoIndicador.objects.values_list("indicador__codigo", flat=True).distinct())
        fatos = fatos[~fatos["indicador"].isin(com_dados)]

    enviados = {}
    for fonte, do_grupo in fatos.groupby("fonte"):
        resultado = Resultado(fatos=do_grupo[COLUNAS_FATO].reset_index(drop=True), linhas_lidas=len(do_grupo))
        with load.execucao_registrada(fonte, f"snapshot_{fonte}", _hash(pasta)) as execucao:
            load.carregar_fatos(execucao, resultado)
        enviados[fonte] = len(do_grupo)
    return enviados


def _restaurar_localidades(pasta: Path) -> None:
    tabelas = {
        atributo: pd.read_csv(pasta / _arquivo_geografico(tabela)) for tabela, atributo in load.TABELAS_GEOGRAFICAS
    }
    with load.execucao_registrada("IBGE", "snapshot_localidades", _hash(pasta)) as execucao:
        load.carregar_localidades(execucao, Localidades(**tabelas, rejeitados=[]))


def _hash(pasta: Path) -> str:
    """Hash do snapshot inteiro, no mesmo formato das entradas do ETL."""
    combinado = hashlib.sha256()
    for arquivo in sorted(pasta.glob("*.csv.gz")):
        combinado.update(f"{arquivo.name}:{sha256_arquivo(arquivo)}\n".encode())
    return combinado.hexdigest()
