"""Load: grava no PostgreSQL o que o transform produziu, de forma idempotente.

Uso típico (é o que o comando `ingest` faz para cada entrada):

    with execucao_registrada("INEP", "TDI_2024_MUNICIPIOS", hash_sha256) as execucao:
        resultado = transformar(...)
        contagem = carregar_fatos(execucao, resultado, anos_escopo=[2024])

Tudo dentro do `with` roda numa transação. Se algo falhar, nada é gravado e a execução fica como FALHA.

A carga dos fatos tem dois passos, ambos em SQL puro (ver "Carga em SQL puro" em docs/modelagem.md):
1. upsert: insere o que é novo e só reescreve o que mudou;
2. remoção: no escopo da entrada, apaga o que não veio mais na fonte.
"""

import json
import logging
import math
from contextlib import contextmanager

import pandas as pd
from django.db import connection, transaction
from django.utils import timezone

from indicadores.models import Fonte, Indicador

from . import sql
from .models import ExecucaoETL, RegistroRejeitado
from .sql import Contagem
from .transform.comum import COLUNAS_FATO, Resultado
from .transform.ibge import Localidades

logger = logging.getLogger(__name__)


class ErroCarga(Exception):
    """Os dados não podem ser carregados como estão. A transação é desfeita."""


# ---------------------------------------------------------------- execuções


def ja_carregado(arquivo: str, hash_sha256: str) -> bool:
    """O mesmo arquivo, com o mesmo conteúdo, já foi carregado com sucesso?"""
    return ExecucaoETL.objects.filter(
        arquivo=arquivo, hash_sha256=hash_sha256, status=ExecucaoETL.Status.SUCESSO
    ).exists()


def registrar_ignorado(fonte: str, arquivo: str, hash_sha256: str) -> ExecucaoETL:
    """Registra que a entrada foi pulada porque o arquivo não mudou desde a última carga."""
    return ExecucaoETL.objects.create(
        fonte=Fonte.objects.get(sigla=fonte),
        arquivo=arquivo,
        hash_sha256=hash_sha256,
        status=ExecucaoETL.Status.IGNORADO,
        finalizado_em=timezone.now(),
    )


def registrar_falha_download(fonte: str, arquivo: str, erro: Exception) -> ExecucaoETL:
    """Registra uma entrada que não chegou a ser processada porque o download falhou.

    Sem o arquivo não há hash: o campo fica vazio. A falha vai para `execucao_etl` e para o log, como as demais.
    """
    logger.error("[%s] falha no download, nada foi gravado: %s", arquivo, erro)
    return ExecucaoETL.objects.create(
        fonte=Fonte.objects.get(sigla=fonte),
        arquivo=arquivo,
        hash_sha256="",
        status=ExecucaoETL.Status.FALHA,
        finalizado_em=timezone.now(),
        mensagem_erro=f"{type(erro).__name__}: {erro}"[:5000],
    )


@contextmanager
def execucao_registrada(fonte: str, arquivo: str, hash_sha256: str):
    """Abre uma execução do ETL e roda o bloco `with` numa transação.

    Saída normal do bloco: a execução é gravada como SUCESSO, com as contagens preenchidas no bloco.
    Exceção no bloco: a transação é desfeita, a execução fica como FALHA com a mensagem, e a exceção segue.
    A linha da execução é criada antes da transação, para que a falha continue registrada depois do rollback.
    """
    execucao = ExecucaoETL.objects.create(
        fonte=Fonte.objects.get(sigla=fonte), arquivo=arquivo, hash_sha256=hash_sha256
    )
    try:
        with transaction.atomic():
            yield execucao
            execucao.status = ExecucaoETL.Status.SUCESSO
            execucao.finalizado_em = timezone.now()
            execucao.save()
    except Exception as erro:
        logger.exception("[%s] falha na carga, nada foi gravado", arquivo)
        _marcar_falha(execucao, erro)
        raise

    logger.info(
        "[%s] SUCESSO: %d lidas, %d inseridas, %d atualizadas, %d inalteradas, %d removidas, %d rejeitadas",
        arquivo,
        execucao.linhas_lidas,
        execucao.linhas_inseridas,
        execucao.linhas_atualizadas,
        execucao.linhas_inalteradas,
        execucao.linhas_removidas,
        execucao.linhas_rejeitadas,
    )


def _marcar_falha(execucao: ExecucaoETL, erro: Exception) -> None:
    # update() direto no banco: o objeto em memória pode ter contagens de uma carga que foi desfeita
    ExecucaoETL.objects.filter(pk=execucao.pk).update(
        status=ExecucaoETL.Status.FALHA,
        finalizado_em=timezone.now(),
        mensagem_erro=f"{type(erro).__name__}: {erro}"[:5000],
    )
    execucao.refresh_from_db()


def registrar_resultado(execucao: ExecucaoETL, contagem: Contagem, linhas_lidas: int, rejeitados: list[dict]) -> None:
    """Preenche as contagens da execução e grava as linhas rejeitadas com o motivo."""
    execucao.linhas_lidas = linhas_lidas
    execucao.linhas_inseridas = contagem.inseridas
    execucao.linhas_atualizadas = contagem.atualizadas
    execucao.linhas_inalteradas = contagem.inalteradas
    execucao.linhas_removidas = contagem.removidas
    execucao.linhas_rejeitadas = len(rejeitados)
    RegistroRejeitado.objects.bulk_create(
        RegistroRejeitado(
            execucao=execucao,
            linha_origem=r["linha_origem"],
            motivo=r["motivo"][:200],
            dados=_json_seguro(r["dados"]),
        )
        for r in rejeitados
    )


def _json_seguro(valor):
    """jsonb não aceita NaN nem tipos do numpy/pandas: converte para o equivalente JSON."""
    if isinstance(valor, dict):
        return {str(k): _json_seguro(v) for k, v in valor.items()}
    if isinstance(valor, list | tuple):
        return [_json_seguro(v) for v in valor]
    if isinstance(valor, float) and (math.isnan(valor) or math.isinf(valor)):
        return None
    if valor is None or isinstance(valor, str | int | float | bool):
        return valor
    return json.loads(json.dumps(valor, default=str))


# ---------------------------------------------------------------- localidades

# (tabela, atributo de `Localidades`), da região ao município: cada tabela referencia a anterior.
TABELAS_GEOGRAFICAS = [
    ("regiao", "regioes"),
    ("uf", "ufs"),
    ("mesorregiao", "mesorregioes"),
    ("microrregiao", "microrregioes"),
    ("municipio", "municipios"),
]


def carregar_localidades(execucao: ExecucaoETL, localidades: Localidades) -> dict[str, Contagem]:
    """Upsert das cinco tabelas geográficas. Devolve a contagem de cada tabela.

    Nada é apagado: um município que sumisse da API levaria junto os fatos dele (CASCADE), e isso precisa
    ser uma decisão manual, não um efeito colateral da carga.
    """
    contagens = {}
    with connection.cursor() as cursor:
        for tabela, atributo in TABELAS_GEOGRAFICAS:
            contagens[tabela] = sql.upsert_dataframe(cursor, tabela, getattr(localidades, atributo), "codigo_ibge")
            logger.info("[%s] %s: %s", execucao.arquivo, tabela, contagens[tabela])

    linhas_validas = sum(len(getattr(localidades, atributo)) for _, atributo in TABELAS_GEOGRAFICAS)
    registrar_resultado(
        execucao,
        sum(contagens.values(), Contagem()),
        linhas_lidas=linhas_validas + len(localidades.rejeitados),
        rejeitados=localidades.rejeitados,
    )
    return contagens


# ---------------------------------------------------------------- fatos

# O transform identifica o indicador pelo código ("ideb"); a tabela guarda o id do catálogo.
# As colunas da tabela são as mesmas do transform, com essa única troca.
COLUNAS_TABELA_FATO = ["indicador_id" if c == "indicador" else c for c in COLUNAS_FATO]

SQL_UPSERT_FATOS = """
    INSERT INTO fato_indicador
           (municipio_id, indicador_id, ano, etapa, rede, valor, estimado, execucao_id, atualizado_em)
    SELECT  municipio_id, indicador_id, ano, etapa, rede, valor, estimado, %(execucao)s, now()
      FROM tmp_fatos
    ON CONFLICT (municipio_id, indicador_id, ano, etapa, rede) DO UPDATE
       SET valor = EXCLUDED.valor,
           estimado = EXCLUDED.estimado,
           execucao_id = EXCLUDED.execucao_id,
           atualizado_em = EXCLUDED.atualizado_em
     WHERE (fato_indicador.valor, fato_indicador.estimado)
           IS DISTINCT FROM (EXCLUDED.valor, EXCLUDED.estimado)
    RETURNING (xmax = 0)
"""

# anos = NULL quando a entrada traz a série inteira do indicador (todos os anos estão no escopo)
SQL_REMOVER_AUSENTES = """
    DELETE FROM fato_indicador f
     WHERE f.indicador_id = ANY(%(indicadores)s)
       AND (%(anos)s::smallint[] IS NULL OR f.ano = ANY(%(anos)s::smallint[]))
       AND NOT EXISTS (
           SELECT 1 FROM tmp_fatos t
            WHERE (t.municipio_id, t.indicador_id, t.ano, t.etapa, t.rede)
                = (f.municipio_id, f.indicador_id, f.ano, f.etapa, f.rede)
       )
"""


def carregar_fatos(execucao: ExecucaoETL, resultado: Resultado, anos_escopo: list[int] | None = None) -> Contagem:
    """Grava os fatos de uma entrada e registra o resultado na execução. Ver `upsert_fatos`."""
    contagem = upsert_fatos(resultado.fatos, execucao.pk, anos_escopo)
    registrar_resultado(execucao, contagem, resultado.linhas_lidas, resultado.rejeitados)
    return contagem


def upsert_fatos(fatos: pd.DataFrame, execucao_id: int, anos_escopo: list[int] | None = None) -> Contagem:
    """Upsert dos fatos e remoção, no escopo da entrada, dos que não vieram mais na fonte.

    `fatos` tem as colunas COLUNAS_FATO do transform. O escopo da remoção são os indicadores presentes em
    `fatos` × `anos_escopo` (o ano de um arquivo anual), ou todos os anos desses indicadores quando
    `anos_escopo` é None (arquivo que traz a série inteira, como o IDEB). O escopo vem da entrada, não dos
    anos que aparecem nos dados: assim, um ano que some inteiro da fonte também é apagado.
    """
    if fatos.empty:
        # Com o escopo vazio, nada seria apagado; mas uma entrada que antes tinha dados e agora não tem
        # nenhum é quase certamente erro de leitura, não uma decisão da fonte. Melhor falhar.
        raise ErroCarga("nenhum fato válido na entrada; carga recusada")
    _validar_anos(fatos, anos_escopo)
    ids_indicadores = _ids_do_catalogo(fatos["indicador"].unique())
    tabela = fatos.assign(indicador_id=fatos["indicador"].map(ids_indicadores))[COLUNAS_TABELA_FATO]

    with connection.cursor() as cursor:
        sql.criar_tabela_temporaria(cursor, "tmp_fatos", copia_de="fato_indicador", colunas=COLUNAS_TABELA_FATO)
        sql.copiar_dataframe(cursor, "tmp_fatos", tabela)

        cursor.execute(SQL_UPSERT_FATOS, {"execucao": execucao_id})
        contagem = sql.contar_upsert(cursor, total_enviado=len(tabela))

        cursor.execute(SQL_REMOVER_AUSENTES, {"indicadores": sorted(ids_indicadores.values()), "anos": anos_escopo})
        removidas = cursor.rowcount

    return Contagem(contagem.inseridas, contagem.atualizadas, contagem.inalteradas, removidas)


def _validar_anos(fatos: pd.DataFrame, anos_escopo: list[int] | None) -> None:
    if anos_escopo is None:
        return
    fora = sorted({int(a) for a in fatos["ano"].unique()} - set(anos_escopo))
    if fora:
        raise ErroCarga(f"anos {fora} fora do escopo da entrada {anos_escopo}")


def _ids_do_catalogo(codigos) -> dict[str, int]:
    ids = dict(Indicador.objects.filter(codigo__in=list(codigos)).values_list("codigo", "id"))
    desconhecidos = sorted(set(codigos) - set(ids))
    if desconhecidos:
        raise ErroCarga(f"indicadores fora do catálogo: {', '.join(desconhecidos)}")
    return ids
