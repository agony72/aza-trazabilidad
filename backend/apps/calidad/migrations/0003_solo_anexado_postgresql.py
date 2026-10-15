from django.db import migrations

from apps.core.inmutable import solo_en_postgresql, sql_trigger_solo_anexado

CREAR, BORRAR = sql_trigger_solo_anexado("observacion")


class Migration(migrations.Migration):
    dependencies = [("calidad", "0002_initial")]

    operations = [migrations.RunPython(solo_en_postgresql(CREAR), solo_en_postgresql(BORRAR))]
