import type {
  BitacoraData,
  Ejemplo,
  Movimiento,
  Perfil,
  PlanFreelancer,
  PlanFreelancerEntrada,
  PreciosBelo,
  RespuestaChat,
  Resumen,
  TarjetaPago,
  TarjetaPropuesta, Proveedor, ProveedorNuevo } from "./types";

export class ErrorApi extends Error {
  constructor(
    public estado: number,
    mensaje: string,
  ) {
    super(mensaje);
  }
}

async function pedir<T>(perfil: Perfil, ruta: string, cuerpo?: unknown, metodo = cuerpo ? "POST" : "GET"): Promise<T> {
  const respuesta = await fetch(`/api${ruta}`, {
    method: metodo,
    headers: { "X-Perfil": perfil, ...(cuerpo ? { "Content-Type": "application/json" } : {}) },
    body: cuerpo ? JSON.stringify(cuerpo) : undefined,
  });
  const datos = await respuesta.json().catch(() => null);
  if (!respuesta.ok) {
    const detalle =
      typeof datos?.detail === "string"
        ? datos.detail
        : respuesta.status === 422
          ? "Revisa los datos: hay un campo vacío, muy largo o con un formato que no reconozco."
          : "No se pudo completar. Intenta otra vez.";
    throw new ErrorApi(respuesta.status, detalle);
  }
  return datos as T;
}

export async function textoDePdf(archivo: File): Promise<string> {
  const respuesta = await fetch("/api/adjuntar", {
    method: "POST",
    headers: { "Content-Type": "application/pdf" },
    body: archivo,
  });
  const datos = await respuesta.json().catch(() => null);
  if (!respuesta.ok) {
    throw new ErrorApi(respuesta.status, typeof datos?.detail === "string" ? datos.detail : "No pude leer el PDF.");
  }
  return datos.texto as string;
}

export function crearApi(perfil: Perfil = "agencia") {
  return {
    resumen: () => pedir<Resumen>(perfil, "/resumen"),
    movimientos: () => pedir<Movimiento[]>(perfil, "/movimientos"),
    pendientes: () => pedir<TarjetaPago[]>(perfil, "/pendientes"),
    eventos: () => pedir<BitacoraData>(perfil, "/eventos"),
    precios: () => pedir<PreciosBelo>(perfil, "/precios"),
    ejemplos: () => pedir<Ejemplo[]>(perfil, "/ejemplos"),
    prepararEjemplo: (id: string) => pedir<TarjetaPago>(perfil, `/ejemplos/${id}`, undefined, "POST"),
    proponerRegla: (datos: { limite_por_pago?: string | null; presupuesto_mes?: string | null }) =>
      pedir<TarjetaPropuesta>(perfil, "/reglas/proponer", datos),
    proveedores: () => pedir<Proveedor[]>(perfil, "/proveedores"),
    proponerProveedor: (datos: ProveedorNuevo) => pedir<TarjetaPropuesta>(perfil, "/proveedores/proponer", datos),
    chat: (mensaje: string) => pedir<RespuestaChat>(perfil, "/chat", { mensaje }),
    confirmar: (id: string, verificado: boolean) =>
      pedir<{ mensaje: string }>(perfil, `/propuestas/${id}/confirmar`, { verificado }),
    rechazar: (id: string) => pedir<{ mensaje: string }>(perfil, `/propuestas/${id}/rechazar`, undefined, "POST"),
    reiniciar: () => pedir<Resumen>(perfil, "/reiniciar", undefined, "POST"),
    planFreelancer: () => pedir<PlanFreelancer>(perfil, "/freelancer/plan"),
    ejemploPlanFreelancer: () => pedir<PlanFreelancerEntrada>(perfil, "/freelancer/ejemplo"),
    guardarPlanFreelancer: (datos: PlanFreelancerEntrada) =>
      pedir<PlanFreelancer>(perfil, "/freelancer/plan", datos, "PUT"),
    proponerIngresoCop: (datos: { monto_cop: number; contraparte: string; proyecto_id?: number | null }) =>
      pedir<TarjetaPropuesta>(perfil, "/freelancer/ingreso-cop", datos),
    cobrarProyecto: (id: number) =>
      pedir<TarjetaPropuesta>(perfil, `/freelancer/proyectos/${id}/cobrar`, undefined, "POST"),
  };
}

export const api = crearApi("agencia");

/** "1200.50" -> "1.200,50" sin pasar por coma flotante. */
export function monto(valor: string | null): string {
  if (valor === null) return "—";
  const [enteros, decimales = "00"] = valor.replace("-", "").split(".");
  return `${valor.startsWith("-") ? "-" : ""}${enteros.replace(/\B(?=(\d{3})+(?!\d))/g, ".")},${decimales}`;
}
