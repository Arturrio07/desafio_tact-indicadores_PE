"""`python manage.py ingest` — ETL dos indicadores.

Exemplos:
    python manage.py ingest                         # todos os conjuntos, todos os anos
    python manage.py ingest --fonte ideb
    python manage.py ingest --fonte rendimento --ano 2023 --ano 2024
    python manage.py ingest --fonte tdi --dry-run   # só extract + transform, sem gravar
    python manage.py ingest --forcar                # recarrega mesmo os arquivos que não mudaram

Ao começar, reaplica o catálogo de indicadores (indicadores/catalogo.py) no banco.
Para cada entrada (arquivo ou lote): extract → transform → load, e uma linha em `execucao_etl`.
- Entrada com o mesmo hash de uma carga bem-sucedida é pulada (IGNORADO), a menos que se use --forcar.
- Uma entrada de fatos que falha não interrompe as outras, mas o comando termina com erro, para que um
  agendador perceba. Já uma falha nas localidades interrompe tudo, porque os fatos dependem dos municípios.
"""

from collections import Counter

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from core.models import Municipio
from indicadores.catalogo import aplicar_catalogo
from indicadores.models import Fonte, Indicador
from ingestao import fontes, load
from ingestao.extract import ErroDownload, extrair
from ingestao.transform import ibge, transformar
from ingestao.transform.comum import Resultado


class Command(BaseCommand):
    help = "Baixa, limpa e carrega os indicadores do INEP e do IBGE para os municípios de PE."

    def add_arguments(self, parser):
        parser.add_argument("--fonte", action="append", choices=fontes.CONJUNTOS, help="conjunto (repetível)")
        parser.add_argument("--ano", action="append", type=int, help="ano (repetível; só arquivos anuais)")
        parser.add_argument("--dry-run", action="store_true", help="não grava nada no banco")
        parser.add_argument("--forcar", action="store_true", help="reprocessa mesmo com hash já carregado")
        parser.add_argument("--atualizar-cache", action="store_true", help="baixa de novo mesmo com cache")

    def handle(self, *args, **opts):
        self.dry_run = opts["dry_run"]
        self.forcar = opts["forcar"]
        self.atualizar_cache = opts["atualizar_cache"]

        if not self.dry_run:
            # Indicador novo em catalogo.py entra no banco aqui, sem precisar de uma migration de dados.
            aplicar_catalogo(Fonte, Indicador)

        pedidos = opts["fonte"] or fontes.CONJUNTOS
        if "localidades" in pedidos:
            try:
                self._processar_localidades()
            except CommandError:
                raise
            except Exception as erro:
                raise CommandError(f"falha nas localidades, carga interrompida: {erro}") from erro

        municipios_validos = self._municipios_validos()
        falhas = []
        for conjunto in fontes.CONJUNTOS:
            if conjunto == "localidades" or conjunto not in pedidos:
                continue
            for entrada in fontes.entradas(conjunto, opts["ano"]):
                try:
                    self._processar_fatos(entrada, municipios_validos)
                except Exception as erro:
                    falhas.append(entrada.nome)
                    self.stdout.write(self.style.ERROR(f"[{entrada.nome}] FALHA: {erro}"))

        if falhas:
            raise CommandError(f"{len(falhas)} entrada(s) falharam: {', '.join(falhas)}")

    # ------------------------------------------------------------ localidades

    def _processar_localidades(self) -> None:
        entrada, hash_entrada, localidades = self._ler_localidades()
        self.stdout.write(
            f"[{entrada.nome}] {len(localidades.mesorregioes)} mesorregiões, "
            f"{len(localidades.microrregioes)} microrregiões, {len(localidades.municipios)} municípios "
            f"({localidades.municipios['area_km2'].notna().sum()} com área), "
            f"{len(localidades.rejeitados)} rejeitados"
        )
        if self.dry_run or self._pular_se_nao_mudou(entrada, hash_entrada):
            return

        with load.execucao_registrada(entrada.fonte, entrada.nome, hash_entrada) as execucao:
            contagens = load.carregar_localidades(execucao, localidades)

        self._escrever_sucesso(entrada, execucao)
        for tabela, contagem in contagens.items():
            self.stdout.write(f"    {tabela:13s} {contagem}")

    def _ler_localidades(self) -> tuple[fontes.Entrada, str, ibge.Localidades]:
        (entrada,) = fontes.entradas("localidades")
        caminhos, hash_entrada = self._extrair(entrada)
        localidades = ibge.transformar_localidades(caminhos["municipios"], caminhos["censo"])
        return entrada, hash_entrada, localidades

    def _municipios_validos(self) -> set[int]:
        """Códigos contra os quais os fatos são validados.

        Na carga, vale a tabela `municipio` do banco (é a FK dos fatos). No dry-run, que não depende do banco,
        vale o arquivo de localidades.
        """
        if self.dry_run:
            _, _, localidades = self._ler_localidades()
            return localidades.codigos
        codigos = set(Municipio.objects.values_list("codigo_ibge", flat=True))
        if not codigos:
            raise CommandError("tabela de municípios vazia: rode antes `manage.py ingest --fonte localidades`")
        return codigos

    # ------------------------------------------------------------ fatos

    def _processar_fatos(self, entrada: fontes.Entrada, municipios_validos: set[int]) -> None:
        caminhos, hash_entrada = self._extrair(entrada)

        if self.dry_run:
            self._escrever_transform(entrada, hash_entrada, transformar(entrada, caminhos, municipios_validos))
            return
        if self._pular_se_nao_mudou(entrada, hash_entrada):
            return

        # o transform roda dentro da execução para que um erro de layout também fique registrado como FALHA
        with load.execucao_registrada(entrada.fonte, entrada.nome, hash_entrada) as execucao:
            resultado = transformar(entrada, caminhos, municipios_validos)
            self._escrever_transform(entrada, hash_entrada, resultado)
            load.carregar_fatos(execucao, resultado, entrada.anos_escopo)

        self._escrever_sucesso(entrada, execucao)

    # ------------------------------------------------------------ apoio

    def _extrair(self, entrada: fontes.Entrada):
        try:
            return extrair(entrada, settings.DATA_RAW_DIR, self.atualizar_cache)
        except ErroDownload as erro:
            if not self.dry_run:  # o dry-run não grava nada no banco, nem a falha
                load.registrar_falha_download(entrada.fonte, entrada.nome, erro)
            raise CommandError(str(erro)) from erro

    def _pular_se_nao_mudou(self, entrada: fontes.Entrada, hash_entrada: str) -> bool:
        if self.forcar or not load.ja_carregado(entrada.nome, hash_entrada):
            return False
        load.registrar_ignorado(entrada.fonte, entrada.nome, hash_entrada)
        self.stdout.write(f"[{entrada.nome}] sem mudança desde a última carga (hash {hash_entrada[:12]}…), ignorado")
        return True

    def _escrever_sucesso(self, entrada: fontes.Entrada, execucao) -> None:
        self.stdout.write(
            self.style.SUCCESS(
                f"[{entrada.nome}] gravado (execução {execucao.pk}): {execucao.linhas_inseridas} inseridas, "
                f"{execucao.linhas_atualizadas} atualizadas, {execucao.linhas_inalteradas} inalteradas, "
                f"{execucao.linhas_removidas} removidas, {execucao.linhas_rejeitadas} rejeitadas"
            )
        )

    def _escrever_transform(self, entrada: fontes.Entrada, hash_entrada: str, resultado: Resultado) -> None:
        """Resumo da limpeza: totais da entrada e, por indicador, anos, municípios e fatos."""
        self.stdout.write(f"[{entrada.nome}] sha256 {hash_entrada[:12]}… {resultado.resumo()}")
        fatos = resultado.fatos
        if fatos.empty:
            return
        por_indicador = fatos.groupby("indicador").agg(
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
        for motivo, n in Counter(r["motivo"] for r in resultado.rejeitados).most_common():
            self.stdout.write(self.style.WARNING(f"    rejeitados: {n} × {motivo}"))
