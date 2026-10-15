-- =============================================================================
-- 91 · Eliminación de tablas (DESTRUCTIVO: solo para reconstruir un entorno de prueba)
-- Ejecutar después de 90. Se eliminan primero los triggers de inmutabilidad,
-- que de otro modo impedirían borrar las filas protegidas.
-- =============================================================================

DROP TRIGGER  IF EXISTS inspeccion_inmutable_trg     ON inspeccion;
DROP TRIGGER  IF EXISTS observacion_solo_anexado_trg ON observacion;
DROP TRIGGER  IF EXISTS auditoria_solo_anexado_trg   ON auditoria;
DROP FUNCTION IF EXISTS inspeccion_inmutable();
DROP FUNCTION IF EXISTS solo_anexado();

DROP TABLE IF EXISTS auditoria;
DROP TABLE IF EXISTS evento;
DROP TABLE IF EXISTS regla_alarma;
DROP TABLE IF EXISTS observacion;
DROP TABLE IF EXISTS inspeccion;
DROP TABLE IF EXISTS equipo_captura;
DROP TABLE IF EXISTS batch;
DROP TABLE IF EXISTS lote;
DROP TABLE IF EXISTS version_receta;
DROP TABLE IF EXISTS receta;
DROP TABLE IF EXISTS usuario;
DROP TABLE IF EXISTS rol;
