"""`python manage.py snapshot` — plano B para quando o INEP ou o IBGE estão fora do ar (ver ingestao/snapshot.py).

Exemplos:
    python manage.py snapshot              # completa o banco com o que falta (nada, se a carga foi completa)
    python manage.py snapshot --forcar     # carrega o snapshot inteiro por cima do banco
    python manage.py snapshot --gerar      # grava o conteúdo atual do banco em data/snapshot/
"""

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from ingestao import snapshot


class Command(BaseCommand):
    help = "Restaura (ou gera) o snapshot dos dados já processados, em data/snapshot/."

    def add_arguments(self, parser):
        parser.add_argument("--gerar", action="store_true", help="grava o banco atual no snapshot")
        parser.add_argument("--forcar", action="store_true", help="restaura tudo, não só o que falta")

    def handle(self, *args, **opts):
        pasta = settings.DATA_SNAPSHOT_DIR
        if opts["gerar"]:
            for arquivo, linhas in snapshot.gerar(pasta).items():
                self.stdout.write(f"    {arquivo:13s} {linhas} linhas")
            self.stdout.write(self.style.SUCCESS(f"snapshot gravado em {pasta}"))
            return

        try:
            enviados = snapshot.restaurar(pasta, forcar=opts["forcar"])
        except FileNotFoundError as erro:
            raise CommandError(str(erro)) from erro
        if not enviados:
            self.stdout.write("snapshot: o banco já tem todos os indicadores, nada a restaurar")
            return
        for fonte, n in enviados.items():
            self.stdout.write(self.style.WARNING(f"snapshot: {n} fatos de {fonte} enviados ao banco (contagens acima)"))
