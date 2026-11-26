"""Rastreabilidade da ingestão: uma linha por arquivo processado e as linhas rejeitadas com o motivo."""

from django.db import models


class ExecucaoETL(models.Model):
    class Status(models.TextChoices):
        EM_ANDAMENTO = "EM_ANDAMENTO", "Em andamento"
        SUCESSO = "SUCESSO", "Sucesso"
        FALHA = "FALHA", "Falha"
        IGNORADO = "IGNORADO", "Ignorado (arquivo já carregado)"

    fonte = models.ForeignKey("indicadores.Fonte", on_delete=models.PROTECT, related_name="execucoes")
    arquivo = models.CharField(max_length=200)
    hash_sha256 = models.CharField(max_length=64)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.EM_ANDAMENTO)
    iniciado_em = models.DateTimeField(auto_now_add=True)
    finalizado_em = models.DateTimeField(null=True, blank=True)
    linhas_lidas = models.PositiveIntegerField(default=0)
    linhas_inseridas = models.PositiveIntegerField(default=0)
    linhas_atualizadas = models.PositiveIntegerField(default=0)
    linhas_inalteradas = models.PositiveIntegerField(default=0)
    linhas_removidas = models.PositiveIntegerField(default=0, help_text="Valores que sumiram da fonte")
    linhas_rejeitadas = models.PositiveIntegerField(default=0)
    mensagem_erro = models.TextField(blank=True)

    class Meta:
        db_table = "execucao_etl"
        verbose_name = "execução do ETL"
        verbose_name_plural = "execuções do ETL"
        ordering = ["-iniciado_em"]
        indexes = [models.Index(fields=["arquivo", "hash_sha256", "status"], name="execucao_busca_hash")]

    def __str__(self):
        return f"{self.arquivo} ({self.status})"


class RegistroRejeitado(models.Model):
    execucao = models.ForeignKey(ExecucaoETL, on_delete=models.CASCADE, related_name="rejeitados")
    linha_origem = models.PositiveIntegerField(null=True, blank=True)
    motivo = models.CharField(max_length=200)
    dados = models.JSONField(help_text="Linha original, como veio da fonte")

    class Meta:
        db_table = "registro_rejeitado"
        verbose_name = "registro rejeitado"
        verbose_name_plural = "registros rejeitados"

    def __str__(self):
        return f"linha {self.linha_origem}: {self.motivo}"
