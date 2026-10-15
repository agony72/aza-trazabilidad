-- =============================================================================
-- 03 · Llaves foráneas (integridad referencial)
-- ON DELETE RESTRICT en todas: un registro con historia asociada no se puede
-- borrar (equivale a PROTECT en Django). Usuarios, recetas y equipos se
-- desactivan; inspecciones, observaciones y auditoría no se borran nunca.
-- =============================================================================

ALTER TABLE usuario
    ADD CONSTRAINT usuario_rol_fk FOREIGN KEY (rol_id) REFERENCES rol (id) ON DELETE RESTRICT;

ALTER TABLE version_receta
    ADD CONSTRAINT version_receta_receta_fk FOREIGN KEY (receta_id) REFERENCES receta (id) ON DELETE RESTRICT,
    ADD CONSTRAINT version_receta_autor_fk  FOREIGN KEY (autor_id)  REFERENCES usuario (id) ON DELETE RESTRICT;

ALTER TABLE lote
    ADD CONSTRAINT lote_receta_fk     FOREIGN KEY (receta_id)     REFERENCES receta (id)  ON DELETE RESTRICT,
    ADD CONSTRAINT lote_creado_por_fk FOREIGN KEY (creado_por_id) REFERENCES usuario (id) ON DELETE RESTRICT;

ALTER TABLE batch
    ADD CONSTRAINT batch_lote_fk FOREIGN KEY (lote_id) REFERENCES lote (id) ON DELETE RESTRICT;

ALTER TABLE inspeccion
    ADD CONSTRAINT inspeccion_batch_fk          FOREIGN KEY (batch_id)          REFERENCES batch (id)          ON DELETE RESTRICT,
    ADD CONSTRAINT inspeccion_version_receta_fk FOREIGN KEY (version_receta_id) REFERENCES version_receta (id) ON DELETE RESTRICT,
    ADD CONSTRAINT inspeccion_operador_fk       FOREIGN KEY (operador_id)       REFERENCES usuario (id)        ON DELETE RESTRICT,
    ADD CONSTRAINT inspeccion_equipo_fk         FOREIGN KEY (equipo_id)         REFERENCES equipo_captura (id) ON DELETE RESTRICT;

ALTER TABLE observacion
    ADD CONSTRAINT observacion_inspeccion_fk FOREIGN KEY (inspeccion_id) REFERENCES inspeccion (id) ON DELETE RESTRICT,
    ADD CONSTRAINT observacion_autor_fk      FOREIGN KEY (autor_id)      REFERENCES usuario (id)    ON DELETE RESTRICT;

ALTER TABLE evento
    ADD CONSTRAINT evento_inspeccion_fk   FOREIGN KEY (inspeccion_id)   REFERENCES inspeccion (id)   ON DELETE RESTRICT,
    ADD CONSTRAINT evento_regla_fk        FOREIGN KEY (regla_id)        REFERENCES regla_alarma (id) ON DELETE RESTRICT,
    ADD CONSTRAINT evento_atendido_por_fk FOREIGN KEY (atendido_por_id) REFERENCES usuario (id)      ON DELETE RESTRICT;

ALTER TABLE auditoria
    ADD CONSTRAINT auditoria_usuario_fk FOREIGN KEY (usuario_id) REFERENCES usuario (id) ON DELETE RESTRICT;
