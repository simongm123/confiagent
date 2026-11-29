import { useState } from "react";
import { crearApi, ErrorApi, monto } from "../api";
import type { PlanFreelancer, TarjetaPropuesta } from "../types";

const BADGE_COBRO = {
  vencido: { texto: (d: number) => `Vencido hace ${d}d`, color: "bg-rose-500/15 text-rose-300" },
  hoy: { texto: () => "Cobra hoy", color: "bg-amber-500/15 text-amber-300" },
  proximo: { texto: (d: number) => `En ${d}d`, color: "bg-sky-500/15 text-sky-300" },
  al_dia: { texto: (d: number) => `En ${d}d`, color: "bg-alto text-suave" },
  cobrado: { texto: () => "Cobrado", color: "bg-emerald-500/10 text-emerald-300" },
};

export function PanelFreelancer({
  plan,
  alProponerIngreso,
  alEditarPlan,
}: {
  plan: PlanFreelancer;
  alProponerIngreso: (tarjeta: TarjetaPropuesta) => void;
  alEditarPlan: () => void;
}) {
  const apiFreelancer = crearApi("freelancer");
  const [montoCop, setMontoCop] = useState("10000");
  const [contraparte, setContraparte] = useState("Cliente Colombia");
  const [ocupado, setOcupado] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const tasaAsk = plan.tasa_cop ? Number(plan.tasa_cop.ask) : 3520;
  const copNum = Number(montoCop);
  const usdtEstimado = Number.isFinite(copNum) && copNum > 0 && tasaAsk > 0 ? (copNum / tasaAsk).toFixed(2) : null;

  async function proponerCop(e: React.FormEvent) {
    e.preventDefault();
    if (!Number.isFinite(copNum) || copNum <= 0 || ocupado) return;
    setOcupado(true);
    setError(null);
    try {
      const tarjeta = await apiFreelancer.proponerIngresoCop({
        monto_cop: Math.round(copNum),
        contraparte: contraparte.trim() || "Cliente",
      });
      alProponerIngreso(tarjeta);
    } catch (err) {
      setError(err instanceof ErrorApi ? err.message : "No pude calcular el ingreso en COP.");
    } finally {
      setOcupado(false);
    }
  }

  async function cobrar(id: number) {
    if (ocupado) return;
    setOcupado(true);
    setError(null);
    try {
      const tarjeta = await apiFreelancer.cobrarProyecto(id);
      alProponerIngreso(tarjeta);
    } catch (err) {
      setError(err instanceof ErrorApi ? err.message : "No pude preparar ese cobro.");
    } finally {
      setOcupado(false);
    }
  }

  return (
    <section className="max-h-[32vh] shrink-0 overflow-y-auto rounded-xl bg-tarjeta p-3 text-xs" aria-label="Control freelancer">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-3">
          <span>
            <strong className="text-texto">Por cobrar:</strong> {monto(plan.resumen.por_cobrar)} USDT
          </span>
          {plan.resumen.cantidad_vencidos > 0 && (
            <span className="rounded-full bg-rose-500/15 px-2.5 py-0.5 font-semibold text-rose-300">
              {plan.resumen.cantidad_vencidos} cobro vencido ({monto(plan.resumen.vencido)} USDT)
            </span>
          )}
          <span>
            <strong className="text-texto">Gastos fijos:</strong> {monto(plan.resumen.gastos_fijos)} USDT
          </span>
          <span>
            <strong className="text-texto">Metas:</strong> {monto(plan.resumen.ahorro_acumulado)} / {monto(plan.resumen.ahorro_objetivo)} USDT
          </span>
          <span>
            <strong className="text-violet-200">Libre tras gastos fijos:</strong> {monto(plan.resumen.libre_real)} USDT
          </span>
        </div>
        <button type="button" className="rounded-full bg-alto px-3 py-1 font-medium text-suave hover:text-texto" onClick={alEditarPlan}>
          Editar plan
        </button>
      </div>

      <details className="mt-2">
        <summary className="cursor-pointer font-medium text-suave hover:text-texto">
          Ver mis cobros, metas e ingresos en pesos
        </summary>

        {error && <p role="alert" className="mt-2 rounded-lg bg-rose-500/10 p-2 text-rose-200">{error}</p>}

        <div className="mt-2 grid gap-3 lg:grid-cols-3">
          <div className="space-y-1.5 rounded-lg bg-panel p-2.5">
            <p className="font-semibold text-texto">Proyectos por fecha ({plan.hoy})</p>
            {plan.proyectos.map((p) => {
              const badge = BADGE_COBRO[p.estado_fecha ?? "al_dia"];
              return (
                <div key={p.id} className="flex items-center justify-between gap-2 border-t border-white/5 pt-1.5">
                  <div className="min-w-0">
                    <p className="truncate font-medium text-texto">{p.cliente} · {monto(p.monto)}</p>
                    <p className="truncate text-[11px] text-tenue">{p.nombre} · {p.fecha_cobro}</p>
                  </div>
                  <div className="flex shrink-0 items-center gap-1.5">
                    <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${badge.color}`}>
                      {badge.texto(p.dias ?? 0)}
                    </span>
                    {p.estado !== "cobrado" && p.id !== undefined && (
                      <button
                        type="button"
                        className="rounded-full bg-marca px-2.5 py-0.5 text-[10px] font-semibold text-white"
                        disabled={ocupado}
                        onClick={() => cobrar(p.id!)}
                      >
                        Ya me pagó
                      </button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>

          <form className="space-y-2 rounded-lg bg-panel p-2.5" onSubmit={proponerCop}>
            <p className="font-semibold text-texto">Ingresar pesos colombianos (COP → USDT)</p>
            <div className="grid grid-cols-2 gap-1.5">
              <input
                type="number"
                min={1}
                className="rounded-lg bg-fondo px-2 py-1 text-texto outline-none"
                aria-label="Monto en pesos colombianos"
                value={montoCop}
                onChange={(e) => setMontoCop(e.target.value)}
              />
              <input
                className="rounded-lg bg-fondo px-2 py-1 text-texto outline-none"
                aria-label="Quién envía"
                value={contraparte}
                onChange={(e) => setContraparte(e.target.value)}
              />
            </div>
            <div className="flex items-center justify-between gap-2">
              <span className="text-[11px] text-tenue">
                {usdtEstimado ? `≈ ${usdtEstimado.replace(".", ",")} USDT (${plan.tasa_cop ? "Belo" : "ref."})` : "Monto inválido"}
              </span>
              <button type="submit" className="rounded-full bg-marca px-3 py-1 font-semibold text-white" disabled={ocupado || !usdtEstimado}>
                Proponer ingreso
              </button>
            </div>
            <p className="text-[10px] text-tenue">Saldo de ejemplo: la demo no se conecta a cuentas reales.</p>
          </form>

          <div className="space-y-1.5 rounded-lg bg-panel p-2.5">
            <p className="font-semibold text-texto">Metas (solo anotadas) y gastos fijos</p>
            {plan.metas.map((m) => {
              const pct = Number(m.objetivo) > 0 ? Math.min(100, Math.round((Number(m.ahorrado) / Number(m.objetivo)) * 100)) : 0;
              return (
                <div key={m.id} className="space-y-0.5">
                  <div className="flex justify-between text-[11px]">
                    <span className="text-suave">{m.nombre} ({m.porcentaje_ingreso}%)</span>
                    <span className="text-tenue">{monto(m.ahorrado)} / {monto(m.objetivo)}</span>
                  </div>
                  <div className="h-1.5 overflow-hidden rounded-full bg-alto">
                    <div className="h-full rounded-full bg-emerald-400" style={{ width: `${pct}%` }} />
                  </div>
                </div>
              );
            })}
            <p className="pt-1 text-[11px] text-tenue">
              Gastos fijos ({plan.gastos.length}): {plan.gastos.map((g) => `${g.nombre} (${monto(g.monto)})`).join(" · ")}
            </p>
          </div>
        </div>
      </details>
    </section>
  );
}
