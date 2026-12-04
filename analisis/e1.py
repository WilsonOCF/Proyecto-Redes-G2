"""E1: compara las mediciones reales hacia el VPS con los perfiles emulados.

Uso:  python analisis/e1.py resultados/e1
Lee todos los <fecha>-<red>.json y escribe resultados/e1/resumen.md (sin IP públicas).
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import fmt  # noqa: E402

PERFIL = {"fibra": (10, 0.0), "4g": (60, 0.5)}   # RTT (ms), pérdida por sentido (%) de CLAUDE.md


def main(carpeta):
    carpeta = Path(carpeta)
    if carpeta.name.startswith("20"):            # generar.py pasa una corrida; E1 usa la carpeta entera
        carpeta = carpeta.parent
    archivos = sorted(carpeta.glob("20*-*.json"))
    md = ["# E1 — Resultado (generado por analisis/e1.py)", "",
          "| Archivo | Red | RTT mín / mediana / p90 (ms) | Jitter (ms) | Pérdida ping (%) | Perfil emulado (RTT, pérdida/sentido) | DNS / TCP / TLS / 1.er byte (ms, medianas) | TLS |",
          "|---|---|---|---|---|---|---|---|"]
    medianas = {}
    for a in archivos:
        d = json.loads(a.read_text(encoding="utf-8"))
        p, h = d["ping"], d["https"]["medianas"]
        medianas.setdefault(d["red"], []).append(p["rtt_mediana"])
        rtt, perd = PERFIL[d["red"]]
        md.append(f"| {a.name} | {d['red']} | {p['rtt_min']} / {p['rtt_mediana']} / {p['rtt_p90']} | {fmt(p['jitter_ms'])} | "
                  f"{fmt(p['perdida_pct'])} | {rtt} ms, {perd} % | {fmt(h['dns_ms'])} / {fmt(h['tcp_ms'])} / {fmt(h['tls_ms'])} / "
                  f"{fmt(h['primer_byte_ms'])} | {d['https']['repeticiones'][0]['tls']} |")
    if "fibra" in medianas and "4g" in medianas:
        dif = min(medianas["4g"]) - min(medianas["fibra"])
        md += ["", f"Diferencia de RTT 4G − fibra hacia el mismo VPS: **{fmt(dif)} ms** (perfiles: 60 − 10 = 50 ms; predicción +30 a +60 ms)."]
    if not archivos:
        md.append("| — | pendiente | | | | | | |")
    (carpeta / "resumen.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main(sys.argv[1])
