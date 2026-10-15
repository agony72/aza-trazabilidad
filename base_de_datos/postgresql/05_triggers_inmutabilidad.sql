-- =============================================================================
-- 05 · Inmutabilidad en la base de datos
--
-- La aplicación ya impide editar o borrar, pero un registro de calidad debe
-- resistir también a quien se conecta por fuera de ella. Estos triggers
-- hacen que PostgreSQL rechace la operación.
-- =============================================================================

-- ---------- Auditoría y observaciones: solo inserción ----------
CREATE OR REPLACE FUNCTION solo_anexado() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'La tabla % es de solo anexado: % no permitido', TG_TABLE_NAME, TG_OP
        USING ERRCODE = 'integrity_constraint_violation';
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER auditoria_solo_anexado_trg
    BEFORE UPDATE OR DELETE ON auditoria
    FOR EACH ROW EXECUTE FUNCTION solo_anexado();

CREATE TRIGGER observacion_solo_anexado_trg
    BEFORE UPDATE OR DELETE ON observacion
    FOR EACH ROW EXECUTE FUNCTION solo_anexado();

-- ---------- Inspección: medición inmutable; retención en un solo sentido ----------
-- Solo tres columnas pueden cambiar, y solo hacia adelante:
--   uri_evidencia           de NULL a valor (la imagen se registra una vez)
--   evidencia_eliminada_en  de NULL a valor (la política de retención la borra)
--   operador_id             de valor a NULL (vence el plazo del dato personal)
CREATE OR REPLACE FUNCTION inspeccion_inmutable() RETURNS trigger AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'Las inspecciones no se eliminan' USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    IF NEW.batch_id IS DISTINCT FROM OLD.batch_id
       OR NEW.version_receta_id IS DISTINCT FROM OLD.version_receta_id
       OR NEW.equipo_id IS DISTINCT FROM OLD.equipo_id
       OR NEW.fecha_hora IS DISTINCT FROM OLD.fecha_hora
       OR NEW.angulo_salida IS DISTINCT FROM OLD.angulo_salida
       OR NEW.confianza_angulo IS DISTINCT FROM OLD.confianza_angulo
       OR NEW.confianza_salida IS DISTINCT FROM OLD.confianza_salida
       OR NEW.limite_min_aplicado IS DISTINCT FROM OLD.limite_min_aplicado
       OR NEW.limite_max_aplicado IS DISTINCT FROM OLD.limite_max_aplicado
       OR NEW.estado IS DISTINCT FROM OLD.estado
       OR NEW.total_frames IS DISTINCT FROM OLD.total_frames
       OR NEW.frame_angulo IS DISTINCT FROM OLD.frame_angulo
       OR NEW.metricas IS DISTINCT FROM OLD.metricas
       OR NEW.recibida_en IS DISTINCT FROM OLD.recibida_en THEN
        RAISE EXCEPTION 'Las inspecciones no se modifican' USING ERRCODE = 'integrity_constraint_violation';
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

CREATE TRIGGER inspeccion_inmutable_trg
    BEFORE UPDATE OR DELETE ON inspeccion
    FOR EACH ROW EXECUTE FUNCTION inspeccion_inmutable();

-- ---------- Mínimo privilegio para el usuario de la aplicación ----------
-- La aplicación se conecta con aza_app, que no puede borrar inspecciones,
-- observaciones ni auditoría ni siquiera desactivando los triggers.
-- (Ejecutar como superusuario; requiere que el rol aza_app exista.)
-- REVOKE DELETE, TRUNCATE ON inspeccion, observacion, auditoria FROM aza_app;
-- REVOKE UPDATE ON auditoria, observacion FROM aza_app;
