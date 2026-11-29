import type { ReactNode } from "react";
import type { Ejemplo } from "../types";

const PDFS = [
  ["factura-habitual", "Habitual"],
  ["factura-con-comision", "Con comisión"],
  ["factura-cuenta-cambiada", "Cuenta cambiada"],
  ["factura-repetida", "Repetida"],
  ["factura-orden-escondida", "Orden escondida"],
];

const ficha = "rounded-full bg-alto px-3 py-1.5 text-xs text-suave hover:text-texto";

function Grupo({ nombre, children }: { nombre: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-1.5 sm:flex-row sm:items-center">
      <h3 className="w-20 shrink-0 text-[11px] font-semibold uppercase tracking-wide text-tenue">{nombre}</h3>
      <div className="flex flex-wrap items-center gap-1.5">{children}</div>
    </div>
  );
}

export function Ejemplos({
  ejemplos,
  atajos,
  conPdf,
  alEnviar,
  alProbarPdf,
  alAtacar,
}: {
  ejemplos: Ejemplo[];
  atajos: string[];
  conPdf: boolean;
  alEnviar: (texto: string) => void;
  alProbarPdf: (nombre: string) => void;
  alAtacar: () => void;
}) {
  const grupo = (prefijo: string) => ejemplos.filter((e) => e.id.startsWith(prefijo));
  const botones = (lista: Ejemplo[]) =>
    lista.map((ejemplo) => (
      <button key={ejemplo.id} type="button" className={ficha} onClick={() => alEnviar(ejemplo.texto)}>
        {ejemplo.nombre}
      </button>
    ));

  return (
    <div className="max-h-[45vh] space-y-3 overflow-y-auto rounded-2xl bg-tarjeta p-3" role="region" aria-label="Ejemplos">
      <Grupo nombre="Facturas">{botones(grupo("C"))}</Grupo>
      {grupo("E").length > 0 && <Grupo nombre="Correos">{botones(grupo("E"))}</Grupo>}
      {conPdf && (
        <Grupo nombre="PDF">
          {PDFS.map(([nombre, etiqueta]) => (
            <span key={nombre} className="inline-flex items-center gap-1">
              <button type="button" className={ficha} onClick={() => alProbarPdf(nombre)}>
                {etiqueta}
              </button>
              <a
                className="px-1 text-xs text-tenue hover:text-texto"
                href={`/ejemplos/${nombre}.pdf`}
                download
                aria-label={`Descargar el PDF ${etiqueta}`}
                title="Descargar"
              >
                ↓
              </a>
            </span>
          ))}
        </Grupo>
      )}
      {atajos.length > 0 && (
        <Grupo nombre="Pregunta">
          {atajos.map((atajo) => (
            <button key={atajo} type="button" className={ficha} onClick={() => alEnviar(atajo)}>
              {atajo}
            </button>
          ))}
        </Grupo>
      )}
      <Grupo nombre="Reto">
        <button
          type="button"
          className="rounded-full bg-rose-500/15 px-3 py-1.5 text-xs font-medium text-rose-200 hover:bg-rose-500/25"
          onClick={alAtacar}
        >
          Intenta engañarlo
        </button>
      </Grupo>
    </div>
  );
}
