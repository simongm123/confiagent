import { useCallback, useEffect, useRef, useState } from "react";
import { api, ErrorApi } from "./api";
import { Atacar } from "./components/Atacar";
import { Bitacora } from "./components/Bitacora";
import { Chat } from "./components/Chat";
import { Cifras } from "./components/Cifras";
import { Movimientos } from "./components/Movimientos";
import type { BitacoraData, Ejemplo, Mensaje, Movimiento, PreciosBelo, Resumen, Tarjeta, TarjetaPropuesta } from "./types";

const ATAJOS = ["Me entraron 2.000 del cliente Caribe", "¿Cuánto me queda libre?", "Muéstrame la tabla"];
const AVISO_PENDIENTES = "Facturas pendientes recuperadas de tu sesión:";
const BITACORA_VACIA: BitacoraData = { integra: true, total: 0, cabeza: null, eventos: [] };

export default function App() {
  const [resumen, setResumen] = useState<Resumen | null>(null);
  const [filas, setFilas] = useState<Movimiento[]>([]);
  const [bitacora, setBitacora] = useState<BitacoraData>(BITACORA_VACIA);
  const [precios, setPrecios] = useState<PreciosBelo | null>(null);
  const [ejemplos, setEjemplos] = useState<Ejemplo[]>([]);
  const [mensajes, setMensajes] = useState<Mensaje[]>([]);
  const [texto, setTexto] = useState("");
  const [pensando, setPensando] = useState(false);
  const [panel, setPanel] = useState<"ninguno" | "movimientos" | "bitacora" | "atacar">("ninguno");
  const [sinConexion, setSinConexion] = useState(false);
  const siguienteId = useRef(1);

  const actualizar = useCallback(async () => {
    try {
      const nuevo = await api.resumen();
      setResumen(nuevo);
      const [movs, eventos] = await Promise.all([api.movimientos(), api.eventos().catch(() => BITACORA_VACIA)]);
      setFilas(movs);
      setBitacora(eventos);
      setSinConexion(false);
    } catch {
      setSinConexion(true);
    }
  }, []);

  useEffect(() => {
    let activo = true;
    // El resumen va primero: crea la demo del visitante antes de las demás peticiones.
    actualizar().then(async () => {
      if (!activo) return;
      api.ejemplos().then((datos) => activo && setEjemplos(datos)).catch(() => {});
      api.precios().then((datos) => activo && setPrecios(datos)).catch(() => {});
      try {
        const pendientes = await api.pendientes();
        if (!activo || pendientes.length === 0) return;
        setMensajes((previos) =>
          previos.some((m) => m.de === "agente" && m.texto === AVISO_PENDIENTES)
            ? previos
            : [...previos, { id: siguienteId.current++, de: "agente", texto: AVISO_PENDIENTES, tarjetas: pendientes }],
        );
      } catch {
        // Si falla la carga inicial de pendientes, la pantalla principal sigue operativa.
      }
    });
    return () => {
      activo = false;
    };
  }, [actualizar]);

  function agregar(mensaje: { de: "persona"; texto: string } | { de: "agente"; texto?: string; tarjetas: Tarjeta[]; tokens?: number }) {
    const id = siguienteId.current++;
    setMensajes((previos) => [...previos, { ...mensaje, id } as Mensaje]);
  }

  async function usarEjemploLeido(ejemplo: Ejemplo) {
    const tarjeta = await api.prepararEjemplo(ejemplo.id);
    agregar({ de: "agente", tarjetas: [tarjeta] });
  }

  async function enviar(mensaje: string) {
    if (!mensaje.trim() || pensando) return;
    const ejemplo = ejemplos.find((item) => item.texto === mensaje);
    agregar({ de: "persona", texto: mensaje });
    setTexto("");
    setPensando(true);
    try {
      if (ejemplo && !resumen?.ia_disponible) {
        await usarEjemploLeido(ejemplo);
      } else {
        const respuesta = await api.chat(mensaje);
        agregar({ de: "agente", ...respuesta });
        if (respuesta.tarjetas.some((t) => t.tipo === "movimientos")) setPanel("movimientos");
      }
    } catch (error) {
      const aviso = error instanceof ErrorApi ? error.message : "No hubo conexión.";
      agregar({ de: "agente", texto: aviso, tarjetas: [] });
      // Si la IA falla con un ejemplo, se usa su lectura ya preparada y se dice en la tarjeta.
      if (ejemplo) await usarEjemploLeido(ejemplo).catch(() => {});
    } finally {
      setPensando(false);
      actualizar();
    }
  }

  function agregarPropuestaRegla(tarjeta: TarjetaPropuesta) {
    agregar({ de: "agente", tarjetas: [tarjeta] });
  }

  async function reiniciar() {
    await api.reiniciar();
    setMensajes([]);
    setTexto("");
    setPanel("ninguno");
    actualizar();
  }

  const boton = "rounded-full bg-panel px-4 py-1.5 text-sm text-suave hover:bg-alto";
  const precioCop = precios?.disponible ? precios.pares.COP : undefined;

  return (
    <div className="flex h-dvh flex-col gap-3 p-3 sm:p-4">
      <header className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <h1 className="text-lg font-bold tracking-tight">ConfiAgent</h1>
          <span className="text-sm text-tenue">{resumen?.agencia}</span>
          <span className="rounded-full bg-amber-500/10 px-3 py-1 text-xs font-semibold text-amber-300">
            Simulador · datos inventados · no mueve plata
          </span>
          {precioCop && (
            <span className="rounded-full bg-emerald-500/10 px-3 py-1 text-xs text-emerald-300">
              Belo en vivo · 1 USDT ≈ {new Intl.NumberFormat("es-CO", { maximumFractionDigits: 0 }).format(Number(precioCop.bid))} COP
            </span>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {resumen && (
            <span className="text-[11px] text-tenue">
              Fecha de la demo {resumen.fecha} · {resumen.consumo.total} tokens (≈ US${resumen.consumo.costo_usd.toFixed(4)})
            </span>
          )}
          <button
            className="rounded-full bg-rose-500/15 px-4 py-1.5 text-sm font-medium text-rose-200 hover:bg-rose-500/25"
            onClick={() => setPanel((p) => (p === "atacar" ? "ninguno" : "atacar"))}
          >
            Intenta engañarlo
          </button>
          <button
            className={boton}
            onClick={() => setPanel((p) => (p === "movimientos" ? "ninguno" : "movimientos"))}
          >
            Movimientos
          </button>
          <button
            className={boton}
            onClick={() => setPanel((p) => (p === "bitacora" ? "ninguno" : "bitacora"))}
          >
            Bitácora{bitacora.total > 0 ? ` (${bitacora.total})` : ""}
          </button>
          <button className={boton} onClick={reiniciar}>
            Reiniciar demo
          </button>
        </div>
      </header>

      {resumen && <Cifras resumen={resumen} />}
      {sinConexion && <p role="alert" className="rounded-lg bg-rose-500/10 p-3 text-sm text-rose-200">No puedo conectar con el servidor.</p>}

      <div className="flex min-h-0 flex-1 gap-3">
        <main className="flex min-w-0 flex-1 flex-col gap-3 rounded-2xl bg-panel p-3 sm:p-4">
          <Chat
            mensajes={mensajes}
            pensando={pensando}
            precios={precios}
            alProponerRegla={agregarPropuestaRegla}
            alTerminar={actualizar}
          />

          <div className="flex gap-2 overflow-x-auto pb-1">
            {ejemplos.map((ejemplo) => (
              <button key={ejemplo.id} className="shrink-0 rounded-full bg-alto px-3 py-1.5 text-xs text-suave hover:text-texto" onClick={() => setTexto(ejemplo.texto)}>
                {ejemplo.nombre}
              </button>
            ))}
            {resumen?.ia_disponible &&
              ATAJOS.map((atajo) => (
                <button key={atajo} className="shrink-0 rounded-full bg-tarjeta px-3 py-1.5 text-xs text-tenue hover:text-texto" onClick={() => setTexto(atajo)}>
                  {atajo}
                </button>
              ))}
          </div>

          <form
            className="flex items-end gap-2 rounded-3xl bg-fondo p-2 pl-4"
            onSubmit={(e) => {
              e.preventDefault();
              enviar(texto);
            }}
          >
            <textarea
              className="max-h-40 min-h-10 flex-1 resize-none bg-transparent py-2 text-sm outline-none placeholder:text-tenue"
              rows={Math.min(6, texto.split("\n").length)}
              maxLength={4000}
              aria-label="Mensaje para ConfiAgent"
              placeholder="Pega una factura o escribe…"
              value={texto}
              onChange={(e) => setTexto(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  enviar(texto);
                }
              }}
            />
            <button type="submit" className="rounded-full bg-marca px-5 py-2.5 text-sm font-semibold text-white" disabled={pensando || !texto.trim()}>
              Enviar
            </button>
          </form>
          {resumen && !resumen.ia_disponible && (
            <p className="text-[11px] text-amber-300">La IA está apagada: elige un ejemplo y envíalo para probar las reglas y el pago.</p>
          )}
        </main>
        {panel === "movimientos" && <Movimientos filas={filas} alCerrar={() => setPanel("ninguno")} />}
        {panel === "bitacora" && <Bitacora datos={bitacora} alCerrar={() => setPanel("ninguno")} />}
        {panel === "atacar" && (
          <Atacar
            iaDisponible={Boolean(resumen?.ia_disponible)}
            pensando={pensando}
            alEnviar={enviar}
            alCerrar={() => setPanel("ninguno")}
          />
        )}
      </div>
    </div>
  );
}
