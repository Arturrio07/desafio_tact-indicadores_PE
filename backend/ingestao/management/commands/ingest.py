"""`python manage.py ingest` — ETL dos indicadores.

Exemplos:
    python manage.py ingest                         # todos os conjuntos, todos os anos
    python manage.py ingest --fonte ideb
    python manage.py ingest --fonte rendimento --ano 2023 --ano 2024
    python manage.py ingest --fonte tdi --dry-run   # só extract + transform, sem gravar
    python manage.py ingest --forcar                # recarrega mesmo os arquivos que não mudaram

Cada entrada (arquivo ou lote) vira uma linha em `execucao_etl`. Uma entrada cujo hash já foi carregado com
sucesso é pulada (IGNORADO). Uma entrada que falha não interrompe as outras; o comando termina com erro no fim,
para que um agendador perceba a falha.
"""

import logging
from collections import Counter

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from core.models import Municipio
from ingestao import fontes, load
from ingestao.extract import ErroDownload, extrair
from ingestao.transform import ibge, transformar

logger = logging.getLogger("ingestao")


class Command(BaseCommand):
    help = "Baixa, limpa e carrega os indicadores do INEP e do IBGE para os municípios de PE."

    def add_arguments(self, parser):
        parser.add_argument("--fonte", action="append", choices=fontes.CONJUNTOS, help="conjunto (repetível)")
        parser.add_argument("--ano", action="append", type=int, help="ano (repetível; só arquivos anuais)")
        parser.add_argument("--dry-run", action="store_true", help="não grava nada no banco")
        parser.add_argument("--forcar", action="store_true", help="reprocessa mesmo com hash já carregado")
        parser.add_argument("--atualizar-cache", action="store_true", help="baixa de novo mesmo com cache")

    def handle(self, *args, **opts):
        self.opts = opts
        self.falhas = []
        pedidos = opts["fonte"] or fontes.CONJUNTOS
        # mantém a ordem de CONJUNTOS (localidades primeiro), qualquer que seja a ordem pedida
        conjuntos = [c for c in fontes.CONJUNTOS if c in pedidos]

        if "localidades" in conjuntos or opts["dry_run"]:
            localidades = self._localidades(carregar="localidades" in conjuntos)
        validos = localidades.codigos if opts["dry_run"] else self._municipios_no_banco()

        for conjunto in conjuntos:
            if conjunto == "localidades":
                continue
            for entrada in fontes.entradas(conjunto, opts["ano"]):
                self._processar(entrada, validos)

        if self.falhas:
            raise CommandError(f"{len(self.falhas)} entrada(s) falharam: {', '.join(self.falhas)}")

    # ------------------------------------------------------------ localidades

    def _localidades(self, carregar: bool) -> ibge.Localidades:
        (entrada,) = fontes.entradas("localidades")
        caminhos, hash_entrada = self._extrair(entrada)
        localidades = ibge.transformar_localidades(caminhos["municipios"], caminhos["censo"])
        if carregar:
            self.stdout.write(
                f"[{entrada.nome}] {len(localidades.mesorregioes)} mesorregiões, "
                f"{len(localidades.microrregioes)} microrregiões, {len(localidades.municipios)} municípios "
                f"({localidades.municipios['area_km2'].notna().sum()} com área), "
                f"{len(localidades.rejeitados)} rejeitados"
            )
            if not self.opts["dry_run"]:
                self._carregar(entrada, hash_entrada, lambda ex: load.carregar_localidades(ex, localidades))
        return localidades

    def _municipios_no_banco(self) -> set[int]:
        codigos = set(Municipio.objects.values_list("codigo_ibge", flat=True))
        if not codigos:
            raise CommandError("tabela de municípios vazia: rode antes `manage.py ingest --fonte localidades`")
        return codigos

    # ------------------------------------------------------------ fatos

    def _processar(self, entrada: fontes.Entrada, validos: set[int]) -> None:
        caminhos, hash_entrada = self._extrair(entrada)

        def transformar_e_relatar():
            resultado = transformar(entrada, caminhos, validos)
            self._relatar(entrada, hash_entrada, resultado)
            return resultado

        if self.opts["dry_run"]:
            transformar_e_relatar()
            return
        # o transform roda dentro da carga, para que um erro de layout também fique registrado como FALHA
        self._carregar(
            entrada, hash_entrada,
            lambda ex: load.carregar_fatos(ex, transformar_e_relatar(), entrada.anos_escopo),
        )

    def _carregar(self, entrada: fontes.Entrada, hash_entrada: str, carga) -> None:
        if not self.opts["forcar"] and load.ja_carregado(entrada.nome, hash_entrada):
            load.registrar_ignorado(entrada.fonte, entrada.nome, hash_entrada)
            self.stdout.write(
                f"[{entrada.nome}] sem mudança desde a última carga (hash {hash_entrada[:12]}…), ignorado"
            )
            return
        try:
            ex = load.executar(entrada.fonte, entrada.nome, hash_entrada, carga)
        except Exception as erro:  # noqa: BLE001 — uma entrada com problema não deve parar as outras
            self.falhas.append(entrada.nome)
            self.stdout.write(self.style.ERROR(f"[{entrada.nome}] FALHA: {erro}"))
            return
        self.stdout.write(self.style.SUCCESS(
            f"[{entrada.nome}] gravado (execução {ex.pk}): {ex.linhas_inseridas} inseridas, "
            f"{ex.linhas_atualizadas} atualizadas, {ex.linhas_inalteradas} inalteradas, "
            f"{ex.linhas_removidas} removidas, {ex.linhas_rejeitadas} rejeitadas"
        ))

    # ------------------------------------------------------------ apoio

    def _extrair(self, entrada: fontes.Entrada):
        try:
            return extrair(entrada, settings.DATA_RAW_DIR, self.opts["atualizar_cache"])
        except ErroDownload as erro:
            raise CommandError(str(erro)) from erro

    def _relatar(self, entrada, hash_entrada, resultado):
        f = resultado.fatos
        self.stdout.write(f"[{entrada.nome}] sha256 {hash_entrada[:12]}… {resultado.resumo()}")
        if f.empty:
            return
        por_indicador = f.groupby("indicador").agg(
            anos=("ano", lambda s: f"{s.min()}–{s.max()}"),
            municipios=("municipio_id", "nunique"),
            fatos=("valor", "size"),
            estimados=("estimado", "sum"),
        )
        for indicador, linha in por_indicador.iterrows():
            self.stdout.write(
                f"    {indicador:24s} anos {linha.anos:9s} {linha.municipios:3d} municípios "
                f"{linha.fatos:6d} fatos {int(linha.estimados):5d} estimados"
            )
        if resultado.rejeitados:
            motivos = Counter(r["motivo"] for r in resultado.rejeitados)
            for motivo, n in motivos.most_common():
                self.stdout.write(self.style.WARNING(f"    rejeitados: {n} × {motivo}"))
