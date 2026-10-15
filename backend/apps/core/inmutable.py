"""
Registros que solo se agregan (inspecciones, bitácora, observaciones).

Se protegen en dos niveles: en Django, el modelo rechaza update() y delete(), y en
PostgreSQL un trigger bloquea UPDATE y DELETE aunque alguien entre directo a la base.
"""

from django.db import models


class RegistroInmutableError(Exception):
    """Se intentó modificar o borrar un registro que solo admite inserción."""


class QuerySetSoloAnexado(models.QuerySet):
    def update(self, **kwargs):
        raise RegistroInmutableError(f"Los registros de {self.model._meta.verbose_name_plural} no se modifican.")

    def delete(self):
        raise RegistroInmutableError(f"Los registros de {self.model._meta.verbose_name_plural} no se eliminan.")

    def _actualizar_campos_permitidos(self, **kwargs):
        """Salida controlada para las únicas columnas que la política permite cambiar."""
        return super().update(**kwargs)


class ModeloSoloAnexado(models.Model):
    """Modelo que se inserta una vez y no admite edición ni borrado."""

    objects = QuerySetSoloAnexado.as_manager()

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise RegistroInmutableError(f"{self._meta.verbose_name.capitalize()} ya registrado: no se modifica.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise RegistroInmutableError(f"{self._meta.verbose_name.capitalize()}: no se elimina.")


def sql_trigger_solo_anexado(tabla: str) -> tuple[str, str]:
    """SQL de PostgreSQL que bloquea UPDATE y DELETE sobre todas las filas de una tabla."""
    funcion = f"{tabla}_solo_anexado"
    crear = f"""
    CREATE OR REPLACE FUNCTION {funcion}() RETURNS trigger AS $$
    BEGIN
        RAISE EXCEPTION 'La tabla {tabla} es de solo anexado: % no permitido', TG_OP
            USING ERRCODE = 'integrity_constraint_violation';
    END;
    $$ LANGUAGE plpgsql;

    DROP TRIGGER IF EXISTS {funcion}_trg ON {tabla};
    CREATE TRIGGER {funcion}_trg
        BEFORE UPDATE OR DELETE ON {tabla}
        FOR EACH ROW EXECUTE FUNCTION {funcion}();
    """
    borrar = f"""
    DROP TRIGGER IF EXISTS {funcion}_trg ON {tabla};
    DROP FUNCTION IF EXISTS {funcion}();
    """
    return crear, borrar


def solo_en_postgresql(sql: str):
    """Envuelve SQL para que una migración RunPython lo ejecute solo en PostgreSQL."""

    def _ejecutar(apps, schema_editor):
        if schema_editor.connection.vendor == "postgresql":
            # Sin parámetros: el SQL de los triggers usa «%» de PL/pgSQL, no marcadores de psycopg.
            schema_editor.execute(sql, params=None)

    return _ejecutar
