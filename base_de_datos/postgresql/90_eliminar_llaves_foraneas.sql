-- =============================================================================
-- 90 · Eliminación de llaves foráneas
-- Paso previo obligatorio para eliminar las tablas en cualquier orden (91).
-- IF EXISTS permite ejecutar el script más de una vez sin error.
-- =============================================================================

ALTER TABLE auditoria      DROP CONSTRAINT IF EXISTS auditoria_usuario_fk;

ALTER TABLE evento         DROP CONSTRAINT IF EXISTS evento_atendido_por_fk;
ALTER TABLE evento         DROP CONSTRAINT IF EXISTS evento_regla_fk;
ALTER TABLE evento         DROP CONSTRAINT IF EXISTS evento_inspeccion_fk;

ALTER TABLE observacion    DROP CONSTRAINT IF EXISTS observacion_autor_fk;
ALTER TABLE observacion    DROP CONSTRAINT IF EXISTS observacion_inspeccion_fk;

ALTER TABLE inspeccion     DROP CONSTRAINT IF EXISTS inspeccion_equipo_fk;
ALTER TABLE inspeccion     DROP CONSTRAINT IF EXISTS inspeccion_operador_fk;
ALTER TABLE inspeccion     DROP CONSTRAINT IF EXISTS inspeccion_version_receta_fk;
ALTER TABLE inspeccion     DROP CONSTRAINT IF EXISTS inspeccion_batch_fk;

ALTER TABLE batch          DROP CONSTRAINT IF EXISTS batch_lote_fk;

ALTER TABLE lote           DROP CONSTRAINT IF EXISTS lote_creado_por_fk;
ALTER TABLE lote           DROP CONSTRAINT IF EXISTS lote_receta_fk;

ALTER TABLE version_receta DROP CONSTRAINT IF EXISTS version_receta_autor_fk;
ALTER TABLE version_receta DROP CONSTRAINT IF EXISTS version_receta_receta_fk;

ALTER TABLE usuario        DROP CONSTRAINT IF EXISTS usuario_rol_fk;
