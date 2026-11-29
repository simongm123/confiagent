"""Las reglas de dependencias como pruebas: si alguien las rompe, falla."""

import ast
from pathlib import Path

PAQUETE = Path(__file__).resolve().parent.parent / "confiagent"
PROHIBIDO = {
    # El dominio es puro.
    "dominio": ("db", "servicios", "agentes", "api", "pagos", "fastapi", "sqlalchemy", "google"),
    # Los agentes solo consultan o proponen: no pueden ejecutar pagos ni tocar la base.
    "agentes": ("servicios.ejecutar", "db.modelos", "pagos", "api"),
}


def _modulos_importados(archivo: Path):
    paquete = ["confiagent", *archivo.relative_to(PAQUETE).parent.parts]
    for nodo in ast.walk(ast.parse(archivo.read_text(encoding="utf-8"))):
        if isinstance(nodo, ast.Import):
            yield from (alias.name for alias in nodo.names)
        elif isinstance(nodo, ast.ImportFrom):
            base = paquete[: len(paquete) - nodo.level + 1] if nodo.level else []
            modulo = ".".join([*base, *(nodo.module.split(".") if nodo.module else [])])
            yield modulo
            yield from (f"{modulo}.{alias.name}" for alias in nodo.names)


def test_dependencias_entre_capas():
    faltas = []
    for capa, prohibidos in PROHIBIDO.items():
        for archivo in (PAQUETE / capa).rglob("*.py"):
            for importado in _modulos_importados(archivo):
                corto = importado.removeprefix("confiagent.")
                if any(corto == p or corto.startswith(f"{p}.") for p in prohibidos):
                    faltas.append(f"{archivo.relative_to(PAQUETE)} importa {importado}")
    assert not faltas, "\n".join(faltas)


def test_ninguna_herramienta_del_agente_ejecuta():
    herramientas = PAQUETE / "agentes" / "herramientas.py"
    if not herramientas.exists():
        return
    arbol = ast.parse(herramientas.read_text(encoding="utf-8"))
    nombres = [n.name for n in ast.walk(arbol) if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef)]
    malas = [n for n in nombres if any(p in n for p in ("confirmar", "ejecutar", "pagar", "aprobar"))]
    assert not malas, f"Herramientas que no deben existir: {malas}"
