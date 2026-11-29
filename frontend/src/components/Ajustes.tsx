import { useEffect, useState, type FormEvent } from "react";
import { crearApi, ErrorApi, monto } from "../api";
import type { Perfil, Proveedor, ProveedorNuevo, Resumen, TarjetaPropuesta } from "../types";

const REDES = { belotag: "Belotag", red_1: "Red 1", red_2: "Red 2" };
const VACIO: ProveedorNuevo = { nombre: "", destino_tipo: "belotag", destino_valor: "", dominio_correo: "" };
const campo = "w-full min-w-0 rounded-lg bg-fondo px-3 py-2 text-sm text-texto outline-none focus:ring-1 focus:ring-violet-300/70";
const principal = "rounded-full bg-marca px-4 py-2 text-sm font-semibold text-white hover:brightness-110";

// "2.000", "2.000,50", "2,000.50" y "2000" son el mismo tipo de dato. Devuelve null si no es un monto.
function aMonto(escrito: string): string | null {
  let texto = escrito.replace(/[\s$]/g, "");
  if (/^\d{1,3}(\.\d{3})+(,\d{1,2})?$/.test(texto)) texto = texto.replace(/\./g, "").replace(",", ".");
  else if (/^\d{1,3}(,\d{3})+(\.\d{1,2})?$/.test(texto)) texto = texto.replace(/,/g, "");
  else texto = texto.replace(",", ".");
  return /^\d{1,9}(\.\d{1,2})?$/.test(texto) && Number(texto) > 0 ? Number(texto).toFixed(2) : null;
}

// Nada se guarda desde aquí: cada envío crea una tarjeta que la persona confirma en la conversación.
export function Ajustes({
  perfil,
  resumen,
  alProponer,
  alCerrar,
}: {
  perfil: Perfil;
  resumen: Resumen;
  alProponer: (tarjeta: TarjetaPropuesta) => void;
  alCerrar: () => void;
}) {
  const [limite, setLimite] = useState(resumen.limite_por_pago ?? "");
  const [presupuesto, setPresupuesto] = useState(resumen.presupuesto_mes ?? "");
  const [proveedores, setProveedores] = useState<Proveedor[]>([]);
  const [nuevo, setNuevo] = useState<ProveedorNuevo>(VACIO);
  const [error, setError] = useState("");

  useEffect(() => {
    crearApi(perfil).proveedores().then(setProveedores).catch(() => setError("No pude leer tus proveedores."));
  }, [perfil]);

  async function proponer(evento: FormEvent, pedir: () => Promise<TarjetaPropuesta>) {
    evento.preventDefault();
    setError("");
    try {
      alProponer(await pedir());
    } catch (fallo) {
      setError(fallo instanceof ErrorApi ? fallo.message : "No hubo conexión.");
    }
  }

  const cambiar = (dato: Partial<ProveedorNuevo>) => setNuevo((actual) => ({ ...actual, ...dato }));

  return (
    <aside className="fixed inset-0 z-10 flex flex-col gap-3 overflow-y-auto bg-panel p-4 md:static md:w-[26rem] md:shrink-0 md:rounded-2xl" aria-label="Ajustes">
      <div className="flex items-center justify-between">
        <h2 className="font-semibold">Ajustes</h2>
        <button className="rounded-full px-3 py-1 text-sm text-suave hover:bg-alto" onClick={alCerrar}>
          Cerrar
        </button>
      </div>
      <p className="text-xs text-tenue">Nada cambia hasta que confirmes la tarjeta en la conversación.</p>
      {error && <p role="alert" className="rounded-lg bg-rose-500/10 p-2.5 text-xs text-rose-200">{error}</p>}

      <form
        className="space-y-2 rounded-xl bg-tarjeta p-3"
        onSubmit={(e) => {
          const [nuevoLimite, nuevoPresupuesto] = [aMonto(limite), aMonto(presupuesto)];
          if (!nuevoLimite || !nuevoPresupuesto) {
            e.preventDefault();
            setError("Escribe cada monto mayor que cero, por ejemplo 2000 o 2.000,50.");
            return;
          }
          proponer(e, () =>
            crearApi(perfil).proponerRegla({
              limite_por_pago: nuevoLimite !== resumen.limite_por_pago ? nuevoLimite : null,
              presupuesto_mes: nuevoPresupuesto !== resumen.presupuesto_mes ? nuevoPresupuesto : null,
            }),
          );
        }}
      >
        <h3 className="text-sm font-semibold">Mis reglas</h3>
        <label className="block text-xs text-suave">
          Límite por pago (USDT)
          <input className={campo} inputMode="decimal" value={limite} onChange={(e) => setLimite(e.target.value)} />
        </label>
        <label className="block text-xs text-suave">
          Presupuesto del mes (USDT)
          <input className={campo} inputMode="decimal" value={presupuesto} onChange={(e) => setPresupuesto(e.target.value)} />
        </label>
        <p className="text-[11px] text-tenue">Este mes llevas gastado {monto(resumen.gastado_mes)}.</p>
        <button
          className={principal}
          disabled={limite === resumen.limite_por_pago && presupuesto === resumen.presupuesto_mes}
        >
          Proponer cambio
        </button>
      </form>

      <section className="space-y-2 rounded-xl bg-tarjeta p-3">
        <h3 className="text-sm font-semibold">Proveedores de confianza ({proveedores.length})</h3>
        <ul className="divide-y divide-white/5">
          {proveedores.map((p) => (
            <li key={p.nombre} className="py-1.5 text-xs">
              <div className="flex justify-between gap-2">
                <span className="font-medium">{p.nombre}</span>
                <span className="shrink-0 text-tenue">{p.pagos ? `${p.pagos} pagos` : "sin pagos"}</span>
              </div>
              <p className="break-all text-tenue">
                {REDES[p.destino.tipo]} · {p.destino.valor}
                {p.dominio_correo && ` · @${p.dominio_correo}`}
              </p>
            </li>
          ))}
        </ul>
      </section>

      <form className="space-y-2 rounded-xl bg-tarjeta p-3" onSubmit={(e) => proponer(e, () => crearApi(perfil).proponerProveedor(nuevo))}>
        <h3 className="text-sm font-semibold">Agregar un proveedor</h3>
        <input className={campo} aria-label="Nombre del proveedor" placeholder="Nombre, tal como sale en sus facturas" required maxLength={200} value={nuevo.nombre} onChange={(e) => cambiar({ nombre: e.target.value })} />
        <div className="flex gap-2">
          <select className={campo.replace("w-full", "w-32 shrink-0")} aria-label="Tipo de cuenta" value={nuevo.destino_tipo} onChange={(e) => cambiar({ destino_tipo: e.target.value as ProveedorNuevo["destino_tipo"] })}>
            {Object.entries(REDES).map(([valor, nombre]) => (
              <option key={valor} value={valor}>{nombre}</option>
            ))}
          </select>
          <input className={campo} aria-label="Cuenta" placeholder="Cuenta" required maxLength={200} value={nuevo.destino_valor} onChange={(e) => cambiar({ destino_valor: e.target.value })} />
        </div>
        <input className={campo} aria-label="Dominio de su correo" placeholder="Dominio de su correo (opcional): empresa.example" maxLength={253} value={nuevo.dominio_correo} onChange={(e) => cambiar({ dominio_correo: e.target.value })} />
        <button className={principal}>Agregar proveedor</button>
      </form>
    </aside>
  );
}
