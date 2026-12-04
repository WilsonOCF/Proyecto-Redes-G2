"""E6: resumen y gráfica de barras por capa.

Uso:  python analisis/e6.py resultados/e6/<fecha-hora>

Lee los CSV de `chaski probe`, calcula medianas por componente y las compara con la
predicción de experimentos/e6/ficha.md (escrita antes de medir): cada componente cuesta
1 RTT, así que el total frío es 4 RTT (H1/H2), 3 RTT (H3) y 1 RTT con conexión reutilizada.
La tolerancia es ±20 %. Escribe resumen.md y e6-barras.png en la carpeta de resultados.
"""
import csv
import statistics
import sys
from pathlib import Path

RTT = {"fibra": 10, "4g": 60, "mala": 200}   # ms
TOL = 0.20
# Predicción en RTT por componente: (dns, tcp, tls/quic, primer byte, total)
PRED = {
    "h1-frio": (1, 1, 1, 1, 4), "h2-frio": (1, 1, 1, 1, 4), "h3-frio": (1, 0, 1, 1, 3),
    "h2-reutilizada": (0, 0, 0, 1, 1), "h3-reutilizada": (0, 0, 0, 1, 1),
}
CAMPOS = ("dns_ms", "tcp_ms", "tls_ms", "primer_byte_ms", "total_ms")
CAPAS = ("DNS (aplicación, UDP 53)", "TCP (transporte)", "TLS 1.3 / QUIC (sesión)", "HTTP: petición → 1.er byte")
COLORES = ("#4C78A8", "#F58518", "#54A24B", "#B279A2")


def leer(ruta, descartar_primera=False):
    with open(ruta, newline="", encoding="utf-8") as f:
        filas = [r for r in csv.DictReader(f)]
    if descartar_primera:
        filas = filas[1:]          # la 1.ª petición abre la conexión (es la «fría»)
    buenas = [r for r in filas if r["estado"] == "200" and not r["error"]]
    return filas, buenas


def mediana(filas, campo):
    return statistics.median(float(r[campo]) for r in filas) if filas else float("nan")


def percentil(valores, p):
    v = sorted(valores)
    return v[min(len(v) - 1, int(round(p * (len(v) - 1))))]


def main(carpeta):
    carpeta = Path(carpeta)
    lineas = [f"# E6 — Resumen ({carpeta.name})", "",
              "Mediana de cada componente en ms. Predicción = n·RTT con ±20 %. ✓ = dentro del rango.", "",
              "| Perfil | Caso | Reps OK | DNS | TCP | TLS/QUIC | 1.er byte | **Total** | Predicho total | ¿Total ±20 %? | Componentes fuera de ±20 % |",
              "|---|---|---|---|---|---|---|---|---|---|---|"]
    datos = {}
    for perfil, rtt in RTT.items():
        for caso, pred in PRED.items():
            ruta = carpeta / f"{perfil}-{caso}.csv"
            if not ruta.exists():
                continue
            todas, buenas = leer(ruta, descartar_primera=caso.endswith("reutilizada"))
            med = [mediana(buenas, c) for c in CAMPOS]
            datos[(perfil, caso)] = med
            fuera = []
            for nombre, valor, n in zip(("DNS", "TCP", "TLS/QUIC", "1.er byte"), med[:4], pred[:4]):
                if n and abs(valor - n * rtt) > TOL * n * rtt:
                    fuera.append(f"{nombre} {valor:.1f} (pred. {n * rtt})")
                if not n and valor > 1.0:
                    fuera.append(f"{nombre} {valor:.1f} (pred. 0)")
            total_pred = pred[4] * rtt
            ok = abs(med[4] - total_pred) <= TOL * total_pred
            lineas.append(f"| {perfil} ({rtt} ms) | {caso} | {len(buenas)}/{len(todas)} | {med[0]:.1f} | {med[1]:.1f} | "
                          f"{med[2]:.1f} | {med[3]:.1f} | **{med[4]:.1f}** | {total_pred} ({total_pred * .8:.0f}–{total_pred * 1.2:.0f}) | "
                          f"{'✓' if ok else '✗'} | {'; '.join(fuera) or '—'} |")

    # Reglas de los RTT: total / RTT
    lineas += ["", "## Total medido en RTT (total ÷ RTT del perfil)", "",
               "| Caso | fibra | 4g | mala | Predicho |", "|---|---|---|---|---|"]
    for caso, pred in PRED.items():
        celdas = []
        for perfil, rtt in RTT.items():
            m = datos.get((perfil, caso))
            celdas.append(f"{m[4] / rtt:.2f}" if m else "—")
        lineas.append(f"| {caso} | " + " | ".join(celdas) + f" | {pred[4]} |")

    # Anexo con pérdida
    anexo = [(c, carpeta / f"mala-anexo3-{c}-frio.csv") for c in ("h2", "h3")]
    if any(r.exists() for _, r in anexo):
        lineas += ["", "## Anexo: red mala con 3 % de pérdida por sentido (conexiones nuevas)", "",
                   "| Caso | Reps OK | Mediana total | p90 total | Máximo | % de reps > 1 s | Errores | Predicho |",
                   "|---|---|---|---|---|---|---|---|"]
        for c, ruta in anexo:
            if not ruta.exists():
                continue
            todas, buenas = leer(ruta)
            tot = [float(r["total_ms"]) for r in buenas]
            errores = ", ".join(sorted({r["error"] for r in todas if r["error"]})) or "ninguno"
            pred = "mediana 800 (640–960)" if c == "h2" else "mediana 600 (480–720)"
            lineas.append(f"| {c}-frio | {len(buenas)}/{len(todas)} | {statistics.median(tot):.0f} | {percentil(tot, .9):.0f} | "
                          f"{max(tot):.0f} | {100 * sum(t > 1000 for t in tot) / len(tot):.0f} % | {errores} | {pred}; ~20 % > 1 s |")
    (carpeta / "resumen.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print("\n".join(lineas))
    grafica(datos, carpeta)


def grafica(datos, carpeta):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib no está instalado: python -m pip install matplotlib")
        return
    casos = list(PRED)
    fig, ejes = plt.subplots(1, 3, figsize=(15, 5))
    for ax, (perfil, rtt) in zip(ejes, RTT.items()):
        fondo = [0.0] * len(casos)
        for k, (capa, color) in enumerate(zip(CAPAS, COLORES)):
            alturas = [datos.get((perfil, c), [0] * 5)[k] if k != 1 or c != "h3-frio" else 0 for c in casos]
            alturas = [0 if a != a else a for a in alturas]       # NaN → 0
            ax.bar(range(len(casos)), alturas, bottom=fondo, color=color, label=capa, width=0.6)
            fondo = [f + a for f, a in zip(fondo, alturas)]
        for i, c in enumerate(casos):
            pred = PRED[c][4] * rtt
            ax.hlines(pred, i - 0.35, i + 0.35, colors="black", linestyles="--", linewidth=1.5,
                      label="predicción (n·RTT)" if i == 0 else None)
            ax.text(i, fondo[i] + rtt * 0.08, f"{fondo[i]:.0f}", ha="center", fontsize=8)
        ax.set_xticks(range(len(casos)))
        ax.set_xticklabels([c.replace("-", "\n") for c in casos], fontsize=8)
        ax.set_title(f"{perfil} (RTT {rtt} ms, pérdida 0 %)")
        ax.set_ylabel("ms (mediana de cada capa)")
    ejes[0].legend(fontsize=7, loc="upper right")
    fig.suptitle("E6: costo por capa de una petición pequeña (suma de medianas por componente)")
    fig.tight_layout()
    destino = carpeta / "e6-barras.png"
    fig.savefig(destino, dpi=140)
    fig.savefig(Path(__file__).parent / "e6-barras.png", dpi=140)
    print(f"gráfica: {destino}")
    plt.close(fig)

    # Versión para el artículo (F09): ancho de dos columnas, rellenos para blanco y negro, PNG + PDF
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from comun import RELLENOS, guardar
    fig, ejes = plt.subplots(1, 3, figsize=(7.0, 2.3))
    for ax, (perfil, rtt) in zip(ejes, RTT.items()):
        fondo = [0.0] * len(casos)
        for k, (capa, color) in enumerate(zip(CAPAS, COLORES)):
            alturas = [datos.get((perfil, c), [0] * 5)[k] if k != 1 or c != "h3-frio" else 0 for c in casos]
            alturas = [0 if a != a else a for a in alturas]
            ax.bar(range(len(casos)), alturas, bottom=fondo, color=color, hatch=RELLENOS[k], edgecolor="black",
                   linewidth=0.4, label=capa, width=0.6)
            fondo = [f + a for f, a in zip(fondo, alturas)]
        for i, c in enumerate(casos):
            ax.hlines(PRED[c][4] * rtt, i - 0.35, i + 0.35, colors="black", linestyles="--", linewidth=1,
                      label="predicción (n·RTT)" if i == 0 else None)
        ax.set_xticks(range(len(casos)), [c.replace("-reutilizada", "\nreut.").replace("-frio", "\nfrío") for c in casos])
        ax.set_title(f"{perfil} (RTT {rtt} ms)")
    ejes[0].set_ylabel("ms (suma de medianas)")
    h, l = ejes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper center", ncol=3, fontsize=7, frameon=False, bbox_to_anchor=(0.5, 0.0))
    guardar(fig, carpeta, "e6-capas")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1])
