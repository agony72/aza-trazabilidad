# Guía de estilos

Estas son las reglas visuales que siguen todas las pantallas. Están programadas como
variables en `frontend/src/estilos/tokens.css`, así que ningún componente inventa su
propio color, tamaño de letra o espaciado.

## Ideas principales

1. **Cada perfil ve lo que necesita.** El operador tiene una sola pantalla con lo justo
   para decidir el siguiente batch. El supervisor parte en un resumen y entra al detalle
   si quiere. El administrador, además, configura.
2. **Un solo tema a la vez.** Grafito (el que viene por defecto) o claro, a elección de
   cada persona. Ninguna pantalla cambia de tema por su cuenta.
3. **El color indica estado, no decora.** Hay un solo color para lo que se puede tocar.
   El verde, rojo, ámbar y gris se usan solo para el resultado de una inspección, y
   siempre van acompañados de texto o de una forma, para quien no distingue colores.
4. **Las animaciones avisan de un cambio.** Solo se mueve lo que cambió: la aguja del
   dial, el número del ángulo, el punto nuevo del gráfico o un panel que se abre. Si el
   computador tiene activada la opción de reducir el movimiento, se respeta.

## Tipografía

Usamos solo Inter, con números de ancho fijo para que las columnas queden alineadas.

| Uso | Tamaño | Grosor |
|-----|--------|--------|
| Rótulos, notas y encabezados de tabla | 12 px | 400 a 500 |
| Tablas y texto secundario | 13 px | 400 |
| Texto normal y botones | 14 px | 400 a 500 |
| Título de una tarjeta | 16 px | 600 |
| Título de la página | 20 px | 600 |
| Cifras importantes | 28 px | 600 |
| Ángulo en la pantalla de planta | 48 px | 600 |

No usamos textos completos en mayúscula ni más de tres grosores de letra.

## Colores

| Variable | Tema grafito | Tema claro | Para qué |
|----------|--------------|------------|----------|
| `--fondo` | `#0e1013` | `#f5f6f7` | Fondo de la aplicación |
| `--superficie` | `#15181c` | `#ffffff` | Tarjetas, menú y paneles |
| `--texto` / `--texto-2` / `--texto-3` | `#e6e8eb` / `#a3aab2` / `#868e98` | `#15181c` / `#4b535d` / `#656d77` | Texto principal, secundario y tenue |
| `--acento` | `#5b9ce0` | `#1f6fb2` | Botones, selección y foco |
| `--ok` | `#3fb27f` | `#17784a` | Aprobado |
| `--mal` | `#ec5f57` | `#c1342c` | Rechazado o peligro |
| `--aviso` | `#d9a23c` | `#94620a` | No concluyente o advertencia |
| `--neutro` | `#8b939c` | `#5c6570` | Sin receta |

Todos los textos, incluso el tenue de 12 px, tienen un contraste de al menos 4,5 a 1 con
su fondo, que es lo que pide el nivel AA de WCAG 2.1. Primero lo calculamos a mano y por
eso aclaramos el gris tenue del tema grafito, que quedaba en 4,2 a 1. Ahora lo revisa una
prueba automática (`frontend/src/estilos/contraste.test.ts`) que lee los colores de
`tokens.css`; la primera vez que corrió encontró el gris tenue del tema claro en 4,37 a 1
sobre `--superficie-3`, y lo oscurecimos a `#656d77`.

## Espacios y formas

- Los espacios son múltiplos de 4 px (4, 8, 12, 16, 20, 24, 32 y 40).
- Bordes redondeados de 6 px en controles, 8 px en elementos internos y 12 px en tarjetas.
- Los controles miden 36 px de alto y las filas de las tablas, 44 px.
- En el tema grafito se usan bordes de 1 px en vez de sombras.

## Componentes

| Componente | Cómo se usa |
|------------|-------------|
| Estado de una inspección | Etiqueta con ícono, texto y color: Aprobado, Rechazado, No concluyente o Sin receta. |
| Botón principal | Uno por pantalla o ventana. La excepción es el «Guardar» que aparece en cada fila editada de una tabla. |
| Tarjeta | Título de 16 px, nota opcional de 12 px y 20 px de margen interior. |
| Tabla | Encabezado de 12 px en gris tenue y filas de 44 px. Cuando hay detalle, se abre haciendo clic en cualquier parte de la fila. |
| Panel lateral | Muestra el detalle de un registro sin perder la lista. Se cierra con Escape o haciendo clic afuera. |
| Ventana de diálogo | Para confirmar algo o para formularios cortos. Escape cancela. |
| Filtros | Todos en una barra y se aplican apenas cambian, sin botón «Aplicar». |
| Dial | 0° arriba y en sentido horario, igual que el sistema de la cámara. Muestra los cuadrantes, la zona de tolerancia y la aguja del color del resultado. |
| Gráfico de tendencia | Línea gris, marcas con forma distinta según el resultado (círculo, rombo o anillo), franja de tolerancia y detalle al pasar el mouse. Un batch sin medición se marca abajo y corta la línea. |

## Menú de cada perfil

| Perfil | Menú | Pantalla al entrar |
|--------|------|--------------------|
| Operador | Sin menú lateral, solo la pantalla de planta | Planta |
| Supervisor | Planta, Resumen, Histórico, Expedientes, Bitácora, Recetas y Lotes (solo consulta) | Resumen |
| Administrador | Lo mismo, más Usuarios, Alarmas y Equipos de captura, con edición | Resumen |

## Pantallas pequeñas

| Ancho de la pantalla | Qué cambia |
|----------------------|------------|
| 1024 px o más | El menú lateral queda fijo |
| De 640 a 1023 px | El menú se abre con un botón |
| Menos de 760 px | En la pantalla de planta, el dial pasa arriba de la lectura |
| Menos de 640 px | La barra superior muestra solo íconos |
