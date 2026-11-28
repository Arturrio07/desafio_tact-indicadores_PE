"""Catálogo dos arquivos de origem: de onde vêm, onde ficam no cache e a que conjunto pertencem.

Um *conjunto* é a unidade que o comando `ingest --fonte` processa. Cada conjunto vira uma ou mais *entradas*
(uma por ano, nos arquivos anuais do INEP), e cada entrada gera uma linha em `execucao_etl`.
"""

from dataclasses import dataclass, field

INEP = "https://download.inep.gov.br"
INDICADORES_INEP = f"{INEP}/informacoes_estatisticas/indicadores_educacionais"
IBGE = "https://servicodados.ibge.gov.br/api"
SIDRA = "https://apisidra.ibge.gov.br/values"

UF_CODIGO = 26  # Pernambuco
UF_SIGLA = "PE"

ANOS_CENSO_ESCOLAR = range(2019, 2026)  # taxas, TDI e DSU: um arquivo por ano
EDICAO_IDEB = 2025  # o arquivo da edição mais recente traz a série 2005–2025 inteira
ANO_INICIAL_IBGE = 2019  # população e PIB: o SIDRA devolve tudo, o ETL filtra o recorte
ANO_FINAL = 2025


@dataclass(frozen=True)
class Arquivo:
    destino: str  # caminho relativo a DATA_RAW_DIR
    url: str


@dataclass(frozen=True)
class Entrada:
    """Um lote processado de uma vez e registrado em uma execução do ETL."""

    conjunto: str
    fonte: str  # sigla de `Fonte`: INEP ou IBGE
    nome: str  # identifica a entrada em `execucao_etl.arquivo`
    arquivos: dict[str, Arquivo] = field(default_factory=dict)  # papel → arquivo
    ano: int | None = None
    # Arquivo anual (taxas, TDI, DSU) cobre só o próprio ano; os demais trazem a série inteira do indicador.
    # Define o escopo em que a carga apaga os valores que sumiram da fonte.
    anual: bool = False

    @property
    def anos_escopo(self) -> list[int] | None:
        """Anos que a entrada cobre por inteiro; None = todos os anos dos indicadores dela."""
        return [self.ano] if self.anual else None


def _inep_anual(prefixo_url: str, ano: int) -> Arquivo:
    nome = prefixo_url.format(ano=ano)
    return Arquivo(destino=f"inep/{nome}.zip", url=f"{INDICADORES_INEP}/{ano}/{nome}.zip")


ARQ_MUNICIPIOS = Arquivo("ibge/municipios_pe.json", f"{IBGE}/v1/localidades/estados/{UF_CODIGO}/municipios")
ARQ_POP_ESTIMADA = Arquivo("ibge/sidra_6579_pop_estimada.json", f"{SIDRA}/t/6579/n6/in%20n3%20{UF_CODIGO}/v/9324/p/all")
ARQ_CENSO_2022 = Arquivo("ibge/sidra_4714_censo2022.json", f"{SIDRA}/t/4714/n6/in%20n3%20{UF_CODIGO}/v/all/p/all")
ARQ_PIB = Arquivo("ibge/sidra_5938_pib.json", f"{SIDRA}/t/5938/n6/in%20n3%20{UF_CODIGO}/v/37/p/all")
ARQ_MALHA = Arquivo(
    "ibge/malha_pe.geojson",
    f"{IBGE}/v3/malhas/estados/{UF_CODIGO}?intrarregiao=municipio"
    "&formato=application/vnd.geo%2Bjson&qualidade=intermediaria",
)

ETAPAS_IDEB = {"AI": "anos_iniciais", "AF": "anos_finais", "EM": "ensino_medio"}


def entradas(conjunto: str, anos: list[int] | None = None) -> list[Entrada]:
    """Lista as entradas de um conjunto, opcionalmente só dos anos pedidos."""
    if conjunto == "localidades":
        return [
            Entrada(
                conjunto,
                "IBGE",
                "localidades_pe",
                {"municipios": ARQ_MUNICIPIOS, "censo": ARQ_CENSO_2022},
            )
        ]
    if conjunto == "ideb":
        ano = EDICAO_IDEB
        arquivos = {
            etapa: Arquivo(
                f"inep/divulgacao_{nome}_municipios_{ano}.zip",
                f"{INEP}/ideb/resultados/divulgacao_{nome}_municipios_{ano}.zip",
            )
            for etapa, nome in ETAPAS_IDEB.items()
        }
        return [Entrada(conjunto, "INEP", f"ideb_municipios_{ano}", arquivos, ano)]
    if conjunto in ("rendimento", "tdi", "dsu"):
        prefixo = {
            "rendimento": "tx_rend_municipios_{ano}",
            "tdi": "TDI_{ano}_MUNICIPIOS",
            "dsu": "DSU_{ano}_MUNICIPIOS",
        }[conjunto]
        selecionados = [a for a in ANOS_CENSO_ESCOLAR if not anos or a in anos]
        return [
            Entrada(conjunto, "INEP", prefixo.format(ano=a), {"planilha": _inep_anual(prefixo, a)}, a, anual=True)
            for a in selecionados
        ]
    if conjunto == "populacao":
        return [Entrada(conjunto, "IBGE", "populacao_pe", {"estimada": ARQ_POP_ESTIMADA, "censo": ARQ_CENSO_2022})]
    if conjunto == "pib":
        # o per capita precisa da população do mesmo ano, então a entrada inclui os arquivos de população
        return [
            Entrada(
                conjunto,
                "IBGE",
                "pib_pe",
                {"pib": ARQ_PIB, "estimada": ARQ_POP_ESTIMADA, "censo": ARQ_CENSO_2022},
            )
        ]
    raise ValueError(f"conjunto desconhecido: {conjunto}")


# Ordem de carga: localidades primeiro (os fatos dependem dos municípios)
CONJUNTOS = ["localidades", "ideb", "rendimento", "tdi", "dsu", "populacao", "pib"]
