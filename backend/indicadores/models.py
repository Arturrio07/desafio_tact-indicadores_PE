"""Catálogo de indicadores e tabela de fatos em formato longo.

Cada valor é uma linha (município × indicador × ano × etapa × rede). Um indicador novo é uma linha em
`Indicador` e uma função de transformação no ETL, sem migration. Ver docs/modelagem.md.
"""

from django.db import models


class Etapa(models.TextChoices):
    ANOS_INICIAIS = "AI", "Anos iniciais do fundamental"
    ANOS_FINAIS = "AF", "Anos finais do fundamental"
    ENSINO_MEDIO = "EM", "Ensino médio"
    GERAL = "GERAL", "Sem recorte de etapa"


class Rede(models.TextChoices):
    TOTAL = "TOTAL", "Total"
    PUBLICA = "PUBLICA", "Pública"
    MUNICIPAL = "MUNICIPAL", "Municipal"
    ESTADUAL = "ESTADUAL", "Estadual"
    FEDERAL = "FEDERAL", "Federal"
    PRIVADA = "PRIVADA", "Privada"


class Fonte(models.Model):
    sigla = models.CharField(max_length=10, unique=True)
    nome = models.CharField(max_length=120)
    url = models.URLField(blank=True)

    class Meta:
        db_table = "fonte"
        ordering = ["sigla"]

    def __str__(self):
        return self.sigla


class Indicador(models.Model):
    class Categoria(models.TextChoices):
        EDUCACAO = "educacao", "Educação"
        DEMOGRAFIA = "demografia", "Demografia"
        ECONOMIA = "economia", "Economia"

    class Agregacao(models.TextChoices):
        MEDIA = "MEDIA", "Média simples dos municípios"
        SOMA = "SOMA", "Soma dos municípios"

    codigo = models.SlugField(max_length=40, unique=True, help_text="Código estável usado pelo ETL e pela API")
    nome = models.CharField(max_length=120)
    descricao = models.TextField(blank=True)
    calculo = models.TextField(
        blank=True, help_text="Como o valor é obtido: publicado pela fonte sem recálculo, ou a fórmula aplicada no ETL"
    )
    unidade = models.CharField(max_length=20, help_text="índice, %, pessoas, R$")
    categoria = models.CharField(max_length=20, choices=Categoria.choices)
    maior_melhor = models.BooleanField(
        null=True, blank=True, help_text="Orienta cores e rankings. Nulo = neutro (população, PIB)."
    )
    agregacao = models.CharField(max_length=5, choices=Agregacao.choices, default=Agregacao.MEDIA)
    casas_decimais = models.PositiveSmallIntegerField(default=1)
    fonte = models.ForeignKey(Fonte, on_delete=models.PROTECT, related_name="indicadores")

    class Meta:
        db_table = "indicador"
        verbose_name_plural = "indicadores"
        ordering = ["categoria", "nome"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(agregacao__in=["MEDIA", "SOMA"]), name="indicador_agregacao_valida"
            ),
        ]

    def __str__(self):
        return self.nome


class FatoIndicador(models.Model):
    municipio = models.ForeignKey("core.Municipio", on_delete=models.CASCADE, related_name="fatos")
    indicador = models.ForeignKey(Indicador, on_delete=models.PROTECT, related_name="fatos")
    ano = models.PositiveSmallIntegerField()
    # Sentinelas (GERAL/TOTAL) em vez de NULL: NULL não colide em UNIQUE e quebraria a idempotência.
    etapa = models.CharField(max_length=5, choices=Etapa.choices, default=Etapa.GERAL)
    rede = models.CharField(max_length=10, choices=Rede.choices, default=Rede.TOTAL)
    # Nunca nulo: ausência na fonte = linha inexistente.
    valor = models.DecimalField(max_digits=16, decimal_places=4)
    estimado = models.BooleanField(default=False, help_text="Valor interpolado ou derivado de estimativa")
    execucao = models.ForeignKey(
        "ingestao.ExecucaoETL",
        on_delete=models.PROTECT,
        related_name="fatos",
        help_text="Última execução que inseriu ou alterou o valor",
    )
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "fato_indicador"
        verbose_name = "fato de indicador"
        verbose_name_plural = "fatos de indicador"
        constraints = [
            models.UniqueConstraint(
                fields=["municipio", "indicador", "ano", "etapa", "rede"], name="fato_indicador_chave_natural"
            ),
            models.CheckConstraint(condition=models.Q(ano__gte=2000, ano__lte=2100), name="fato_ano_valido"),
            models.CheckConstraint(condition=models.Q(etapa__in=Etapa.values), name="fato_etapa_valida"),
            models.CheckConstraint(condition=models.Q(rede__in=Rede.values), name="fato_rede_valida"),
        ]
        indexes = [
            # mapa, ranking e agregados: "todos os municípios para indicador/ano/recorte"
            models.Index(fields=["indicador", "ano", "etapa", "rede"], name="fato_consulta_recorte"),
        ]

    def __str__(self):
        return f"{self.indicador.codigo} {self.municipio_id} {self.ano} {self.etapa}/{self.rede} = {self.valor}"
