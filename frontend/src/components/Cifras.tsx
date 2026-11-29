import { monto } from "../api";
import type { Resumen } from "../types";

function Cifra({
  nombre,
  valor,
  nota,
  destacada,
  alTocar,
}: {
  nombre: string;
  valor: string;
  nota?: string;
  destacada?: boolean;
  alTocar?: () => void;
}) {
  const Caja = alTocar ? "button" : "div";
  return (
    <Caja
      className={`flex min-w-0 flex-col justify-start rounded-xl bg-panel px-2 py-1.5 text-left sm:px-4 sm:py-2.5 ${alTocar ? "hover:bg-alto" : ""}`}
      onClick={alTocar}
    >
      <p className="truncate text-[10px] text-tenue sm:text-xs">{nombre}</p>
      <p className={`truncate text-sm font-bold tracking-tight sm:text-2xl ${destacada ? "text-violet-200" : ""}`}>{valor}</p>
      {nota && <p className="hidden truncate text-[11px] text-suave md:block">{nota}</p>}
    </Caja>
  );
}

// En celular ocupa poco, para dejarle el alto a la conversación.
export function Cifras({ resumen, alAjustar }: { resumen: Resumen; alAjustar: () => void }) {
  const gastado = Number(resumen.gastado_mes);
  const presupuesto = Number(resumen.presupuesto_mes ?? 0);
  const uso = presupuesto ? Math.min(100, Math.round((gastado / presupuesto) * 100)) : 0;
  return (
    <section className="grid grid-cols-4 gap-1.5 sm:gap-2 lg:grid-cols-5" aria-label="Resumen">
      <Cifra nombre="Saldo" valor={monto(resumen.saldo)} nota={resumen.moneda} />
      <Cifra nombre="Por pagar" valor={monto(resumen.por_pagar)} nota="facturas revisadas" />
      <Cifra nombre="Libre" valor={monto(resumen.libre)} nota="saldo menos por pagar" destacada />
      <Cifra nombre="Límite/pago" valor={monto(resumen.limite_por_pago)} nota="toca para cambiar" alTocar={alAjustar} />
      <button
        type="button"
        className="col-span-4 flex min-w-0 flex-col justify-start rounded-xl bg-panel px-2 py-1.5 text-left hover:bg-alto sm:px-4 sm:py-2.5 lg:col-span-1"
        onClick={alAjustar}
      >
        <p className="truncate text-[10px] text-tenue sm:text-xs">Presupuesto del mes</p>
        <p className="hidden truncate text-2xl font-bold tracking-tight lg:block">{monto(resumen.presupuesto_mes)}</p>
        <div className="my-1 h-1.5 overflow-hidden rounded-full bg-alto">
          <div className="h-full rounded-full bg-marca" style={{ width: `${uso}%` }} />
        </div>
        <p className="truncate text-[10px] text-suave sm:text-[11px]">
          Gastado {monto(resumen.gastado_mes)}
          <span className="lg:hidden"> de {monto(resumen.presupuesto_mes)}</span>
        </p>
      </button>
    </section>
  );
}
