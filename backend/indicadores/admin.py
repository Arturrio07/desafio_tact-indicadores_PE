from django.contrib import admin

from .models import FatoIndicador, Fonte, Indicador

admin.site.register(Fonte)


@admin.register(Indicador)
class IndicadorAdmin(admin.ModelAdmin):
    list_display = ["codigo", "nome", "unidade", "categoria", "maior_melhor", "agregacao", "fonte"]


@admin.register(FatoIndicador)
class FatoIndicadorAdmin(admin.ModelAdmin):
    list_display = ["municipio", "indicador", "ano", "etapa", "rede", "valor", "estimado"]
    list_filter = ["indicador", "ano", "etapa", "rede"]
    search_fields = ["municipio__nome"]
    raw_id_fields = ["municipio", "execucao"]
