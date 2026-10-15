"""
Genera la planificación del proyecto (metodología Crystal Clear) en tres formatos:

- Carta_Gantt_AZA.xlsx : carta Gantt diaria, dependencias, ruta crítica,
                         distribución de esfuerzo por integrante e hitos.
- Carta_Gantt_AZA.png / .svg : figura para el informe (ancho de impresión 16 cm).
- Jira_backlog_importar.csv : épicas (iteraciones) e historias/tareas para el
                              importador CSV de Jira.

El plan sigue el capítulo «Planificación del proyecto» del informe de la
Unidad II (iteración 0 desde el 28-09-2026, iteraciones de dos semanas,
revisiones de entrega el 1 y el 29 de noviembre) y agrega las tareas que exige
la pauta de la Entrega 2: Jira, SonarQube, pruebas de caja negra, navegabilidad
y carga, ronda de usabilidad con cinco usuarios, manual y video del prototipo.

Uso:  python gen_gantt.py
"""

import csv
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
from openpyxl import Workbook  # noqa: E402
from openpyxl.formatting.rule import FormulaRule  # noqa: E402
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side  # noqa: E402
from openpyxl.utils import get_column_letter  # noqa: E402
from openpyxl.worksheet.datavalidation import DataValidation  # noqa: E402

AQUI = Path(__file__).resolve().parent
INICIO, FIN = date(2026, 9, 28), date(2026, 12, 4)
HOY = date(2026, 10, 12)

MC, DR, MS, EQ = "Mauricio Contreras", "Daniel del Real", "Matías Sáenz", "Todo el equipo"
# Paleta validada con validate_palette.js (modo claro): PASS en las cinco comprobaciones.
COLOR = {MC: "#1B6FA8", DR: "#B00000", MS: "#1baf7a", EQ: "#8c8b86"}
INK, INK_2, GRILLA, SUPERFICIE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"


@dataclass
class Tarea:
    id: str
    iteracion: str
    nombre: str
    responsable: str
    entregable: str
    puntos: int
    inicio: date
    fin: date
    depende: str = ""
    critica: bool = False

    @property
    def dias(self) -> int:
        return (self.fin - self.inicio).days + 1

    @property
    def estado(self) -> str:
        if self.fin < HOY:
            return "Terminado"
        if self.inicio <= HOY:
            return "En curso"
        return "Pendiente"


def d(dia, mes):
    return date(2026, mes, dia)


IT0 = "Iteración 0 · Exploración 360°"
IT1 = "Iteración 1 · Esqueleto que camina"
IT2 = "Iteración 2 · Operación y administración"
IT3 = "Iteración 3 · Trazabilidad"
IT4 = "Iteración 4 · Análisis y estabilización"
CIE = "Cierre · Entrega y defensa"

ITERACIONES = [
    (IT0, d(28, 9), d(4, 10)),
    (IT1, d(5, 10), d(18, 10)),
    (IT2, d(19, 10), d(1, 11)),
    (IT3, d(2, 11), d(15, 11)),
    (IT4, d(16, 11), d(29, 11)),
    (CIE, d(30, 11), d(4, 12)),
]

TAREAS = [
    # Iteración 0 — exploración de 360° y planificación relámpago
    Tarea("T01", IT0, "Estudio tecnológico y repositorio GitHub", MC, "Estudio tecnológico", 0, d(28, 9), d(1, 10)),
    Tarea("T02", IT0, "Arquitectura 4+1 versión 1", MC, "Vistas 4+1", 0, d(30, 9), d(4, 10), "T01"),
    Tarea("T03", IT0, "Política de acceso y análisis de amenazas", DR, "Políticas y amenazas", 0, d(1, 10), d(4, 10),
          "T02"),
    Tarea("T04", IT0, "Modelo de datos v2 y diccionario", MS, "Modelo conceptual y lógico", 0, d(28, 9), d(2, 10),
          critica=True),
    Tarea("T05", IT0, "Guía visual y prototipo en Figma", MS, "Guía de estilos", 0, d(1, 10), d(4, 10)),
    Tarea("T06", IT0, "Plan de pruebas versión 1", MS, "Plan de pruebas", 0, d(2, 10), d(4, 10)),
    Tarea("T07", IT0, "Aprendizaje guiado de Django y React", EQ, "—", 0, d(28, 9), d(29, 9)),
    Tarea("T08", IT0, "Planificación relámpago y backlog en Jira", EQ, "Backlog y sprints", 0, d(3, 10), d(4, 10),
          "T04"),
    # Iteración 1 — 21 puntos
    Tarea("T09", IT1, "Tablas, restricciones y scripts SQL", MS, "Scripts del modelo", 0, d(5, 10), d(7, 10), "T04",
          True),
    Tarea("T10", IT1, "Simulador de resultados", MS, "CU-09", 3, d(8, 10), d(10, 10), "T09"),
    Tarea("T11", IT1, "Recepción de resultados sin duplicados", MC, "CU-06", 8, d(8, 10), d(13, 10), "T09", True),
    Tarea("T12", IT1, "Veredicto automático", MC, "CU-07", 5, d(13, 10), d(15, 10), "T11", True),
    Tarea("T13", IT1, "Inicio de sesión, claves, bloqueo y permisos", DR, "CU-01", 5, d(8, 10), d(14, 10),
          "T09, T03", True),
    Tarea("T14", IT1, "Frontend base: diseño y navegación por perfil", MS, "Prototipo v1", 0, d(10, 10), d(17, 10),
          "T05"),
    Tarea("T15", IT1, "Ronda 1 de usabilidad (5 usuarios)", MS, "Pauta de chequeo", 0, d(16, 10), d(18, 10), "T14"),
    Tarea("T16", IT1, "Taller de reflexión de la iteración 1", EQ, "Acuerdos escritos", 0, d(18, 10), d(18, 10)),
    # Iteración 2 — 24 puntos · revisión de la Entrega 1
    Tarea("T17", IT2, "Pantalla del operador con tendencia y alertas", MC, "CU-10", 8, d(19, 10), d(24, 10),
          "T12, T15", True),
    Tarea("T18", IT2, "Recetas con historial de versiones", DR, "CU-03", 8, d(19, 10), d(24, 10), "T13"),
    Tarea("T19", IT2, "Administración de usuarios y roles", DR, "CU-02", 5, d(24, 10), d(28, 10), "T13"),
    Tarea("T20", IT2, "Gestión de lotes", MS, "CU-04", 3, d(19, 10), d(21, 10), "T09"),
    Tarea("T21", IT2, "Ajustes de la ronda 1 y componentes reutilizables", MS, "Prototipo v2", 0, d(21, 10),
          d(25, 10), "T15"),
    Tarea("T22", IT2, "Revisión de código con SonarQube (caja blanca)", DR, "Informe SonarQube", 0, d(27, 10),
          d(29, 10), "T18, T19"),
    Tarea("T23", IT2, "Pruebas de caja negra, navegabilidad y carga", MS, "Informe de pruebas", 0, d(26, 10),
          d(30, 10), "T17"),
    Tarea("T24", IT2, "Manual de usuario y video del prototipo", MC, "Manual y video", 0, d(28, 10), d(31, 10),
          "T17, T21", True),
    Tarea("T25", IT2, "Taller de reflexión de la iteración 2", EQ, "Acuerdos escritos", 0, d(31, 10), d(31, 10)),
    # Iteración 3 — 24 puntos
    Tarea("T26", IT3, "Agente de planta con cola local", MC, "CU-08", 8, d(2, 11), d(8, 11), "T11"),
    Tarea("T27", IT3, "Prueba de volumen con 100 mil registros", MC, "Resultados de volumen", 0, d(9, 11), d(11, 11),
          "T10"),
    Tarea("T28", IT3, "Histórico con cinco filtros", MS, "CU-12", 5, d(2, 11), d(6, 11), "T12, T20", True),
    Tarea("T29", IT3, "Expediente de lote con tolerancias históricas", DR, "CU-13", 8, d(6, 11), d(13, 11),
          "T28, T18", True),
    Tarea("T30", IT3, "Observaciones sobre inspecciones", MS, "CU-11", 3, d(9, 11), d(11, 11), "T28"),
    Tarea("T31", IT3, "Ronda 2 de usabilidad", EQ, "Registro de cambios", 0, d(14, 11), d(15, 11), "T29"),
    # Iteración 4 — 16 puntos · revisión de la Entrega 2
    Tarea("T32", IT4, "Panel de indicadores", MS, "CU-14", 5, d(16, 11), d(20, 11), "T28"),
    Tarea("T33", IT4, "Bitácora de auditoría", MS, "CU-16", 3, d(20, 11), d(22, 11)),
    Tarea("T34", IT4, "Exportación de consultas y expedientes", MS, "CU-15", 3, d(23, 11), d(25, 11), "T28"),
    Tarea("T35", IT4, "Reglas de alarma", DR, "CU-05", 5, d(16, 11), d(20, 11)),
    Tarea("T36", IT4, "Pruebas de seguridad (OWASP ZAP) y corrección", DR, "Informe de seguridad", 0, d(21, 11),
          d(27, 11), "T29", True),
    Tarea("T37", IT4, "Rendimiento final, retención y configuración de producción", MC, "Configuración prod.", 0,
          d(16, 11), d(25, 11), "T27"),
    # Cierre
    Tarea("T38", CIE, "Despliegue en la nube y manual de instalación", MC, "Sistema publicado", 0, d(30, 11),
          d(2, 12), "T36, T37", True),
    Tarea("T39", CIE, "Ensayo de defensa cruzado", EQ, "Defensa", 0, d(3, 12), d(4, 12), "T38", True),
]

HITOS = [
    ("Fin de la exploración de 360°", d(4, 10)),
    ("Demostración del esqueleto que camina", d(18, 10)),
    ("Revisión de la Entrega 1", d(1, 11)),
    ("Demostración de trazabilidad", d(15, 11)),
    ("Revisión de la Entrega 2", d(29, 11)),
    ("Defensa final", d(4, 12)),
]


def _verificar():
    ids = {t.id for t in TAREAS}
    for t in TAREAS:
        assert t.inicio <= t.fin, t.id
        for dep in filter(None, (x.strip() for x in t.depende.split(","))):
            assert dep in ids, (t.id, dep)
            previa = next(x for x in TAREAS if x.id == dep)
            assert previa.inicio <= t.inicio, f"{t.id} empieza antes que su dependencia {dep}"
    puntos = defaultdict(int)
    for t in TAREAS:
        puntos[t.iteracion] += t.puntos
    assert puntos[IT1] == 21 and puntos[IT2] == 24 and puntos[IT3] == 24 and puntos[IT4] == 16
    assert sum(puntos.values()) == 85


# ---------------------------------------------------------------------------
# Excel
# ---------------------------------------------------------------------------

def _relleno(color_hex):
    return PatternFill("solid", start_color=color_hex.lstrip("#").upper())


def excel():
    libro = Workbook()
    hoja = libro.active
    hoja.title = "Carta Gantt"
    fino = Side(style="thin", color="BFBFBF")
    borde = Border(left=fino, right=fino, top=fino, bottom=fino)
    cabecera = ["ID", "Iteración", "Tarea", "Responsable", "Entregable / CU", "Puntos", "Inicio", "Fin", "Días",
                "Depende de", "Ruta crítica", "Estado al 12-10-2026"]
    hoja.append(["Carta Gantt — Sistema de Monitoreo y Trazabilidad · Aceros AZA / Robotic Systems Chile · "
                 "Metodología Crystal Clear"])
    hoja["A1"].font = Font(bold=True, size=13, color="B00000")
    hoja.append(["Equipo: Mauricio Benjamin Contreras Lisboa, Daniel del Real, Matías Sáenz · "
                 "Docente: Teresa Jesús Tapia Soto · Iteraciones de dos semanas"])
    hoja["A2"].font = Font(italic=True, color="52514E")

    dias = [INICIO + timedelta(days=i) for i in range((FIN - INICIO).days + 1)]
    fila_cab = 4
    primera_dia = len(cabecera) + 1
    for col, texto in enumerate(cabecera, 1):
        celda = hoja.cell(fila_cab, col, texto)
        celda.font = Font(bold=True)
        celda.fill = _relleno("#D9D9D9")
        celda.border = borde
        celda.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    meses = {9: "sep", 10: "oct", 11: "nov", 12: "dic"}
    for i, dia in enumerate(dias):
        col = primera_dia + i
        celda = hoja.cell(fila_cab, col, dia.day)
        celda.font = Font(bold=True, size=8)
        celda.alignment = Alignment(horizontal="center")
        celda.fill = _relleno("#FFE699" if dia == HOY else ("#EDEDED" if dia.weekday() >= 5 else "#D9D9D9"))
        celda.border = borde
        if dia.day == 1 or i == 0:
            hoja.cell(fila_cab - 1, col, meses[dia.month]).font = Font(bold=True, size=8)
        hoja.column_dimensions[get_column_letter(col)].width = 3.2

    fila = fila_cab + 1
    for nombre_it, ini_it, fin_it in ITERACIONES:
        hoja.cell(fila, 1, nombre_it).font = Font(bold=True, color="FFFFFF")
        for col in range(1, primera_dia + len(dias)):
            hoja.cell(fila, col).fill = _relleno("#404040")
        hoja.cell(fila, 7, ini_it).number_format = "dd-mm-yyyy"
        hoja.cell(fila, 8, fin_it).number_format = "dd-mm-yyyy"
        for c in (7, 8):
            hoja.cell(fila, c).font = Font(bold=True, color="FFFFFF")
        fila += 1
        for t in [x for x in TAREAS if x.iteracion == nombre_it]:
            valores = [t.id, nombre_it.split(" · ")[0], t.nombre, t.responsable, t.entregable, t.puntos or None,
                       t.inicio, t.fin, None, t.depende or "—", "Sí" if t.critica else "", t.estado]
            for col, valor in enumerate(valores, 1):
                celda = hoja.cell(fila, col, valor)
                celda.border = borde
                celda.alignment = Alignment(vertical="center", wrap_text=col in (3, 5))
            hoja.cell(fila, 7).number_format = hoja.cell(fila, 8).number_format = "dd-mm-yyyy"
            hoja.cell(fila, 9, f"=H{fila}-G{fila}+1")
            if t.critica:
                hoja.cell(fila, 11).font = Font(bold=True, color="B00000")
            for i, dia in enumerate(dias):
                celda = hoja.cell(fila, primera_dia + i)
                celda.border = borde
                if t.inicio <= dia <= t.fin:
                    celda.fill = _relleno(COLOR[t.responsable])
                    if t.critica:
                        celda.value = "■" if i % 2 == 0 else None
                        celda.font = Font(color="FFFFFF", size=7)
                elif dia.weekday() >= 5:
                    celda.fill = _relleno("#F7F7F7")
            fila += 1

    ultima = fila - 1
    estados = DataValidation(type="list", formula1='"Pendiente,En curso,Terminado,Bloqueado"', allow_blank=False)
    hoja.add_data_validation(estados)
    estados.add(f"L{fila_cab + 1}:L{ultima}")
    hoja.conditional_formatting.add(f"L{fila_cab + 1}:L{ultima}",
                                    FormulaRule(formula=[f'L{fila_cab + 1}="Terminado"'], fill=_relleno("#E2EFDA")))
    hoja.conditional_formatting.add(f"L{fila_cab + 1}:L{ultima}",
                                    FormulaRule(formula=[f'L{fila_cab + 1}="En curso"'], fill=_relleno("#FFF2CC")))
    for col, ancho in zip("ABCDEFGHIJKL", [6, 13, 44, 20, 22, 7, 11, 11, 6, 12, 8, 13], strict=True):
        hoja.column_dimensions[col].width = ancho
    hoja.freeze_panes = hoja.cell(fila_cab + 1, primera_dia)

    fila += 1
    hoja.cell(fila, 3, "Simbología").font = Font(bold=True)
    for responsable, color in COLOR.items():
        fila += 1
        hoja.cell(fila, 2).fill = _relleno(color)
        hoja.cell(fila, 3, responsable)
    fila += 1
    hoja.cell(fila, 2, "■").font = Font(bold=True)
    hoja.cell(fila, 3, "Tarea en la ruta crítica (un atraso mueve la fecha final)")
    fila += 1
    hoja.cell(fila, 2).fill = _relleno("#FFE699")
    hoja.cell(fila, 3, "Día de corte del estado: 12-10-2026")

    # --- Distribución de esfuerzo (fórmulas sobre la hoja Gantt) ---
    esfuerzo = libro.create_sheet("Distribución de esfuerzo")
    esfuerzo.append(["Distribución del esfuerzo por integrante e iteración (puntos de historia y días-tarea)"])
    esfuerzo["A1"].font = Font(bold=True, size=12, color="B00000")
    esfuerzo.append([])
    columnas = ["Integrante"] + [n.split(" · ")[0] for n, _, _ in ITERACIONES] + ["Total puntos", "Días-tarea",
                                                                                  "Tareas"]
    esfuerzo.append(columnas)
    for c in range(1, len(columnas) + 1):
        esfuerzo.cell(3, c).font = Font(bold=True)
        esfuerzo.cell(3, c).fill = _relleno("#D9D9D9")
    rango = f"'Carta Gantt'!$D${fila_cab + 1}:$D${ultima}"
    for r, integrante in enumerate([MC, DR, MS, EQ], start=4):
        esfuerzo.cell(r, 1, integrante)
        for c, (nombre_it, _, _) in enumerate(ITERACIONES, start=2):
            corto = nombre_it.split(" · ")[0]
            esfuerzo.cell(r, c, f"=SUMIFS('Carta Gantt'!$F${fila_cab + 1}:$F${ultima},{rango},$A{r},"
                                f"'Carta Gantt'!$B${fila_cab + 1}:$B${ultima},\"{corto}\")")
        n = len(ITERACIONES)
        esfuerzo.cell(r, n + 2, f"=SUM(B{r}:{get_column_letter(n + 1)}{r})")
        esfuerzo.cell(r, n + 3, f"=SUMIFS('Carta Gantt'!$I${fila_cab + 1}:$I${ultima},{rango},$A{r})")
        esfuerzo.cell(r, n + 4, f"=COUNTIF({rango},$A{r})")
    total = 8
    esfuerzo.cell(total, 1, "Total").font = Font(bold=True)
    for c in range(2, len(columnas) + 1):
        letra = get_column_letter(c)
        esfuerzo.cell(total, c, f"=SUM({letra}4:{letra}7)").font = Font(bold=True)
    esfuerzo.append([])
    esfuerzo.append(["Matías Sáenz suma menos puntos de casos de uso porque además lidera el modelo de datos, el "
                     "diseño de pantallas y la coordinación de pruebas, que no se estiman en puntos."])
    esfuerzo.column_dimensions["A"].width = 22
    for c in range(2, len(columnas) + 1):
        esfuerzo.column_dimensions[get_column_letter(c)].width = 13

    # --- Hitos ---
    hitos = libro.create_sheet("Hitos")
    hitos.append(["Hito", "Fecha", "Evidencia"])
    for c in range(1, 4):
        hitos.cell(1, c).font = Font(bold=True)
        hitos.cell(1, c).fill = _relleno("#D9D9D9")
    evidencias = ["Repositorio, arquitectura v1 y backlog en Jira", "El simulador envía, se guarda y se ve",
                  "Prototipo v2, manual, video, SonarQube y pruebas", "Expediente de lote y reenvío sin duplicados",
                  "Sistema completo con evidencia de pruebas y seguridad", "Sistema publicado y defensa"]
    for (nombre, fecha), evidencia in zip(HITOS, evidencias, strict=True):
        hitos.append([nombre, fecha, evidencia])
        hitos.cell(hitos.max_row, 2).number_format = "dd-mm-yyyy"
    hitos.column_dimensions["A"].width = 38
    hitos.column_dimensions["B"].width = 12
    hitos.column_dimensions["C"].width = 52

    salida = AQUI / "Carta_Gantt_AZA.xlsx"
    libro.save(salida)
    return salida


# ---------------------------------------------------------------------------
# Figura
# ---------------------------------------------------------------------------

def figura():
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 6.6, "svg.fonttype": "none"})
    filas = []
    for nombre_it, ini, fin in ITERACIONES:
        filas.append(("iteracion", nombre_it, ini, fin))
        filas.extend(("tarea", t, None, None) for t in TAREAS if t.iteracion == nombre_it)

    alto_fila = 0.155
    fig, ax = plt.subplots(figsize=(6.3, alto_fila * len(filas) + 0.9))
    fig.patch.set_facecolor(SUPERFICIE)
    ax.set_facecolor(SUPERFICIE)
    origen = INICIO.toordinal()

    for y, (tipo, objeto, ini, fin) in enumerate(filas):
        if tipo == "iteracion":
            ax.axhspan(y - 0.5, y + 0.5, color="#ecebe7", zorder=0, lw=0)
            ax.text(0.2, y, objeto, ha="left", va="center", fontsize=6.4, fontweight="bold", color=INK, zorder=6,
                    bbox={"facecolor": "#ecebe7", "edgecolor": "none", "pad": 0.6})
            continue
        t = objeto
        izquierda = t.inicio.toordinal() - origen
        ancho = t.dias
        ax.barh(y, ancho, left=izquierda, height=0.62, color=COLOR[t.responsable], zorder=3,
                edgecolor=INK if t.critica else SUPERFICIE, linewidth=0.9 if t.critica else 0.6)
        etiqueta = f"{t.id} {t.nombre}" + (f" ({t.entregable})" if t.entregable.startswith("CU-") else "")
        ax.text(izquierda + ancho + 0.4, y, etiqueta, va="center", ha="left", fontsize=5.6, color=INK_2, zorder=6,
                bbox={"facecolor": SUPERFICIE, "edgecolor": "none", "pad": 0.4})

    total_dias = (FIN - INICIO).days + 1
    for nombre, fecha in HITOS:
        x = fecha.toordinal() - origen + 1
        ax.axvline(x, color=INK, lw=0.6, ls=(0, (2, 2)), zorder=2)
    hoy = HOY.toordinal() - origen + 0.5
    ax.axvline(hoy, color="#c98500", lw=1.1, zorder=5)
    ax.text(hoy + 0.6, -0.95, "Hoy 12-oct", color="#8a5a00", fontsize=6, ha="left", va="center", fontweight="bold",
            zorder=7, bbox={"facecolor": SUPERFICIE, "edgecolor": "none", "pad": 0.4})

    semanas = [INICIO + timedelta(days=7 * i) for i in range(total_dias // 7 + 1)]
    ax.set_xticks([(s.toordinal() - origen) for s in semanas])
    ax.set_xticklabels([s.strftime("%d-%m") for s in semanas], fontsize=6, color=INK_2)
    ax.xaxis.tick_top()
    ax.set_xlim(0, total_dias + 26)
    ax.set_ylim(len(filas) - 0.5, -1.4)
    ax.set_yticks([])
    ax.grid(axis="x", color=GRILLA, lw=0.5, zorder=1)
    for lado in ("left", "right", "bottom", "top"):
        ax.spines[lado].set_visible(False)

    leyenda = [Patch(facecolor=c, edgecolor="none", label=r) for r, c in COLOR.items()]
    leyenda.append(Patch(facecolor="white", edgecolor=INK, linewidth=0.9, label="Ruta crítica"))
    leyenda.append(Line2D([0], [0], color=INK, lw=0.6, ls=(0, (2, 2)), label="Hito / revisión"))
    ax.legend(handles=leyenda, loc="upper center", bbox_to_anchor=(0.5, -0.004), ncol=6, frameon=False,
              fontsize=5.8, handlelength=1.2, columnspacing=1.0)
    fig.tight_layout(pad=0.4)
    for extension in ("png", "svg"):
        fig.savefig(AQUI / f"Carta_Gantt_AZA.{extension}", dpi=300, facecolor=SUPERFICIE)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Jira
# ---------------------------------------------------------------------------

def jira():
    """
    CSV para «Configuración del sistema → Importación externa → CSV» de Jira.
    Cada iteración es una épica y un sprint. El responsable va en la etiqueta
    porque el importador exige el correo de cada cuenta para asignar.
    """
    salida = AQUI / "Jira_backlog_importar.csv"
    sprints = {n: f"Iteración {i}" for i, (n, _, _) in enumerate(ITERACIONES)}
    sprints[CIE] = "Cierre"
    with salida.open("w", newline="", encoding="utf-8") as archivo:
        escritor = csv.writer(archivo)
        escritor.writerow(["Issue Id", "Parent Id", "Issue Type", "Summary", "Description", "Story Points", "Sprint",
                           "Labels", "Labels", "Priority", "Start date", "Due date"])
        for i, (nombre, ini, fin) in enumerate(ITERACIONES, start=1):
            escritor.writerow([f"E{i}", "", "Epic", nombre, f"Del {ini:%d-%m-%Y} al {fin:%d-%m-%Y}. Crystal Clear.",
                               "", "", "iteracion", "", "Medium", ini.isoformat(), fin.isoformat()])
        epica = {n: f"E{i}" for i, (n, _, _) in enumerate(ITERACIONES, start=1)}
        for t in TAREAS:
            tipo = "Story" if t.entregable.startswith("CU-") else "Task"
            descripcion = f"Entregable: {t.entregable}. Depende de: {t.depende or 'ninguna'}."
            etiqueta = t.responsable.split()[0].lower().replace("í", "i").replace("á", "a")
            escritor.writerow([t.id, epica[t.iteracion], tipo, f"{t.id} · {t.nombre}", descripcion, t.puntos or "",
                               sprints[t.iteracion], etiqueta, "ruta-critica" if t.critica else "",
                               "High" if t.critica else "Medium", t.inicio.isoformat(), t.fin.isoformat()])
    return salida


if __name__ == "__main__":
    _verificar()
    print("Excel :", excel())
    figura()
    print("Figura:", AQUI / "Carta_Gantt_AZA.png")
    print("Jira  :", jira())
