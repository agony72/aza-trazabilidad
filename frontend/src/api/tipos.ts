/** Tipos de los datos que devuelve la API del backend. */
export type CodigoRol = "OPERADOR" | "SUPERVISOR" | "ADMINISTRADOR";
export type Estado = "APROBADO" | "RECHAZADO" | "SIN_RECETA" | "NO_CONCLUYENTE";

export type Capacidad =
  | "resultado_vigente"
  | "registrar_observacion"
  | "historico"
  | "detalle_inspeccion"
  | "expediente_lote"
  | "indicadores"
  | "administrar_usuarios"
  | "consultar_recetas"
  | "atender_alarmas"
  | "administrar_recetas"
  | "consultar_lotes"
  | "administrar_lotes"
  | "gestionar_lote_en_curso"
  | "configurar_alarmas"
  | "consultar_eventos"
  | "bitacora_auditoria"
  | "exportar"
  | "estado_captura"
  | "administrar_equipos";

export interface Rol {
  codigo: CodigoRol;
  nombre: string;
  descripcion?: string;
}

export interface Sesion {
  id: number;
  username: string;
  nombre: string;
  rol: Rol;
  capacidades: Capacidad[];
  csrf?: string;
}

export interface Pagina<T> {
  total: number;
  pagina: number;
  paginas: number;
  tamano: number;
  resultados: T[];
}

export interface FilaInspeccion {
  id: number;
  fecha_hora: string;
  numero_gatillo: number;
  turno: string;
  lote: string;
  receta: string;
  version_receta: number | null;
  /** Nulo cuando la cámara no logró medir: el batch queda no concluyente. */
  angulo_salida: number | null;
  limite_min_aplicado: number | null;
  limite_max_aplicado: number | null;
  estado: Estado;
  estado_texto: string;
}

export interface Observacion {
  id: number;
  autor: string;
  fecha_hora: string;
  texto: string;
}

export interface EventoResumen {
  id: number;
  fecha_hora: string;
  severidad: string;
  mensaje: string;
  atendido?: boolean;
}

export interface DetalleInspeccion extends FilaInspeccion {
  operador: string | null;
  equipo: string | null;
  confianza_angulo: string;
  confianza_salida: string;
  total_frames: number | null;
  frame_angulo: number | null;
  metricas: Record<string, unknown>;
  recibida_en: string;
  evidencia: { disponible: boolean; mensaje: string | null };
  observaciones: Observacion[];
  eventos: EventoResumen[];
}

export interface HistoricoRespuesta extends Pagina<FilaInspeccion> {
  filtro_por_defecto: boolean;
  filtros: Record<string, string | string[]>;
}

export interface PuntoTendencia {
  id: number;
  fecha_hora: string;
  numero_gatillo: number;
  lote: string;
  receta: string;
  /** Nulo cuando la cámara no logró medir: el batch queda no concluyente. */
  angulo_salida: number | null;
  limite_min_aplicado: number | null;
  limite_max_aplicado: number | null;
  estado: Estado;
  estado_texto: string;
}

export interface EstadoEquipo {
  id: number;
  nombre: string;
  ultimo_contacto: string | null;
  ultimo_resultado: string | null;
  sin_contacto: boolean;
  pendientes_envio: number;
  capacidad_cola: number | null;
  porcentaje_cola: number | null;
  alerta_cola: boolean;
  version_agente: string;
}

export interface LoteEnCurso {
  id: number;
  codigo: string;
  receta: string;
  receta_id: number;
  fecha_inicio: string;
}

export interface Vigente {
  hora_servidor: string;
  receta: string | null;
  lote: string | null;
  /** Nulo cuando nadie ha iniciado un lote: los resultados de la planta no tienen a qué asociarse. */
  lote_en_curso: LoteEnCurso | null;
  bandas: { version: number; limite_min: number; limite_max: number } | null;
  ultimo: PuntoTendencia | null;
  tendencia: PuntoTendencia[];
  cantidad_tendencia: number;
  mensaje: string | null;
  rechazos_consecutivos: number;
  alerta_rechazos: boolean;
  /** Nulo si la regla de rechazos consecutivos está suspendida. */
  umbral_rechazos: number | null;
  eventos_activos: EventoResumen[];
  equipos: EstadoEquipo[];
}

export interface ResultadosTurno {
  turno: string;
  desde: string;
  total: number;
  aprobados: number;
  rechazados: number;
  no_concluyentes: number;
  sin_receta: number;
  resultados: PuntoTendencia[];
}

export interface Indicadores {
  periodo: { desde: string; hasta: string };
  minimo_registros: number;
  registros: number;
  computables: number;
  excluidas: { sin_receta: number; no_concluyentes: number };
  aprobadas: number;
  rechazadas: number;
  tasa_aprobacion: number | null;
  desviacion_media: number | null;
  mensaje: string | null;
  por_receta: {
    receta_id: number;
    receta: string;
    total: number;
    computables: number;
    tasa_aprobacion: number | null;
    desviacion_media: number | null;
  }[];
  por_turno: { turno: string; total: number; rechazadas: number }[];
  por_turno_y_receta: { turno: string; receta: string; total: number }[];
  serie_diaria: {
    dia: string;
    total: number;
    computables: number;
    tasa_aprobacion: number | null;
    desviacion_media: number | null;
  }[];
}

export interface Catalogos {
  estados: { codigo: Estado; nombre: string }[];
  turnos: string[];
  recetas: { id: number; nombre: string; activa: boolean }[];
  roles: { codigo: CodigoRol; nombre: string }[];
}

export interface ResumenLote {
  codigo: string;
  receta: string;
  fecha_inicio: string;
  fecha_termino: string | null;
  en_curso: boolean;
  observacion: string;
  total: number;
  aprobadas: number;
  rechazadas: number;
  sin_receta: number;
  no_concluyentes: number;
}

export interface Expediente {
  lote: ResumenLote;
  inspecciones: DetalleInspeccion[];
}

export interface Usuario {
  id: number;
  username: string;
  nombre: string;
  rol: Rol;
  activo: boolean;
  ultimo_acceso: string | null;
  fecha_alta: string;
}

export interface VersionReceta {
  id: number;
  numero_version: number;
  limite_min: number;
  limite_max: number;
  vigente_desde: string;
  vigente_hasta: string | null;
  vigente: boolean;
  autor: string;
  inspecciones_evaluadas: number | null;
}

export interface Receta {
  id: number;
  nombre: string;
  descripcion: string;
  activa: boolean;
  creada_en: string;
  version_vigente: VersionReceta | null;
  total_versiones: number | null;
  versiones?: VersionReceta[];
}

export interface Lote {
  id: number;
  codigo: string;
  receta: string;
  receta_id: number;
  fecha_inicio: string;
  fecha_termino: string | null;
  en_curso: boolean;
  observacion: string;
  total_batches: number | null;
  creado_por: string | null;
}

export interface ReglaAlarma {
  id: number;
  nombre: string;
  tipo: string;
  tipo_texto: string;
  parametro: number;
  severidad: string;
  activa: boolean;
}

export interface Evento {
  id: number;
  fecha_hora: string;
  regla: string;
  severidad: string;
  mensaje: string;
  inspeccion: number | null;
  lote: string | null;
  atendido: boolean;
  atendido_por: string | null;
  atendido_en: string | null;
}

export interface EquipoCaptura {
  id: number;
  nombre: string;
  descripcion: string;
  activo: boolean;
  tiene_clave: boolean;
  prefijo_clave: string | null;
  clave_emitida_en: string | null;
  revocado_en: string | null;
  ultimo_contacto: string | null;
  ultimo_resultado: string | null;
  pendientes_envio: number;
  capacidad_cola: number | null;
  porcentaje_cola: number | null;
  version_agente: string;
  creado_en: string;
  clave?: string;
  aviso?: string;
}

export interface RegistroAuditoria {
  id: number;
  fecha_hora: string;
  usuario: string | null;
  actor_descripcion: string;
  accion: string;
  accion_texto: string;
  entidad: string;
  id_entidad: string;
  valor_anterior: unknown;
  valor_nuevo: unknown;
  origen_ip: string | null;
  detalle: string;
}
