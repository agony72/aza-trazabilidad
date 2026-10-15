from django.db import migrations

REGLAS = [
    # Tres rechazos consecutivos generan una alerta visible.
    ("Rechazos consecutivos", "RECHAZOS_CONSECUTIVOS", 3, "ALTA"),
    # Umbrales supuestos: se confirman con la empresa.
    ("Deriva sostenida del ángulo", "DERIVA_SOSTENIDA", 5, "MEDIA"),
    ("Cámara sin medición confiable", "NO_CONCLUYENTES_CONSECUTIVOS", 3, "MEDIA"),
]


def crear(apps, schema_editor):
    ReglaAlarma = apps.get_model("alarmas", "ReglaAlarma")
    for nombre, tipo, parametro, severidad in REGLAS:
        ReglaAlarma.objects.get_or_create(
            nombre=nombre, defaults={"tipo": tipo, "parametro": parametro, "severidad": severidad}
        )


class Migration(migrations.Migration):
    dependencies = [("alarmas", "0002_initial")]

    operations = [migrations.RunPython(crear, migrations.RunPython.noop)]
