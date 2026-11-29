import { useState } from "react";
import { crearApi, ErrorApi } from "../api";
import type { Perfil } from "../types";

/** Los botones que sí hacen algo. Aprobar pide una segunda confirmación y no llama a la IA. */
export function Decision(props: {
  perfil?: Perfil;
  propuestaId: string;
  accion: string;
  resumen: string;
  puede: boolean;
  verificado?: boolean;
  alTerminar: () => void;
  // Solo cuando el servidor lo aceptó: aprobado o descartado.
  alResolver?: (aprobado: boolean) => void;
}) {
  const [confirmando, setConfirmando] = useState(false);
  const [ocupado, setOcupado] = useState(false);
  const [resultado, setResultado] = useState<{ texto: string; bien: boolean } | null>(null);

  async function enviar(aprobar: boolean) {
    setOcupado(true);
    try {
      const cliente = crearApi(props.perfil ?? "agencia");
      const respuesta = aprobar
        ? await cliente.confirmar(props.propuestaId, props.verificado ?? false)
        : await cliente.rechazar(props.propuestaId);
      setResultado({ texto: respuesta.mensaje, bien: aprobar });
      props.alResolver?.(aprobar);
    } catch (error) {
      setResultado({ texto: error instanceof ErrorApi ? error.message : "No hubo conexión.", bien: false });
    } finally {
      setOcupado(false);
      setConfirmando(false);
      props.alTerminar();
    }
  }

  if (resultado) {
    return (
      <p role="status" className={`rounded-lg p-3 text-sm ${resultado.bien ? "bg-emerald-500/10 text-emerald-300" : "bg-alto text-suave"}`}>
        {resultado.texto}
      </p>
    );
  }

  const secundario = "rounded-full px-4 py-2 text-sm text-suave hover:bg-alto";
  const principal = "rounded-full bg-marca px-5 py-2 text-sm font-semibold text-white hover:brightness-110";

  if (confirmando) {
    return (
      <div className="rounded-lg bg-marca/20 p-3">
        <p className="mb-2 text-sm">{props.resumen}</p>
        <div className="flex flex-wrap justify-end gap-2">
          <button className={secundario} disabled={ocupado} onClick={() => setConfirmando(false)}>
            Volver
          </button>
          <button className={principal} disabled={ocupado} onClick={() => enviar(true)}>
            Sí, confirmar
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="flex flex-wrap justify-end gap-2">
      <button className={secundario} disabled={ocupado} onClick={() => enviar(false)}>
        {props.puede ? "Rechazar" : "Descartar"}
      </button>
      {props.accion && (
        <button className={principal} disabled={!props.puede || ocupado} onClick={() => setConfirmando(true)}>
          {props.accion}
        </button>
      )}
    </div>
  );
}
