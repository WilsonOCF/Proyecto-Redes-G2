"""E3: agotamiento de puertos del NAT (isp-fibra con MASQUERADE --to-ports 20000-20999).

Uso:  python analisis/e3.py resultados/e3/<fecha-hora>

Principal: 1100 conexiones simultáneas (principal.txt, salida de sockets.py y fotos de conntrack).
Tasa: éxitos y errores por segundo (CSV de chaski run) y entradas de conntrack en el tiempo.
Escribe resumen.md y e3-nat.(png|pdf).
"""
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import COLORES, TRAZOS, fmt, guardar, plt  # noqa: E402


def por_segundo(filas):
    ok, err = Counter(), Counter()
    for f in filas:
        s = int(float(f["t_plan"]))
        (ok if f["estado"] == "200" and not f["error"] else err)[s] += 1
    n = max(list(ok) + list(err) + [0]) + 1
    return [ok[i] for i in range(n)], [err[i] for i in range(n)]


def leer_conntrack(ruta):
    """(t, total, en TIME_WAIT) por muestra."""
    pts, t, nums = [], None, []
    for l in ruta.read_text(encoding="utf-8", errors="replace").splitlines() if ruta.exists() else []:
        if l.startswith("t="):
            if t is not None and len(nums) >= 2:
                pts.append((t, nums[0], nums[1]))
            t, nums = float(l[2:]), []
        elif l.strip().isdigit():
            nums.append(int(l.strip()))
    if t is not None and len(nums) >= 2:
        pts.append((t, nums[0], nums[1]))
    return [(t - pts[0][0], a, b) for t, a, b in pts] if pts else []


def main(carpeta):
    carpeta = Path(carpeta)
    md = ["# E3 — Resultado (generado por analisis/e3.py)", "", "## Principal: 1100 conexiones simultáneas, 1000 puertos de NAT", ""]
    p = (carpeta / "principal.txt").read_text(encoding="utf-8", errors="replace") if (carpeta / "principal.txt").exists() else ""
    m = re.search(r"\{.*\}", p)
    if m:
        d = json.loads(m.group(0))
        md.append(f"- sockets.py: pedidas {d['pedidas']}, **establecidas {d['establecidas']}**, fallidas {d['fallidas']}, "
                  f"sin respuesta tras 20 s {d['sin_respuesta']}.")
    for clave in ("conntrack ESTABLISHED a :8081", "puertos traducidos (mín, máx, distintos)", "agente: ESTAB / SYN-SENT", "conntrack -C"):
        bloque = p.split(f"## {clave}\n")[1].split("\n## ")[0].strip() if f"## {clave}\n" in p else "—"
        md.append(f"- {clave}: `{bloque}`")
    cs = p.split("## conntrack -S\n")[1].split("\n## ")[0] if "## conntrack -S\n" in p else ""
    tot = Counter()
    for k, v in re.findall(r"(\w+)=(\d+)", cs):
        tot[k] += int(v)
    md.append("- conntrack -S (suma de CPU): " + ", ".join(f"{k}={tot[k]}" for k in ("found", "invalid", "insert", "insert_failed", "drop", "early_drop", "clash_resolve") if k in tot))

    md += ["", "## Variante de tasa (20 conexiones nuevas/s) y mitigación", "",
           "| Caso | Peticiones | Éxitos | Errores (tipo: n) | Éxitos/s desde t = 60 s | conntrack máx. | TIME_WAIT máx. en conntrack |",
           "|---|---|---|---|---|---|---|"]
    series = {}
    for c in ("tasa-nueva", "tasa-reutilizar"):
        ruta = carpeta / f"e3-{c}.csv"
        if not ruta.exists():
            continue
        filas = list(csv.DictReader(open(ruta, encoding="utf-8")))
        ok, err = por_segundo(filas)
        series[c] = (ok, err)
        tipos = Counter(f["error"] or f"http_{f['estado']}" for f in filas if f["error"] or f["estado"] != "200")
        ct = leer_conntrack(carpeta / f"conntrack-{c}.txt")
        reg = ok[60:]
        md.append(f"| {c} | {len(filas)} | {sum(ok)} | {', '.join(f'{k}: {v}' for k, v in tipos.most_common()) or '0'} | "
                  f"{fmt(sum(reg) / len(reg), 1) if reg else '—'} | {max((a for _, a, _ in ct), default='—')} | "
                  f"{max((b for _, _, b in ct), default='—')} |")
    (carpeta / "resumen.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))

    if "tasa-nueva" in series:
        fig, ax = plt.subplots(figsize=(3.4, 2.4))
        ok, err = series["tasa-nueva"]
        ax.plot(ok, color=COLORES[0], ls=TRAZOS[0], lw=1, label="éxitos/s")
        ax.plot(err, color=COLORES[1], ls=TRAZOS[1], lw=1, label="errores/s")
        ax.axhline(1000 / 120, color="black", ls=":", lw=0.8, label="1000 / 120 s")
        ct = leer_conntrack(carpeta / "conntrack-tasa-nueva.txt")
        if ct:
            ax2 = ax.twinx()
            ax2.plot([t for t, _, _ in ct], [b for _, _, b in ct], color="gray", lw=0.8)
            ax2.set_ylabel("entradas TIME_WAIT en conntrack (gris)")
        ax.set_xlabel("segundo de la prueba")
        ax.set_ylabel("conexiones por segundo")
        ax.set_title("E3: NAT con 1000 puertos, 20 conexiones nuevas/s")
        ax.legend(frameon=False, fontsize=7)
        guardar(fig, carpeta, "e3-nat")


if __name__ == "__main__":
    main(sys.argv[1])
