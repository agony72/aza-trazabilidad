-- 04 · Restricciones de unicidad, de dominio e índices
-- Las reglas de negocio se declaran en la base de datos, no solo en la
-- aplicación: aunque alguien opere la base por fuera, no puede romperlas.

-- Unicidad
ALTER TABLE rol            ADD CONSTRAINT rol_codigo_uq            UNIQUE (codigo);
ALTER TABLE rol            ADD CONSTRAINT rol_nombre_uq            UNIQUE (nombre);
ALTER TABLE usuario        ADD CONSTRAINT usuario_username_uq      UNIQUE (username);
ALTER TABLE receta         ADD CONSTRAINT receta_nombre_uq         UNIQUE (nombre);
ALTER TABLE version_receta ADD CONSTRAINT version_receta_numero_uq UNIQUE (receta_id, numero_version);
ALTER TABLE lote           ADD CONSTRAINT lote_codigo_uq           UNIQUE (codigo);
-- Gatillo + marca temporal identifican una ráfaga. Es lo que hace idempotente el reenvío.
ALTER TABLE batch          ADD CONSTRAINT batch_gatillo_fecha_uq   UNIQUE (numero_gatillo, fecha_hora_gatillo);
-- Un batch produce exactamente una inspección.
ALTER TABLE inspeccion     ADD CONSTRAINT inspeccion_batch_uq      UNIQUE (batch_id);
ALTER TABLE equipo_captura ADD CONSTRAINT equipo_nombre_uq         UNIQUE (nombre);
ALTER TABLE equipo_captura ADD CONSTRAINT equipo_prefijo_uq        UNIQUE (prefijo_clave);
ALTER TABLE regla_alarma   ADD CONSTRAINT regla_alarma_nombre_uq   UNIQUE (nombre);

-- Una sola versión abierta (vigente) por receta: índice único parcial.
CREATE UNIQUE INDEX version_receta_una_vigente_uq ON version_receta (receta_id) WHERE vigente_hasta IS NULL;

-- Dominio (CHECK)
ALTER TABLE rol ADD CONSTRAINT rol_codigo_ck
    CHECK (codigo IN ('OPERADOR', 'SUPERVISOR', 'ADMINISTRADOR'));

ALTER TABLE version_receta ADD CONSTRAINT version_receta_min_menor_max_ck CHECK (limite_min < limite_max);
ALTER TABLE version_receta ADD CONSTRAINT version_receta_rango_ck        CHECK (limite_min >= 0 AND limite_max <= 360);
ALTER TABLE version_receta ADD CONSTRAINT version_receta_vigencia_ck
    CHECK (vigente_hasta IS NULL OR vigente_hasta > vigente_desde);
ALTER TABLE version_receta ADD CONSTRAINT version_receta_numero_ck       CHECK (numero_version >= 0);

ALTER TABLE lote  ADD CONSTRAINT lote_fechas_ck CHECK (fecha_termino IS NULL OR fecha_termino >= fecha_inicio);
ALTER TABLE batch ADD CONSTRAINT batch_gatillo_ck CHECK (numero_gatillo >= 0);

ALTER TABLE inspeccion ADD CONSTRAINT inspeccion_angulo_rango_ck CHECK (angulo_salida >= 0 AND angulo_salida <= 360);
-- Sin ángulo solo puede quedar un batch no concluyente (la cámara no logró medir).
ALTER TABLE inspeccion ADD CONSTRAINT inspeccion_sin_angulo_no_concluyente_ck
    CHECK (angulo_salida IS NOT NULL OR estado = 'NO_CONCLUYENTE');
ALTER TABLE inspeccion ADD CONSTRAINT inspeccion_estado_ck
    CHECK (estado IN ('APROBADO', 'RECHAZADO', 'SIN_RECETA', 'NO_CONCLUYENTE'));
-- Si hubo versión de receta, los límites aplicados quedaron copiados.
ALTER TABLE inspeccion ADD CONSTRAINT inspeccion_limites_copiados_ck
    CHECK (version_receta_id IS NULL OR (limite_min_aplicado IS NOT NULL AND limite_max_aplicado IS NOT NULL));
ALTER TABLE inspeccion ADD CONSTRAINT inspeccion_confianza_ck
    CHECK (confianza_angulo IN ('', 'alta', 'media', 'baja') AND confianza_salida IN ('', 'alta', 'media', 'baja'));

ALTER TABLE regla_alarma ADD CONSTRAINT regla_alarma_parametro_ck CHECK (parametro BETWEEN 2 AND 50);
ALTER TABLE regla_alarma ADD CONSTRAINT regla_alarma_tipo_ck
    CHECK (tipo IN ('RECHAZOS_CONSECUTIVOS', 'DERIVA_SOSTENIDA', 'NO_CONCLUYENTES_CONSECUTIVOS'));
ALTER TABLE equipo_captura ADD CONSTRAINT equipo_pendientes_ck CHECK (pendientes_envio >= 0);

-- Índices (consultas frecuentes: histórico, expediente, ingesta)
CREATE INDEX usuario_rol_idx              ON usuario (rol_id);
CREATE INDEX version_receta_vigencia_idx  ON version_receta (receta_id, vigente_hasta);
CREATE INDEX lote_fecha_inicio_idx        ON lote (fecha_inicio);
CREATE INDEX batch_lote_idx               ON batch (lote_id);
CREATE INDEX inspeccion_fecha_idx         ON inspeccion (fecha_hora);
CREATE INDEX inspeccion_estado_fecha_idx  ON inspeccion (estado, fecha_hora);
CREATE INDEX inspeccion_version_idx       ON inspeccion (version_receta_id);
-- Dato semiestructurado: búsqueda por cualquier clave del metricas.json.
CREATE INDEX inspeccion_metricas_gin_idx  ON inspeccion USING GIN (metricas jsonb_path_ops);
CREATE INDEX observacion_inspeccion_idx   ON observacion (inspeccion_id);
CREATE INDEX regla_alarma_activa_idx      ON regla_alarma (activa);
CREATE INDEX evento_fecha_idx             ON evento (fecha_hora);
CREATE INDEX evento_atendido_idx          ON evento (atendido);
CREATE INDEX auditoria_entidad_fecha_idx  ON auditoria (entidad, fecha_hora);
CREATE INDEX auditoria_usuario_fecha_idx  ON auditoria (usuario_id, fecha_hora);
CREATE INDEX auditoria_accion_idx         ON auditoria (accion);

-- Índices de llaves foráneas. PostgreSQL no los crea solo y sin ellos cada
-- JOIN o validación de la FK recorre la tabla completa. Las FK que ya son la
-- primera columna de otro índice (batch_lote_idx, inspeccion_batch_uq,
-- version_receta_numero_uq, auditoria_usuario_fecha_idx) no necesitan uno propio.
CREATE INDEX version_receta_autor_idx     ON version_receta (autor_id);
CREATE INDEX lote_receta_idx              ON lote (receta_id);
CREATE INDEX lote_creado_por_idx          ON lote (creado_por_id);
CREATE INDEX inspeccion_operador_idx      ON inspeccion (operador_id);
CREATE INDEX inspeccion_equipo_idx        ON inspeccion (equipo_id);
CREATE INDEX observacion_autor_idx        ON observacion (autor_id);
CREATE INDEX evento_inspeccion_idx        ON evento (inspeccion_id);
CREATE INDEX evento_regla_idx             ON evento (regla_id);
CREATE INDEX evento_atendido_por_idx      ON evento (atendido_por_id);
