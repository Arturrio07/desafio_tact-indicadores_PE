"""Adiciona `Indicador.calculo` (como cada valor é obtido) e reaplica o catálogo para preenchê-lo."""

from django.db import migrations, models


def carregar(apps, schema_editor):
    from indicadores.catalogo import aplicar_catalogo

    aplicar_catalogo(apps.get_model("indicadores", "Fonte"), apps.get_model("indicadores", "Indicador"))


class Migration(migrations.Migration):
    dependencies = [
        ("indicadores", "0003_catalogo"),
    ]

    operations = [
        migrations.AddField(
            model_name="indicador",
            name="calculo",
            field=models.TextField(
                blank=True,
                help_text="Como o valor é obtido: publicado pela fonte sem recálculo, ou a fórmula aplicada no ETL",
            ),
        ),
        migrations.RunPython(carregar, migrations.RunPython.noop),
    ]
