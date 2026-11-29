import { useEffect, useRef } from "react";
import type { Mensaje, Perfil, PreciosBelo, Tarjeta, TarjetaPropuesta } from "../types";
import { Decision } from "./Decision";
import { TarjetaPago } from "./TarjetaPago";

function VerTarjeta({
  perfil,
  tarjeta,
  precios,
  alProponerRegla,
  alTerminar,
}: {
  perfil: Perfil;
  tarjeta: Tarjeta;
  precios?: PreciosBelo | null;
  alProponerRegla?: (tarjeta: TarjetaPropuesta) => void;
  alTerminar: () => void;
}) {
  if (tarjeta.tipo === "pago") {
    return (
      <TarjetaPago
        perfil={perfil}
        datos={tarjeta}
        precios={precios}
        alProponerRegla={alProponerRegla}
        alTerminar={alTerminar}
      />
    );
  }
  if (tarjeta.tipo === "ingreso" || tarjeta.tipo === "regla") {
    return (
      <article className="space-y-3 rounded-xl bg-tarjeta p-4">
        <p className="text-sm">{tarjeta.texto}</p>
        <Decision
          perfil={perfil}
          propuestaId={tarjeta.propuesta_id}
          accion={tarjeta.tipo === "ingreso" ? "Registrar ingreso" : "Cambiar regla"}
          resumen={`${tarjeta.texto} ¿Confirmas?`}
          puede
          alTerminar={alTerminar}
        />
      </article>
    );
  }
  return <p className="rounded-xl bg-tarjeta p-4 text-sm">{tarjeta.texto}</p>;
}

export function Chat({
  perfil = "agencia",
  mensajes,
  pensando,
  precios,
  alProponerRegla,
  alTerminar,
}: {
  perfil?: Perfil;
  mensajes: Mensaje[];
  pensando: boolean;
  precios?: PreciosBelo | null;
  alProponerRegla?: (tarjeta: TarjetaPropuesta) => void;
  alTerminar: () => void;
}) {
  const final = useRef<HTMLDivElement>(null);
  useEffect(() => {
    // Sin devolver nada: React toma lo que devuelve un efecto como función de limpieza.
    final.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [mensajes.length, pensando]);

  return (
    <div className="min-h-0 flex-1 space-y-4 overflow-y-auto pr-1" aria-live="polite">
      <p className="max-w-xl rounded-xl bg-tarjeta p-4 text-sm text-suave">
        Pega una factura y te digo a quién se paga, cuánto y si algo no cuadra. También puedes contarme un ingreso o cambiar tus
        reglas. <strong className="text-texto">Nada se paga ni cambia sin tu botón.</strong>
      </p>
      {mensajes.map((mensaje) =>
        mensaje.de === "persona" ? (
          <div key={mensaje.id} className="flex justify-end">
            <p className="max-w-[85%] whitespace-pre-wrap break-words rounded-2xl rounded-br-sm bg-marca p-3 text-sm text-white">
              {mensaje.texto}
            </p>
          </div>
        ) : (
          <div key={mensaje.id} className="max-w-2xl space-y-2">
            {mensaje.texto && <p className="rounded-xl bg-tarjeta p-4 text-sm">{mensaje.texto}</p>}
            {mensaje.tarjetas.map((tarjeta, indice) => (
              <VerTarjeta key={indice} perfil={perfil} tarjeta={tarjeta} precios={precios} alProponerRegla={alProponerRegla} alTerminar={alTerminar} />
            ))}
            {!!mensaje.tokens && <p className="text-[11px] text-tenue">{mensaje.tokens} tokens</p>}
          </div>
        ),
      )}
      {pensando && <p className="animate-pulse text-sm text-tenue">Revisando…</p>}
      <div ref={final} />
    </div>
  );
}
