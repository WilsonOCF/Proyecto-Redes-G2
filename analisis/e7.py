"""E7: H1 frente a H2 frente a H3, página de 31 objetos.

Uso:  python analisis/e7.py resultados/e7/<fecha-hora>

Lee cargas.csv (total de cada carga) y los CSV por objeto (`fin_ms`).
- Mediana e IC 95 % (bootstrap) por condición y protocolo.
- Mann-Whitney (bilateral) H2 frente a H3 y H1 frente a H2, con delta de Cliff (tamaño del efecto).
- Fracción «tiempo hasta el 15.º objeto / total» (la mitad de la página): mide si los objetos
  terminan repartidos (H3 sin HOL) o a saltos (H2 con HOL).
Escribe resumen.md, e7-total.(png|pdf) y e7-objetos.(png|pdf).
"""
import csv
import sys
from pathlib import Path

from scipy.stats import mannwhitneyu

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import COLORES, MARCAS, RELLENOS, TRAZOS, fmt, guardar, ic95_mediana, plt  # noqa: E402

CONDS = [("fibra", "normal"), ("4g", "normal"), ("mala", "p0"), ("mala", "p3")]
NCOND = {("fibra", "normal"): "fibra", ("4g", "normal"): "4g (0,5 %)", ("mala", "p0"): "mala 0 %", ("mala", "p3"): "mala 3 %"}
PROTOS = ["h1", "h2", "h3"]
PRED = {  # ms, de experimentos/e7/ficha.md (escrita antes de medir)
    ("fibra", "normal"): {"h1": (120, 200), "h2": (100, 170), "h3": (100, 170)},
    ("4g", "normal"): {"h1": (450, 800), "h2": (450, 800), "h3": (400, 750)},
    ("mala", "p0"): {"h1": (3200, 4300), "h2": (3200, 4300), "h3": (3000, 4100)},
    ("mala", "p3"): {"h1": (4000, 8000), "h2": (8000, 15000), "h3": (8000, 17000)},
}


def cliff(a, b):
    """Delta de Cliff: P(a > b) − P(a < b). |d| < 0,147 despreciable, < 0,33 pequeño, < 0,474 mediano, si no grande."""
    if not a or not b:
        return float("nan")
    mayor = sum(1 for x in a for y in b if x > y)
    menor = sum(1 for x in a for y in b if x < y)
    return (mayor - menor) / (len(a) * len(b))


def magnitud(d):
    d = abs(d)
    return "despreciable" if d < 0.147 else "pequeño" if d < 0.33 else "mediano" if d < 0.474 else "grande"


def comparar(a, b):
    if len(a) < 2 or len(b) < 2:
        return float("nan"), float("nan")
    return mannwhitneyu(a, b, alternative="two-sided").pvalue, cliff(a, b)


def fraccion_mitad(carpeta, perfil, cond, proto):
    """Para cada carga completa: (fin del 15.º objeto de 30) / (fin del último)."""
    fr = []
    for ruta in sorted(carpeta.glob(f"{perfil}-{cond}-{proto}-*.csv")):
        filas = [f for f in csv.DictReader(open(ruta, encoding="utf-8")) if f["objeto"] != "index.html"]
        fines = sorted(float(f["fin_ms"]) for f in filas if f["estado"] == "200" and not f["error"])
        if len(fines) == 30:
            fr.append(fines[14] / fines[-1])
    return fr


def main(carpeta):
    carpeta = Path(carpeta)
    cargas = list(csv.DictReader(open(carpeta / "cargas.csv", encoding="utf-8")))
    datos = {}
    for (p, c) in CONDS:
        for proto in PROTOS:
            fil = [f for f in cargas if f["perfil"] == p and f["condicion"] == c and f["proto"] == proto]
            ok = [float(f["total_ms"]) for f in fil if f["objetos_ok"] == "31"]
            datos[(p, c, proto)] = dict(v=ok, n=len(fil), fallos=len(fil) - len(ok),
                                        con=sorted({f["conexiones"] for f in fil if f["objetos_ok"] == "31"}))
    completas = sum(len(d["v"]) for d in datos.values())

    md = ["# E7 — Resultado (generado por analisis/e7.py)", "",
          f"Cargas completas (31/31): **{completas}** de {len(cargas)}. Orden aleatorio (semilla 2026).", "",
          "## Tiempo total de la página (ms)", "",
          "| Condición | Proto | n ok / n | Mediana | IC 95 % | mín–máx | conexiones | Predicción | ¿Dentro? |",
          "|---|---|---|---|---|---|---|---|---|"]
    for (p, c) in CONDS:
        for proto in PROTOS:
            d = datos[(p, c, proto)]
            med, lo, hi = ic95_mediana(d["v"])
            a, b = PRED[(p, c)][proto]
            md.append(f"| {NCOND[(p, c)]} | {proto.upper()} | {len(d['v'])}/{d['n']} | {fmt(med, 0)} | {fmt(lo, 0)}–{fmt(hi, 0)} | "
                      f"{fmt(min(d['v'], default=float('nan')), 0)}–{fmt(max(d['v'], default=float('nan')), 0)} | "
                      f"{'/'.join(d['con'])} | {a}–{b} | {'sí' if a <= med <= b else 'no'} |")

    md += ["", "## Pruebas de Mann-Whitney (bilateral) y delta de Cliff", "",
           "| Condición | Comparación | p | delta de Cliff | magnitud | ¿diferencia significativa (α = 0,05)? |", "|---|---|---|---|---|---|"]
    for (p, c) in CONDS:
        for x, y in (("h2", "h3"), ("h1", "h2"), ("h1", "h3")):
            pv, d = comparar(datos[(p, c, x)]["v"], datos[(p, c, y)]["v"])
            md.append(f"| {NCOND[(p, c)]} | {x.upper()} vs {y.upper()} | {fmt(pv, 4)} | {fmt(d, 2)} | {magnitud(d) if d == d else '—'} | "
                      f"{'sí' if pv < 0.05 else 'no'} |")
    md += ["", "Delta de Cliff > 0: el primero tarda más que el segundo.", "",
           "## ¿Los objetos terminan repartidos o a saltos? (15.º objeto / total)", "",
           "| Condición | H1 | H2 | H3 | Mann-Whitney H2 vs H3 (p) |", "|---|---|---|---|---|"]
    for (p, c) in CONDS:
        fr = {proto: fraccion_mitad(carpeta, p, c, proto) for proto in PROTOS}
        pv, _ = comparar(fr["h2"], fr["h3"])
        md.append(f"| {NCOND[(p, c)]} | " + " | ".join(fmt(ic95_mediana(fr[x])[0], 2) for x in PROTOS) + f" | {fmt(pv, 4)} |")
    (carpeta / "resumen.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))

    # Figura 1: tiempo total por condición y protocolo (puntos + mediana), escala log
    fig, ax = plt.subplots(figsize=(3.4, 2.5))
    for j, proto in enumerate(PROTOS):
        for i, (p, c) in enumerate(CONDS):
            v = datos[(p, c, proto)]["v"]
            x = i + (j - 1) * 0.25
            ax.scatter([x] * len(v), v, s=7, marker=MARCAS[j], color=COLORES[j], alpha=0.7,
                       label=proto.upper() if i == 0 else None)
            if v:
                ax.hlines(ic95_mediana(v)[0], x - 0.1, x + 0.1, color="black", lw=1.2)
    ax.set_yscale("log")
    ax.set_xticks(range(len(CONDS)), [NCOND[k] for k in CONDS])
    ax.set_ylabel("tiempo de la página (ms, log)")
    ax.set_title("E7: página de 31 objetos (raya = mediana)")
    ax.legend(frameon=False, loc="upper left")
    guardar(fig, carpeta, "e7-total")

    # Figura 2: en mala 3 %, objetos terminados en el tiempo (carga de mediana de cada protocolo)
    fig, ax = plt.subplots(figsize=(3.4, 2.3))
    for j, proto in enumerate(PROTOS):
        curvas = []
        for ruta in sorted(carpeta.glob(f"mala-p3-{proto}-*.csv")):
            filas = list(csv.DictReader(open(ruta, encoding="utf-8")))
            fines = sorted(float(f["fin_ms"]) / 1000 for f in filas if f["estado"] == "200" and not f["error"])
            if len(fines) == 31:
                curvas.append(fines)
        if curvas:
            curvas.sort(key=lambda f: f[-1])
            f = curvas[len(curvas) // 2]
            ax.step(f, range(1, 32), where="post", ls=TRAZOS[j], color=COLORES[j], lw=1.3,
                    label=f"{proto.upper()} (total {fmt(f[-1], 1)} s)")
    ax.set_xlabel("tiempo (s)")
    ax.set_ylabel("objetos terminados")
    ax.set_title("E7: mala 3 %, carga de mediana")
    ax.legend(frameon=False, loc="lower right")
    guardar(fig, carpeta, "e7-objetos")


if __name__ == "__main__":
    main(sys.argv[1])
