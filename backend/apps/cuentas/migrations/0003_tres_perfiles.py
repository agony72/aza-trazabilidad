"""
Tres perfiles: operador, supervisor y administrador.

El analista de calidad tenía las mismas capacidades que el supervisor, así que se
fundió con él. Quien tuviera ese rol pasa a supervisor antes de borrarlo, para
no dejar cuentas huérfanas ni perder su trazabilidad.
"""

from django.db import migrations, models

DESCRIPCIONES = {
    "OPERADOR": ("Operador", "Ve el resultado vigente en planta, la tendencia y registra observaciones."),
    "SUPERVISOR": (
        "Supervisor",
        "Consulta toda la información: resumen, histórico, expedientes, bitácora, recetas y lotes.",
    ),
    "ADMINISTRADOR": (
        "Administrador",
        "Todo lo del supervisor, y además configura usuarios, recetas, lotes, alarmas y equipos.",
    ),
}


def fundir_calidad_en_supervisor(apps, schema_editor):
    Rol = apps.get_model("cuentas", "Rol")
    Usuario = apps.get_model("cuentas", "Usuario")
    for codigo, (nombre, descripcion) in DESCRIPCIONES.items():
        Rol.objects.filter(codigo=codigo).update(nombre=nombre, descripcion=descripcion)
    calidad = Rol.objects.filter(codigo="CALIDAD").first()
    if calidad is None:
        return
    supervisor = Rol.objects.get(codigo="SUPERVISOR")
    Usuario.objects.filter(rol=calidad).update(rol=supervisor)
    calidad.delete()


def restaurar_calidad(apps, schema_editor):
    Rol = apps.get_model("cuentas", "Rol")
    Rol.objects.get_or_create(
        codigo="CALIDAD",
        defaults={"nombre": "Calidad", "descripcion": "Reconstruye expedientes de lote y consulta la bitácora."},
    )


class Migration(migrations.Migration):
    dependencies = [("cuentas", "0002_roles_iniciales")]

    operations = [
        migrations.RunPython(fundir_calidad_en_supervisor, restaurar_calidad),
        migrations.AlterField(
            model_name="rol",
            name="codigo",
            field=models.CharField(
                choices=[
                    ("OPERADOR", "Operador de línea"),
                    ("SUPERVISOR", "Supervisor de producción"),
                    ("ADMINISTRADOR", "Administrador del sistema"),
                ],
                max_length=20,
                unique=True,
            ),
        ),
    ]
