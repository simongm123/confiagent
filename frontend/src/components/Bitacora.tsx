import type { BitacoraData } from "../types";

const ACCIONES: Record<string, { etiqueta: string; color: string }> = {
  aprobado_pago: { etiqueta: "Pago aprobado", color: "bg-emerald-500/10 text-emerald-300" },
  aprobado_ingreso: { etiqueta: "Ingreso registrado", color: "bg-emerald-500/10 text-emerald-300" },
  aprobado_proveedor: { etiqueta: "Proveedor agregado", color: "bg-emerald-500/10 text-emerald-300" },
  aprobado_regla: { etiqueta: "Regla actualizada", color: "bg-emerald-500/10 text-emerald-300" },
  por_verificar: { etiqueta: "Por verificar", color: "bg-amber-500/10 text-amber-300" },
  frenada: { etiqueta: "Pago frenado", color: "bg-rose-500/15 text-rose-300" },
  rechazado_pago: { etiqueta: "Pago rechazado", color: "bg-alto text-suave" },
  rechazado_ingreso: { etiqueta: "Ingreso rechazado", color: "bg-alto text-suave" },
  rechazado_proveedor: { etiqueta: "Proveedor rechazado", color: "bg-alto text-suave" },
  rechazado_regla: { etiqueta: "Regla rechazada", color: "bg-alto text-suave" },
};

function horaLocal(iso: string): string {
  const fecha = new Date(iso);
  return Number.isNaN(fecha.getTime()) ? iso : fecha.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

export function Bitacora({ datos, alCerrar }: { datos: BitacoraData; alCerrar: () => void }) {
  return (
    <aside className="fixed inset-0 z-10 flex flex-col bg-panel p-4 md:static md:w-[26rem] md:shrink-0 md:rounded-2xl" aria-label="Bitácora auditable">
      <div className="mb-2 flex items-center justify-between">
        <h2 className="font-semibold">Bitácora auditable</h2>
        <button className="rounded-full px-3 py-1 text-sm text-suave hover:bg-alto" onClick={alCerrar}>
          Cerrar
        </button>
      </div>

      <div className="mb-3">
        <span
          className={`inline-block rounded-full px-3 py-1 text-xs font-semibold ${
            datos.integra ? "bg-emerald-500/10 text-emerald-300" : "bg-rose-500/15 text-rose-300"
          }`}
        >
          {datos.integra ? `Cadena SHA-256 íntegra · ${datos.total} eventos` : "Integridad de la cadena alterada"}
        </span>
      </div>

      <div className="min-h-0 flex-1 space-y-2 overflow-y-auto pr-1">
        {datos.eventos.length === 0 ? (
          <p className="rounded-xl bg-tarjeta p-3 text-sm text-tenue">
            Aún no hay decisiones registradas. Aquí aparecerá cada pago aprobado, frenado, por verificar o rechazado.
          </p>
        ) : (
          datos.eventos.map((evento) => {
            const meta = ACCIONES[evento.accion] ?? { etiqueta: evento.accion, color: "bg-alto text-suave" };
            return (
              <article key={evento.id} className="space-y-1 rounded-xl bg-tarjeta p-3 text-sm">
                <div className="flex items-center justify-between gap-2">
                  <span className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${meta.color}`}>{meta.etiqueta}</span>
                  <span className="text-[11px] text-tenue">{horaLocal(evento.fecha)}</span>
                </div>
                <p className="text-suave">{evento.detalle}</p>
                <p className="font-mono text-[10px] text-tenue">sha256: {evento.hash.slice(0, 12)}…</p>
              </article>
            );
          })
        )}
      </div>
    </aside>
  );
}
