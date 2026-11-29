"""Filtros de /api/municipios/."""

import django_filters
from django.db.models import Q

from .models import Municipio


class MunicipioFiltro(django_filters.FilterSet):
    uf = django_filters.CharFilter(
        field_name="microrregiao__mesorregiao__uf__sigla", lookup_expr="iexact", label="Sigla da UF (ex.: PE)"
    )
    mesorregiao = django_filters.NumberFilter(
        field_name="microrregiao__mesorregiao_id", label="Código IBGE da mesorregião (ex.: 2601 = Sertão)"
    )
    microrregiao = django_filters.NumberFilter(field_name="microrregiao_id", label="Código IBGE da microrregião")
    busca = django_filters.CharFilter(
        method="filtrar_busca", label="Parte do nome, sem diferenciar acento e maiúscula, ou o início do código IBGE"
    )

    class Meta:
        model = Municipio
        fields = ["uf", "mesorregiao", "microrregiao", "busca"]

    def filtrar_busca(self, queryset, name, value):
        termo = value.strip()
        # `unaccent` (extensão do PostgreSQL, criada na migration core 0002): "sao jose" encontra "São José".
        condicao = Q(nome__unaccent__icontains=termo)
        if termo.isdigit():
            condicao |= Q(codigo_ibge__startswith=termo)
        return queryset.filter(condicao)
