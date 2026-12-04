"""Regenera TODAS las tablas y figuras desde resultados/ con un solo comando.

Uso:  analisis\\.venv\\Scripts\\python analisis/generar.py

Para cada experimento toma la corrida más reciente de resultados/eN/<fecha-hora>/ (o la fijada
en ELEGIDAS, que es la que cita el artículo) y ejecuta analisis/eN.py. Las figuras quedan
en esa carpeta y copiadas en analisis/figuras/ (PNG y PDF). Después copia los PDF a articulo/figuras/.
"""
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
# Corridas que cita el artículo (si una no existe, se usa la más reciente).
ELEGIDAS = {
    "e6": "2026-11-30_03-55-43",
}
SCRIPTS = ["e6", "e5", "e2", "e7", "e4", "e3", "e8", "e9", "e1"]


def corrida(exp):
    base = RAIZ / "resultados" / exp
    if exp in ELEGIDAS and (base / ELEGIDAS[exp]).is_dir():
        return base / ELEGIDAS[exp]
    carpetas = sorted(p for p in base.glob("20*") if p.is_dir()) if base.is_dir() else []
    return carpetas[-1] if carpetas else None


def main():
    fallos = 0
    for exp in SCRIPTS:
        script = RAIZ / "analisis" / f"{exp}.py"
        carpeta = corrida(exp)
        if not script.exists() or carpeta is None:
            print(f"[{exp}] sin script o sin resultados: se omite")
            continue
        print(f"[{exp}] {carpeta.relative_to(RAIZ)}")
        r = subprocess.run([sys.executable, str(script), str(carpeta)], cwd=RAIZ, capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        if r.returncode != 0:
            fallos += 1
            print(r.stderr[-800:])
    destino = RAIZ / "articulo" / "figuras"
    destino.mkdir(parents=True, exist_ok=True)
    for pdf in (RAIZ / "analisis" / "figuras").glob("*.pdf"):
        shutil.copy(pdf, destino / pdf.name)
    print(f"figuras copiadas a {destino.relative_to(RAIZ)}; fallos: {fallos}")
    sys.exit(1 if fallos else 0)


if __name__ == "__main__":
    main()
