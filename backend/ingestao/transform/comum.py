"""Regras de limpeza compartilhadas por todas as fontes.

Todo transform devolve um `Resultado`: os fatos limpos, já no formato da tabela `fato_indicador`,
e as linhas rejeitadas com o motivo. Nada é descartado em silêncio, com duas exceções documentadas:
linhas fora do recorte (outras UFs, notas de rodapé) e valores marcados como ausentes pela fonte.
"""

import math
import unicodedata
from dataclasses import dataclass, field

import pandas as pd

# Colunas dos fatos que todo transform entrega. O indicador vai pelo código ("ideb"); a troca pelo id do
# catálogo acontece só na carga (ver `load.COLUNAS_TABELA_FATO`), para que o transform não dependa do banco.
COLUNAS_FATO = ["municipio_id", "indicador", "ano", "etapa", "rede", "valor", "estimado"]
CHAVE_NATURAL = ["municipio_id", "indicador", "ano", "etapa", "rede"]

# Marcadores de "não divulgado / não se aplica": INEP usa "-" e "--", o SAEB "ND", o SIDRA "...", "-" e "X".
MARCADORES_AUSENCIA = {"", "-", "--", "---", "ND", "...", "X", "NAN", "NONE"}

# Faixa válida por unidade. Valor fora da faixa é rejeitado (erro de fonte ou de leitura), não truncado.
FAIXAS = {
    "ideb": (0, 10),
    "taxa_aprovacao": (0, 100),
    "taxa_reprovacao": (0, 100),
    "taxa_abandono": (0, 100),
    "distorcao_idade_serie": (0, 100),
    "docentes_superior": (0, 100),
    "populacao": (1, 20_000_000),
    "pib_per_capita": (1, 10_000_000),
}

REDES = {
    "TOTAL": "TOTAL",
    "PUBLICA": "PUBLICA",
    "MUNICIPAL": "MUNICIPAL",
    "ESTADUAL": "ESTADUAL",
    "FEDERAL": "FEDERAL",
    "PRIVADA": "PRIVADA",
}


@dataclass
class Resultado:
    fatos: pd.DataFrame
    rejeitados: list[dict] = field(default_factory=list)
    linhas_lidas: int = 0
    duplicatas_removidas: int = 0
    ausentes: int = 0  # valores marcados como não divulgados (não viram linha)

    def resumo(self) -> str:
        return (
            f"{self.linhas_lidas} linhas lidas, {len(self.fatos)} fatos válidos, "
            f"{self.ausentes} valores ausentes, {len(self.rejeitados)} rejeitados, "
            f"{self.duplicatas_removidas} duplicatas removidas"
        )


def sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))


def normalizar_rede(rotulo) -> str | None:
    """'Pública', 'PUBLICA', ' pública ' → 'PUBLICA'. Rótulo desconhecido → None."""
    if not isinstance(rotulo, str):
        return None
    return REDES.get(sem_acento(rotulo).strip().upper())


def normalizar_codigo_municipio(valor) -> int | None:
    """Aceita 2611606, '2611606', ' 2611606 ', '2611606.0'. Qualquer coisa que não dê 7 dígitos → None."""
    if valor is None or (isinstance(valor, float) and math.isnan(valor)):
        return None
    texto = str(valor).strip()
    if texto.endswith(".0"):
        texto = texto[:-2]
    if len(texto) != 7 or not texto.isdigit():
        return None
    return int(texto)


def para_numero(valor) -> tuple[float | None, bool]:
    """Converte um valor bruto em número.

    Devolve (número, é_ausente). Marcador de ausência → (None, True); texto que não é número nem
    marcador → (None, False), que vira rejeição. Aceita vírgula como separador decimal.
    """
    if valor is None or (isinstance(valor, float) and math.isnan(valor)):
        return None, True
    if isinstance(valor, int | float):
        return float(valor), False
    texto = str(valor).strip()
    if texto.upper() in MARCADORES_AUSENCIA:
        return None, True
    texto = texto.replace(" ", "")
    if "," in texto:
        texto = texto.replace(".", "").replace(",", ".")
    try:
        numero = float(texto)
    except ValueError:
        return None, False
    if math.isnan(numero) or math.isinf(numero):
        return None, False
    return numero, False


def rejeicao(linha_origem: int | None, motivo: str, dados: dict) -> dict:
    limpos = {str(k): (None if isinstance(v, float) and math.isnan(v) else v) for k, v in dados.items()}
    return {"linha_origem": linha_origem, "motivo": motivo, "dados": limpos}


def finalizar(
    registros: list[dict],
    rejeitados: list[dict],
    linhas_lidas: int,
    ausentes: int,
    municipios_validos: set[int] | None,
) -> Resultado:
    """Validações finais comuns: município conhecido, faixa de valor e chave natural sem duplicatas.

    `registros` tem as colunas de COLUNAS_FATO mais `_linha` (linha de origem) e `_dados` (linha original).
    """
    validos = []
    for r in registros:
        if municipios_validos is not None and r["municipio_id"] not in municipios_validos:
            rejeitados.append(rejeicao(r["_linha"], "município fora da tabela de municípios", r["_dados"]))
            continue
        minimo, maximo = FAIXAS.get(r["indicador"], (-math.inf, math.inf))
        if not minimo <= r["valor"] <= maximo:
            rejeitados.append(
                rejeicao(r["_linha"], f"{r['indicador']} fora da faixa [{minimo}, {maximo}]", r["_dados"])
            )
            continue
        validos.append(r)

    df = pd.DataFrame(validos, columns=[*COLUNAS_FATO, "_linha", "_dados"])
    duplicadas = df.duplicated(CHAVE_NATURAL, keep="first")
    for _, r in df[duplicadas].iterrows():
        rejeitados.append(rejeicao(r["_linha"], "duplicata da chave natural", r["_dados"]))
    df = df[~duplicadas]

    fatos = (
        df[COLUNAS_FATO]
        .astype({"municipio_id": "int64", "ano": "int64", "valor": "float64", "estimado": "bool"})
        .reset_index(drop=True)
    )
    return Resultado(
        fatos=fatos,
        rejeitados=rejeitados,
        linhas_lidas=linhas_lidas,
        duplicatas_removidas=int(duplicadas.sum()),
        ausentes=ausentes,
    )
