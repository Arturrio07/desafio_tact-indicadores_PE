"""Views de /api/indicadores/, /api/agregados/ e /api/ranking/.

Todas seguem o mesmo fluxo: validar os parâmetros com um serializer `Parametros*` (400 se inválidos),
chamar a consulta em `consultas.py` e serializar a resposta.
"""

from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from core.api import validar_parametros

from . import consultas
from .models import Indicador
from .serializers import (
    IndicadorSerializer,
    ParametrosAgregados,
    ParametrosRanking,
    ParametrosSerie,
    RespostaAgregadosSerializer,
    RespostaRankingSerializer,
    RespostaSerieSerializer,
)


@extend_schema_view(
    list=extend_schema(summary="Catálogo de indicadores, com o cálculo de cada um e os recortes que têm dados"),
    retrieve=extend_schema(summary="Um indicador do catálogo, pelo código (ex.: ideb)"),
)
class IndicadorViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Indicador.objects.select_related("fonte")
    serializer_class = IndicadorSerializer
    lookup_field = "codigo"
    pagination_class = None  # são poucos indicadores
    filterset_fields = ["categoria"]

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "recortes": consultas.recortes_por_indicador()}

    @extend_schema(
        summary="Série temporal do indicador em um município",
        parameters=[ParametrosSerie],
        responses=RespostaSerieSerializer,
    )
    @action(detail=True)
    def serie(self, request, codigo=None):
        indicador = self.get_object()
        parametros = validar_parametros(ParametrosSerie, request)
        municipio = parametros["municipio"]
        pontos = consultas.serie(indicador, municipio.pk, parametros.get("etapa"), parametros.get("rede"))
        resposta = {"indicador": indicador.codigo, "municipio": municipio, "pontos": pontos}
        return Response(RespostaSerieSerializer(resposta).data)


class AgregadosView(APIView):
    @extend_schema(
        summary="Indicador agregado por mesorregião, microrregião ou UF, com o método de cálculo",
        parameters=[ParametrosAgregados],
        responses=RespostaAgregadosSerializer,
    )
    def get(self, request):
        parametros = validar_parametros(ParametrosAgregados, request)
        indicador, recorte, ano = parametros["indicador"], parametros["recorte"], parametros.get("ano")
        resposta = {
            "indicador": indicador.codigo,
            "nivel": parametros["nivel"],
            "etapa": recorte.etapa,
            "rede": recorte.rede,
            "ano": ano,
            "metodo": indicador.agregacao,
            "descricao_metodo": consultas.DESCRICAO_METODO[indicador.agregacao],
            "resultados": consultas.agregar(indicador, parametros["nivel"], recorte, ano),
        }
        return Response(RespostaAgregadosSerializer(resposta).data)


class RankingView(APIView):
    @extend_schema(
        summary="Ranking dos municípios em um indicador, ano e recorte",
        parameters=[ParametrosRanking],
        responses=RespostaRankingSerializer,
    )
    def get(self, request):
        parametros = validar_parametros(ParametrosRanking, request)
        indicador, recorte = parametros["indicador"], parametros["recorte"]
        ano = parametros.get("ano") or consultas.ultimo_ano(indicador, recorte)
        ordem = parametros.get("ordem") or consultas.ordem_padrao(indicador)
        itens, total = consultas.ranking(
            indicador, recorte, ano, ordem, parametros["limite"], parametros.get("mesorregiao")
        )
        resposta = {
            "indicador": indicador.codigo,
            "ano": ano,
            "etapa": recorte.etapa,
            "rede": recorte.rede,
            "ordem": ordem,
            "total": total,
            "resultados": itens,
        }
        return Response(RespostaRankingSerializer(resposta).data)
