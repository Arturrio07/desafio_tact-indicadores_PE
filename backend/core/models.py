"""Hierarquia geográfica do IBGE: região → UF → mesorregião → microrregião → município.

A chave primária de todas as tabelas é o código oficial do IBGE. É o mesmo código usado pelo INEP,
pelo SIDRA e pela malha do mapa, e recarregar a hierarquia não gera ids novos.
"""

from django.db import models


class Regiao(models.Model):
    codigo_ibge = models.PositiveSmallIntegerField(primary_key=True)
    sigla = models.CharField(max_length=2, unique=True)
    nome = models.CharField(max_length=20)

    class Meta:
        db_table = "regiao"
        verbose_name = "região"
        verbose_name_plural = "regiões"
        ordering = ["codigo_ibge"]

    def __str__(self):
        return self.nome


class UF(models.Model):
    codigo_ibge = models.PositiveSmallIntegerField(primary_key=True)
    sigla = models.CharField(max_length=2, unique=True)
    nome = models.CharField(max_length=40)
    regiao = models.ForeignKey(Regiao, on_delete=models.PROTECT, related_name="ufs")

    class Meta:
        db_table = "uf"
        verbose_name = "UF"
        verbose_name_plural = "UFs"
        ordering = ["sigla"]

    def __str__(self):
        return self.sigla


class Mesorregiao(models.Model):
    codigo_ibge = models.PositiveIntegerField(primary_key=True)
    nome = models.CharField(max_length=80)
    uf = models.ForeignKey(UF, on_delete=models.PROTECT, related_name="mesorregioes")

    class Meta:
        db_table = "mesorregiao"
        verbose_name = "mesorregião"
        verbose_name_plural = "mesorregiões"
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class Microrregiao(models.Model):
    codigo_ibge = models.PositiveIntegerField(primary_key=True)
    nome = models.CharField(max_length=80)
    mesorregiao = models.ForeignKey(Mesorregiao, on_delete=models.PROTECT, related_name="microrregioes")

    class Meta:
        db_table = "microrregiao"
        verbose_name = "microrregião"
        verbose_name_plural = "microrregiões"
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class Municipio(models.Model):
    codigo_ibge = models.PositiveIntegerField(primary_key=True, help_text="Código IBGE de 7 dígitos")
    nome = models.CharField(max_length=80)
    microrregiao = models.ForeignKey(Microrregiao, on_delete=models.PROTECT, related_name="municipios")
    area_km2 = models.DecimalField(
        max_digits=10, decimal_places=3, null=True, blank=True, help_text="Área territorial (Censo 2022)"
    )

    class Meta:
        db_table = "municipio"
        verbose_name = "município"
        ordering = ["nome"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(codigo_ibge__gte=1_000_000, codigo_ibge__lte=9_999_999),
                name="municipio_codigo_7_digitos",
            ),
        ]

    def __str__(self):
        return self.nome
