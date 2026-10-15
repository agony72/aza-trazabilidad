from django.db import migrations

ROLES = [
    ("OPERADOR", "Operador", "Consulta el resultado vigente, la tendencia y registra observaciones."),
    ("SUPERVISOR", "Supervisor", "Analiza históricos, indicadores y exporta consultas."),
    ("CALIDAD", "Calidad", "Reconstruye expedientes de lote y consulta la bitácora de auditoría."),
    ("ADMINISTRADOR", "Administrador", "Gestiona usuarios, recetas, lotes, alarmas y equipos de captura."),
]


def crear_roles(apps, schema_editor):
    Rol = apps.get_model("cuentas", "Rol")
    for codigo, nombre, descripcion in ROLES:
        Rol.objects.update_or_create(codigo=codigo, defaults={"nombre": nombre, "descripcion": descripcion})


class Migration(migrations.Migration):
    dependencies = [("cuentas", "0001_initial")]

    operations = [migrations.RunPython(crear_roles, migrations.RunPython.noop)]
