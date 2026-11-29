import { monto } from "../api";
import type { Movimiento } from "../types";

export function Movimientos({ filas, alCerrar }: { filas: Movimiento[]; alCerrar: () => void }) {
  return (
    <aside className="fixed inset-0 z-10 flex flex-col bg-panel p-4 md:static md:w-[26rem] md:shrink-0 md:rounded-2xl" aria-label="Movimientos">
      <div className="mb-3 flex items-center justify-between">
        <h2 className="font-semibold">Ingresos y egresos</h2>
        <button className="rounded-full px-3 py-1 text-sm text-suave hover:bg-alto" onClick={alCerrar}>
          Cerrar
        </button>
      </div>
      <div
        className="min-h-0 flex-1 overflow-y-auto"
        role="region"
        aria-label="Tabla de ingresos y egresos"
        tabIndex={0}
      >
        <table className="w-full text-sm">
          <thead className="sticky top-0 bg-panel text-left text-[11px] uppercase text-tenue">
            <tr>
              <th className="py-1 font-medium">Detalle</th>
              <th className="py-1 text-right font-medium">Monto</th>
              <th className="py-1 text-right font-medium">Saldo</th>
            </tr>
          </thead>
          <tbody>
            {filas.map((fila) => (
              <tr key={fila.id} className="border-t border-white/5 align-top">
                <td className="py-2 pr-2">
                  {fila.contraparte}
                  <span className="block text-[11px] text-tenue">
                    {fila.fecha}
                    {fila.numero && ` · ${fila.numero}`}
                    {fila.tipo === "pago" && fila.comision !== "0.00" && ` · comisión ${monto(fila.comision)}`}
                  </span>
                </td>
                <td className={`py-2 text-right tabular-nums ${fila.tipo === "pago" ? "" : "text-emerald-300"}`}>
                  {fila.tipo === "pago" ? "−" : "+"}
                  {monto(fila.monto)}
                </td>
                <td className="py-2 pl-2 text-right tabular-nums text-suave">{monto(fila.saldo)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </aside>
  );
}
