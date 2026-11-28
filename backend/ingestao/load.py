"""Load: grava no PostgreSQL o que o transform produziu, de forma idempotente.

Cada entrada (arquivo ou lote de arquivos) é carregada numa transação própria:

1. os dados limpos vão por COPY para uma tabela temporária com os mesmos tipos da tabela final;
2. um `INSERT ... ON CONFLICT DO UPDATE ... WHERE ... IS DISTINCT FROM` insere o que é novo e só reescreve
   o que mudou. `RETURNING (xmax = 0)` diz se cada linha tocada foi inserida (true) ou atualizada (false);
   as que o WHERE barrou não voltam e contam como inalteradas;
3. nos fatos, as linhas do escopo da entrada (indicadores × anos presentes nela) que não vieram mais na
   fonte são apagadas.

Se qualquer passo falhar, a transação desfaz tudo e a execução fica registrada como FALHA.
Ver a seção "Carga em SQL puro" de docs/modelagem.md.
"""

import json
import logging
import math
from collections.abc import Callable, Iterable

from django.db import connection, transaction
from django.utils import timezone

from indicadores.models import Fonte, Indicador

from .models import ExecucaoETL, RegistroRejeitado
from .transform.comum import Resultado
from .transform.ibge import Localidades

logger = logging.getLogger(__name__)

COLUNAS_FATO = ["municipio_id", "indicador_id", "ano", "etapa", "rede", "valor", "estimado"]
CHAVE_FATO = ["municipio_id", "indicador_id", "ano", "etapa", "rede"]

# Ordem importa: cada tabela referencia a anterior.
TABELAS_GEO = [
    ("regiao", "regioes", ["codigo_ibge", "sigla", "nome"]),
    ("uf", "ufs", ["codigo_ibge", "sigla", "nome", "regiao_id"]),
    ("mesorregiao", "mesorregioes", ["codigo_ibge", "nome", "uf_id"]),
    ("microrregiao", "microrregioes", ["codigo_ibge", "nome", "mesorregiao_id"]),
    ("municipio", "municipios", ["codigo_ibge", "nome", "microrregiao_id", "area_km2"]),
]


class ErroCarga(Exception):
    pass


# ---------------------------------------------------------------- execuções


def ja_carregado(arquivo: str, hash_sha256: str) -> bool:
    """O mesmo arquivo, com o mesmo conteúdo, já foi carregado com sucesso?"""
    return ExecucaoETL.objects.filter(
        arquivo=arquivo, hash_sha256=hash_sha256, status=ExecucaoETL.Status.SUCESSO
    ).exists()


def registrar_ignorado(fonte: str, arquivo: str, hash_sha256: str) -> ExecucaoETL:
    agora = timezone.now()
    return ExecucaoETL.objects.create(
        fonte=Fonte.objects.get(sigla=fonte), arquivo=arquivo, hash_sha256=hash_sha256,
        status=ExecucaoETL.Status.IGNORADO, finalizado_em=agora,
    )


def executar(fonte: str, arquivo: str, hash_sha256: str, carga: Callable[[ExecucaoETL], None]) -> ExecucaoETL:
    """Abre uma execução, roda `carga(execucao)` numa transação e fecha a execução com SUCESSO ou FALHA.

    A linha da execução é criada fora da transação, para que a falha continue registrada depois do rollback.
    `carga` preenche as contagens no objeto; elas só são gravadas se tudo der certo.
    """
    execucao = ExecucaoETL.objects.create(
        fonte=Fonte.objects.get(sigla=fonte), arquivo=arquivo, hash_sha256=hash_sha256
    )
    try:
        with transaction.atomic():
            carga(execucao)
            execucao.status = ExecucaoETL.Status.SUCESSO
            execucao.finalizado_em = timezone.now()
            execucao.save()
    except Exception as erro:
        logger.exception("[%s] falha na carga, nada foi gravado", arquivo)
        ExecucaoETL.objects.filter(pk=execucao.pk).update(
            status=ExecucaoETL.Status.FALHA, finalizado_em=timezone.now(),
            mensagem_erro=f"{type(erro).__name__}: {erro}"[:5000],
        )
        execucao.refresh_from_db()
        raise
    logger.info(
        "[%s] %s: %d lidas, %d inseridas, %d atualizadas, %d inalteradas, %d removidas, %d rejeitadas",
        arquivo, execucao.status, execucao.linhas_lidas, execucao.linhas_inseridas, execucao.linhas_atualizadas,
        execucao.linhas_inalteradas, execucao.linhas_removidas, execucao.linhas_rejeitadas,
    )
    return execucao


# ---------------------------------------------------------------- SQL


def _tabela_temporaria(cursor, nome: str, origem: str, colunas: list[str]) -> None:
    """Tabela temporária com os mesmos tipos das colunas da tabela final, sem restrições.

    O DROP antes do CREATE cobre o caso de duas cargas na mesma transação (os testes rodam assim),
    em que o ON COMMIT DROP ainda não aconteceu.
    """
    cursor.execute(f"DROP TABLE IF EXISTS {nome}")
    cursor.execute(
        f"CREATE TEMP TABLE {nome} ON COMMIT DROP AS SELECT {', '.join(colunas)} FROM {origem} WITH NO DATA"
    )


def _copiar(cursor, tabela: str, colunas: list[str], linhas: Iterable[tuple]) -> None:
    with cursor.copy(f"COPY {tabela} ({', '.join(colunas)}) FROM STDIN") as copy:
        for linha in linhas:
            copy.write_row(linha)


def _upsert(cursor, tabela: str, temporaria: str, colunas: list[str], chave: list[str],
            extras: dict[str, str] | None = None) -> tuple[int, int]:
    """INSERT ... ON CONFLICT que só reescreve linhas com valor diferente. Devolve (inseridas, atualizadas).

    `extras` são colunas preenchidas por expressão SQL (ex.: execução, timestamp) e que não entram na
    comparação: mudar só a execução não conta como alteração.
    """
    extras = extras or {}
    comparadas = [c for c in colunas if c not in chave]
    destino = [*colunas, *extras]
    origem = [*colunas, *extras.values()]
    atribuicoes = [f"{c} = EXCLUDED.{c}" for c in comparadas + list(extras)]
    atuais = ", ".join(f"{tabela}.{c}" for c in comparadas)
    novos = ", ".join(f"EXCLUDED.{c}" for c in comparadas)
    cursor.execute(
        f"""
        INSERT INTO {tabela} ({', '.join(destino)})
        SELECT {', '.join(origem)} FROM {temporaria}
        ON CONFLICT ({', '.join(chave)}) DO UPDATE SET {', '.join(atribuicoes)}
        WHERE ROW({atuais}) IS DISTINCT FROM ROW({novos})
        RETURNING (xmax = 0) AS inserido
        """
    )
    resultado = [inserido for (inserido,) in cursor.fetchall()]
    inseridas = sum(resultado)
    return inseridas, len(resultado) - inseridas


# ---------------------------------------------------------------- localidades


def _nulo(valor):
    """NaN do pandas → NULL; escalares do numpy → tipos Python, que o psycopg sabe enviar."""
    if hasattr(valor, "item"):
        valor = valor.item()
    return None if isinstance(valor, float) and math.isnan(valor) else valor


def carregar_localidades(execucao: ExecucaoETL, localidades: Localidades) -> None:
    """Upsert das cinco tabelas geográficas, da região ao município.

    Nada é apagado: um município que sumisse da API levaria junto os fatos dele (CASCADE), e isso precisa
    ser uma decisão manual, não um efeito colateral da carga.
    """
    lidas = inseridas = atualizadas = 0
    with connection.cursor() as cursor:
        for tabela, atributo, colunas in TABELAS_GEO:
            df = getattr(localidades, atributo)
            temporaria = f"tmp_{tabela}"
            _tabela_temporaria(cursor, temporaria, tabela, colunas)
            linhas = (tuple(_nulo(v) for v in r) for r in df[colunas].itertuples(index=False, name=None))
            _copiar(cursor, temporaria, colunas, linhas)
            ins, atu = _upsert(cursor, tabela, temporaria, colunas, ["codigo_ibge"])
            logger.info("[%s] %s: %d linhas, %d inseridas, %d atualizadas", execucao.arquivo, tabela, len(df), ins, atu)
            lidas += len(df)
            inseridas += ins
            atualizadas += atu
    execucao.linhas_lidas = lidas + len(localidades.rejeitados)
    execucao.linhas_inseridas = inseridas
    execucao.linhas_atualizadas = atualizadas
    execucao.linhas_inalteradas = lidas - inseridas - atualizadas
    _gravar_rejeitados(execucao, localidades.rejeitados)


# ---------------------------------------------------------------- fatos


def carregar_fatos(execucao: ExecucaoETL, resultado: Resultado, anos_escopo: list[int] | None = None) -> None:
    """Upsert dos fatos e remoção, no escopo da entrada, dos que não vieram mais na fonte.

    O escopo da remoção são os indicadores presentes na entrada × `anos_escopo` (o ano de um arquivo anual)
    ou, com `anos_escopo=None`, todos os anos desses indicadores (arquivo que traz a série inteira, como o
    IDEB). O escopo vem da entrada e não dos anos presentes nos dados: assim, um ano que some inteiro da
    fonte também é apagado.
    """
    fatos = resultado.fatos
    if fatos.empty:
        # Sem fatos, o escopo da remoção ficaria vazio e nada seria apagado; mas um arquivo que antes tinha
        # dados e agora não tem nenhum é quase certamente erro de leitura, não uma decisão da fonte.
        raise ErroCarga("nenhum fato válido na entrada; carga recusada")

    ids = dict(Indicador.objects.filter(codigo__in=fatos["indicador"].unique()).values_list("codigo", "id"))
    desconhecidos = sorted(set(fatos["indicador"]) - set(ids))
    if desconhecidos:
        raise ErroCarga(f"indicadores fora do catálogo: {', '.join(desconhecidos)}")

    linhas = (
        (int(m), ids[i], int(a), e, r, float(v), bool(est))
        for m, i, a, e, r, v, est in fatos[
            ["municipio_id", "indicador", "ano", "etapa", "rede", "valor", "estimado"]
        ].itertuples(index=False, name=None)
    )
    indicadores_escopo = sorted(ids.values())
    if anos_escopo is not None:
        fora_do_escopo = sorted({int(a) for a in fatos["ano"].unique()} - set(anos_escopo))
        if fora_do_escopo:
            raise ErroCarga(f"anos {fora_do_escopo} fora do escopo da entrada {anos_escopo}")

    with connection.cursor() as cursor:
        _tabela_temporaria(cursor, "tmp_fatos", "fato_indicador", COLUNAS_FATO)
        _copiar(cursor, "tmp_fatos", COLUNAS_FATO, linhas)
        inseridas, atualizadas = _upsert(
            cursor, "fato_indicador", "tmp_fatos", COLUNAS_FATO, CHAVE_FATO,
            extras={"execucao_id": str(int(execucao.pk)), "atualizado_em": "now()"},
        )
        cursor.execute(
            """
            DELETE FROM fato_indicador f
             WHERE f.indicador_id = ANY(%s) AND (%s::smallint[] IS NULL OR f.ano = ANY(%s::smallint[]))
               AND NOT EXISTS (
                   SELECT 1 FROM tmp_fatos t
                    WHERE t.municipio_id = f.municipio_id AND t.indicador_id = f.indicador_id
                      AND t.ano = f.ano AND t.etapa = f.etapa AND t.rede = f.rede
               )
            """,
            [indicadores_escopo, anos_escopo, anos_escopo],
        )
        removidas = cursor.rowcount

    execucao.linhas_lidas = resultado.linhas_lidas
    execucao.linhas_inseridas = inseridas
    execucao.linhas_atualizadas = atualizadas
    execucao.linhas_inalteradas = len(fatos) - inseridas - atualizadas
    execucao.linhas_removidas = removidas
    _gravar_rejeitados(execucao, resultado.rejeitados)


# ---------------------------------------------------------------- rejeitados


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


def _gravar_rejeitados(execucao: ExecucaoETL, rejeitados: list[dict]) -> None:
    RegistroRejeitado.objects.bulk_create(
        RegistroRejeitado(
            execucao=execucao, linha_origem=r["linha_origem"], motivo=r["motivo"][:200],
            dados=_json_seguro(r["dados"]),
        )
        for r in rejeitados
    )
    execucao.linhas_rejeitadas = len(rejeitados)
