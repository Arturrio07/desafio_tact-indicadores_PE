from django.contrib import admin

from .models import UF, Mesorregiao, Microrregiao, Municipio, Regiao

admin.site.register([Regiao, UF, Mesorregiao, Microrregiao])


@admin.register(Municipio)
class MunicipioAdmin(admin.ModelAdmin):
    list_display = ["codigo_ibge", "nome", "microrregiao", "area_km2"]
    search_fields = ["nome", "codigo_ibge"]
    list_filter = ["microrregiao__mesorregiao"]
