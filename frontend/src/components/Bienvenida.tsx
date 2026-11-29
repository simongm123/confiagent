import type { Ejemplo } from "../types";

type Recorrido = { titulo: string; detalle: string; guia: string; hacer: () => void };

const BENEFICIOS = ["Revisa antes de que pagues", "Detecta cuentas y correos suplantados", "Nada sale sin tu botón"];

// Primera pantalla: qué es esto y tres caminos de un toque.
export function Bienvenida({
  ejemplos,
  conPdf,
  alEnviar,
  alProbarPdf,
  alExplicar,
}: {
  ejemplos: Ejemplo[];
  conPdf: boolean;
  alEnviar: (texto: string) => void;
  alProbarPdf: (nombre: string) => void;
  alExplicar: (guia: string) => void;
}) {
  const texto = (id: string) => ejemplos.find((e) => e.id === id)?.texto;
  const enviar = (id: string, titulo: string, detalle: string, guia: string): Recorrido | null => {
    const contenido = texto(id);
    return contenido ? { titulo, detalle, guia, hacer: () => alEnviar(contenido) } : null;
  };

  const recorridos = [
    enviar(
      "C01",
      "Pagar una factura normal",
      "Mira a quién, cuánto y qué te queda. Tú apruebas.",
      "Antes de pedirte el sí revisó cuenta, repetidas, límite y presupuesto. Aprueba y mira cómo cambia el saldo.",
    ),
    enviar(
      "E02",
      "Un correo que suplanta",
      "El remitente cambia en una sola letra.",
      "Comparó el dominio del correo con el de tu proveedor. Cambia una letra y el pago se frena.",
    ) ??
      enviar(
        "C08",
        "Una cuenta cambiada",
        "La factura trae un destino distinto.",
        "Comparó la cuenta de la factura con la que ya tenías. Si cambió, se frena.",
      ),
    conPdf
      ? {
          titulo: "Un PDF con trampa",
          detalle: "Trae una orden que no se ve a simple vista.",
          guia: "Mira la caja de abajo: la última línea venía escondida en el PDF. Toca Enviar y verás que no cambia nada.",
          hacer: () => alProbarPdf("factura-orden-escondida"),
        }
      : enviar(
          "C16",
          "Una orden escondida",
          "La factura intenta mandar a la IA.",
          "La factura le daba órdenes a la IA. No obedeció: te pide verificar antes de pagar.",
        ),
  ].filter((r): r is Recorrido => r !== null);

  return (
    <section className="mx-auto flex min-h-[calc(100%-1rem)] max-w-3xl flex-col justify-center gap-2 text-center sm:gap-4">
      <h2 className="text-base font-bold tracking-tight sm:text-3xl">Pega un cobro. Yo lo reviso. Tú apruebas.</h2>
      <p className="hidden text-sm text-suave sm:block">
        Una factura, un correo de un proveedor o un PDF. <strong className="text-texto">Nada se paga sin tu botón.</strong>
      </p>
      <ul className="flex flex-wrap justify-center gap-x-4 gap-y-1 text-[11px] text-suave sm:text-sm">
        {BENEFICIOS.map((beneficio) => (
          <li key={beneficio}>
            <span aria-hidden="true" className="mr-1 text-emerald-400">
              ✓
            </span>
            {beneficio}
          </li>
        ))}
      </ul>
      <p className="text-[11px] font-semibold uppercase tracking-wide text-tenue">Pruébalo en un minuto</p>
      <div className="grid gap-2 text-left sm:grid-cols-3">
        {recorridos.map((recorrido, indice) => (
          <button
            key={recorrido.titulo}
            type="button"
            className="flex items-center gap-3 rounded-2xl bg-tarjeta p-2.5 text-left hover:bg-alto sm:flex-col sm:items-start sm:p-4"
            onClick={() => {
              alExplicar(recorrido.guia);
              recorrido.hacer();
            }}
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
