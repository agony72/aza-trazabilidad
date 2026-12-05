# Seguridad del sistema

En este documento está lo que hicimos en seguridad: las políticas de acceso, las
amenazas que consideramos y los estándares de código que seguimos. Para cada punto
indicamos dónde está en el código y qué prueba automática lo comprueba.

## 1. Políticas de autenticación y autorización

| # | Política | Dónde está | Prueba |
|---|----------|------------|--------|
| P1 | Cada persona entra con su propio usuario. No hay cuentas compartidas ni el PIN de cuatro dígitos que usa el sistema actual. | `apps/cuentas/models.py` | `test_autenticacion.py` |
| P2 | Las claves tienen al menos 12 caracteres, con mayúscula, minúscula, número y carácter especial. Se rechazan las claves comunes, y el sistema dice qué condición falta. | `apps/cuentas/validadores.py` | `test_politica_de_claves_indica_que_condicion_falta` |
| P3 | Las claves se guardan con Argon2id (el algoritmo que recomienda OWASP), nunca como texto y nunca en la bitácora. | `PASSWORD_HASHERS` en `config/settings/base.py` | `test_las_claves_se_guardan_con_hash_y_nunca_en_claro` |
| P4 | Después de cinco intentos fallidos, la cuenta se bloquea por 15 minutos, aunque luego se escriba la clave correcta. El bloqueo queda en la bitácora. | django-axes y `apps/cuentas/bloqueo.py` | `test_cinco_intentos_fallidos_bloquean_la_cuenta` |
| P5 | Ante cualquier error al ingresar el mensaje es el mismo, "Usuario o clave incorrectos", para no revelar qué usuarios existen. | `apps/cuentas/vistas.py` | `test_el_mensaje_de_error_no_revela_si_el_usuario_existe` |
| P6 | La sesión viaja en una cookie que JavaScript no puede leer (HttpOnly, SameSite y, en producción, Secure). Al iniciar sesión se cambia el identificador de la sesión. | `SESSION_*` en settings y `apps/cuentas/autenticacion.py` | `test_la_cookie_de_sesion_es_httponly` |
| P7 | La sesión dura como máximo 8 horas (un turno) y se cierra tras 30 minutos sin uso. Las consultas automáticas de fondo no cuentan como uso. | `apps/cuentas/middleware.py` | `test_la_sesion_dura_como_maximo_un_turno_aunque_haya_actividad`, `test_las_consultas_automaticas_no_cuentan_como_actividad` |
| P8 | Todo lo que modifica datos exige el token CSRF, incluido el inicio de sesión. | `apps/cuentas/autenticacion.py` (`exigir_csrf`) | `test_sin_token_csrf_el_inicio_de_sesion_se_rechaza` |
| P9 | Los permisos están en una sola tabla por perfil (operador, supervisor, administrador) y lo que no está permitido explícitamente se niega. | `apps/core/permisos.py` | `test_matriz_de_autorizacion` (42 combinaciones de perfil y ruta) |
| P10 | El menú muestra solo lo que cada perfil puede usar, pero quien decide de verdad es el servidor. | `frontend/src/app/navegacion.ts` | `test_matriz_de_autorizacion` |
| P11 | El PC de la planta usa su propia clave de servicio, que se puede revocar. Se guarda solo su SHA-256 y se compara en tiempo constante. Esa clave solo sirve para enviar resultados, y la sesión de una persona no sirve para enviarlos. | `apps/captura/credenciales.py` y `autenticacion.py` | `test_credencial_*`, `test_una_sesion_de_usuario_no_sirve_para_la_ingesta` |
| P12 | Quedan registrados los inicios y cierres de sesión, los intentos fallidos, los bloqueos, los accesos negados, las claves de planta rechazadas y cada consulta a la bitácora. Los usuarios no se borran, se desactivan. | `apps/auditoria/` | `test_auditoria.py`, `test_los_usuarios_no_se_borran_se_desactivan` |

## 2. Amenazas y cómo las mitigamos

| # | Amenaza (OWASP Top 10) | Ejemplo en este sistema | Qué hicimos |
|---|------------------------|-------------------------|-------------|
| A1 | Inyección SQL (A03) | Escribir `' OR 1=1 --` en un filtro del histórico | Toda consulta pasa por el ORM de Django, que separa los datos de la instrucción, y los filtros se validan antes. Prueba: `test_intentos_de_inyeccion_sql_se_rechazan_sin_tocar_la_base`. |
| A2 | Control de acceso roto (A01) | Un operador intenta entrar a `/api/v1/usuarios/` o exportar el histórico | Permisos revisados en el servidor, todo lo no permitido se niega y el intento queda registrado. |
| A3 | Adivinar claves (A07) | Probar muchas claves contra una cuenta | Bloqueo a los 5 intentos, máximo 10 intentos por minuto desde una misma IP (la IP se toma del servidor de entrada, no de una cabecera que se pueda falsificar) y Argon2id. |
| A4 | Hacerse pasar por la cámara | Enviar resultados falsos al histórico | Clave de servicio propia y revocable; cada intento rechazado queda en la bitácora. |
| A5 | Alterar un registro de calidad | Cambiar un "rechazado" por "aprobado" | Las inspecciones no se pueden modificar en ningún nivel: no hay rutas para editarlas, el modelo lo rechaza y un trigger de PostgreSQL lo bloquea. |
| A6 | XSS (A03) | Escribir `<script>` en una observación | React muestra todo como texto, el revisor de código prohíbe insertar HTML directo y la política de contenido no permite scripts en línea. |
| A7 | CSRF y clickjacking | Una página externa envía un formulario usando la sesión del usuario | Token CSRF en cada cambio, cookies SameSite y prohibición de mostrar el sistema dentro de otra página. |
| A8 | Archivos maliciosos | Un "PNG" que en realidad es otra cosa, o un nombre como `../../etc/passwd` | Las imágenes se validan con Pillow, tienen límite de tamaño, se vuelven a guardar como PNG y el nombre lo pone el servidor. Nunca se publican como archivo directo. |
| A9 | Datos expuestos (A02, A05) | Una clave subida al repositorio o tráfico sin cifrar | Las claves solo están en archivos `.env` que no se suben a Git, HTTPS obligatorio en el servidor y errores sin detalles internos. |
| A10 | Fórmulas en exportaciones | Un texto `=HYPERLINK(...)` que Excel ejecuta al abrir el CSV | Las celdas que empiezan con `=`, `+`, `-` o `@` se neutralizan. Prueba: `test_las_celdas_que_parecen_formulas_se_neutralizan`. |

## 3. Estándares de código seguro

| # | Estándar | Cómo lo aplicamos | Herramienta |
|---|----------|-------------------|-------------|
| E1 | OWASP Top 10 y ASVS como lista de revisión | Cada amenaza de la sección 2 tiene su control y su prueba | pytest |
| E2 | Validar todo lo que entra en el servidor | Los serializadores revisan tipo, largo, rango y valores permitidos. La ruta de la planta rechaza campos que no conoce | pytest |
| E3 | Claves fuera del código (12-Factor App) | `config/settings/entorno.py` y archivos `.env.example` sin valores reales | `.gitignore` |
| E4 | Errores sin detalles internos | Un solo manejador de errores; los detalles quedan en el registro con el identificador de la solicitud | `apps/core/excepciones.py` y `registro.py` |
| E5 | Revisión automática del código en cada cambio | Ruff con las reglas de seguridad de Bandit en Python y ESLint en el frontend, que prohíbe `eval` e insertar HTML directo | `ruff check`, `ruff format --check` y `npm run lint` en la integración continua; en octubre de 2026 se hizo además una revisión con SonarQube |
| E6 | Librerías con versión fija y revisadas | Versiones exactas en `requirements.txt` y `package-lock.json` | `pip-audit` y `npm audit --omit=dev` en cada pull request; `npm audit` completo a mano. En noviembre `pip-audit` encontró tres vulnerabilidades en Pillow (se actualizó a 13.0.0) y `npm audit` una en Vitest (se actualizó a 4.1.12). El 5 de diciembre `npm audit` encontró dos altas en react-router, que sí llega al navegador (se actualizó a 7.18.6). Quedan tres en herramientas de desarrollo que no llegan al servidor ni al navegador: cross-spawn (crítica, dentro de ESLint), ws (alta, dentro de jsdom, solo en las pruebas) y minimatch (moderada, dentro de typescript-eslint). Se actualizan cuando la versión que las corrige tenga dos semanas publicada, entre el 7 y el 12 de diciembre; Dependabot las propone solo con esa espera |

## 4. Datos personales (Ley N.º 21.719)

- El operador queda asociado a la inspección solo para poder rastrearla. Ningún
  indicador se calcula por persona (`test_indicadores_nunca_se_agrupan_por_persona`).
- A los 365 días se borra el nombre del operador de la inspección, pero el dato del
  proceso se mantiene (`apps/inspecciones/retencion.py`).
- Las imágenes se borran a los 90 días.

Los dos plazos son supuestos nuestros y hay que confirmarlos con la empresa.
