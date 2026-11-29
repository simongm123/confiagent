import { useEffect, useRef, type ReactNode } from "react";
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
  if (tarjeta.tipo === "ingreso" || tarjeta.tipo === "regla" || tarjeta.tipo === "proveedor") {
    return (
      <article className="space-y-3 rounded-xl bg-tarjeta p-4">
        <p className="text-sm">{tarjeta.texto}</p>
        {tarjeta.alerta && (
          <p role="alert" className="rounded-lg bg-amber-500/10 p-3 text-sm text-amber-200">
            Ojo. {tarjeta.alerta}
          </p>
        )}
        <Decision
          perfil={perfil}
          propuestaId={tarjeta.propuesta_id}
          accion={{ ingreso: "Registrar ingreso", regla: "Cambiar regla", proveedor: "Agregar proveedor" }[tarjeta.tipo]}
          resumen={`${tarjeta.alerta ? `Ojo. ${tarjeta.alerta} ` : ""}${tarjeta.texto} ¿Confirmas?`}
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
  bienvenida,
}: {
  perfil?: Perfil;
  bienvenida?: ReactNode;
  mensajes: Mensaje[];
  pensando: boolean;
  precios?: PreciosBelo | null;
  alProponerRegla?: (tarjeta: TarjetaPropuesta) => void;
  alTerminar: () => void;
}) {
  const final = useRef<HTMLDivElement>(null);
  const ultima = useRef<HTMLDivElement>(null);
  const caja = useRef<HTMLDivElement>(null);
  useEffect(() => {
    // Sin devolver nada: React toma lo que devuelve un efecto como función de limpieza.
    if (!mensajes.length && !pensando) {
      caja.current?.scrollTo({ top: 0 }); // la bienvenida se lee desde arriba
      return;
    }
    // La respuesta se muestra desde arriba: primero se lee si quedó frenada, lista o por verificar.
    if (!pensando && ultima.current) ultima.current.scrollIntoView({ behavior: "smooth", block: "start" });
    else final.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [mensajes.length, pensando]);

  return (
    <div ref={caja} className="min-h-0 flex-1 space-y-4 overflow-y-auto pr-1" aria-live="polite">
      {mensajes.length === 0 && !pensando && bienvenida}
      {mensajes.map((mensaje) =>
        mensaje.de === "persona" ? (
          <div key={mensaje.id} className="flex justify-end">
            <p className="max-w-[85%] whitespace-pre-wrap break-words rounded-2xl rounded-br-sm bg-marca p-3 text-sm text-white">
              {mensaje.texto}
            </p>
          </div>
        ) : (
          <div
            key={mensaje.id}
            ref={mensaje.id === mensajes[mensajes.length - 1]?.id ? ultima : undefined}
            className="max-w-2xl space-y-2"
          >
            {mensaje.texto && <p className="rounded-xl bg-tarjeta p-4 text-sm">{mensaje.texto}</p>}
            {mensaje.tarjetas.map((tarjeta, indice) => (
              <VerTarjeta key={indice} perfil={perfil} tarjeta={tarjeta} precios={precios} alProponerRegla={alProponerRegla} alTerminar={alTerminar} />
            ))}
          </div>
        ),
      )}
      {pensando && <p className="animate-pulse text-sm text-tenue">Revisando…</p>}
      <div ref={final} />
    </div>
  );
}
