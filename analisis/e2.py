"""E2: bufferbloat en el 4G (pfifo frente a fq_codel).

Uso:  python analisis/e2.py resultados/e2/<fecha-hora>

Lee ping-*.txt (RTT de cada eco), sondeo-*.csv (peticiones H2 de chaski a 5/s),
tc-*.txt (backlog y descartes de la cola del router, cada 1 s) y cpu-*.txt.
Escribe resumen.md, e2-latencia.(png|pdf) y e2-cola.(png|pdf).
"""
import csv
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import COLORES, TRAZOS, fmt, guardar, ic95_mediana, percentil, plt  # noqa: E402

CASOS = ["sin-carga", "pfifo", "fq_codel"]
NOMBRE = {"sin-carga": "sin carga", "pfifo": "pfifo + 4 descargas", "fq_codel": "fq_codel + 4 descargas"}
PRED_PING = {"sin-carga": (60, 63), "pfifo": (400, 700), "fq_codel": (60, 80)}


def reps(carpeta, caso):
    return sorted(int(m.group(1)) for p in carpeta.glob(f"ping-{caso}-r*.txt")
                  if (m := re.search(r"-r(\d+)\.txt$", p.name)))


def leer_ping(ruta):
    return [float(x) for x in re.findall(r"time=([\d.]+) ms", ruta.read_text(encoding="utf-8", errors="replace"))]


def leer_sondeo(ruta):
    if not ruta.exists():
        return [], 0
    filas = list(csv.DictReader(open(ruta, encoding="utf-8")))
    buenas = [float(f["total_envio_ms"]) for f in filas if f["estado"] == "200" and not f["error"]]
    return buenas, len(filas) - len(buenas)


def leer_tc(ruta):
    """Lista de (t, backlog_paquetes, enviados_bytes, descartes) muestreada cada segundo."""
    pts, t, sent, drop = [], None, None, None
    for linea in ruta.read_text(encoding="utf-8", errors="replace").splitlines():
        if linea.startswith("t="):
            t = float(linea[2:])
        m = re.search(r"Sent (\d+) bytes \d+ pkt \(dropped (\d+)", linea)
        if m:
            sent, drop = int(m.group(1)), int(m.group(2))
        m = re.search(r"backlog \S+ (\d+)p", linea)
        if m and t is not None and sent is not None:
            pts.append((t, int(m.group(1)), sent, drop))
    if pts:
        t0 = pts[0][0]
        pts = [(t - t0, *r) for t, *r in pts]
    return pts


def main(carpeta):
    carpeta = Path(carpeta)
    res = {}
    for c in CASOS:
        ping, sondeo, errores, backlog, mbps, drops = [], [], 0, [], [], []
        for r in reps(carpeta, c):
            ping += leer_ping(carpeta / f"ping-{c}-r{r}.txt")
            s, e = leer_sondeo(carpeta / f"sondeo-{c}-r{r}.csv")
            sondeo += s
            errores += e
            tc = leer_tc(carpeta / f"tc-{c}-r{r}.txt")
            if len(tc) > 2:
                backlog += [p[1] for p in tc]
                dt = tc[-1][0] - tc[0][0]
                mbps.append((tc[-1][2] - tc[0][2]) * 8 / dt / 1e6)
                drops.append(tc[-1][3] - tc[0][3])
        res[c] = dict(ping=ping, sondeo=sondeo, errores=errores, backlog=backlog, mbps=mbps, drops=drops,
                      n=len(reps(carpeta, c)), pm=ic95_mediana(ping), sm=ic95_mediana(sondeo))
    base = res["sin-carga"]["pm"][0]

    md = ["# E2 — Resultado (generado por analisis/e2.py)", "",
          "4G con pérdida 0 %, RTT 60 ms, 20/5 Mbit/s. Ping cada 0,2 s y peticiones H2 a 5/s durante 30 s por repetición.", "",
          "| Caso | reps | Ping mediana (ms) | IC 95 % | p90 | × sin carga | Petición H2 mediana (ms) | p90 | errores | backlog mediana (paq.) | máx. | descartes por rep. | bajada medida (Mbit/s) | Predicción ping | ¿Dentro? |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for c in CASOS:
        r = res[c]
        (pm, lo, hi), sm = r["pm"], r["sm"][0]
        a, b = PRED_PING[c]
        md.append(f"| {NOMBRE[c]} | {r['n']} | {fmt(pm)} | {fmt(lo)}–{fmt(hi)} | {fmt(percentil(r['ping'], 90))} | "
                  f"{fmt(pm / base, 1)}× | {fmt(sm)} | {fmt(percentil(r['sondeo'], 90))} | {r['errores']} | "
                  f"{fmt(percentil(r['backlog'], 50), 0)} | {max(r['backlog'], default=0)} | "
                  f"{', '.join(map(str, r['drops']))} | {', '.join(fmt(x, 1) for x in r['mbps'])} | {a}–{b} | "
                  f"{'sí' if a <= pm <= b else 'no'} |")
    for c in ("pfifo", "fq_codel"):
        cpu = carpeta / f"cpu-{c}.txt"
        if cpu.exists():
            lineas = [l for l in cpu.read_text(encoding="utf-8").splitlines() if re.search(r"edge|app-\d|postgres", l)]
            md += ["", f"CPU con carga ({NOMBRE[c]}, `docker stats`): " + "; ".join(lineas)]
    (carpeta / "resumen.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))

    # Figura 1: CDF del RTT del ping
    fig, ax = plt.subplots(figsize=(3.4, 2.8))
    for i, c in enumerate(CASOS):
        v = sorted(res[c]["ping"])
        if v:
            ax.plot(v, [(k + 1) / len(v) for k in range(len(v))], ls=TRAZOS[i], color=COLORES[i], lw=1.3, label=NOMBRE[c])
    ax.set_xscale("log")
    ax.set_xticks([50, 100, 200, 400])
    ax.set_xticklabels(["50", "100", "200", "400"])
    ax.minorticks_off()
    ax.set_xlabel("RTT del ping (ms, escala log)")
    ax.set_ylabel("fracción acumulada")
    ax.set_title("E2: latencia con el 4G saturado")
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.3), ncol=2, fontsize=7)
    guardar(fig, carpeta, "e2-latencia")

    # Figura 2: backlog de la cola en el tiempo (repetición 1)
    fig, ax = plt.subplots(figsize=(3.4, 2.7))
    for i, c in enumerate(CASOS):
        tc = leer_tc(carpeta / f"tc-{c}-r1.txt")
        if tc:
            ax.plot([p[0] for p in tc], [p[1] for p in tc], ls=TRAZOS[i], color=COLORES[i], lw=1.3, label=NOMBRE[c])
    ax.set_xlabel("tiempo (s)")
    ax.set_ylabel("paquetes en cola (backlog)")
    ax.set_title("E2: cola del router isp-4g (tc -s qdisc)")
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.3), ncol=2, fontsize=7)
    guardar(fig, carpeta, "e2-cola")


if __name__ == "__main__":
    main(sys.argv[1])
