"""E4: TIME_WAIT (E4a) y cola de aceptación llena (E4b).

Uso:  python analisis/e4.py resultados/e4/<fecha-hora>

E4a: éxitos y errores por segundo (CSV de chaski run) y TIME_WAIT del cliente (bench) y del servidor (edge).
E4b: histograma de la latencia de conexiones nuevas con el edge congelado 2 s de cada 5 s,
     con tcp_syn_linear_timeouts = 0 (clásico) y = 4 (Linux moderno); SYN retransmitidos en el pcap.
Escribe resumen.md, e4a-timewait.(png|pdf) y e4b-escalones.(png|pdf).
"""
import csv
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import COLORES, TRAZOS, fmt, guardar, plt  # noqa: E402

TSHARK = r"C:\Program Files\Wireshark\tshark.exe"
CASOS_A = ["cliente-cierra", "servidor-cierra", "reutilizar"]
TOPE = 28232 / 60


def leer_run(ruta):
    return list(csv.DictReader(open(ruta, encoding="utf-8"))) if ruta.exists() else []


def por_segundo(filas):
    ok, err = Counter(), Counter()
    for f in filas:
        s = int(float(f["t_plan"]))
        if f["estado"] == "200" and not f["error"]:
            ok[s] += 1
        else:
            err[s] += 1
    n = max(list(ok) + list(err) + [0]) + 1
    return [ok[i] for i in range(n)], [err[i] for i in range(n)]


def leer_muestras(ruta):
    """Archivo de Muestreo con un número por muestra → lista de (t relativo, valor)."""
    pts, t = [], None
    if not ruta.exists():
        return pts
    for l in ruta.read_text(encoding="utf-8", errors="replace").splitlines():
        if l.startswith("t="):
            t = float(l[2:])
        elif l.strip().isdigit() and t is not None:
            pts.append((t, int(l.strip())))
    return [(t - pts[0][0], v) for t, v in pts] if pts else pts


def syn_retrans(pcap):
    if not (Path(TSHARK).exists() and pcap.exists()):
        return None
    r = subprocess.run([TSHARK, "-r", str(pcap), "-Y", "tcp.flags.syn == 1 && tcp.flags.ack == 0 && tcp.analysis.retransmission",
                        "-T", "fields", "-e", "frame.number"], capture_output=True, text=True)
    return len(r.stdout.split())


def main(carpeta):
    carpeta = Path(carpeta)
    md = ["# E4 — Resultado (generado por analisis/e4.py)", "", "## E4a — TIME_WAIT (1000 conexiones nuevas/s desde bench, sin NAT)", "",
          f"Tope predicho: 28 232 puertos / 60 s = {fmt(TOPE, 0)} conexiones/s.", "",
          "| Caso | Peticiones | Éxitos | Errores (tipo: n) | Éxitos/s (media) | Éxitos/s desde t = 60 s | TIME_WAIT máx. cliente | TIME_WAIT máx. edge |",
          "|---|---|---|---|---|---|---|---|"]
    series = {}
    for c in CASOS_A:
        filas = leer_run(carpeta / f"e4a-{c}.csv")
        if not filas:
            continue
        ok, err = por_segundo(filas)
        series[c] = (ok, err)
        tipos = Counter(f["error"] or f"http_{f['estado']}" for f in filas if f["error"] or f["estado"] != "200")
        dur = len(ok)
        regimen = ok[60:] if dur > 70 else []
        twc = max((v for _, v in leer_muestras(carpeta / f"tw-bench-{c}.txt")), default=0)
        tws = max((v for _, v in leer_muestras(carpeta / f"tw-edge-{c}.txt")), default=0)
        md.append(f"| {c} | {len(filas)} | {sum(ok)} | {', '.join(f'{k}: {v}' for k, v in tipos.most_common()) or '0'} | "
                  f"{fmt(sum(ok) / dur, 0)} | {fmt(sum(regimen) / len(regimen), 0) if regimen else '—'} | {twc} | {tws} |")
    if "cliente-cierra" in series:
        ok = series["cliente-cierra"][0]
        bloques = [(i, v) for i, v in enumerate(ok)]
        md += ["", "Éxitos por segundo en `cliente-cierra` (cada 5 s): " +
               ", ".join(f"t={i}: {v}" for i, v in bloques[::5])]

    # --- E4b
    md += ["", "## E4b — cola de aceptación (backlog = 8) con el edge congelado 2 s de cada 5 s (50 conexiones/s, 60 s)", "",
           "| tcp_syn_linear_timeouts | Peticiones | Errores | < 0,5 s | ≈ 1 s (0,5–1,5) | ≈ 2 s (1,5–2,5) | ≈ 3 s (2,5–3,5) | > 3,5 s | SYN retransmitidos (pcap) | nstat del edge (después − antes) |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    lat = {}
    for lin in ("0", "4"):
        filas = leer_run(carpeta / f"e4b-lineal{lin}.csv")
        if not filas:
            continue
        v = [float(f["total_envio_ms"]) / 1000 for f in filas if f["estado"] == "200" and not f["error"]]
        lat[lin] = v
        cajas = [sum(1 for x in v if x < 0.5), sum(1 for x in v if 0.5 <= x < 1.5), sum(1 for x in v if 1.5 <= x < 2.5),
                 sum(1 for x in v if 2.5 <= x < 3.5), sum(1 for x in v if x >= 3.5)]
        log = (carpeta / f"e4b-lineal{lin}.log").read_text(encoding="utf-8", errors="replace")
        antes = dict(re.findall(r"(TcpExt\w+)\s+(\d+)", log.split("## nstat del edge antes")[1].split("## nstat del edge después")[0]))
        despues = dict(re.findall(r"(TcpExt\w+)\s+(\d+)", log.split("## nstat del edge después")[1]))
        dif = ", ".join(f"{k.replace('TcpExt', '')} +{int(despues[k]) - int(antes.get(k, 0))}" for k in despues)
        md.append(f"| {lin} | {len(filas)} | {len(filas) - len(v)} | " + " | ".join(map(str, cajas)) +
                  f" | {syn_retrans(carpeta / f'e4b-lineal{lin}.pcap')} | {dif} |")
    (carpeta / "resumen.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))

    # Figura E4a
    if series:
        fig, ax = plt.subplots(figsize=(3.4, 2.4))
        for i, c in enumerate(CASOS_A):
            if c in series:
                ax.plot(series[c][0], ls=TRAZOS[i], color=COLORES[i], lw=1, label=f"éxitos/s, {c}")
        ax.axhline(TOPE, color="black", ls=":", lw=0.8, label="28 232 / 60 s")
        tw = leer_muestras(carpeta / "tw-bench-cliente-cierra.txt")
        if tw:
            ax2 = ax.twinx()
            ax2.plot([t for t, _ in tw], [v / 1000 for _, v in tw], color="gray", lw=0.8)
            ax2.set_ylabel("TIME_WAIT del cliente (miles, gris)")
        ax.set_xlabel("segundo de la prueba")
        ax.set_ylabel("conexiones con éxito por segundo")
        ax.set_title("E4a: 1000 conexiones nuevas/s desde un cliente")
        ax.legend(frameon=False, fontsize=6, loc="lower left")
        guardar(fig, carpeta, "e4a-timewait")
    # Figura E4b
    if lat:
        fig, ejes = plt.subplots(1, 2, figsize=(3.4, 2.0), sharey=True)
        for ax, (lin, v), col in zip(ejes, sorted(lat.items()), COLORES):
            ax.hist(v, bins=[x / 10 for x in range(0, 61)], color=col, edgecolor="black", linewidth=0.3)
            ax.set_yscale("log")
            ax.set_title(f"linear_timeouts = {lin}")
            ax.set_xlabel("latencia (s)")
        ejes[0].set_ylabel("conexiones")
        fig.suptitle("E4b: escalones por SYN retransmitidos", fontsize=9, y=1.03)
        guardar(fig, carpeta, "e4b-escalones")


if __name__ == "__main__":
    main(sys.argv[1])
