from django.contrib import admin

from .models import ExecucaoETL, RegistroRejeitado


@admin.register(ExecucaoETL)
class ExecucaoETLAdmin(admin.ModelAdmin):
    list_display = [
        "iniciado_em",
        "arquivo",
        "status",
        "linhas_lidas",
        "linhas_inseridas",
        "linhas_atualizadas",
        "linhas_inalteradas",
        "linhas_removidas",
        "linhas_rejeitadas",
    ]
    list_filter = ["status", "fonte"]


@admin.register(RegistroRejeitado)
class RegistroRejeitadoAdmin(admin.ModelAdmin):
    list_display = ["execucao", "linha_origem", "motivo"]
    list_filter = ["motivo"]
