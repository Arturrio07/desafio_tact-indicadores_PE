"""Carrega o catálogo de fontes e indicadores (ver indicadores/catalogo.py)."""

from django.db import migrations


def carregar(apps, schema_editor):
    from indicadores.catalogo import aplicar_catalogo

    aplicar_catalogo(apps.get_model("indicadores", "Fonte"), apps.get_model("indicadores", "Indicador"))


class Migration(migrations.Migration):
    dependencies = [
        ("indicadores", "0002_initial"),
    ]

    operations = [
        migrations.RunPython(carregar, migrations.RunPython.noop),
    ]
