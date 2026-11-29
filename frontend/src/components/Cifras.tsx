import { monto } from "../api";
import type { Resumen } from "../types";

function Cifra({ nombre, valor, nota, destacada }: { nombre: string; valor: string; nota?: string; destacada?: boolean }) {
  return (
    <div className="min-w-0 rounded-xl bg-panel px-3 py-2 sm:px-4 sm:py-3">
      <p className="truncate text-[11px] text-tenue sm:text-xs">{nombre}</p>
      <p className={`truncate text-base font-bold tracking-tight sm:text-2xl ${destacada ? "text-violet-200" : ""}`}>{valor}</p>
      {nota && <p className="hidden truncate text-[11px] text-suave sm:block">{nota}</p>}
    </div>
  );
}

export function Cifras({ resumen }: { resumen: Resumen }) {
  const gastado = Number(resumen.gastado_mes);
  const presupuesto = Number(resumen.presupuesto_mes ?? 0);
  const uso = presupuesto ? Math.min(100, Math.round((gastado / presupuesto) * 100)) : 0;
  return (
    <section className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-5" aria-label="Resumen">
      <Cifra nombre="Saldo" valor={monto(resumen.saldo)} nota={resumen.moneda} />
      <Cifra nombre="Por pagar" valor={monto(resumen.por_pagar)} nota="facturas revisadas sin pagar" />
      <Cifra nombre="Libre" valor={monto(resumen.libre)} nota="saldo menos lo por pagar" destacada />
      <Cifra nombre="Límite por pago" valor={monto(resumen.limite_por_pago)} nota="lo defines tú" />
      <div className="col-span-2 min-w-0 rounded-xl bg-panel px-3 py-2 sm:col-span-1 sm:px-4 sm:py-3">
        <p className="truncate text-[11px] text-tenue sm:text-xs">Presupuesto del mes</p>
        <p className="truncate text-base font-bold tracking-tight sm:text-2xl">{monto(resumen.presupuesto_mes)}</p>
        <div className="my-1 h-1.5 overflow-hidden rounded-full bg-alto">
          <div className="h-full rounded-full bg-marca" style={{ width: `${uso}%` }} />
        </div>
        <p className="truncate text-[11px] text-suave">Gastado {monto(resumen.gastado_mes)}</p>
      </div>
    </section>
  );
}
