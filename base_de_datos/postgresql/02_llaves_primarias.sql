-- =============================================================================
-- 02 · Llaves primarias
-- Cada tabla usa un identificador numérico simple; las claves con significado
-- de negocio (código de lote, gatillo + fecha) se declaran únicas en 04.
-- Con claves simples no hay dependencias parciales (segunda forma normal).
-- =============================================================================

ALTER TABLE rol             ADD CONSTRAINT rol_pk             PRIMARY KEY (id);
ALTER TABLE usuario         ADD CONSTRAINT usuario_pk         PRIMARY KEY (id);
ALTER TABLE receta          ADD CONSTRAINT receta_pk          PRIMARY KEY (id);
ALTER TABLE version_receta  ADD CONSTRAINT version_receta_pk  PRIMARY KEY (id);
ALTER TABLE lote            ADD CONSTRAINT lote_pk            PRIMARY KEY (id);
ALTER TABLE batch           ADD CONSTRAINT batch_pk           PRIMARY KEY (id);
ALTER TABLE equipo_captura  ADD CONSTRAINT equipo_captura_pk  PRIMARY KEY (id);
ALTER TABLE inspeccion      ADD CONSTRAINT inspeccion_pk      PRIMARY KEY (id);
ALTER TABLE observacion     ADD CONSTRAINT observacion_pk     PRIMARY KEY (id);
ALTER TABLE regla_alarma    ADD CONSTRAINT regla_alarma_pk    PRIMARY KEY (id);
ALTER TABLE evento          ADD CONSTRAINT evento_pk          PRIMARY KEY (id);
ALTER TABLE auditoria       ADD CONSTRAINT auditoria_pk       PRIMARY KEY (id);
