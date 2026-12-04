"""E5: throughput con 3 % de pérdida, CUBIC frente a BBR.

Uso:  python analisis/e5.py resultados/e5/<fecha-hora>

Lee descargas.csv (salida de curl) y los muestreos de `ss -tin` del edge (cada 200 ms).
Escribe resumen.md, e5-throughput.(png|pdf) y e5-cwnd.(png|pdf).
La predicción (experimentos/e5/ficha.md, escrita antes de medir) va fija aquí abajo.
"""
import csv
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import COLORES, MARCAS, RELLENOS, TRAZOS, fmt, guardar, ic95_mediana, plt  # noqa: E402

NOMINAL = 2.0                                     # Mbit/s de bajada de la red mala
MATHIS = 1460 * 8 / 0.2 * 1.22 / 0.03 ** 0.5 / 1e6   # ≈ 0,41 Mbit/s
CASOS = ["p0-cubic", "p0-bbr", "p3-cubic", "p3-bbr"]
NOMBRE = {"p0-cubic": "0 %, CUBIC", "p0-bbr": "0 %, BBR", "p3-cubic": "3 %, CUBIC", "p3-bbr": "3 %, BBR"}
PRED = {"p0-cubic": (1.8, 1.95), "p0-bbr": (1.8, 1.95), "p3-cubic": (0.29, 0.55), "p3-bbr": (1.5, 1.9)}
TSHARK = r"C:\Program Files\Wireshark\tshark.exe"


def leer_descargas(carpeta):
    filas = list(csv.DictReader(open(carpeta / "descargas.csv", encoding="utf-8")))
    for f in filas:
        b, tls, total = float(f["bytes"]), float(f["t_tls"]), float(f["t_total"])
        f["mbps"] = b * 8 / (total - tls) / 1e6   # desde que se envía la petición hasta el último byte
        f["completa"] = b >= 5242880
    return filas


def leer_ss(ruta):
    """Lista de (t, cwnd, srtt_ms, retrans_total, bytes_acked) de la conexión que descarga."""
    puntos, t = [], None
    for linea in open(ruta, encoding="utf-8", errors="replace"):
        if linea.startswith("t="):
            t = float(linea[2:])
        elif "cwnd:" in linea and t is not None:
            cw = re.search(r"\bcwnd:(\d+)", linea)
            rtt = re.search(r"\brtt:([\d.]+)/", linea)
            rt = re.search(r"\bretrans:\d+/(\d+)", linea)
            ack = re.search(r"\bbytes_acked:(\d+)", linea)
            if cw and rtt:
                puntos.append((t, int(cw.group(1)), float(rtt.group(1)), int(rt.group(1)) if rt else 0,
                               int(ack.group(1)) if ack else 0))
    puntos = [p for p in puntos if p[4] > 100_000 or p[1] > 10] or puntos   # solo la descarga, no el handshake
    if puntos:
        t0 = puntos[0][0]
        puntos = [(t - t0, *resto) for t, *resto in puntos]
    return puntos


def retrans_pcap(pcap):
    if not (Path(TSHARK).exists() and pcap.exists()):
        return None
    r = subprocess.run([TSHARK, "-r", str(pcap), "-Y", "tcp.analysis.retransmission && tcp.srcport == 443",
                        "-T", "fields", "-e", "frame.number"], capture_output=True, text=True)
    return len(r.stdout.split())


def main(carpeta):
    carpeta = Path(carpeta)
    filas = leer_descargas(carpeta)
    res = {}
    for c in CASOS:
        v = [f["mbps"] for f in filas if f["caso"] == c]
        tt = [float(f["t_total"]) for f in filas if f["caso"] == c]
        retr = []
        for f in filas:
            if f["caso"] == c:
                pts = leer_ss(carpeta / f"ss-{c}-r{f['rep']}.txt")
                if pts:
                    retr.append(max(p[3] for p in pts))
        med, lo, hi = ic95_mediana(v)
        res[c] = dict(v=v, med=med, lo=lo, hi=hi, tt=ic95_mediana(tt)[0], retr=retr,
                      completas=sum(f["completa"] for f in filas if f["caso"] == c), n=len(v),
                      pcap=retrans_pcap(carpeta / f"edge-{c}.pcap"))

    # --- resumen.md
    md = ["# E5 — Resultado (generado por analisis/e5.py)", "",
          f"Descarga de 5 MiB por H1 desde agente-mala (RTT 200 ms, 2 Mbit/s). Throughput = bytes·8 / (t_total − t_tls). "
          f"Mathis: {fmt(MATHIS, 2)} Mbit/s.", "",
          "| Caso | n | completas | Throughput mediana (Mbit/s) | IC 95 % | % del nominal | Tiempo mediana (s) | Retrans. por descarga (ss) | Retrans. en pcap (rep 1) | Predicción (Mbit/s) | ¿Dentro? |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for c in CASOS:
        r = res[c]
        a, b = PRED[c]
        ok = "sí" if a <= r["med"] <= b else "no"
        md.append(f"| {NOMBRE[c]} | {r['n']} | {r['completas']} | {fmt(r['med'], 2)} | {fmt(r['lo'], 2)}–{fmt(r['hi'], 2)} | "
                  f"{fmt(100 * r['med'] / NOMINAL, 0)} % | {fmt(r['tt'], 1)} | {', '.join(map(str, r['retr'])) or '—'} | "
                  f"{r['pcap'] if r['pcap'] is not None else '—'} | {fmt(a, 2)}–{fmt(b, 2)} | {ok} |")
    md += ["", "Valores por repetición (Mbit/s):", ""]
    md += [f"- {NOMBRE[c]}: " + ", ".join(fmt(x, 3) for x in res[c]["v"]) for c in CASOS]
    if res["p3-cubic"]["med"] == res["p3-cubic"]["med"] and res["p3-bbr"]["med"]:
        md += ["", f"Con 3 % de pérdida, BBR / CUBIC = {fmt(res['p3-bbr']['med'] / res['p3-cubic']['med'], 1)}×."]
    (carpeta / "resumen.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))

    # --- Figura 1: throughput por caso, con nominal y Mathis
    fig, ax = plt.subplots(figsize=(3.4, 2.4))
    for i, c in enumerate(CASOS):
        r = res[c]
        ax.bar(i, r["med"], color=COLORES[i], hatch=RELLENOS[i], edgecolor="black", linewidth=0.6)
        ax.errorbar(i, r["med"], yerr=[[r["med"] - r["lo"]], [r["hi"] - r["med"]]], color="black", capsize=3, lw=0.8)
        ax.scatter([i] * len(r["v"]), r["v"], s=8, color="black", zorder=3)
    ax.axhline(NOMINAL, color="black", ls="--", lw=0.8, label="nominal 2 Mbit/s")
    ax.axhline(MATHIS, color="black", ls=":", lw=0.8, label=f"Mathis (3 %) {fmt(MATHIS, 2)}")
    ax.set_xticks(range(len(CASOS)), [NOMBRE[c].replace(", ", "\n") for c in CASOS])
    ax.set_ylabel("throughput (Mbit/s)")
    ax.set_title("E5: descarga de 5 MiB en la red mala")
    ax.legend(loc="upper center", frameon=False, ncol=2, fontsize=7)
    ax.set_ylim(0, 2.7)
    guardar(fig, carpeta, "e5-throughput")

    # --- Figura 2: arriba, cwnd con 3 % de pérdida (CUBIC cae en cada pérdida, BBR no);
    #     abajo, RTT de los 4 casos (con 0 % y CUBIC la cola pfifo se llena: bufferbloat)
    fig, ejes = plt.subplots(2, 1, figsize=(3.4, 3.6), sharex=True)
    for i, c in enumerate(CASOS):
        pts = leer_ss(carpeta / f"ss-{c}-r1.txt")
        if not pts:
            continue
        t = [p[0] for p in pts]
        if c.startswith("p3"):
            ejes[0].plot(t, [p[1] for p in pts], ls=TRAZOS[i], color=COLORES[i], lw=1, label=NOMBRE[c])
        ejes[1].plot(t, [p[2] for p in pts], ls=TRAZOS[i], color=COLORES[i], lw=1, label=NOMBRE[c])
    ejes[0].set_ylabel("cwnd (segmentos)")
    ejes[0].set_title("E5: ventana de congestión con 3 % de pérdida (ss -tin)")
    ejes[0].legend(frameon=False, ncol=2, fontsize=7)
    ejes[1].set_ylabel("RTT suavizado (ms, log)")
    ejes[1].set_xlabel("tiempo desde el inicio de la descarga (s)")
    ejes[1].set_yscale("log")
    ejes[1].legend(frameon=False, ncol=2, fontsize=6)
    guardar(fig, carpeta, "e5-cwnd")


if __name__ == "__main__":
    main(sys.argv[1])
