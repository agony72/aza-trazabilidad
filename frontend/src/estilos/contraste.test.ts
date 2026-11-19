import { readFileSync } from "node:fs";
import { resolve } from "node:path";

// Se leen los colores directo de tokens.css, así la prueba falla si alguien cambia un color
// de la guía de estilos y deja un texto por debajo del contraste mínimo.
const css = readFileSync(resolve(process.cwd(), "src/estilos/tokens.css"), "utf-8");

function colores(selector: string): Map<string, string> {
  const inicio = css.indexOf(selector);
  const bloque = css.slice(inicio, css.indexOf("}", inicio));
  const encontrados = new Map<string, string>();
  for (const coincidencia of bloque.matchAll(/--([\w-]+):\s*(#[0-9a-f]{6});/gi)) {
    encontrados.set(coincidencia[1] ?? "", coincidencia[2] ?? "");
  }
  return encontrados;
}

// Luminancia relativa y razón de contraste según WCAG 2.1.
function luminancia(hex: string): number {
  const canal = (inicio: number) => {
    const valor = parseInt(hex.slice(inicio, inicio + 2), 16) / 255;
    return valor <= 0.03928 ? valor / 12.92 : ((valor + 0.055) / 1.055) ** 2.4;
  };
  return 0.2126 * canal(1) + 0.7152 * canal(3) + 0.0722 * canal(5);
}

function contraste(a: string, b: string): number {
  const claro = Math.max(luminancia(a), luminancia(b));
  const oscuro = Math.min(luminancia(a), luminancia(b));
  return (claro + 0.05) / (oscuro + 0.05);
}

const TEXTOS = ["texto", "texto-2", "texto-3", "acento", "ok", "mal", "aviso", "neutro"];
const FONDOS = ["fondo", "superficie", "superficie-2", "superficie-3"];

describe.each([
  { tema: "grafito", selector: '[data-tema="oscuro"]' },
  { tema: "claro", selector: '[data-tema="claro"]' },
])("contraste de la guía de estilos, tema $tema", ({ selector }) => {
  const paleta = colores(selector);
  const color = (nombre: string) => paleta.get(nombre) ?? "";

  it.each(TEXTOS.flatMap((texto) => FONDOS.map((fondo) => [texto, fondo] as const)))(
    "%s sobre %s alcanza 4,5:1 (WCAG AA)",
    (texto, fondo) => {
      expect(contraste(color(texto), color(fondo))).toBeGreaterThanOrEqual(4.5);
    },
  );

  it("el texto de los botones principales se lee sobre el acento", () => {
    expect(contraste(color("acento-texto"), color("acento"))).toBeGreaterThanOrEqual(4.5);
  });
});
