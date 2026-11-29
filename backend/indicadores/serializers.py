"""Serializers da API de indicadores.

Dois tipos:
- `Parametros*` validam a query string (erro vira 400 no formato único) e documentam os parâmetros no Swagger;
- os demais descrevem as respostas.
"""

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from core.models import Municipio
from core.serializers import MunicipioResumoSerializer, campo_valor

from . import consultas
from .consultas import Recorte
from .models import Etapa, FatoIndicador, Fonte, Indicador, Rede

# ---------------------------------------------------------------- parâmetros


class ParametrosRecorte(serializers.Serializer):
    """Indicador + recorte. Sem `etapa`/`rede`, usa o único valor que o indicador tem ou, na rede, PUBLICA."""

    indicador = serializers.SlugRelatedField(
        slug_field="codigo",
        queryset=Indicador.objects.all(),
        help_text="Código do indicador (ex.: ideb)",
        error_messages={"does_not_exist": "indicador inexistente: {value}"},
    )
    etapa = serializers.ChoiceField(
        choices=Etapa.choices, required=False, help_text="Obrigatória quando o indicador tem mais de uma etapa"
    )
    rede = serializers.ChoiceField(
        choices=Rede.choices,
        required=False,
        help_text="Padrão: PUBLICA, a rede comum a todos os indicadores do INEP; TOTAL nos do IBGE",
    )

    def validate(self, dados):
        indicador = dados["indicador"]
        etapas, redes = consultas.etapas_e_redes(indicador)
        etapa = dados.get("etapa") or _unico(etapas)
        rede = dados.get("rede") or _rede_padrao(redes)
        if etapa is None:
            opcoes = ", ".join(sorted(etapas))
            raise serializers.ValidationError({"etapa": [f"informe a etapa de {indicador.codigo}: {opcoes}"]})
        if rede is None:
            opcoes = ", ".join(sorted(redes))
            raise serializers.ValidationError({"rede": [f"informe a rede de {indicador.codigo}: {opcoes}"]})
        dados["recorte"] = Recorte(etapa=etapa, rede=rede)
        return dados


def _unico(valores: set[str]) -> str | None:
    return next(iter(valores)) if len(valores) == 1 else None


def _rede_padrao(redes: set[str]) -> str | None:
    """A única rede do indicador (TOTAL nos do IBGE) ou, se houver várias, a pública."""
    if len(redes) == 1:
        return next(iter(redes))
    return Rede.PUBLICA.value if Rede.PUBLICA in redes else None


class ParametrosAgregados(ParametrosRecorte):
    nivel = serializers.ChoiceField(choices=list(consultas.NIVEIS), default="mesorregiao")
    ano = serializers.IntegerField(
        required=False, min_value=2000, max_value=2100, help_text="Sem ano, devolve a série de todos os anos"
    )


class ParametrosRanking(ParametrosRecorte):
    ano = serializers.IntegerField(
        required=False, min_value=2000, max_value=2100, help_text="Padrão: o último ano com dado no recorte"
    )
    ordem = serializers.ChoiceField(
        choices=["asc", "desc"],
        required=False,
        help_text="Padrão: melhores primeiro (asc quando menor é melhor, como no abandono)",
    )
    limite = serializers.IntegerField(default=10, min_value=1, max_value=500)
    mesorregiao = serializers.IntegerField(required=False, help_text="Código IBGE: ranking dentro da mesorregião")


class ParametrosSerie(serializers.Serializer):
    municipio = serializers.PrimaryKeyRelatedField(
        queryset=Municipio.objects.all(),
        help_text="Código IBGE de 7 dígitos (ex.: 2611606 = Recife)",
        error_messages={"does_not_exist": "município inexistente: {pk_value}"},
    )
    etapa = serializers.ChoiceField(choices=Etapa.choices, required=False, help_text="Sem etapa: todas")
    rede = serializers.ChoiceField(choices=Rede.choices, required=False, help_text="Sem rede: todas")


# ---------------------------------------------------------------- catálogo


class FonteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Fonte
        fields = ["sigla", "nome", "url"]


class RecorteDisponivelSerializer(serializers.Serializer):
    etapa = serializers.CharField()
    rede = serializers.CharField()
    anos = serializers.ListField(child=serializers.IntegerField())


class IndicadorSerializer(serializers.ModelSerializer):
    """Um indicador do catálogo, com `calculo` (como o valor é obtido) e os recortes que têm dados.

    Os recortes vêm do contexto (`recortes_por_indicador`), calculados uma vez para a lista inteira.
    """

    fonte = FonteSerializer()
    metodo_agregacao = serializers.CharField(source="get_agregacao_display")
    recortes = serializers.SerializerMethodField()

    class Meta:
        model = Indicador
        fields = [
            "codigo",
            "nome",
            "descricao",
            "calculo",
            "unidade",
            "categoria",
            "maior_melhor",
            "casas_decimais",
            "agregacao",
            "metodo_agregacao",
            "fonte",
            "recortes",
        ]

    @extend_schema_field(RecorteDisponivelSerializer(many=True))
    def get_recortes(self, indicador):
        recortes = self.context["recortes"].get(indicador.id, [])
        return RecorteDisponivelSerializer(recortes, many=True).data


# ---------------------------------------------------------------- valores


class PontoSerieSerializer(serializers.ModelSerializer):
    valor = campo_valor()

    class Meta:
        model = FatoIndicador
        fields = ["ano", "etapa", "rede", "valor", "estimado"]


class RespostaSerieSerializer(serializers.Serializer):
    indicador = serializers.CharField()
    municipio = MunicipioResumoSerializer()
    pontos = PontoSerieSerializer(many=True)


class AgregadoSerializer(serializers.Serializer):
    codigo_ibge = serializers.IntegerField()
    nome = serializers.CharField()
    ano = serializers.IntegerField()
    valor = campo_valor(source="agregado", help_text="Média simples ou soma, conforme `metodo`")
    minimo = campo_valor()
    maximo = campo_valor()
    municipios_com_dado = serializers.IntegerField()
    municipios_total = serializers.IntegerField()
    estimados = serializers.IntegerField(help_text="Quantos dos valores somados ou médios são estimados")


class RespostaAgregadosSerializer(serializers.Serializer):
    indicador = serializers.CharField()
    nivel = serializers.CharField()
    etapa = serializers.CharField()
    rede = serializers.CharField()
    ano = serializers.IntegerField(allow_null=True)
    metodo = serializers.CharField(help_text="MEDIA ou SOMA, conforme o catálogo do indicador")
    descricao_metodo = serializers.CharField()
    resultados = AgregadoSerializer(many=True)


class ItemRankingSerializer(serializers.ModelSerializer):
    posicao = serializers.IntegerField()
    municipio = MunicipioResumoSerializer()
    mesorregiao = serializers.CharField(source="municipio.microrregiao.mesorregiao.nome")
    valor = campo_valor()

    class Meta:
        model = FatoIndicador
        fields = ["posicao", "municipio", "mesorregiao", "valor", "estimado"]


class RespostaRankingSerializer(serializers.Serializer):
    indicador = serializers.CharField()
    ano = serializers.IntegerField(allow_null=True)
    etapa = serializers.CharField()
    rede = serializers.CharField()
    ordem = serializers.CharField()
    total = serializers.IntegerField(help_text="Municípios com dado no recorte (antes do limite)")
    resultados = ItemRankingSerializer(many=True)
