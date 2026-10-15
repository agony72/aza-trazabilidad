-- =============================================================================
-- 06 · Datos de prueba mínimos (SIMULADOS: no son registros reales de Aceros AZA)
-- Las tolerancias son ilustrativas: la tabla de recetas de la planta está vacía.
-- Se toma como base el rango «óptimo» de 0° a 90° que marca el sistema de captura.
-- Para un escenario completo (un mes de inspecciones, evidencia, alarmas) use:
--     python manage.py poblar_demo --reiniciar
-- =============================================================================

BEGIN;

INSERT INTO rol (codigo, nombre, descripcion) VALUES
    ('OPERADOR',      'Operador',      'Ve el resultado vigente en planta, la tendencia y registra observaciones.'),
    ('SUPERVISOR',    'Supervisor',    'Consulta toda la información: resumen, histórico, expedientes, bitácora, recetas y lotes.'),
    ('ADMINISTRADOR', 'Administrador', 'Todo lo del supervisor, y además configura usuarios, recetas, lotes, alarmas y equipos.');

-- Las claves de usuario se crean desde la aplicación (Argon2id). Este hash es
-- un marcador inválido: la cuenta queda sin poder ingresar hasta que el
-- administrador le asigne una clave.
INSERT INTO usuario (password, username, nombre, rol_id)
SELECT '!sin-clave-asignada', 'admin.sql', 'Administración (carga SQL)', id FROM rol WHERE codigo = 'ADMINISTRADOR';

INSERT INTO receta (nombre, descripcion) VALUES
    ('SAE 1008 5,5 mm', 'Alambrón de bajo carbono, diámetro 5,5 mm'),
    ('SAE 1018 6,5 mm', 'Alambrón de bajo carbono, diámetro 6,5 mm');

INSERT INTO version_receta (receta_id, numero_version, limite_min, limite_max, vigente_desde, vigente_hasta, autor_id)
SELECT r.id, 1, 0, 90, now() - interval '60 days', now() - interval '10 days', u.id
FROM receta r, usuario u WHERE r.nombre = 'SAE 1008 5,5 mm' AND u.username = 'admin.sql';

INSERT INTO version_receta (receta_id, numero_version, limite_min, limite_max, vigente_desde, autor_id)
SELECT r.id, 2, 5, 85, now() - interval '10 days', u.id
FROM receta r, usuario u WHERE r.nombre = 'SAE 1008 5,5 mm' AND u.username = 'admin.sql';

INSERT INTO version_receta (receta_id, numero_version, limite_min, limite_max, vigente_desde, autor_id)
SELECT r.id, 1, 0, 90, now() - interval '60 days', u.id
FROM receta r, usuario u WHERE r.nombre = 'SAE 1018 6,5 mm' AND u.username = 'admin.sql';

INSERT INTO lote (codigo, receta_id, fecha_inicio)
SELECT 'L-SQL-001', id, now() - interval '20 days' FROM receta WHERE nombre = 'SAE 1008 5,5 mm';

INSERT INTO regla_alarma (nombre, tipo, parametro, severidad) VALUES
    ('Rechazos consecutivos',          'RECHAZOS_CONSECUTIVOS',        3, 'ALTA'),
    ('Deriva sostenida del ángulo',    'DERIVA_SOSTENIDA',             5, 'MEDIA'),
    ('Cámara sin medición confiable',  'NO_CONCLUYENTES_CONSECUTIVOS', 3, 'MEDIA');

-- Dos batches con su inspección: uno con la versión 1 (antes del ajuste) y
-- otro con la versión 2. El mismo ángulo de 3° entra en la versión 1 y queda
-- fuera de la 2; el segundo además llegó con baja confianza de salida, así que
-- queda no concluyente. Cada uno conserva los límites con que se
-- evaluó.
INSERT INTO batch (lote_id, numero_gatillo, fecha_hora_gatillo, turno)
SELECT id, 1001, now() - interval '15 days', 'A' FROM lote WHERE codigo = 'L-SQL-001';
INSERT INTO batch (lote_id, numero_gatillo, fecha_hora_gatillo, turno)
SELECT id, 1002, now() - interval '2 days', 'B' FROM lote WHERE codigo = 'L-SQL-001';

INSERT INTO inspeccion (batch_id, version_receta_id, fecha_hora, angulo_salida, confianza_angulo, confianza_salida,
                        limite_min_aplicado, limite_max_aplicado, estado, total_frames, frame_angulo, metricas)
SELECT b.id, v.id, b.fecha_hora_gatillo, 3.00, 'alta', 'alta', v.limite_min, v.limite_max, 'APROBADO', 130, 41,
       '{"total_frames": 130, "exit_angle_deg": 3.0, "angle_confidence": "alta", "exit_confidence": "alta",
         "circle_method": "hough", "circle_radius": 421.5, "scene": "salida_rollo"}'::jsonb
FROM batch b JOIN version_receta v ON v.numero_version = 1
JOIN receta r ON r.id = v.receta_id AND r.nombre = 'SAE 1008 5,5 mm'
WHERE b.numero_gatillo = 1001;

INSERT INTO inspeccion (batch_id, version_receta_id, fecha_hora, angulo_salida, confianza_angulo, confianza_salida,
                        limite_min_aplicado, limite_max_aplicado, estado, total_frames, frame_angulo, metricas)
SELECT b.id, v.id, b.fecha_hora_gatillo, 3.00, 'alta', 'baja', v.limite_min, v.limite_max, 'NO_CONCLUYENTE', 128, 37,
       '{"total_frames": 128, "exit_angle_deg": 3.0, "angle_confidence": "alta", "exit_confidence": "baja",
         "circle_method": "hough+kmeans", "circle_radius": 419.8, "scene": "salida_rollo"}'::jsonb
FROM batch b JOIN version_receta v ON v.numero_version = 2
JOIN receta r ON r.id = v.receta_id AND r.nombre = 'SAE 1008 5,5 mm'
WHERE b.numero_gatillo = 1002;

INSERT INTO auditoria (actor_descripcion, accion, entidad, valor_nuevo, detalle)
VALUES ('carga SQL', 'ALTA', 'datos_prueba', '{"script": "06_datos_prueba.sql"}', 'Carga inicial de datos simulados');

COMMIT;
