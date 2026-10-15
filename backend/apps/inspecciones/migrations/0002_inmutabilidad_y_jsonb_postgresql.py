"""
Reglas que solo PostgreSQL puede imponer:

1. Trigger de inmutabilidad. Bloquea DELETE y cualquier
   UPDATE que toque columnas de medición. Las columnas de retención solo
   pueden avanzar en un sentido: uri_evidencia de NULL a valor,
   evidencia_eliminada_en de NULL a valor y operador_id de valor a NULL.
2. Índice GIN sobre `metricas` (JSONB) para consultar el metricas.json de la
   cámara por cualquiera de sus claves (dato semiestructurado).
"""

from django.db import migrations

from apps.core.inmutable import solo_en_postgresql

COLUMNAS_PROTEGIDAS = [
    "batch_id",
    "version_receta_id",
    "equipo_id",
    "fecha_hora",
    "angulo_salida",
    "confianza_angulo",
    "confianza_salida",
    "limite_min_aplicado",
    "limite_max_aplicado",
    "estado",
    "total_frames",
    "frame_angulo",
    "metricas",
    "recibida_en",
]

_CAMBIO_PROTEGIDO = " OR ".join(f"NEW.{c} IS DISTINCT FROM OLD.{c}" for c in COLUMNAS_PROTEGIDAS)

CREAR = f"""
CREATE OR REPLACE FUNCTION inspeccion_inmutable() RETURNS trigger AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'Las inspecciones no se eliminan'
            USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    IF {_CAMBIO_PROTEGIDO} THEN
        RAISE EXCEPTION 'Las inspecciones no se modifican'
            USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    IF OLD.uri_evidencia IS NOT NULL AND NEW.uri_evidencia IS DISTINCT FROM OLD.uri_evidencia THEN
        RAISE EXCEPTION 'La referencia a la evidencia solo se registra una vez'
            USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    IF OLD.evidencia_eliminada_en IS NOT NULL
       AND NEW.evidencia_eliminada_en IS DISTINCT FROM OLD.evidencia_eliminada_en THEN
        RAISE EXCEPTION 'La fecha de eliminación de la evidencia no se modifica'
            USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    IF NEW.operador_id IS NOT NULL AND NEW.operador_id IS DISTINCT FROM OLD.operador_id THEN
        RAISE EXCEPTION 'El operador de una inspección solo puede desvincularse'
            USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS inspeccion_inmutable_trg ON inspeccion;
CREATE TRIGGER inspeccion_inmutable_trg
    BEFORE UPDATE OR DELETE ON inspeccion
    FOR EACH ROW EXECUTE FUNCTION inspeccion_inmutable();

CREATE INDEX IF NOT EXISTS inspeccion_metricas_gin_idx ON inspeccion USING GIN (metricas jsonb_path_ops);
"""

BORRAR = """
DROP INDEX IF EXISTS inspeccion_metricas_gin_idx;
DROP TRIGGER IF EXISTS inspeccion_inmutable_trg ON inspeccion;
DROP FUNCTION IF EXISTS inspeccion_inmutable();
"""


class Migration(migrations.Migration):
    dependencies = [("inspecciones", "0001_initial")]

    operations = [migrations.RunPython(solo_en_postgresql(CREAR), solo_en_postgresql(BORRAR))]
