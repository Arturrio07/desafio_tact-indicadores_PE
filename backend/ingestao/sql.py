"""Operações em SQL puro para carga em massa, independentes do que está sendo carregado.

Servem para qualquer tabela: criar uma tabela temporária com os tipos da tabela final, enviar um DataFrame
por COPY e fazer o upsert que distingue linha inserida, atualizada e inalterada.

Nomes de tabela e de coluna entram no SQL por f-string. Isso é seguro aqui porque eles vêm sempre de
constantes do código, nunca de entrada do usuário. Valores entram sempre como parâmetros.
"""

import math
from dataclasses import astuple, dataclass

import pandas as pd


@dataclass(frozen=True)
class Contagem:
    """O que uma carga fez com as linhas de uma tabela."""

    inseridas: int = 0
    atualizadas: int = 0
    inalteradas: int = 0
    removidas: int = 0

    def __add__(self, outra: "Contagem") -> "Contagem":
        return Contagem(*(a + b for a, b in zip(astuple(self), astuple(outra), strict=True)))

    def __str__(self) -> str:
        return (
            f"{self.inseridas} inseridas, {self.atualizadas} atualizadas, "
            f"{self.inalteradas} inalteradas, {self.removidas} removidas"
        )


def criar_tabela_temporaria(cursor, nome: str, copia_de: str, colunas: list[str]) -> None:
    """Cria `nome` com as mesmas colunas e tipos de `copia_de`, sem restrições, apagada no fim da transação.

    O DROP antes do CREATE cobre duas cargas na mesma transação (é assim que os testes rodam),
    caso em que o ON COMMIT DROP ainda não aconteceu.
    """
    cursor.execute(f"DROP TABLE IF EXISTS {nome}")
    cursor.execute(
        f"CREATE TEMP TABLE {nome} ON COMMIT DROP AS SELECT {', '.join(colunas)} FROM {copia_de} WITH NO DATA"
    )


def copiar_dataframe(cursor, tabela: str, df: pd.DataFrame) -> None:
    """Envia as linhas do DataFrame por COPY. As colunas do DataFrame são as colunas de destino."""
    colunas = ", ".join(df.columns)
    with cursor.copy(f"COPY {tabela} ({colunas}) FROM STDIN") as copy:
        for linha in df.itertuples(index=False, name=None):
            copy.write_row(tuple(_valor_python(v) for v in linha))


def _valor_python(valor):
    """Escalares do numpy → tipos Python (que o psycopg sabe enviar); NaN do pandas → NULL."""
    if hasattr(valor, "item"):
        valor = valor.item()
    if isinstance(valor, float) and math.isnan(valor):
        return None
    return valor


def contar_upsert(cursor, total_enviado: int) -> Contagem:
    """Lê o `RETURNING (xmax = 0)` de um upsert.

    O PostgreSQL devolve uma linha para cada registro inserido (true) ou atualizado (false). Os registros
    barrados pelo WHERE do DO UPDATE não voltam: são os inalterados.
    """
    inseridos = [inserido for (inserido,) in cursor.fetchall()]
    inseridas = sum(inseridos)
    atualizadas = len(inseridos) - inseridas
    return Contagem(inseridas, atualizadas, inalteradas=total_enviado - inseridas - atualizadas)


def upsert_dataframe(cursor, tabela: str, df: pd.DataFrame, chave: str) -> Contagem:
    """Grava o DataFrame em `tabela`: insere linhas novas e só reescreve as que têm alguma coluna diferente.

    As colunas do DataFrame devem ter os mesmos nomes das colunas da tabela, e `chave` deve ser uma
    restrição única dela. Não apaga nada. Exemplo: `upsert_dataframe(cursor, "municipio", df, "codigo_ibge")`.
    """
    colunas = list(df.columns)
    demais = [c for c in colunas if c != chave]
    temporaria = f"tmp_{tabela}"

    criar_tabela_temporaria(cursor, temporaria, copia_de=tabela, colunas=colunas)
    copiar_dataframe(cursor, temporaria, df)
    cursor.execute(
        f"""
        INSERT INTO {tabela} ({", ".join(colunas)})
        SELECT {", ".join(colunas)} FROM {temporaria}
        ON CONFLICT ({chave}) DO UPDATE
           SET {", ".join(f"{c} = EXCLUDED.{c}" for c in demais)}
         WHERE ROW({", ".join(f"{tabela}.{c}" for c in demais)})
               IS DISTINCT FROM ROW({", ".join(f"EXCLUDED.{c}" for c in demais)})
        RETURNING (xmax = 0)
        """
    )
    return contar_upsert(cursor, total_enviado=len(df))
