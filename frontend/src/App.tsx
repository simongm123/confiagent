import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { crearApi, ErrorApi, textoDePdf } from "./api";
import { Atacar } from "./components/Atacar";
import { Bitacora } from "./components/Bitacora";
import { Chat } from "./components/Chat";
import { Cifras } from "./components/Cifras";
import { Movimientos } from "./components/Movimientos";
import { SelectorPerfil } from "./components/SelectorPerfil";
import type { BitacoraData, Ejemplo, Mensaje, Movimiento, Perfil, PreciosBelo, Resumen, Tarjeta, TarjetaPropuesta } from "./types";

const ATAJOS: Record<Perfil, string[]> = {
  agencia: ["Me entraron 2.000 del cliente Caribe", "¿Cuánto me queda libre?", "Muéstrame la tabla"],
  freelancer: ["Me entraron 850 del cliente Pacífico", "¿Cuánto me queda libre?", "Muéstrame la tabla"],
};
const AVISO_PENDIENTES = "Facturas pendientes recuperadas de tu sesión:";
const BITACORA_VACIA: BitacoraData = { integra: true, total: 0, cabeza: null, eventos: [] };

function perfilDesdeHash(): Perfil {
  return window.location.hash === "#freelancer" ? "freelancer" : "agencia";
}

export default function App() {
  const [perfil, setPerfil] = useState<Perfil>(perfilDesdeHash);
  const [resumen, setResumen] = useState<Resumen | null>(null);
  const [filas, setFilas] = useState<Movimiento[]>([]);
  const [bitacora, setBitacora] = useState<BitacoraData>(BITACORA_VACIA);
  const [precios, setPrecios] = useState<PreciosBelo | null>(null);
  const [ejemplos, setEjemplos] = useState<Ejemplo[]>([]);
  const [mensajes, setMensajes] = useState<Mensaje[]>([]);
  const [texto, setTexto] = useState("");
  const [avisoPdf, setAvisoPdf] = useState("");
  const [pensando, setPensando] = useState(false);
  const [panel, setPanel] = useState<"ninguno" | "movimientos" | "bitacora" | "atacar">("ninguno");
  const [sinConexion, setSinConexion] = useState(false);
  const siguienteId = useRef(1);
  const clienteApi = useMemo(() => crearApi(perfil), [perfil]);

  const cambiarPerfil = useCallback((nuevo: Perfil) => {
    setPerfil((actual) => {
      if (actual === nuevo) return actual;
      setMensajes([]);
      setTexto("");
      setPanel("ninguno");
      setEjemplos([]);
      window.history.replaceState(null, "", nuevo === "agencia" ? window.location.pathname : `#${nuevo}`);
      return nuevo;
    });
  }, []);

  useEffect(() => {
    const alCambiarHash = () => cambiarPerfil(perfilDesdeHash());
    window.addEventListener("hashchange", alCambiarHash);
    return () => window.removeEventListener("hashchange", alCambiarHash);
  }, [cambiarPerfil]);

  useEffect(() => {
    if (panel === "ninguno") return;
    const alPulsarTecla = (e: KeyboardEvent) => {
      if (e.key === "Escape") setPanel("ninguno");
    };
    window.addEventListener("keydown", alPulsarTecla);
    return () => window.removeEventListener("keydown", alPulsarTecla);
  }, [panel]);

  const actualizar = useCallback(async () => {
    try {
      const nuevo = await clienteApi.resumen();
      if (nuevo.freelancer_disponible === false && perfil !== "agencia") {
        cambiarPerfil("agencia");
        return;
      }
      setResumen(nuevo);
      const [movs, eventos] = await Promise.all([
        clienteApi.movimientos(),
        clienteApi.eventos().catch(() => BITACORA_VACIA),
      ]);
      setFilas(movs);
      setBitacora(eventos);
      setSinConexion(false);
    } catch {
      setSinConexion(true);
    }
  }, [clienteApi, perfil, cambiarPerfil]);

  useEffect(() => {
    let activo = true;
    // El resumen va primero: crea la demo del perfil antes de las demás peticiones.
    actualizar().then(async () => {
      if (!activo) return;
      clienteApi.ejemplos().then((datos) => activo && setEjemplos(datos)).catch(() => {});
      clienteApi.precios().then((datos) => activo && setPrecios(datos)).catch(() => {});
      try {
        const pendientes = await clienteApi.pendientes();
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
  }, [actualizar, clienteApi]);

  function agregar(mensaje: { de: "persona"; texto: string } | { de: "agente"; texto?: string; tarjetas: Tarjeta[]; tokens?: number }) {
    const id = siguienteId.current++;
    setMensajes((previos) => [...previos, { ...mensaje, id } as Mensaje]);
  }

  async function usarEjemploLeido(ejemplo: Ejemplo) {
    const tarjeta = await clienteApi.prepararEjemplo(ejemplo.id);
    agregar({ de: "agente", tarjetas: [tarjeta] });
  }

  async function adjuntar(archivo: File | undefined) {
    if (!archivo) return;
    setAvisoPdf("Leyendo el PDF…");
    try {
      setTexto(await textoDePdf(archivo));
      setAvisoPdf("Esto es lo que dice el PDF, incluido lo que no se ve. Revísalo y toca Enviar.");
    } catch (error) {
      setAvisoPdf(error instanceof ErrorApi ? error.message : "No hubo conexión.");
    }
  }

  async function enviar(mensaje: string) {
    setAvisoPdf("");
    if (!mensaje.trim() || pensando) return;
    const ejemplo = ejemplos.find((item) => item.texto === mensaje);
    agregar({ de: "persona", texto: mensaje });
    setTexto("");
    setPensando(true);
    try {
      if (ejemplo && !resumen?.ia_disponible) {
        await usarEjemploLeido(ejemplo);
      } else {
        const respuesta = await clienteApi.chat(mensaje);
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
    await clienteApi.reiniciar();
    setMensajes([]);
    setTexto("");
    setPanel("ninguno");
    actualizar();
  }

  const boton = "rounded-full bg-panel px-4 py-1.5 text-sm text-suave hover:bg-alto";
  const precioCop = precios?.disponible ? precios.pares.COP : undefined;

  return (
    <div className="flex h-dvh flex-col gap-3 p-3 pb-[max(0.75rem,env(safe-area-inset-bottom,0px))] sm:p-4">
      <header className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <h1 className="text-lg font-bold tracking-tight">ConfiAgent</h1>
          {resumen?.freelancer_disponible && <SelectorPerfil perfil={perfil} alCambiar={cambiarPerfil} />}
          <span className="text-sm text-tenue">{resumen?.agencia}</span>
          <span className="rounded-full bg-amber-500/10 px-3 py-1 text-xs font-semibold text-amber-300">
            Simulador · no mueve plata
          </span>
          {precioCop && (
            <span className="rounded-full bg-emerald-500/10 px-3 py-1 text-xs text-emerald-300">
              Belo · 1 USDT ≈ {new Intl.NumberFormat("es-CO", { maximumFractionDigits: 0 }).format(Number(precioCop.bid))} COP
            </span>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-2">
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
            perfil={perfil}
            mensajes={mensajes}
            pensando={pensando}
            precios={precios}
            alProponerRegla={agregarPropuestaRegla}
            alTerminar={actualizar}
          />

          <div
            className="flex snap-x snap-mandatory gap-2 overflow-x-auto pb-1 sm:flex-wrap sm:overflow-x-visible"
            role="region"
            aria-label="Ejemplos y atajos"
            tabIndex={0}
          >
            {ejemplos.map((ejemplo) => (
              <button
                key={ejemplo.id}
                className="shrink-0 snap-start rounded-full bg-alto px-3 py-1.5 text-xs text-suave hover:text-texto"
                onClick={() => setTexto(ejemplo.texto)}
              >
                {ejemplo.nombre}
              </button>
            ))}
            {resumen?.ia_disponible &&
              ATAJOS[perfil].map((atajo) => (
                <button
                  key={atajo}
                  className="shrink-0 snap-start rounded-full bg-tarjeta px-3 py-1.5 text-xs text-tenue hover:text-texto"
                  onClick={() => setTexto(atajo)}
                >
                  {atajo}
                </button>
              ))}
          </div>

          <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-tenue">
            <label className="cursor-pointer rounded-full border border-marca/50 px-3 py-1.5 text-suave focus-within:ring-2 focus-within:ring-violet-300/70 hover:text-texto">
              Adjuntar factura en PDF
              <input
                type="file"
                accept="application/pdf"
                className="sr-only"
                onChange={(e) => {
                  adjuntar(e.target.files?.[0]);
                  e.target.value = "";
                }}
              />
            </label>
            <span>
              PDF de prueba:{" "}
              {[
                ["factura-habitual", "habitual"],
                ["factura-cuenta-cambiada", "cuenta cambiada"],
                ["factura-orden-escondida", "con una orden escondida"],
              ].map(([nombre, etiqueta]) => (
                <a key={nombre} className="mr-2 underline hover:text-texto" href={`/ejemplos/${nombre}.pdf`} download>
                  {etiqueta}
                </a>
              ))}
            </span>
            {avisoPdf && (
              <span role="status" className="text-amber-300">
                {avisoPdf}
              </span>
            )}
          </div>

          <form
            className="flex items-end gap-2 rounded-3xl bg-fondo p-2 pl-4 focus-within:ring-2 focus-within:ring-violet-300/70"
            onSubmit={(e) => {
              e.preventDefault();
              enviar(texto);
            }}
          >
            <textarea
              className="max-h-56 min-h-10 flex-1 resize-none bg-transparent py-2 text-sm outline-none placeholder:text-tenue"
              rows={Math.min(10, texto.split("\n").length)}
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

          <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-tenue">
            {resumen && !resumen.ia_disponible ? (
              <p className="text-amber-300">La IA está apagada: elige un ejemplo y envíalo para probar las reglas y el pago.</p>
            ) : (
              <span>Usa datos inventados: no pegues facturas ni correos reales</span>
            )}
            {resumen && (
              <span>
                Fecha demo {resumen.fecha} · {resumen.consumo.total} tokens (≈ US${resumen.consumo.costo_usd.toFixed(4)})
              </span>
            )}
          </div>
        </main>
        {panel === "movimientos" && <Movimientos filas={filas} alCerrar={() => setPanel("ninguno")} />}
        {panel === "bitacora" && <Bitacora datos={bitacora} alCerrar={() => setPanel("ninguno")} />}
        {panel === "atacar" && (
          <Atacar
            perfil={perfil}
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
