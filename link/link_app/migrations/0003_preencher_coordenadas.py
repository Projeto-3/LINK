from django.db import migrations

from link_app.cidades import coordenadas


def preencher(apps, schema_editor):
    Projeto = apps.get_model("link_app", "Projeto")
    for p in Projeto.objects.filter(latitude__isnull=True):
        coord = coordenadas(p.cidade)
        if coord:
            p.latitude, p.longitude = coord
            p.save(update_fields=["latitude", "longitude"])


class Migration(migrations.Migration):
    dependencies = [("link_app", "0002_depoimento_alter_demanda_options_and_more")]
    operations = [migrations.RunPython(preencher, migrations.RunPython.noop)]
