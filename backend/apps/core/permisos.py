"""
Permisos por perfil: el operador ve la planta, el supervisor consulta todo y el
administrador además configura.

Cada vista declara la capacidad que necesita y la matriz de abajo dice qué perfil la
tiene. Así los permisos están en un solo lugar (se prueban en tests/test_permisos.py).
"""

from rest_framework.permissions import BasePermission

from apps.core.roles import CodigoRol
from apps.core.senales import acceso_denegado

OP = CodigoRol.OPERADOR
SUP = CodigoRol.SUPERVISOR
ADM = CodigoRol.ADMINISTRADOR
TODOS = frozenset({OP, SUP, ADM})
CONSULTA = frozenset({SUP, ADM})


class Capacidad:
    RESULTADO_VIGENTE = "resultado_vigente"
    REGISTRAR_OBSERVACION = "registrar_observacion"
    HISTORICO = "historico"
    DETALLE_INSPECCION = "detalle_inspeccion"
    EXPEDIENTE_LOTE = "expediente_lote"
    INDICADORES = "indicadores"
    ADMINISTRAR_USUARIOS = "administrar_usuarios"
    CONSULTAR_RECETAS = "consultar_recetas"
    ADMINISTRAR_RECETAS = "administrar_recetas"
    CONSULTAR_LOTES = "consultar_lotes"
    ADMINISTRAR_LOTES = "administrar_lotes"
    GESTIONAR_LOTE_EN_CURSO = "gestionar_lote_en_curso"  # cambio de orden de producción en planta
    CONFIGURAR_ALARMAS = "configurar_alarmas"
    CONSULTAR_EVENTOS = "consultar_eventos"  # alertas visibles en la pantalla de planta
    ATENDER_ALARMAS = "atender_alarmas"
    BITACORA_AUDITORIA = "bitacora_auditoria"
    EXPORTAR = "exportar"
    ESTADO_CAPTURA = "estado_captura"
    ADMINISTRAR_EQUIPOS = "administrar_equipos"  # credenciales de servicio


MATRIZ: dict[str, frozenset[str]] = {
    Capacidad.RESULTADO_VIGENTE: TODOS,
    Capacidad.REGISTRAR_OBSERVACION: TODOS,
    Capacidad.DETALLE_INSPECCION: TODOS,
    Capacidad.HISTORICO: CONSULTA,
    Capacidad.EXPEDIENTE_LOTE: CONSULTA,
    Capacidad.INDICADORES: CONSULTA,
    Capacidad.ADMINISTRAR_USUARIOS: frozenset({ADM}),
    Capacidad.CONSULTAR_RECETAS: CONSULTA,
    Capacidad.ADMINISTRAR_RECETAS: frozenset({ADM}),
    Capacidad.CONSULTAR_LOTES: CONSULTA,
    Capacidad.ADMINISTRAR_LOTES: frozenset({ADM}),
    Capacidad.GESTIONAR_LOTE_EN_CURSO: TODOS,
    Capacidad.CONFIGURAR_ALARMAS: frozenset({ADM}),
    Capacidad.CONSULTAR_EVENTOS: TODOS,
    Capacidad.ATENDER_ALARMAS: CONSULTA,
    Capacidad.BITACORA_AUDITORIA: CONSULTA,
    Capacidad.EXPORTAR: CONSULTA,
    Capacidad.ESTADO_CAPTURA: TODOS,
    Capacidad.ADMINISTRAR_EQUIPOS: frozenset({ADM}),
}


def rol_de(usuario) -> str | None:
    if not getattr(usuario, "is_authenticated", False):
        return None
    return getattr(usuario, "codigo_rol", None)


def puede(usuario, capacidad: str) -> bool:
    rol = rol_de(usuario)
    return rol is not None and rol in MATRIZ[capacidad]


def capacidades_de(usuario) -> list[str]:
    rol = rol_de(usuario)
    return sorted(c for c, roles in MATRIZ.items() if rol in roles)


class TieneCapacidad(BasePermission):
    """
    Permiso DRF. La vista declara `capacidad = Capacidad.X`, o un diccionario
    `capacidades = {"GET": ..., "POST": ...}` cuando la exigencia cambia según
    el método. Sin declaración, se niega (denegación por defecto).
    """

    message = "No tiene permisos para realizar esta acción"

    def has_permission(self, request, view):
        if not hasattr(view, request.method.lower()):
            # Método sin operación definida: se deja que DRF responda 405.
            # No hay nada que proteger porque no existe código que ejecutar.
            return True
        capacidad = self.capacidad_requerida(request, view)
        if capacidad is None:
            return False
        permitido = puede(request.user, capacidad)
        if not permitido and getattr(request.user, "is_authenticated", False):
            # La bitácora escucha esta señal y deja registrado el intento.
            acceso_denegado.send(sender=TieneCapacidad, request=request, capacidad=capacidad)
        return permitido

    @staticmethod
    def capacidad_requerida(request, view):
        por_metodo = getattr(view, "capacidades", None)
        if por_metodo:
            return por_metodo.get(request.method) or por_metodo.get("*")
        return getattr(view, "capacidad", None)
