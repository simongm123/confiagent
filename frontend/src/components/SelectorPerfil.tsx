import type { Perfil } from "../types";

const PERFILES: { id: Perfil; nombre: string }[] = [
  { id: "agencia", nombre: "Agencia" },
  { id: "freelancer", nombre: "Freelancer" },
];

export function SelectorPerfil({
  perfil,
  alCambiar,
}: {
  perfil: Perfil;
  alCambiar: (nuevo: Perfil) => void;
}) {
  return (
    <div
      className="inline-flex rounded-full bg-panel p-0.5"
      role="group"
      aria-label="Perfil de demostración"
    >
      {PERFILES.map(({ id, nombre }) => {
        const activo = perfil === id;
        return (
          <button
            key={id}
            type="button"
            aria-pressed={activo}
            className={`rounded-full px-3.5 py-1 text-xs font-semibold transition-colors ${
              activo ? "bg-marca text-white" : "text-suave hover:text-texto"
            }`}
            onClick={() => alCambiar(id)}
          >
            {nombre}
          </button>
        );
      })}
    </div>
  );
}
