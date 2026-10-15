/** Revisión en pantalla de la política de claves; el servidor vuelve a validar siempre. */
export function faltasClave(clave: string): string[] {
  const faltas: string[] = [];
  if (/^\d{4}$/.test(clave)) faltas.push("No se admiten claves numéricas de cuatro dígitos.");
  if (clave.length < 12) faltas.push("La clave debe tener al menos 12 caracteres.");
  if (!/[A-ZÁÉÍÓÚÑ]/.test(clave)) faltas.push("La clave debe incluir al menos una letra mayúscula.");
  if (!/[a-záéíóúñ]/.test(clave)) faltas.push("La clave debe incluir al menos una letra minúscula.");
  if (!/\d/.test(clave)) faltas.push("La clave debe incluir al menos un número.");
  if (!/[^A-Za-z0-9ÁÉÍÓÚÑáéíóúñ]/.test(clave)) faltas.push("La clave debe incluir al menos un carácter especial.");
  return faltas;
}
