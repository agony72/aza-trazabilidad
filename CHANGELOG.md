# Cambios por versión

Las versiones siguen el formato 1.2.3: el último número sube con una corrección, el del medio
con una mejora y el primero con un cambio que obliga a migrar datos o a actualizar el agente de
planta. Cómo se publica una versión está en `docs/MANTENCION.md`.

## 1.0.0 (diciembre de 2026)

Primera versión completa del sistema, lista para instalar en un servidor de pruebas.

- Registro de cada resultado de la cámara desde el agente de planta, con cola local para los
  cortes de red y sin duplicados al reenviar.
- Veredicto con la tolerancia de la receta vigente; cada inspección guarda los límites con que
  se evaluó y no se puede modificar.
- Pantalla de planta con el último resultado, el dial y la tendencia de los últimos 20 batches.
- Resumen con indicadores, histórico con filtros, expediente de lote con exportación a CSV e
  impresión, y bitácora de auditoría.
- Administración de usuarios, recetas versionadas, lotes, reglas de alarma y equipos de captura.
- El operador de cada inspección es quien inició el lote en curso, salvo que el agente informe
  otro.
- Respaldo diario de la base con 7 copias diarias, 4 semanales y 12 mensuales, y retención
  nocturna de imágenes y de la identidad del operador.
- Despliegue con Docker Compose (pendiente de probar en un servidor): las imágenes quedan en un
  volumen privado del servidor.
- Dependabot semanal, formulario de incidencias y rama principal protegida.
