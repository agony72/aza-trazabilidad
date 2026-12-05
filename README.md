# AZA Trazabilidad

Sistema web para monitorear la salida del alambrón en Aceros AZA. En cada batch, la
cámara de la planta mide el ángulo de salida del rollo. El sistema recibe esa medición,
la compara con la tolerancia de la receta que se está produciendo y guarda el
resultado de forma que no se pueda modificar después. Así, para cualquier lote, se
puede saber cómo salió cada batch y con qué criterio se evaluó.

Equipo: Mauricio Contreras, Daniel del Real y Matías Sáenz.

> Los datos de demostración son simulados: no son mediciones reales de Aceros AZA.

## Qué puede hacer cada perfil

| Perfil | Qué ve y qué hace |
|--------|-------------------|
| Operador | Una sola pantalla, la de planta: el ángulo del último batch, si fue aprobado o rechazado y por qué, un dial, la tendencia de los últimos 20 batches, los resultados de su turno y un aviso si hay rechazos seguidos. Puede abrir el detalle de cualquier batch, dejar observaciones y cambiar el lote en curso cuando cambia la orden de producción. |
| Supervisor | Puede consultar todo: el resumen del día, la semana o el mes, el histórico con filtros, el detalle de cada inspección, el expediente de un lote, la bitácora, las recetas y los lotes. Atiende las alarmas y exporta a CSV. |
| Administrador | Lo mismo que el supervisor, y además configura: usuarios, recetas, lotes, alarmas y los equipos de la planta. |

## Cómo iniciarlo

Hace falta tener instalado:

- Python 3.12 o superior (<https://www.python.org>, marcando "Add python.exe to PATH").
- Node.js 20.19 o superior (<https://nodejs.org>, versión LTS).

PostgreSQL es opcional. Sin él, el sistema usa SQLite y funciona igual para probarlo.

Después:

1. Descargar el proyecto (`git clone` o el ZIP desde GitHub).
2. Hacer doble clic en `iniciar.bat`.

La primera vez instala todo lo necesario y carga datos de demostración, así que se
demora unos minutos. Las siguientes veces parte en segundos. Se abren tres ventanas
(backend, frontend y planta simulada) y el navegador en <http://localhost:5173>.
Para detener el sistema basta con cerrar esas ventanas.

Cuentas de prueba (solo existen en la demo):

| Usuario | Perfil | Clave |
|---------|--------|-------|
| `admin.aza` | Administrador | `AzaDemo-Admin#2026` |
| `supervisor.aza` | Supervisor | `AzaDemo-Superv#2026` |
| `operador.aza` | Operador | `AzaDemo-Operador#2026` |

`iniciar.bat` acepta algunas opciones si se ejecuta desde una terminal en la carpeta
del proyecto:

```powershell
.\iniciar.bat -Reiniciar
.\iniciar.bat -SinPlanta
```

`-Reiniciar` borra los datos y vuelve a cargar la demo desde cero. `-SinPlanta` no
inicia la planta simulada.

### Usar PostgreSQL

Para probar con el mismo motor que se usaría en la empresa:

1. Con PostgreSQL instalado, crear el usuario y la base desde `psql`:

   ```sql
   CREATE ROLE aza_app LOGIN CREATEDB PASSWORD 'una-clave-larga';
   CREATE DATABASE aza_trazabilidad OWNER aza_app;
   ```

2. En `backend/.env` cambiar `DB_MOTOR=sqlite` por `DB_MOTOR=postgresql` y completar
   el resto de los datos de conexión (están de ejemplo en ese mismo archivo).
3. Volver a ejecutar `iniciar.bat`. Crea las tablas y carga la demo sola.

Si PostgreSQL no está instalado como servicio de Windows (un clúster creado con
`initdb`), se agrega en `backend/.env` la línea `PG_CARPETA_DATOS=` con su carpeta de
datos, por ejemplo `%USERPROFILE%\aza-postgres\datos`. Así `iniciar.bat` lo enciende si
está apagado, y queda corriendo aunque se cierren sus ventanas. La carpeta tiene que estar
fuera de `AppData`: los programas instalados desde la Microsoft Store desvían esa carpeta
a una propia, y el clúster creado desde ellos después no aparece.

Los datos se pueden mirar con HeidiSQL o pgAdmin. Los scripts SQL equivalentes, por
si se quieren correr a mano, están en `base_de_datos/postgresql/`.

## Cómo está organizado

| Carpeta | Qué contiene |
|---------|--------------|
| `frontend/` | Lo que se ve en el navegador, hecho en React. |
| `backend/` | La API en Django: recibe los datos de la planta, aplica las reglas y guarda en la base de datos. |
| `agente_planta/` | Programa pequeño que va en el PC de la planta, al lado de la cámara. Toma cada resultado y lo envía al servidor. Si se corta internet, los guarda y los manda después. |
| `base_de_datos/postgresql/` | Scripts SQL separados: tablas, llaves, índices, triggers, datos de prueba y consultas. |
| `docs/` | Decisiones del proyecto, seguridad, guía de estilos, mantención y análisis del sistema de la cámara. |

El backend está dividido en módulos, uno por tema:

| Módulo | De qué se encarga |
|--------|-------------------|
| `core` | Lo común: permisos por perfil, registros que no se pueden modificar, formato de errores. |
| `cuentas` | Usuarios, roles, inicio de sesión, bloqueo por intentos fallidos y política de claves. |
| `recetas` | Recetas y sus versiones de tolerancia. |
| `produccion` | Lotes y batches. |
| `captura` | Los equipos de planta y sus claves de acceso. |
| `inspecciones` | Recepción de resultados, veredicto, histórico, imágenes y retención. |
| `calidad` | Observaciones y expediente de lote. |
| `alarmas` | Reglas de alarma y eventos. |
| `monitoreo` | Pantalla de planta e indicadores. |
| `auditoria` | Bitácora de acciones. |
| `demo` | Comando `poblar_demo` con los datos de demostración. |

Los módulos están en capas y cada uno depende solo de los de abajo: `core` no importa a ningún
otro, `auditoria` solo a `core`, y así hasta `monitoreo` y `calidad`, que leen de los demás.
Cuando una capa baja debe avisar a una alta se usa una señal de Django: la ingesta avisa cada
inspección nueva y `alarmas` la escucha. Los datos de demostración viven en `demo`, aparte,
porque conocen a todos los módulos.

Dentro de cada módulo, `models.py` define los datos, `servicios.py` tiene las reglas de
negocio, `serializers.py` valida lo que llega y `vistas.py` atiende las rutas de la API.
La regla que decide si un batch se aprueba está en `inspecciones/dominio.py`.

## Conectar con la planta real

En la demo, la "planta" es un simulador. En la empresa, el agente lee directamente las
carpetas que el sistema actual de la cámara (APP-AZA) ya escribe por cada batch, sin
tener que modificarlo:

1. En **Configuración > Equipos de captura** se genera la clave del PC de la planta y se
   copia en `agente_planta/.env`, junto con la dirección `https://` del servidor.
   El lote no se configura ahí: el operador lo inicia desde la pantalla de planta y el
   servidor asocia cada resultado al lote que estaba en curso a la hora en que se midió.
   El operador de cada inspección es quien inició ese lote; `AZA_OPERADOR` se deja vacío,
   salvo que la línea tenga siempre la misma persona a cargo.
2. En el PC de la planta se ejecuta
   `python agente.py vigilar --carpeta <carpeta de resultados de APP-AZA>`.
   La primera vez solo toma lo que se capture desde ese momento; con `--desde AAAA-MM-DD`
   carga también lo anterior.
3. Se deja programado para que arranque junto con el equipo.

Si la cámara no logra medir un batch, igual se registra como "no concluyente", así que
ningún batch se pierde. Si llegan resultados de un momento en que no había lote en curso,
el agente los guarda aparte y se recuperan con `python agente.py reencolar --lote CODIGO`.

## Pruebas

Desde `backend`:

```powershell
.venv\Scripts\python -m pytest --cov
```

Desde `frontend`:

```powershell
npm test
```

| Qué se probó | Resultado |
|--------------|-----------|
| Pruebas del backend (reglas, API, seguridad, permisos y triggers de la base) | 278 aprobadas sobre PostgreSQL, 88 % del código cubierto y 100 % de la regla del veredicto. Incluyen una prueba de arquitectura que falla si aparece una dependencia circular entre módulos, y las del respaldo de la base y de las tareas diarias |
| Pruebas del agente de planta (`pytest ../agente_planta`) | 12 aprobadas: cortes de red, reintentos, orden (también en el cambio de horario), duplicados, reinicio, cola llena, lectura del `.env` y avisos sin conexión o sin lote |
| Pruebas del frontend | 120 aprobadas, 49 % del código cubierto. Incluyen el contraste WCAG AA de los 66 pares de colores de la guía de estilos, el cliente de la API y pruebas de las pantallas de planta, histórico, expediente, usuarios, recetas y equipos con la API simulada |
| Volumen: histórico con 100 mil inspecciones (`pytest -m rendimiento -s`) | p95 de 145 ms sobre PostgreSQL (la meta es 2 s) |
| Carga con Locust: 10 usuarios durante 2 minutos | 0 errores; ingesta sobre 2 resultados por segundo con p95 bajo 200 ms |
| Estrés con Locust: 80 usuarios durante 3 minutos | 0 errores a unas 35 solicitudes por segundo, después de quitar las conexiones persistentes en desarrollo |
| Revisión de estilo y seguridad del código (`ruff check`, `ruff format --check`, `npm run lint`, `npm run typecheck`) | Sin observaciones |
| Vulnerabilidades conocidas en las librerías (`pip-audit -r requirements.txt`, `npm audit`) | Ninguna en Python ni en las librerías que llegan al navegador. Pillow se actualizó a 13.0.0, Vitest a 4.1.12 y react-router a 7.18.6; quedan tres en herramientas de desarrollo que esperan su corrección (ver `docs/SEGURIDAD.md`). Dependabot revisa cada lunes |
| Especificación OpenAPI (`manage.py spectacular --validate --fail-on-warn`) | Sin errores |

La documentación de la API se ve en <http://127.0.0.1:8000/api/docs/> con el sistema
corriendo. Incluye la ruta que usa la planta para enviar los resultados.

## Mantención

El respaldo diario de la base se hace con `manage.py respaldar_base --carpeta <carpeta>`, que guarda
7 copias diarias, 4 semanales y 12 mensuales. Cómo programarlo, cómo probar la restauración, las
fechas de fin de soporte de cada pieza y cómo reportar una incidencia está en `docs/MANTENCION.md`.

## Instalación en un servidor con Docker

> Pendiente de probar: la configuración está escrita, pero todavía no se ha ejecutado.

Para dejar el sistema en un servidor de la empresa está `docker-compose.yml`, que levanta
todo junto: PostgreSQL, el backend con Gunicorn, el respaldo de la base todos los días a
las 02:00, la retención todas las noches a las 03:00 y Caddy, que se encarga del certificado
HTTPS. Las imágenes quedan en un volumen privado del servidor y solo las entrega el backend a
quien tiene permiso. Los pasos serían copiar
`.env.example` como `.env`, completar las claves y ejecutar
`docker compose up -d --build`. Esta forma de instalar no carga datos de demostración.

Si se instala un servidor de pruebas aparte del de planta, se puede definir
`VITE_AVISO_ENTORNO` al compilar el frontend (por ejemplo `Servidor de pruebas`) y ese
texto aparece al pie del menú. Sin la variable no se muestra nada.

## Cómo trabajamos

Usamos Crystal Clear, la metodología que elegimos al planificar el proyecto. En el
repositorio eso se traduce en:

- `main` siempre tiene que funcionar y está protegida: nada entra sin pull request y sin la
  integración continua en verde.
- Cada integrante desarrolla y prueba su parte en su propio equipo. Cuando tiene un avance,
  se lo entrega al integrante a cargo del repositorio, que lo revisa, lo prueba y lo sube en
  una rama propia con su pull request. Por eso casi todo el historial sale de una sola cuenta.
- Una tarea está terminada cuando las pruebas pasan, cumple los criterios de aceptación de
  su historia de usuario y fue revisada antes de integrarla.
- Los mensajes de commit van en español, con el tipo de cambio y un solo tema, por ejemplo
  `fix(agente): aviso de sin conexión al iniciar`.
- Las ramas llevan un prefijo según el tipo de cambio: `feat/`, `fix/`, `perf/`,
  `refactor/`, `test/`, `docs/` o `ci/`.
- Cada pull request pasa por GitHub Actions (`.github/workflows/ci.yml`): ruff, ESLint,
  TypeScript, las pruebas del backend sobre PostgreSQL, las del agente y del frontend, la
  especificación OpenAPI y pip-audit. Si algo falla, no se fusiona.

## Supuestos

Estos valores no son datos de Aceros AZA. Los definimos nosotros para poder armar el
sistema y hay que confirmarlos con la empresa: turnos de 8 horas desde las 07:00, las
tolerancias de las recetas, cuánto tiempo se guardan las imágenes (90 días) y la
identidad del operador (365 días). La tolerancia de una receta va de un límite menor a uno
mayor entre 0° y 360°, sin cruzar el 0°, igual que en el sistema actual de la cámara. La mayoría se cambia en `backend/config/settings/base.py`;
los umbrales de las alarmas se cambian desde **Configuración > Alarmas**.
