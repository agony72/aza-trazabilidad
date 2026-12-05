# Decisiones del proyecto

Aquí dejamos registradas las decisiones técnicas más importantes: qué elegimos, qué
descartamos y por qué. Cuando una decisión cambió algo que habíamos planteado antes,
lo indicamos.

## 1. Base de datos: PostgreSQL

Al principio en el grupo se propuso usar HeidiSQL, pero HeidiSQL no es una base de
datos, es un programa para administrarlas. Sirve para MySQL, MariaDB, PostgreSQL y SQL
Server. Lo que había que decidir era el motor, así que comparamos tres opciones:

| Criterio | PostgreSQL | MySQL / MariaDB | MongoDB |
|----------|------------|-----------------|---------|
| Relaciones entre tablas y transacciones | Completas | Completas | Limitadas |
| Restricciones e índices parciales (por ejemplo, "solo una versión vigente por receta") | Sí | Restricciones desde MySQL 8.0.16, sin índices parciales | No aplica |
| Triggers que impiden editar o borrar registros | Sí | Sí, con limitaciones | No |
| Guardar el JSON de la cámara y buscar dentro de él | Sí (JSONB con índice) | Sí, con menos opciones de índice | Sí |
| Fechas con zona horaria | Sí | No en DATETIME | Sí |
| Soporte en Django | Incluido | Incluido | Paquete aparte |

Elegimos PostgreSQL porque es el único que cumple las dos cosas que más necesitamos en
una sola base: que los registros de calidad no se puedan alterar y poder guardar el
`metricas.json` completo que entrega la cámara. HeidiSQL se puede seguir usando para mirar
los datos, eligiendo "PostgreSQL (TCP/IP)" al conectarse.

El proyecto maneja tres tipos de datos:

- Estructurados: las tablas de usuarios, recetas, lotes, batches, inspecciones, etc.
- Semiestructurados: el `metricas.json` de cada batch, en una columna JSONB con índice.
  Hay ejemplos de consultas en `base_de_datos/postgresql/07_consultas_ejemplo.sql`.
- No estructurados: las imágenes de la cámara, que se guardan fuera de la base (en una
  carpeta privada del servidor) y la inspección solo guarda dónde están.

Descartamos MongoDB como base principal porque los datos son muy relacionados entre sí
(lote, batch, inspección y versión de receta) y la integridad nos importa más que la
flexibilidad. La parte flexible la cubre el JSONB.

Para desarrollar usamos PostgreSQL 18 en local (Docker usa la 16, y no dependemos de nada
que exista solo en la 18). También se puede usar SQLite para probar sin instalar nada,
pero en SQLite no existen los triggers ni el índice del JSON.

## 2. Frontend en React

En el primer planteamiento el frontend iba a ser con plantillas de Django y HTMX. Lo
cambiamos a una aplicación en React con TypeScript, que se arma con Vite y se comunica
con Django por una API.

Lo cambiamos porque en el grupo manejamos mejor JavaScript y Node, porque la pantalla de
planta se tiene que actualizar sola cada pocos segundos y mantener el último dato si se
cae la red, y porque así la API queda lista para otros usos (por ejemplo, una pantalla
grande en la línea).

Una aplicación así suele guardar un token de acceso en el navegador, y eso es un riesgo
si alguien logra inyectar código. Nosotros no lo hacemos: la sesión sigue siendo una
cookie de Django que JavaScript no puede leer, y el frontend se sirve desde la misma
dirección que la API.

## 3. Sesión de Django en vez de JWT

Un JWT guardado en el navegador queda al alcance de JavaScript y no se puede anular antes
de que venza. Con la sesión de Django, al cerrar sesión o por inactividad queda anulada en
el servidor, y el token CSRF protege todo lo que modifica datos.

La sesión se cierra a los 30 minutos sin uso o a las 8 horas aunque se esté usando (un
turno). Las consultas que la aplicación hace sola en segundo plano no cuentan como uso,
salvo la pantalla de planta: si está abierta, es porque alguien la está mirando. Así el
operador inicia sesión una vez por turno.

## 4. Módulos del backend

El diseño inicial tenía los módulos `cuentas`, `recetas`, `produccion`, `inspecciones`,
`monitoreo`, `calidad`, `alarmas`, `auditoria` y `agente_planta`. Agregamos dos más:
`captura`, para las claves de los equipos de la planta, y `core`, para lo que comparten
todos (permisos, registros que no se modifican, formato de errores). Después agregamos
`demo`, que carga los datos de demostración (ver la decisión 12).

## 5. Metodología: Crystal Clear

La decidimos como grupo y no cambia. Trabajamos en iteraciones de dos semanas y cerramos
cada una con un taller de reflexión.

## 6. Tres perfiles en vez de cuatro

En el diseño inicial había cuatro perfiles: operador, supervisor, analista de calidad y
administrador. Al armar la tabla de permisos vimos que el analista de calidad y el
supervisor podían hacer exactamente lo mismo, así que los juntamos:

| Perfil | Idea |
|--------|------|
| Operador | Solo lo necesario para decidir el siguiente batch: una pantalla, sin menú. |
| Supervisor | Ve toda la información, sin poder cambiar la configuración. Atiende alarmas y exporta. |
| Administrador | Lo mismo que el supervisor, y además configura lo que usan los otros dos. |

Si alguien tenía el perfil de calidad, la migración `cuentas/0003_tres_perfiles` lo pasa
a supervisor. Los permisos están en `backend/apps/core/permisos.py` y se prueban ruta por
ruta y perfil por perfil.

## 7. El ángulo se mide en un plato circular

Al revisar el código del sistema actual de la cámara ([ver análisis](INGENIERIA_INVERSA.md))
encontramos tres cosas que habíamos supuesto mal:

- El ángulo se mide con el 0° arriba y en sentido horario. El dial del sistema web usa esa
  misma convención.
- El sistema marca como "óptimo" el rango de 0° a 90°. Las recetas de la demo parten de
  ahí, y no de los 170° a 190° que habíamos inventado al principio.
- Como el plato es circular, 355° está a 5° del 0°, no a 355°. Todos los cálculos de
  distancia usan esa idea. Antes, con una resta normal, el resumen mostraba una desviación
  media de 38,7° cuando la real era de 18,0°.

También vimos que la cámara informa la confianza de la medición como texto (por ejemplo
`ALTA (2/3)` o `NO DETECTADO`). El sistema lo traduce a alta, media o baja, y si es baja
el resultado queda "no concluyente".

## 8. Diseño de la interfaz

La primera versión de la interfaz tenía muchas tipografías, pesos y colores, cambiaba de
tema oscuro a claro según la pantalla y mostraba demasiada información. La rehicimos con
reglas fijas, que están en la [guía de estilos](GUIA_ESTILOS.md): una sola tipografía, un
solo color para lo que se puede tocar, y verde, rojo, ámbar y gris reservados para el
resultado de una inspección. Las animaciones están solo donde algo cambia.

## 9. Ningún batch se pierde y un lote cerrado no cambia

- Si la cámara no logra medir un batch, igual se registra, sin ángulo y como "no
  concluyente". La base de datos solo permite que falte el ángulo en ese caso.
- Un lote cerrado no recibe inspecciones posteriores a su cierre, porque su expediente es
  el que se entregó. Lo que se midió antes del cierre sí entra, aunque llegue tarde.
- Si el servidor rechaza resultados porque el lote estaba mal configurado en el PC de la
  planta, el agente los guarda aparte y se pueden volver a enviar con el lote corregido.

## 10. Alarmas

- El aviso de rechazos seguidos de la pantalla de planta usa el mismo umbral que la regla
  configurada en **Configuración > Alarmas**.
- La alarma de deriva avisa cuando el ángulo se aleja del centro durante cinco batches
  seguidos y ya va en la mitad del camino hacia el límite. Si solo oscila cerca del centro
  no avisa, porque eso no anticipa un rechazo.
- Marcar una alarma como atendida lo pueden hacer el supervisor y el administrador.

## 11. El operador cambia el lote, pero no pausa el registro

Al revisar qué hace el operador en APP-AZA (ver `INGENIERIA_INVERSA.md`) vimos que en
nuestro sistema solo podía mirar. Lo más importante que le faltaba era indicar el cambio
de orden de producción: el lote en curso estaba escrito a mano en la configuración del
agente.

- El operador inicia el lote nuevo desde la pantalla de planta, eligiendo la receta. El
  lote anterior se cierra en el mismo segundo: la línea tiene un solo lote abierto.
- El agente ya no necesita saber el lote. El servidor asocia cada resultado al lote que
  estaba en curso a la hora en que se midió, así que un resultado que llega tarde por un
  corte de red queda en el lote correcto.
- El operador puede abrir cualquier batch del gráfico y ver los resultados de su turno,
  como hacía en APP-AZA con "Ver resultados".
- **No hay pausa del registro.** Si se pudiera pausar, desaparecerían batches justo cuando
  algo anda mal. Cuando la línea se detiene la cámara no dispara y no llegan datos.
  Encender o apagar la captura sigue siendo cosa de APP-AZA: el sistema web no controla
  la cámara.

## 12. Módulos en capas y señales entre ellos

Al dibujar los paquetes con las importaciones reales vimos que `core` importaba a casi
todos los demás y que `inspecciones`, `alarmas` y `calidad` se importaban entre sí. Así
un cambio en un módulo podía romper otro que no tenía nada que ver.

- Los módulos quedan en capas: cada uno importa solo a los de abajo y `core` no importa
  a ninguno.
- Cuando una capa baja tiene que avisar a una alta usamos una señal de Django. La ingesta
  avisa cada inspección nueva y el motor de alarmas la escucha; los permisos avisan un
  acceso denegado y la bitácora lo registra.
- Los datos de demostración pasan a su propio módulo, `demo`, del que nadie depende.
- `core/tests/test_arquitectura.py` falla si aparece un ciclo, si `core` importa a otro
  módulo o si alguien depende de `demo`.

## 13. Sin conexiones persistentes en el servidor de desarrollo

En la prueba de estrés con 80 usuarios PostgreSQL se quedó sin conexiones. `runserver`
atiende cada solicitud en un hilo nuevo y, con `CONN_MAX_AGE` en 60 s, cada hilo dejaba su
conexión abierta. En desarrollo usamos `CONN_MAX_AGE = 0`: cada solicitud abre y cierra la
suya. La ingesta queda un poco más lenta, pero muy bajo su meta de 500 ms. En producción se
mantiene en 60 s, porque Gunicorn trabaja con un número fijo de procesos y las conexiones
no crecen sin límite.

## 14. Imágenes en una carpeta del servidor, sin MinIO

Las imágenes se guardaban en MinIO, un servidor de archivos compatible con Amazon S3. En
octubre de 2025 MinIO dejó de publicar sus imágenes de Docker gratuitas y su edición
comunitaria quedó solo con correcciones caso a caso, así que seguir usándolo significaba
instalar una pieza sin actualizaciones de seguridad.

Cambiamos el despliegue a una carpeta privada en un volumen del servidor:

- El backend ya sabía guardar en disco: es lo mismo que se usa en desarrollo y lo cubren
  las pruebas. Cada imagen se entrega solo a un usuario con sesión y permiso.
- El respaldo de las imágenes pasa a ser copiar una carpeta, sin otra herramienta.
- Si más adelante la empresa quiere guardar las imágenes en la nube, el almacenamiento
  compatible con S3 sigue disponible con la variable `ALMACEN_EVIDENCIA=s3`, apuntando a un
  servicio que se mantenga (por ejemplo Amazon S3).

