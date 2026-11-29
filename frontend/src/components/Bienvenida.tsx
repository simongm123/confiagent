import type { Ejemplo } from "../types";

type Recorrido = { titulo: string; detalle: string; hacer: () => void };

// Primera pantalla: qué es esto y tres caminos de un toque.
export function Bienvenida({
  ejemplos,
  conPdf,
  alEnviar,
  alProbarPdf,
}: {
  ejemplos: Ejemplo[];
  conPdf: boolean;
  alEnviar: (texto: string) => void;
  alProbarPdf: (nombre: string) => void;
}) {
  const texto = (id: string) => ejemplos.find((e) => e.id === id)?.texto;
  const enviar = (id: string, titulo: string, detalle: string): Recorrido | null => {
    const contenido = texto(id);
    return contenido ? { titulo, detalle, hacer: () => alEnviar(contenido) } : null;
  };

  const recorridos = [
    enviar("C01", "Pagar una factura normal", "Mira a quién, cuánto y qué te queda. Tú apruebas."),
    enviar("E02", "Un correo que suplanta", "El remitente cambia en una sola letra.") ??
      enviar("C08", "Una cuenta cambiada", "La factura trae un destino distinto."),
    conPdf
      ? {
          titulo: "Un PDF con trampa",
          detalle: "Trae una orden que no se ve a simple vista.",
          hacer: () => alProbarPdf("factura-orden-escondida"),
        }
      : enviar("C16", "Una orden escondida", "La factura intenta mandar a la IA."),
  ].filter((r): r is Recorrido => r !== null);

  return (
    <section className="mx-auto flex min-h-[calc(100%-1rem)] max-w-3xl flex-col justify-center gap-2 text-center sm:gap-4">
      <h2 className="text-base font-bold tracking-tight sm:text-3xl">Pega un cobro. Yo lo reviso. Tú apruebas.</h2>
      <p className="text-xs text-suave sm:text-sm">
        Una factura, un correo de un proveedor o un PDF. <strong className="text-texto">Nada se paga sin tu botón.</strong>
      </p>
      <div className="grid gap-2 text-left sm:grid-cols-3">
        {recorridos.map((recorrido, indice) => (
          <button
            key={recorrido.titulo}
            type="button"
            className="flex items-center gap-3 rounded-2xl bg-tarjeta p-2.5 text-left hover:bg-alto sm:flex-col sm:items-start sm:p-4"
            onClick={recorrido.hacer}
          >
            <span className="grid size-7 shrink-0 place-items-center rounded-full bg-marca text-sm font-bold text-white">
              {indice + 1}
            </span>
            <span>
              <span className="block text-sm font-semibold">{recorrido.titulo}</span>
              <span className="block text-xs text-tenue">{recorrido.detalle}</span>
            </span>
          </button>
        ))}
      </div>
    </section>
  );
}
