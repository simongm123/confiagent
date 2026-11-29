import { useState } from "react";
import { monto } from "../api";
import type { Destino, TarjetaPago as Datos } from "../types";
import { Decision } from "./Decision";

const ESTADOS = {
  lista: { nombre: "Lista", color: "bg-emerald-500/10 text-emerald-300", aviso: "" },
  por_verificar: { nombre: "Por verificar", color: "bg-amber-500/10 text-amber-300", aviso: "bg-amber-500/10 text-amber-200" },
  frenada: { nombre: "Frenada", color: "bg-rose-500/15 text-rose-300", aviso: "bg-rose-500/10 text-rose-200" },
};
const REDES = { belotag: "Belotag", red_1: "Red 1", red_2: "Red 2" };

const describir = (destino: Destino) => `${REDES[destino.tipo]} · ${destino.valor}`;

function Dato({ nombre, valor }: { nombre: string; valor: string }) {
  return (
    <div>
      <dt className="text-[11px] text-tenue">{nombre}</dt>
      <dd className="text-sm font-semibold">{valor}</dd>
    </div>
  );
}

export function TarjetaPago({ datos, alTerminar }: { datos: Datos; alTerminar: () => void }) {
  const [verificado, setVerificado] = useState(false);
  const estado = ESTADOS[datos.estado];
  const cambioDestino = datos.motivos.some((m) => m.codigo === "DESTINO_CAMBIADO");
  const puede = datos.estado === "lista" || (datos.estado === "por_verificar" && verificado);

  return (
    <article className="space-y-3 rounded-xl bg-tarjeta p-4">
      <header className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h3 className="font-semibold">{datos.beneficiario ?? "No pude identificar quién cobra"}</h3>
          <p className="text-xs text-tenue">
            Factura {datos.numero ?? "sin número"}
            {datos.ejemplo && " · ejemplo ya leído, sin IA"}
          </p>
        </div>
        <span className={`rounded-full px-3 py-1 text-xs font-semibold uppercase tracking-wide ${estado.color}`}>{estado.nombre}</span>
      </header>

      {datos.motivos.length > 0 && (
        <ul className={`space-y-1 rounded-lg p-3 text-sm ${estado.aviso}`}>
          {datos.motivos.map((motivo) => (
            <li key={motivo.codigo}>{motivo.texto}</li>
          ))}
        </ul>
      )}

      {cambioDestino && datos.destino && datos.destino_registrado && (
        <div className="grid gap-2 sm:grid-cols-2">
          <div className="rounded-lg bg-panel p-3">
            <p className="text-[11px] uppercase tracking-wide text-tenue">Destino registrado</p>
            <p className="break-all font-mono text-sm text-emerald-300">{describir(datos.destino_registrado)}</p>
          </div>
          <div className="rounded-lg bg-rose-500/10 p-3">
            <p className="text-[11px] uppercase tracking-wide text-rose-300">Destino en la factura</p>
            <p className="break-all font-mono text-sm text-rose-200">{describir(datos.destino)}</p>
          </div>
        </div>
      )}

      <dl className="grid grid-cols-2 gap-2 rounded-lg bg-panel px-3 py-2 sm:grid-cols-4">
        <Dato nombre="Monto" valor={monto(datos.monto)} />
        <Dato nombre="Comisión" valor={monto(datos.comision)} />
        <Dato nombre="Sale en total" valor={monto(datos.total)} />
        <Dato nombre="Te quedaría" valor={monto(datos.saldo_despues)} />
      </dl>

      {!cambioDestino && datos.destino && <p className="break-all text-xs text-tenue">Destino: {describir(datos.destino)}</p>}

      {datos.estado === "por_verificar" && (
        <label className="flex items-start gap-2 text-sm text-suave">
          <input type="checkbox" className="mt-1" checked={verificado} onChange={(e) => setVerificado(e.target.checked)} />
          Lo verifiqué por un contacto que ya tenía, no por el de este mensaje.
        </label>
      )}

      <Decision
        propuestaId={datos.propuesta_id}
        accion={datos.estado === "frenada" ? "" : "Aprobar pago"}
        resumen={`Vas a pagar ${monto(datos.total)} USDT (con comisión) a ${datos.beneficiario}. El pago es simulado.`}
        puede={puede}
        verificado={verificado}
        alTerminar={alTerminar}
      />
    </article>
  );
}
