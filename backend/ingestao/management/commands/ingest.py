"""`python manage.py ingest` — ETL dos indicadores.

Exemplos:
    python manage.py ingest                         # todos os conjuntos, todos os anos
    python manage.py ingest --fonte ideb
    python manage.py ingest --fonte rendimento --ano 2023 --ano 2024
    python manage.py ingest --fonte tdi --dry-run   # só extract + transform, sem gravar

Estado no Dia 2: extract e transform prontos; a carga no banco (upsert em SQL puro) entra no Dia 3.
Até lá o comando roda sempre como --dry-run.
"""

import logging
from collections import Counter

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from ingestao import fontes
from ingestao.extract import ErroDownload, extrair
from ingestao.transform import ibge, transformar
from ingestao.transform.inep import ErroLayout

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
        conjuntos = opts["fonte"] or fontes.CONJUNTOS
        raw_dir = settings.DATA_RAW_DIR
        if not opts["dry_run"]:
            aviso = "carga no banco ainda não implementada (Dia 3): rodando como --dry-run"
            self.stdout.write(self.style.WARNING(aviso))

        # A tabela de municípios valida todos os fatos. No dry-run ela vem direto do arquivo de localidades.
        (loc_entrada,) = fontes.entradas("localidades")
        caminhos, _ = self._extrair(loc_entrada, raw_dir, opts["atualizar_cache"])
        localidades = ibge.transformar_localidades(caminhos["municipios"], caminhos["censo"])
        validos = localidades.codigos

        if "localidades" in conjuntos:
            self.stdout.write(
                f"[localidades] {len(localidades.regioes)} região, {len(localidades.ufs)} UF, "
                f"{len(localidades.mesorregioes)} mesorregiões, {len(localidades.microrregioes)} microrregiões, "
                f"{len(localidades.municipios)} municípios "
                f"({localidades.municipios['area_km2'].notna().sum()} com área), "
                f"{len(localidades.rejeitados)} rejeitados"
            )

        for conjunto in conjuntos:
            if conjunto == "localidades":
                continue
            for entrada in fontes.entradas(conjunto, opts["ano"]):
                caminhos, hash_entrada = self._extrair(entrada, raw_dir, opts["atualizar_cache"])
                try:
                    resultado = transformar(entrada, caminhos, validos)
                except ErroLayout as erro:
                    raise CommandError(f"[{entrada.nome}] layout inesperado: {erro}") from erro
                self._relatar(entrada, hash_entrada, resultado)

    def _extrair(self, entrada, raw_dir, atualizar):
        try:
            return extrair(entrada, raw_dir, atualizar)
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
