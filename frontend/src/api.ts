import type { BitacoraData, Ejemplo, Movimiento, PreciosBelo, RespuestaChat, Resumen, TarjetaPago, TarjetaPropuesta } from "./types";

export class ErrorApi extends Error {
  constructor(
    public estado: number,
    mensaje: string,
  ) {
    super(mensaje);
  }
}

async function pedir<T>(ruta: string, cuerpo?: unknown, metodo = cuerpo ? "POST" : "GET"): Promise<T> {
  const respuesta = await fetch(`/api${ruta}`, {
    method: metodo,
    headers: cuerpo ? { "Content-Type": "application/json" } : undefined,
    body: cuerpo ? JSON.stringify(cuerpo) : undefined,
  });
  const datos = await respuesta.json().catch(() => null);
  if (!respuesta.ok) {
    const detalle = typeof datos?.detail === "string" ? datos.detail : "No se pudo completar. Intenta otra vez.";
    throw new ErrorApi(respuesta.status, detalle);
  }
  return datos as T;
}

export const api = {
  resumen: () => pedir<Resumen>("/resumen"),
  movimientos: () => pedir<Movimiento[]>("/movimientos"),
  pendientes: () => pedir<TarjetaPago[]>("/pendientes"),
  eventos: () => pedir<BitacoraData>("/eventos"),
  precios: () => pedir<PreciosBelo>("/precios"),
  ejemplos: () => pedir<Ejemplo[]>("/ejemplos"),
  prepararEjemplo: (id: string) => pedir<TarjetaPago>(`/ejemplos/${id}`, undefined, "POST"),
  proponerRegla: (datos: { limite_por_pago?: string | null; presupuesto_mes?: string | null }) =>
    pedir<TarjetaPropuesta>("/reglas/proponer", datos),
  chat: (mensaje: string) => pedir<RespuestaChat>("/chat", { mensaje }),
  confirmar: (id: string, verificado: boolean) =>
    pedir<{ mensaje: string }>(`/propuestas/${id}/confirmar`, { verificado }),
  rechazar: (id: string) => pedir<{ mensaje: string }>(`/propuestas/${id}/rechazar`, undefined, "POST"),
  reiniciar: () => pedir<Resumen>("/reiniciar", undefined, "POST"),
};

/** "1200.50" -> "1.200,50" sin pasar por coma flotante. */
export function monto(valor: string | null): string {
  if (valor === null) return "—";
  const [enteros, decimales = "00"] = valor.replace("-", "").split(".");
  return `${valor.startsWith("-") ? "-" : ""}${enteros.replace(/\B(?=(\d{3})+(?!\d))/g, ".")},${decimales}`;
}
