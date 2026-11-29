import { useEffect, useState } from "react";
import { crearApi, ErrorApi } from "../api";
import type { GastoFijoPlan, MetaPlan, PlanFreelancer, PlanFreelancerEntrada, ProyectoPlan } from "../types";

function vacioProyecto(hoy: string): ProyectoPlan {
  return { cliente: "", nombre: "", monto: "250.00", fecha_cobro: hoy, estado: "pendiente" };
}

function vacioGasto(): GastoFijoPlan {
  return { nombre: "", monto: "100.00", dia_mes: 1, destino_tipo: "belotag", destino_valor: "" };
}

function vaciaMeta(): MetaPlan {
  return { nombre: "", objetivo: "500.00", ahorrado: "0.00", porcentaje_ingreso: 10 };
}

export function OnboardingFreelancer({
  planInicial,
  alGuardar,
  alCancelar,
}: {
  planInicial: PlanFreelancer;
  alGuardar: (plan: PlanFreelancer) => void;
  alCancelar?: () => void;
}) {
  const apiFreelancer = crearApi("freelancer");
  const [proyectos, setProyectos] = useState<ProyectoPlan[]>(planInicial.proyectos);
  const [gastos, setGastos] = useState<GastoFijoPlan[]>(planInicial.gastos);
  const [metas, setMetas] = useState<MetaPlan[]>(planInicial.metas);
  const [ocupado, setOcupado] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setProyectos(planInicial.proyectos);
    setGastos(planInicial.gastos);
    setMetas(planInicial.metas);
  }, [planInicial]);

  async function cargarEjemplo() {
    setOcupado(true);
    setError(null);
    try {
      const ejemplo = await apiFreelancer.ejemploPlanFreelancer();
      setProyectos(ejemplo.proyectos);
      setGastos(ejemplo.gastos);
      setMetas(ejemplo.metas);
    } catch (err) {
      setError(err instanceof ErrorApi ? err.message : "No pude cargar el ejemplo.");
    } finally {
      setOcupado(false);
    }
  }

  async function guardar(e: React.FormEvent) {
    e.preventDefault();
    setOcupado(true);
    setError(null);
    const entrada: PlanFreelancerEntrada = {
      proyectos: proyectos.filter((p) => p.cliente.trim() && p.nombre.trim()).map((p) => ({
        cliente: p.cliente.trim(),
        nombre: p.nombre.trim(),
        monto: p.monto.trim(),
        fecha_cobro: p.fecha_cobro,
        estado: p.estado === "cobrado" ? "cobrado" : "pendiente",
      })),
      gastos: gastos.filter((g) => g.nombre.trim()).map((g) => ({
        nombre: g.nombre.trim(),
        monto: g.monto.trim(),
        dia_mes: Number(g.dia_mes) || 1,
        destino_tipo: g.destino_tipo,
        destino_valor: g.destino_valor.trim(),
      })),
      metas: metas.filter((m) => m.nombre.trim()).map((m) => ({
        nombre: m.nombre.trim(),
        objetivo: m.objetivo.trim(),
        ahorrado: m.ahorrado.trim() || "0.00",
        porcentaje_ingreso: Number(m.porcentaje_ingreso) || 0,
      })),
    };
    try {
      const guardado = await apiFreelancer.guardarPlanFreelancer(entrada);
      alGuardar(guardado);
    } catch (err) {
      setError(err instanceof ErrorApi ? err.message : "Revisa los montos y fechas (ej. 250.00).");
    } finally {
      setOcupado(false);
    }
  }

  const campo = "rounded-lg bg-fondo px-2.5 py-1.5 text-xs text-texto outline-none focus:ring-1 focus:ring-violet-300/70";

  return (
    <section className="flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto rounded-2xl bg-panel p-4" aria-label="Configuración inicial freelancer">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-lg font-bold tracking-tight">Tu plan financiero como freelancer</h2>
          <p className="text-xs text-suave">
            Define tus proyectos, cuándo te pagan, tus gastos fijos y metas de ahorro. Los destinos de tus gastos fijos quedan como proveedores de confianza. Tú apruebas cada pago.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            className="rounded-full bg-alto px-4 py-1.5 text-xs font-semibold text-texto hover:brightness-110"
            disabled={ocupado}
            onClick={cargarEjemplo}
          >
            Cargar ejemplo de Valentina (1 clic)
          </button>
          {alCancelar && (
            <button type="button" className="rounded-full px-3 py-1.5 text-xs text-suave hover:bg-alto" onClick={alCancelar}>
              {planInicial.configurado ? "Volver al panel" : "Saltar y probar un cobro"}
            </button>
          )}
        </div>
      </div>

      {error && <p role="alert" className="rounded-lg bg-rose-500/10 p-2.5 text-xs text-rose-200">{error}</p>}

      <form className="space-y-4" onSubmit={guardar}>
        <div className="space-y-2 rounded-xl bg-tarjeta p-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold">1. Proyectos y cobros esperados</h3>
            <button type="button" className="rounded-full bg-alto px-3 py-1 text-xs text-suave hover:text-texto" onClick={() => setProyectos((v) => [...v, vacioProyecto(planInicial.hoy)])}>
              + Proyecto
            </button>
          </div>
          {proyectos.length === 0 && <p className="text-xs text-tenue">Sin proyectos todavía. Agrega uno o carga el ejemplo en 1 clic.</p>}
          {proyectos.map((p, i) => (
            <div key={i} className="grid gap-2 sm:grid-cols-[1fr_1fr_7rem_9rem_auto]">
              <input className={campo} placeholder="Cliente" value={p.cliente} onChange={(e) => setProyectos((l) => l.map((x, idx) => (idx === i ? { ...x, cliente: e.target.value } : x)))} />
              <input className={campo} placeholder="Proyecto" value={p.nombre} onChange={(e) => setProyectos((l) => l.map((x, idx) => (idx === i ? { ...x, nombre: e.target.value } : x)))} />
              <input className={campo} placeholder="650.00" value={p.monto} onChange={(e) => setProyectos((l) => l.map((x, idx) => (idx === i ? { ...x, monto: e.target.value } : x)))} />
              <input type="date" className={campo} value={p.fecha_cobro} onChange={(e) => setProyectos((l) => l.map((x, idx) => (idx === i ? { ...x, fecha_cobro: e.target.value } : x)))} />
              <button type="button" className="rounded-lg px-2 py-1 text-xs text-rose-300 hover:bg-alto" onClick={() => setProyectos((l) => l.filter((_, idx) => idx !== i))}>
                Quitar
              </button>
            </div>
          ))}
        </div>

        <div className="space-y-2 rounded-xl bg-tarjeta p-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold">2. Gastos recurrentes mensuales</h3>
            <button type="button" className="rounded-full bg-alto px-3 py-1 text-xs text-suave hover:text-texto" onClick={() => setGastos((v) => [...v, vacioGasto()])}>
              + Gasto fijo
            </button>
          </div>
          {gastos.length === 0 && <p className="text-xs text-tenue">Sin gastos fijos cargados.</p>}
          {gastos.map((g, i) => (
            <div key={i} className="grid gap-2 sm:grid-cols-[1fr_7rem_5rem_7rem_1fr_auto]">
              <input className={campo} placeholder="Servicio / proveedor" value={g.nombre} onChange={(e) => setGastos((l) => l.map((x, idx) => (idx === i ? { ...x, nombre: e.target.value } : x)))} />
              <input className={campo} placeholder="150.00" value={g.monto} onChange={(e) => setGastos((l) => l.map((x, idx) => (idx === i ? { ...x, monto: e.target.value } : x)))} />
              <input type="number" min={1} max={31} className={campo} placeholder="Día" value={g.dia_mes} onChange={(e) => setGastos((l) => l.map((x, idx) => (idx === i ? { ...x, dia_mes: Number(e.target.value) } : x)))} />
              <select className={campo} value={g.destino_tipo} onChange={(e) => setGastos((l) => l.map((x, idx) => (idx === i ? { ...x, destino_tipo: e.target.value as GastoFijoPlan["destino_tipo"] } : x)))}>
                <option value="belotag">Belotag</option>
                <option value="red_1">Red 1</option>
                <option value="red_2">Red 2</option>
              </select>
              <input className={campo} placeholder="Destino confiable" value={g.destino_valor} onChange={(e) => setGastos((l) => l.map((x, idx) => (idx === i ? { ...x, destino_valor: e.target.value } : x)))} />
              <button type="button" className="rounded-lg px-2 py-1 text-xs text-rose-300 hover:bg-alto" onClick={() => setGastos((l) => l.filter((_, idx) => idx !== i))}>
                Quitar
              </button>
            </div>
          ))}
        </div>

        <div className="space-y-2 rounded-xl bg-tarjeta p-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold">3. Metas de ahorro (% de cada ingreso)</h3>
            <button type="button" className="rounded-full bg-alto px-3 py-1 text-xs text-suave hover:text-texto" onClick={() => setMetas((v) => [...v, vaciaMeta()])}>
              + Meta
            </button>
          </div>
          {metas.length === 0 && <p className="text-xs text-tenue">Sin metas de ahorro definidas.</p>}
          {metas.map((m, i) => (
            <div key={i} className="grid gap-2 sm:grid-cols-[1fr_7rem_7rem_6rem_auto]">
              <input className={campo} placeholder="Nombre de la meta" value={m.nombre} onChange={(e) => setMetas((l) => l.map((x, idx) => (idx === i ? { ...x, nombre: e.target.value } : x)))} />
              <input className={campo} placeholder="Objetivo (1000.00)" value={m.objetivo} onChange={(e) => setMetas((l) => l.map((x, idx) => (idx === i ? { ...x, objetivo: e.target.value } : x)))} />
              <input className={campo} placeholder="Ahorrado (0.00)" value={m.ahorrado} onChange={(e) => setMetas((l) => l.map((x, idx) => (idx === i ? { ...x, ahorrado: e.target.value } : x)))} />
              <input type="number" min={0} max={100} className={campo} placeholder="% ingreso" value={m.porcentaje_ingreso} onChange={(e) => setMetas((l) => l.map((x, idx) => (idx === i ? { ...x, porcentaje_ingreso: Number(e.target.value) } : x)))} />
              <button type="button" className="rounded-lg px-2 py-1 text-xs text-rose-300 hover:bg-alto" onClick={() => setMetas((l) => l.filter((_, idx) => idx !== i))}>
                Quitar
              </button>
            </div>
          ))}
        </div>

        <div className="flex justify-end">
          <button type="submit" className="rounded-full bg-marca px-6 py-2.5 text-sm font-semibold text-white hover:brightness-110" disabled={ocupado}>
            {ocupado ? "Guardando…" : "Guardar y abrir mi panel"}
          </button>
        </div>
      </form>
    </section>
  );
}
