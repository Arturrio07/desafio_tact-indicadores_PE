"""Transform: arquivos brutos → fatos limpos no formato de `fato_indicador` + rejeições com motivo."""

from pathlib import Path

from ..fontes import ANO_FINAL, ANO_INICIAL_IBGE, Entrada
from . import ibge, inep
from .comum import Resultado


def anos_ibge(ate: int = ANO_FINAL) -> range:
    return range(ANO_INICIAL_IBGE, ate + 1)


def transformar(entrada: Entrada, caminhos: dict[str, Path], municipios_validos: set[int] | None) -> Resultado:
    """Aplica o transform do conjunto da entrada. `localidades` tem saída própria (ver `ibge.Localidades`)."""
    c = entrada.conjunto
    if c == "ideb":
        partes = [inep.transformar_ideb(caminhos[e], e, municipios_validos) for e in ("AI", "AF", "EM")]
        return _juntar(partes)
    if c == "rendimento":
        return inep.transformar_rendimento(caminhos["planilha"], entrada.ano, municipios_validos)
    if c == "tdi":
        return inep.transformar_tdi(caminhos["planilha"], entrada.ano, municipios_validos)
    if c == "dsu":
        return inep.transformar_dsu(caminhos["planilha"], entrada.ano, municipios_validos)
    if c in ("populacao", "pib"):
        anos = anos_ibge()
        pop = ibge.transformar_populacao(caminhos["estimada"], caminhos["censo"], anos, municipios_validos)
        if c == "populacao":
            return pop
        return ibge.transformar_pib_per_capita(caminhos["pib"], pop.fatos, anos, municipios_validos)
    raise ValueError(f"conjunto sem transform de fatos: {c}")


def _juntar(partes: list[Resultado]) -> Resultado:
    import pandas as pd

    return Resultado(
        fatos=pd.concat([p.fatos for p in partes], ignore_index=True),
        rejeitados=[r for p in partes for r in p.rejeitados],
        linhas_lidas=sum(p.linhas_lidas for p in partes),
        duplicatas_removidas=sum(p.duplicatas_removidas for p in partes),
        ausentes=sum(p.ausentes for p in partes),
    )
