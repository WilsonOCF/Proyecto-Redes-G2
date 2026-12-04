"""E9 (bonus): coordinated omission, wrk (modelo cerrado) frente a CHASKI (modelo abierto).

Uso:  python analisis/e9.py resultados/e9/<fecha-hora>

Escribe resumen.md y e9-percentiles.(png|pdf).
"""
import csv
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import COLORES, MARCAS, fmt, guardar, percentil, plt  # noqa: E402

PCTS = [50, 75, 90, 99]


def a_ms(valor, unidad):
    return float(valor) * {"us": 0.001, "ms": 1, "s": 1000, "m": 60000}[unidad]


def leer_wrk(ruta):
    t = ruta.read_text(encoding="utf-8", errors="replace")
    pct = {int(p): a_ms(v, u) for p, v, u in re.findall(r"^\s*(\d+)%\s+([\d.]+)(us|ms|s|m)\s*$", t, re.M)}
    m = re.search(r"Latency\s+\S+\s+\S+\s+([\d.]+)(us|ms|s|m)", t)
    rps = re.search(r"Requests/sec:\s+([\d.]+)", t)
    tot = re.search(r"(\d+) requests in", t)
    return pct, (a_ms(*m.groups()) if m else float("nan")), float(rps.group(1)) if rps else float("nan"), int(tot.group(1)) if tot else 0


def main(carpeta):
    carpeta = Path(carpeta)
    wpct, wmax, wrps, wtot = leer_wrk(carpeta / "wrk.txt")
    filas = list(csv.DictReader(open(carpeta / "chaski-200.csv", encoding="utf-8")))
    ok = [f for f in filas if f["estado"] == "200" and not f["error"]]
    envio = [float(f["total_envio_ms"]) for f in ok]
    plan = [float(f["total_plan_ms"]) for f in ok]
    md = ["# E9 — Resultado (generado por analisis/e9.py)", "",
          "Apps congeladas 1 s de cada 10 s. `/api/productos` por HTTP en claro (8081) desde bench.", "",
          "| Herramienta | Peticiones | p50 (ms) | p75 | p90 | p99 | máx. |", "|---|---|---|---|---|---|---|",
          f"| wrk (10 conexiones, modelo cerrado) | {wtot} | " + " | ".join(fmt(wpct.get(p, float('nan')), 1) for p in PCTS) + f" | {fmt(wmax, 0)} |",
          f"| CHASKI 200/s, desde el envío | {len(filas)} | " + " | ".join(fmt(percentil(envio, p), 1) for p in PCTS) + f" | {fmt(max(envio, default=float('nan')), 0)} |",
          f"| CHASKI 200/s, desde el instante planificado | {len(filas)} | " + " | ".join(fmt(percentil(plan, p), 1) for p in PCTS) + f" | {fmt(max(plan, default=float('nan')), 0)} |",
          "", f"wrk: {fmt(wrps, 0)} pet/s. Errores de CHASKI: {len(filas) - len(ok)}.",
          f"p99 CHASKI (plan) / p99 wrk = {fmt(percentil(plan, 99) / wpct.get(99, float('nan')), 0)}×."]
    (carpeta / "resumen.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))

    fig, ax = plt.subplots(figsize=(3.4, 2.3))
    ax.plot(PCTS, [wpct.get(p, float("nan")) for p in PCTS], marker=MARCAS[0], color=COLORES[0], label="wrk (cerrado)")
    ax.plot(PCTS, [percentil(plan, p) for p in PCTS], marker=MARCAS[1], color=COLORES[1], ls="--", label="CHASKI (abierto, desde el plan)")
    ax.set_yscale("log")
    ax.set_xticks(PCTS, [f"p{p}" for p in PCTS])
    ax.set_ylabel("latencia (ms, log)")
    ax.set_title("E9: el mismo servidor, dos herramientas")
    ax.legend(frameon=False)
    guardar(fig, carpeta, "e9-percentiles")


if __name__ == "__main__":
    main(sys.argv[1])
