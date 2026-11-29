"""Views de /api/municipios/."""

from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import viewsets

from .filtros import MunicipioFiltro
from .models import Municipio
from .serializers import MunicipioDetalheSerializer, MunicipioSerializer


@extend_schema_view(
    list=extend_schema(summary="Lista os municípios, com filtros por UF, mesorregião, microrregião e busca"),
    retrieve=extend_schema(summary="Um município, com a área e o valor mais recente de cada indicador"),
)
class MunicipioViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Municipio.objects.select_related("microrregiao__mesorregiao__uf").order_by("nome")
    filterset_class = MunicipioFiltro

    def get_serializer_class(self):
        if self.action == "retrieve":
            return MunicipioDetalheSerializer
        return MunicipioSerializer
