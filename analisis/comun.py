"""Funciones compartidas por los análisis (e2.py, e5.py, e7.py, ...).

- IC 95 % por bootstrap de la mediana (no supone distribución normal).
- Estilo de figuras para el artículo: legible en dos columnas y distinguible en blanco y negro
  (cada serie lleva además un trazo o un relleno distinto, no solo un color).
"""
import random
import shutil
import statistics
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

for _f in (sys.stdout, sys.stderr):      # consolas de Windows en cp1252: que «−» y las tildes no rompan
    _f.reconfigure(encoding="utf-8", errors="replace")

RAIZ = Path(__file__).resolve().parent.parent
FIGURAS = RAIZ / "analisis" / "figuras"

COLORES = ["#4C78A8", "#F58518", "#54A24B", "#B279A2", "#E45756", "#72B7B2"]
TRAZOS = ["-", "--", ":", "-."]
MARCAS = ["o", "s", "^", "D", "v", "x"]
RELLENOS = ["", "//", "..", "xx", "\\\\", "++"]

plt.rcParams.update({"font.size": 9, "axes.titlesize": 9, "axes.labelsize": 9, "legend.fontsize": 8,
                     "xtick.labelsize": 8, "ytick.labelsize": 8, "figure.dpi": 150, "savefig.bbox": "tight"})


def ic95_mediana(valores, n=5000, semilla=1):
    """Mediana e intervalo de confianza del 95 % por bootstrap (percentiles 2,5 y 97,5)."""
    v = [x for x in valores if x == x]
    if not v:
        return float("nan"), float("nan"), float("nan")
    if len(v) == 1:
        return v[0], v[0], v[0]
    r = random.Random(semilla)
    meds = sorted(statistics.median(r.choices(v, k=len(v))) for _ in range(n))
    return statistics.median(v), meds[int(0.025 * n)], meds[int(0.975 * n) - 1]


def percentil(valores, p):
    v = sorted(valores)
    if not v:
        return float("nan")
    k = (len(v) - 1) * p / 100
    i = int(k)
    return v[i] if i + 1 >= len(v) else v[i] + (v[i + 1] - v[i]) * (k - i)


def guardar(fig, carpeta, nombre):
    """Guarda PNG y PDF en la carpeta de resultados y copia ambos a analisis/figuras/."""
    FIGURAS.mkdir(parents=True, exist_ok=True)
    for ext in ("png", "pdf"):
        ruta = Path(carpeta) / f"{nombre}.{ext}"
        fig.savefig(ruta)
        shutil.copy(ruta, FIGURAS / ruta.name)
    plt.close(fig)


def fmt(x, d=1):
    """Número con coma decimal (estilo del artículo)."""
    return "—" if x != x else f"{x:.{d}f}".replace(".", ",")
