# Mantención del sistema

Acá están las tareas que mantienen el sistema funcionando después de instalarlo en la planta:
respaldos, restauración, actualizaciones, incidencias y versiones. El plan completo, con roles,
frecuencias e indicadores, está en el informe final del proyecto.

## Respaldo diario de la base

El comando `respaldar_base` hace una copia de PostgreSQL con `pg_dump` y borra las que ya no
sirven. Se guardan 7 copias diarias, la última de cada una de las 4 semanas más recientes y la
última de cada uno de los 12 meses más recientes. Si un día no hay copia, no se borra nada que
haga falta: la regla cuenta días, semanas y meses que tengan copia.

Desde `backend`:

```powershell
.venv\Scripts\python manage.py respaldar_base --carpeta D:\respaldos\aza
```

La copia se escribe primero como `.parcial` y se renombra al terminar, así una copia cortada a
la mitad nunca queda con el nombre de una buena. Necesita el cliente de PostgreSQL (`pg_dump`)
en el mismo equipo.

Para que corra solo todos los días a las 02:00 en un servidor Windows:

```powershell
schtasks /create /sc daily /st 02:00 /tn "AZA respaldo" /tr "C:\aza\backend\.venv\Scripts\python.exe C:\aza\backend\manage.py respaldar_base --carpeta D:\respaldos\aza"
```

Con Docker no hace falta programarlo: el servicio `respaldo` de `docker-compose.yml` corre el
mismo comando todos los días a las 02:00 y guarda las copias en el volumen `respaldos`. Igual
que el resto del despliegue con contenedores, está pendiente de probar.

Además de la copia en el servidor, la carpeta de respaldos se copia a un disco externo y a un
segundo equipo de TI (tres copias, en dos medios y una fuera de la sala de servidores).

Las imágenes de evidencia no van en `pg_dump`: viven en la carpeta `almacen_privado` (con
Docker, en el volumen `evidencia`). Todos los domingos se copia esa carpeta al mismo disco
externo; como la retención borra las imágenes de más de 90 días, la copia nunca crece sin
límite.

## Prueba de restauración (una vez al mes)

Un respaldo que nunca se restauró no sirve de nada. Una vez al mes se restaura la última copia
en una base aparte y se compara la cantidad de filas de cada tabla:

```powershell
createdb -U aza_app aza_restaurada
pg_restore -U aza_app -d aza_restaurada D:\respaldos\aza\aza_2026-12-05_0200.dump
```

Después se cuentan las filas de `inspeccion`, `batch`, `lote` y `auditoria` en las dos bases.
Si coinciden, se anota la fecha y el tiempo que tomó, y se borra `aza_restaurada`. La meta es
volver a operar en menos de 4 horas desde el último respaldo.

## Actualizaciones de librerías

Dependabot (`.github/dependabot.yml`) revisa cada lunes si hay versiones nuevas y abre pull
requests: uno con los cambios menores juntos y uno por cada cambio mayor. Solo propone versiones
que llevan al menos 14 días publicadas, porque un paquete comprometido suele detectarse en esos
primeros días; las correcciones de seguridad no esperan. Cada uno pasa por la
integración continua como cualquier otro cambio. Django se queda en la versión LTS; pasar a la
siguiente LTS se planifica aparte.

Fechas de fin de soporte que hay que tener presentes:

| Pieza | Versión | Fin de soporte |
|-------|---------|----------------|
| Node.js (solo para compilar el frontend) | 22 | 30 de abril de 2027 |
| Django | 5.2 LTS | abril de 2028 |
| PostgreSQL | 16 | 9 de noviembre de 2028 |
| Python | 3.13 (desarrollo, integración continua e imagen Docker) | octubre de 2029 |

## Capacidad de ingesta

El servidor acepta hasta 600 resultados por minuto desde cada equipo de captura (variable
`THROTTLE_INGESTA`), es decir, 10 por segundo. Hoy la planta envía uno por batch. Si una línea
nueva o un cambio de ritmo acerca el envío a ese límite, se sube la variable junto con los
procesos de Gunicorn; si no, el servidor responde que espere y el agente reintenta, sin perder
nada, pero con atraso.

## Incidencias

Los errores se reportan con el formulario **Incidencia** de GitHub, que pide la severidad:

| Severidad | Qué significa | Plazo |
|-----------|---------------|-------|
| Alta | No se puede registrar, se pierde un dato o hay un problema de seguridad | Atención en 2 horas y corrección en 24 horas |
| Media | Algo no funciona, pero se puede seguir trabajando | 5 días hábiles |
| Baja | Detalle de presentación | Versión mensual siguiente |

Cada corrección parte con una prueba que reproduce el error, va en una rama `fix/` y entra a
`main` con un pull request.

## Versiones

Las versiones se numeran como `1.2.3`: el último número sube con una corrección, el del medio
con una mejora y el primero con un cambio que obliga a migrar datos o a actualizar el agente de
planta. Antes de instalar una versión se respalda la base, y se instala en el cambio de turno.
