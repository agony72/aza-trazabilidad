-- =============================================================================
-- 07 · Consultas de ejemplo: datos estructurados y semiestructurados
--
-- Estructurado     → tablas con columnas tipadas (lote, receta, inspección).
-- Semiestructurado → columna JSONB `metricas` con el metricas.json completo de
--                    la cámara, consultable por cualquiera de sus claves.
-- No estructurado  → la imagen diagnóstica vive en MinIO/S3; la tabla guarda
--                    solo su referencia (uri_evidencia).
-- =============================================================================

-- 1. Expediente de lote: todas sus inspecciones con la tolerancia que regía
SELECT i.fecha_hora, b.numero_gatillo, i.angulo_salida, i.estado,
       i.limite_min_aplicado, i.limite_max_aplicado, v.numero_version
FROM inspeccion i
JOIN batch b ON b.id = i.batch_id
JOIN lote l  ON l.id = b.lote_id
LEFT JOIN version_receta v ON v.id = i.version_receta_id
WHERE l.codigo = 'L-SQL-001'
ORDER BY i.fecha_hora, i.id;

-- 2. Tasa de aprobación por receta en los últimos 30 días.
--    Sin receta y no concluyentes no entran en el cálculo. La desviación se mide
--    sobre el plato circular: 355° está a 5° del 0°, no a 355°.
SELECT r.nombre,
       COUNT(*) FILTER (WHERE i.estado IN ('APROBADO', 'RECHAZADO'))                    AS computables,
       ROUND(100.0 * COUNT(*) FILTER (WHERE i.estado = 'APROBADO')
             / NULLIF(COUNT(*) FILTER (WHERE i.estado IN ('APROBADO', 'RECHAZADO')), 0), 1) AS tasa_aprobacion,
       ROUND(AVG(LEAST(ABS(i.angulo_salida - (i.limite_min_aplicado + i.limite_max_aplicado) / 2),
                       360 - ABS(i.angulo_salida - (i.limite_min_aplicado + i.limite_max_aplicado) / 2)))
             FILTER (WHERE i.estado IN ('APROBADO', 'RECHAZADO')), 2)                     AS desviacion_media
FROM inspeccion i
JOIN batch b  ON b.id = i.batch_id
JOIN lote l   ON l.id = b.lote_id
JOIN receta r ON r.id = l.receta_id
WHERE i.fecha_hora >= now() - interval '30 days'
GROUP BY r.nombre
ORDER BY r.nombre;

-- 3. Semiestructurado: inspecciones donde la cámara informó baja confianza en la
--    detección de salida. Usa el índice GIN con el operador de contención @>.
SELECT i.id, i.fecha_hora, i.estado, i.metricas ->> 'exit_confidence' AS confianza_salida
FROM inspeccion i
WHERE i.metricas @> '{"exit_confidence": "baja"}';

-- 4. Semiestructurado: radio del plato detectado por método de detección,
--    leyendo valores numéricos dentro del JSON.
SELECT i.metricas ->> 'circle_method'                          AS metodo,
       COUNT(*)                                                AS inspecciones,
       ROUND(AVG((i.metricas ->> 'circle_radius')::numeric), 1) AS radio_medio_px
FROM inspeccion i
WHERE i.metricas ? 'circle_radius'
GROUP BY i.metricas ->> 'circle_method';

-- 5. Semiestructurado: claves presentes en los metricas.json recibidos. Si la
--    cámara empieza a enviar un campo nuevo, aparece aquí sin cambiar el esquema.
SELECT clave, COUNT(*) AS veces
FROM inspeccion i, jsonb_object_keys(i.metricas) AS clave
GROUP BY clave
ORDER BY veces DESC;

-- 6. Reenvío idempotente: este INSERT falla por la restricción única
--    batch_gatillo_fecha_uq si el gatillo ya fue registrado. Descomentar para probar.
-- INSERT INTO batch (lote_id, numero_gatillo, fecha_hora_gatillo)
-- SELECT lote_id, numero_gatillo, fecha_hora_gatillo FROM batch WHERE numero_gatillo = 1001;

-- 7. Inmutabilidad: este UPDATE es rechazado por el trigger. Descomentar para probar.
-- UPDATE inspeccion SET estado = 'APROBADO' WHERE estado = 'NO_CONCLUYENTE';

-- 8. Plan de ejecución del histórico filtrado: debe usar los índices de fecha y estado.
EXPLAIN ANALYZE
SELECT i.id, i.fecha_hora, i.angulo_salida, i.estado
FROM inspeccion i
WHERE i.fecha_hora >= now() - interval '7 days' AND i.estado = 'RECHAZADO'
ORDER BY i.fecha_hora DESC
LIMIT 25;
