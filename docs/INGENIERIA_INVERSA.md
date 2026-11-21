# Análisis del sistema actual de la cámara (APP-AZA)

Robotic Systems Chile nos entregó el código de APP-AZA, el programa que corre hoy en el
PC de la planta junto a la cámara. Lo revisamos para entender qué información produce y
qué le muestra al operador, y así diseñar el sistema web a partir de lo que ya existe.

## Qué le muestra hoy al operador

| Lo que muestra APP-AZA | Dónde está en su código | Cómo lo tomamos en el sistema web |
|------------------------|-------------------------|-----------------------------------|
| Una imagen grande con el ángulo dibujado | `ui/app.py`, función `_display_analysis_result` | El dial de la pantalla de planta, y la imagen en el detalle de cada inspección |
| Un texto con el ángulo y el número de cuadro | `ui/app.py` | El ángulo en grande, el resultado y una frase que lo explica |
| Una barra abajo con el operador, si la cámara está en operación o en espera, la temperatura y el espacio usado | `ui/app.py`, función `actualizar_barra_estado` | El indicador "Captura en línea", que siempre está visible |
| Un aviso grande de APROBADO o RECHAZADO | `ui/components.py`, clase `HMIOverlay` | La etiqueta del resultado y el borde que se ilumina cuando llega un batch nuevo |
| Un panel con los últimos 20 registros y las líneas de tolerancia | `ui/dashboard.py` | El gráfico de los últimos 20 batches con la franja de tolerancia |

## Qué hace hoy el operador en APP-AZA

Además de lo que muestra, revisamos qué acciones tiene el operador en el menú lateral
(`ui/app.py`). Cualquier usuario puede usarlas, salvo borrar, que es solo del admin.

| Acción en APP-AZA | Qué hace | Cómo queda en el sistema web |
|-------------------|----------|------------------------------|
| Ejecutar / Detener análisis | Enciende y apaga la captura de la cámara | Se queda en APP-AZA: el sistema web no controla la cámara |
| Ver resultados | Recorre los resultados anteriores con ‹ › | Detalle de cualquier batch del gráfico y lista de resultados del turno |
| Descargar | Exporta los resultados | Lo hace el supervisor, porque saca datos del sistema |
| Seleccionar directorio, analizar ráfaga guardada, abrir carpeta | Configuración de la cámara | No aplica |
| Borrar archivo o carpeta (solo admin) | Elimina ráfagas | No existe: los registros no se borran |

APP-AZA no tiene ninguna acción para indicar el lote: la columna `lote` de su base existe,
pero nunca se llena. En el sistema web el operador inicia el lote desde la pantalla de
planta cuando cambia la orden de producción.

## Cómo mide el ángulo

- El 0° está arriba y el ángulo crece en sentido horario (`_angle_endpoint` calcula
  `90 - angle`). El dial del sistema web usa la misma convención.
- La imagen divide el plato en cuatro cuadrantes y marca como "ÓPTIMO – EN RANGO" el
  tramo de 0° a 90° (`is_optimal_angle`). Las recetas de la demo usan esa tolerancia
  como base.
- Como el plato es circular, 355° está a 5° del 0°. El sistema web calcula todas las
  distancias de esa forma.

## Qué datos deja por cada batch

Por cada disparo de la cámara, APP-AZA crea una carpeta `AAAA-MM-DD/Trigger_NNNN_AAAAMMDD_HHMMSS`
con las imágenes, un `metricas.json` y la imagen de resultado. El `metricas.json` trae la
escena, el brillo de fondo, el cuadro donde se detectó la salida, la confianza de esa
detección, el círculo del plato (centro, radio y método), el cuadro del ángulo, el ángulo
y la confianza del ángulo. El sistema web guarda ese archivo completo en la inspección.

La confianza viene como texto. La de la salida puede ser `ALTA (2/3)`, `MEDIA (solo D)`,
`BAJA (solo C)` o `NO DETECTADO`, y la del ángulo `ALTA`, `MEDIA`, `SIN_SENAL`,
`SIN_CIRCULO` o `SIN_FONDO_PREVIO`. El sistema las traduce a alta, media o baja, y
cualquier detección fallida cuenta como baja.

Hay otros detalles de ese archivo que tuvimos que considerar:

- Cuando la cámara no detecta la salida o el plato, la carpeta igual se crea, pero sin
  ángulo. El sistema web registra ese batch como "no concluyente" para que no se pierda.
- El archivo puede traer el valor `NaN`, que no es JSON válido; el agente lo cambia por
  un valor vacío.
- El archivo se escribe al final del análisis, así que el agente espera a que esté
  completo antes de leerlo.
- Trae la ruta completa de la imagen en el PC de la planta; el agente solo envía el
  nombre del archivo.
- El nombre de la carpeta tiene la hora local del PC, así que el agente usa la zona
  horaria del sistema operativo, que considera el cambio de horario de verano e
  invierno. El PC de la planta usa Linux (las rutas de APP-AZA están en `/home/aza/`).

## Lo que encontramos y que coincide con nuestro diagnóstico

- En el flujo normal de captura (`workers/sequence.py`) nunca se llama a
  `procesar_analisis_industrial`, así que el resultado no se asocia a ninguna receta ni
  lote. Por eso la tabla de registros estaba vacía.
- La base local crea un usuario `admin` con PIN `1234` (`database/models.py`).
- Cuando las carpetas superan los 40 GB, se borran completas, con imágenes y métricas
  juntas (`results_retention.py`).
- El monitor web (`web/monitor.py`) transmite capturas de pantalla por la red local sin
  pedir ningún tipo de acceso.

## Cómo se conecta el sistema web

El agente de planta (`agente_planta/agente.py`, modo `vigilar`) lee las carpetas que
APP-AZA ya escribe, sin modificar su código, y envía cada resultado al servidor. Si se
corta la conexión, los guarda y los manda cuando vuelve. Recuerda qué carpetas ya envió,
así que si el PC se reinicia no repite nada, y la primera vez solo toma los batches nuevos
(con `--desde` se cargan los anteriores).

El agente no necesita saber el lote: el servidor asocia cada resultado al lote que el
operador tenía en curso a esa hora. Igual queda en el cuestionario de validación quién
decide hoy el cambio de lote en la planta y cada cuánto ocurre.
