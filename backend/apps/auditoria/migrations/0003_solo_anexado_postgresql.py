from django.db import migrations

from apps.core.inmutable import solo_en_postgresql, sql_trigger_solo_anexado

CREAR, BORRAR = sql_trigger_solo_anexado("auditoria")


class Migration(migrations.Migration):
    dependencies = [("auditoria", "0002_initial")]

    operations = [migrations.RunPython(solo_en_postgresql(CREAR), solo_en_postgresql(BORRAR))]
