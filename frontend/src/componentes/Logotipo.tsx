/** Marca: el plato del formador de espiras con su cuadrante de tolerancia. */
export function Logotipo({ tamano = 24 }: { tamano?: number }) {
  return (
    <svg width={tamano} height={tamano} viewBox="0 0 24 24" aria-hidden="true" focusable="false">
      <rect width="24" height="24" rx="6" fill="var(--acento)" />
      <circle cx="12" cy="12" r="6.5" fill="none" stroke="var(--acento-texto)" strokeOpacity="0.45" strokeWidth="1.5" />
      <path d="M12 12 L12 5.5 A6.5 6.5 0 0 1 18.5 12 Z" fill="var(--acento-texto)" fillOpacity="0.9" />
    </svg>
  );
}
