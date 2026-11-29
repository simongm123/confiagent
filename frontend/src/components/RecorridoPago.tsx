// Muestra por dónde pasa un pago. Los dos primeros pasos ocurren hoy; los de Belo todavía no.
export type Avance = "pendiente" | "frenada" | "pagada" | "descartada";

type Estado = "hecho" | "actual" | "futuro" | "detenido" | "simulado";

const PUNTO: Record<Estado, string> = {
  hecho: "bg-emerald-500 text-fondo",
  actual: "bg-marca text-white",
  futuro: "border border-white/20 text-tenue",
  detenido: "bg-rose-500/80 text-white",
  simulado: "bg-amber-400 text-fondo",
};

export function RecorridoPago({ avance }: { avance: Avance }) {
  const frenada = avance === "frenada";
  const pagada = avance === "pagada";
  const pasos: { nombre: string; detalle: string; estado: Estado }[] = [
    {
      nombre: "Reglas",
      detalle: frenada ? "Frenado: no sigue" : "Revisado en código",
      estado: frenada ? "detenido" : "hecho",
    },
    {
      nombre: "Tu aprobación",
      detalle: pagada ? "Aprobado aquí" : avance === "descartada" ? "Descartado" : "Con tu botón",
      estado: pagada ? "hecho" : avance === "pendiente" ? "actual" : "futuro",
    },
    { nombre: "Aprobación en Belo", detalle: "Segunda llave · aún no conectado", estado: "futuro" },
    {
      nombre: "Envío",
      detalle: pagada ? "Simulado: no se movió plata" : "Hoy es simulado",
      estado: pagada ? "simulado" : "futuro",
    },
  ];

  return (
    <div className="rounded-lg border border-white/10 p-2.5">
      <p className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-tenue">Recorrido del pago</p>
      <ol className="grid gap-2 sm:grid-cols-4">
        {pasos.map((paso, indice) => (
          <li key={paso.nombre} className="flex items-start gap-2" aria-current={paso.estado === "actual" ? "step" : undefined}>
            <span className={`grid size-5 shrink-0 place-items-center rounded-full text-[10px] font-bold ${PUNTO[paso.estado]}`}>
              {paso.estado === "hecho" ? "✓" : paso.estado === "detenido" ? "✕" : paso.estado === "simulado" ? "≈" : indice + 1}
            </span>
            <span className="min-w-0">
              <span className={`block text-xs font-semibold ${paso.estado === "futuro" ? "text-tenue" : ""}`}>{paso.nombre}</span>
              <span className="block text-[10px] leading-tight text-tenue">{paso.detalle}</span>
            </span>
          </li>
        ))}
      </ol>
    </div>
  );
}
