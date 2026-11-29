"""Serializers de /api/municipios/."""

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from indicadores import consultas
from indicadores.models import FatoIndicador

from .models import Mesorregiao, Microrregiao, Municipio

# Valores de indicador saem como número JSON, com a precisão da tabela de fatos (numeric(16,4)).
CASAS_VALOR = 4


def campo_valor(**kwargs):
    return serializers.DecimalField(max_digits=20, decimal_places=CASAS_VALOR, coerce_to_string=False, **kwargs)


class MunicipioResumoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Municipio
        fields = ["codigo_ibge", "nome"]


class MicrorregiaoResumoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Microrregiao
        fields = ["codigo_ibge", "nome"]


class MesorregiaoResumoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Mesorregiao
        fields = ["codigo_ibge", "nome"]


class MunicipioSerializer(serializers.ModelSerializer):
    microrregiao = MicrorregiaoResumoSerializer()
    mesorregiao = MesorregiaoResumoSerializer(source="microrregiao.mesorregiao")
    uf = serializers.CharField(source="microrregiao.mesorregiao.uf.sigla")

    class Meta:
        model = Municipio
        fields = ["codigo_ibge", "nome", "uf", "mesorregiao", "microrregiao"]


class ValorRecenteSerializer(serializers.ModelSerializer):
    indicador = serializers.CharField(source="indicador.codigo")
    valor = campo_valor()

    class Meta:
        model = FatoIndicador
        fields = ["indicador", "ano", "etapa", "rede", "valor", "estimado"]


class MunicipioDetalheSerializer(MunicipioSerializer):
    """O município com área e o valor mais recente de cada indicador × recorte (para a página de detalhe)."""

    area_km2 = campo_valor(allow_null=True)
    ultimos_valores = serializers.SerializerMethodField()

    class Meta(MunicipioSerializer.Meta):
        fields = [*MunicipioSerializer.Meta.fields, "area_km2", "ultimos_valores"]

    @extend_schema_field(ValorRecenteSerializer(many=True))
    def get_ultimos_valores(self, municipio):
        return ValorRecenteSerializer(consultas.ultimos_valores(municipio.pk), many=True).data
