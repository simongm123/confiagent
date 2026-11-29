import { useState } from "react";
import { crearApi, ErrorApi, monto } from "../api";
import type { Destino, Perfil, PreciosBelo, TarjetaPago as Datos, TarjetaPropuesta } from "../types";
import { Decision } from "./Decision";
import { RecorridoPago, type Avance } from "./RecorridoPago";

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

function horaVigencia(iso?: string): string | null {
  if (!iso) return null;
  const fecha = new Date(iso);
  if (Number.isNaN(fecha.getTime())) return null;
  return fecha.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

function referenciaLocal(total: string | null, precios?: PreciosBelo | null): string | null {
  if (!total || !precios?.disponible) return null;
  const usdt = Number(total);
  if (!Number.isFinite(usdt) || usdt <= 0) return null;
  const partes = (["COP", "ARS"] as const)
    .map((moneda) => {
      const par = precios.pares[moneda];
      if (!par) return null;
      const valor = Math.round(usdt * Number(par.bid));
      return `≈ ${new Intl.NumberFormat("es-CO", { maximumFractionDigits: 0 }).format(valor)} ${moneda}`;
    })
    .filter(Boolean);
  return partes.length ? `Ref. Belo en vivo: ${partes.join(" · ")}` : null;
}

export function TarjetaPago({
  perfil = "agencia",
  datos,
  precios,
  alProponerRegla,
  alTerminar,
}: {
  perfil?: Perfil;
  datos: Datos;
  precios?: PreciosBelo | null;
  alProponerRegla?: (tarjeta: TarjetaPropuesta) => void;
  alTerminar: () => void;
}) {
  const [verificado, setVerificado] = useState(false);
  const [resuelta, setResuelta] = useState<Avance | null>(null);
  const [proponiendo, setProponiendo] = useState(false);
  const [propuesto, setPropuesto] = useState(false);
  const [errorAjuste, setErrorAjuste] = useState<string | null>(null);
  const estado = ESTADOS[datos.estado];
  const cambioDestino = datos.motivos.some((m) => m.codigo === "DESTINO_CAMBIADO");
  const puede = datos.estado === "lista" || (datos.estado === "por_verificar" && verificado);
  const vigencia = datos.estado !== "frenada" ? horaVigencia(datos.vence) : null;
  const refLocal = referenciaLocal(datos.total, precios);
  // Una comisión de cero no se muestra; si no se pudo calcular (null), se ve el guion.
  const sinComision = datos.comision === "0.00";
  const detalleComision = sinComision ? "" : ` (${monto(datos.monto)} + ${monto(datos.comision)} de comisión)`;

  async function proponerAjuste() {
    if (!datos.contrafactual || proponiendo || propuesto) return;
    setProponiendo(true);
    setErrorAjuste(null);
    try {
      const tarjeta = await crearApi(perfil).proponerRegla({
        limite_por_pago: datos.contrafactual.limite_por_pago,
        presupuesto_mes: datos.contrafactual.presupuesto_mes,
      });
      setPropuesto(true);
      alProponerRegla?.(tarjeta);
    } catch (error) {
      setErrorAjuste(error instanceof ErrorApi ? error.message : "No pude preparar el ajuste.");
    } finally {
      setProponiendo(false);
    }
  }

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

      <dl className={`grid grid-cols-2 gap-2 rounded-lg bg-panel px-3 py-2 ${sinComision ? "sm:grid-cols-3" : "sm:grid-cols-4"}`}>
        <Dato nombre="Monto" valor={monto(datos.monto)} />
        {!sinComision && <Dato nombre="Comisión" valor={monto(datos.comision)} />}
        <Dato nombre="Sale en total" valor={monto(datos.total)} />
        <Dato nombre="Te quedaría" valor={monto(datos.saldo_despues)} />
      </dl>

      {!cambioDestino && datos.destino && <p className="break-all text-xs text-tenue">Destino: {describir(datos.destino)}</p>}

      {(vigencia || refLocal) && (
        <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-tenue">
          {vigencia && (
            <span>
              Esta propuesta vence a las {vigencia}
            </span>
          )}
          {refLocal && <span>{refLocal}</span>}
        </div>
      )}

      {datos.contrafactual && (
        <div className="space-y-2 rounded-lg border border-marca/40 bg-marca/10 p-3 text-sm">
          <p className="text-xs font-semibold uppercase tracking-wide text-violet-200">Ajuste mínimo verificado</p>
          <p className="text-suave">{datos.contrafactual.texto}</p>
          {errorAjuste && <p className="text-xs text-rose-300">{errorAjuste}</p>}
          {alProponerRegla && !propuesto && (
            <button
              type="button"
              className="rounded-full bg-alto px-4 py-1.5 text-xs font-semibold text-texto hover:bg-marca hover:text-white"
              disabled={proponiendo}
              onClick={proponerAjuste}
            >
              {proponiendo ? "Preparando…" : "Proponer este ajuste"}
            </button>
          )}
          {propuesto && <p className="text-xs text-emerald-300">Propuesta de regla creada abajo para confirmar.</p>}
        </div>
      )}

      {datos.estado === "por_verificar" && (
        <label className="flex items-start gap-2 text-sm text-suave">
          <input type="checkbox" className="mt-1" checked={verificado} onChange={(e) => setVerificado(e.target.checked)} />
          Lo verifiqué por un contacto que ya tenía, no por el de este mensaje.
        </label>
      )}

      <RecorridoPago avance={resuelta ?? (datos.estado === "frenada" ? "frenada" : "pendiente")} />

      <Decision
        alResolver={(aprobado) => setResuelta(aprobado ? "pagada" : "descartada")}
        perfil={perfil}
        propuestaId={datos.propuesta_id}
        accion={datos.estado === "frenada" ? "" : "Aprobar pago"}
        resumen={`Vas a pagar ${monto(datos.total)} USDT${detalleComision} a ${datos.beneficiario}. El pago es simulado.`}
        puede={puede}
        verificado={verificado}
        alTerminar={alTerminar}
      />
    </article>
  );
}
