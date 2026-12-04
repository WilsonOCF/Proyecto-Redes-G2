"""E8: rampa → capacidad, pico ×3 con y sin límite de tasa, balanceo con un backend lento.

Uso:  python analisis/e8.py resultados/e8/<fecha-hora>

Escribe resumen.md, e8-pico.(png|pdf).
"""
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import COLORES, TRAZOS, fmt, guardar, percentil, plt  # noqa: E402


def leer(ruta):
    return list(csv.DictReader(open(ruta, encoding="utf-8"))) if ruta.exists() else []


def resumen(filas):
    ok = [float(f["total_plan_ms"]) for f in filas if f["estado"] == "200" and not f["error"]]
    tipos = Counter(f["error"] or f"http_{f['estado']}" for f in filas if f["error"] or f["estado"] != "200")
    n = max(len(filas), 1)
    return dict(n=len(filas), ok=len(ok), p50=percentil(ok, 50), p99=percentil(ok, 99), tipos=tipos,
                r429=100 * tipos.get("http_429", 0) / n,
                r5xx=100 * sum(v for k, v in tipos.items() if k in ("http_5xx",) or k.startswith("http_5")) / n,
                rerr=100 * (len(filas) - len(ok)) / n)


def serie(filas):
    """Por segundo: (correctas, 429, otros errores, p99 de las correctas)."""
    grupos = defaultdict(list)
    for f in filas:
        grupos[int(float(f["t_plan"]))].append(f)
    n = max(grupos, default=-1) + 1
    out = []
    for s in range(n):
        g = grupos.get(s, [])
        ok = [float(f["total_plan_ms"]) for f in g if f["estado"] == "200" and not f["error"]]
        r429 = sum(1 for f in g if f["estado"] == "429")
        out.append((len(ok), r429, len(g) - len(ok) - r429, percentil(ok, 99)))
    return out


def main(carpeta):
    carpeta = Path(carpeta)
    md = ["# E8 — Resultado (generado por analisis/e8.py)", "", "## Rampa (`/api/buscar`, H2, desde agente-fibra)", "",
          "| Tasa (pet/s) | Peticiones | p99 (ms) | Errores (%) |", "|---|---|---|---|"]
    rampa = leer(carpeta / "rampa.csv")
    md += [f"| {r['tasa']} | {r['peticiones']} | {fmt(float(r['p99_ms']), 0)} | {fmt(float(r['errores_pct']), 2)} |" for r in rampa]
    cap = (carpeta / "capacidad.txt").read_text(encoding="utf-8").strip() if (carpeta / "capacidad.txt").exists() else "—"
    md += ["", f"**{cap}** (mayor tasa con p99 < 300 ms y errores < 1 %).", "",
           "## Pico ×3 durante 20 s", "",
           "| Caso | Peticiones | Correctas | p50 (ms) | p99 de las correctas (ms) | 429 (%) | 5xx (%) | Todos los errores (tipo: n) |",
           "|---|---|---|---|---|---|---|---|"]
    picos = {}
    for c in ("pico-sin-limite", "pico-con-limite"):
        f = leer(carpeta / f"{c}.csv")
        if not f:
            continue
        r = resumen(f)
        picos[c] = serie(f)
        md.append(f"| {c} | {r['n']} | {r['ok']} | {fmt(r['p50'], 0)} | {fmt(r['p99'], 0)} | {fmt(r['r429'], 1)} | {fmt(r['r5xx'], 2)} | "
                  f"{', '.join(f'{k}: {v}' for k, v in r['tipos'].most_common()) or '0'} |")
        cpu = carpeta / f"cpu-{c}.txt"
        if cpu.exists():
            md.append(f"| ↳ CPU a mitad del pico | " + "; ".join(l for l in cpu.read_text(encoding='utf-8').splitlines()
                                                              if any(x in l for x in ("app-", "edge", "agente-fibra"))) + " | | | | | | |")
    md += ["", "## Balanceo con app-3 lenta (0,2 CPU en vez de 0,5)", "",
           "| Algoritmo | Peticiones | p50 (ms) | p99 (ms) | errores (%) | reparto app-1 / app-2 / app-3 | % a app-3 |", "|---|---|---|---|---|---|---|"]
    for up in ("round_robin", "least_conn"):
        f = leer(carpeta / f"balanceo-{up}.csv")
        if not f:
            continue
        r = resumen(f)
        rp = json.loads((carpeta / f"reparto-{up}.txt").read_text(encoding="utf-8")) if (carpeta / f"reparto-{up}.txt").exists() else {}
        tot = sum(rp.values()) or 1
        md.append(f"| {up} | {r['n']} | {fmt(r['p50'], 0)} | {fmt(r['p99'], 0)} | {fmt(r['rerr'], 2)} | "
                  f"{rp.get('app-1', '—')} / {rp.get('app-2', '—')} / {rp.get('app-3', '—')} | {fmt(100 * rp.get('app-3', 0) / tot, 1)} % |")
    (carpeta / "resumen.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))

    if picos:
        fig, ejes = plt.subplots(2, 1, figsize=(3.4, 3.4), sharex=True)
        for i, (c, s) in enumerate(picos.items()):
            ejes[0].plot([x[0] for x in s], ls=TRAZOS[i], color=COLORES[i], lw=1, label=f"correctas/s, {c}")
            if c == "pico-con-limite":
                ejes[0].plot([x[1] for x in s], ls=":", color=COLORES[2], lw=1, label="429/s (con límite)")
            ejes[1].plot([x[3] / 1000 for x in s], ls=TRAZOS[i], color=COLORES[i], lw=1, label=c)
        ejes[0].axvspan(20, 40, color="0.9")
        ejes[1].axvspan(20, 40, color="0.9")
        ejes[0].set_ylabel("respuestas/s")
        ejes[1].set_ylabel("p99 por segundo (s)")
        ejes[1].set_yscale("log")
        ejes[1].set_xlabel("segundo (gris = pico ×3)")
        ejes[0].legend(frameon=False, fontsize=6)
        ejes[0].set_title("E8: pico ×3 con y sin límite de tasa")
        guardar(fig, carpeta, "e8-pico")


if __name__ == "__main__":
    main(sys.argv[1])
