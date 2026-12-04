"""Mide los tres perfiles ISP y escribe la tabla esperado vs medido (F03).

    python resultados/f03/medir.py

Por cada perfil: ping de 1000 paquetes (RTT y pérdida), traceroute, iperf3 de
bajada y subida con la pérdida en 0, conntrack del router y la IP de origen
que ve el edge. Los datos en bruto quedan junto a este archivo.
"""
import json
import math
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
EDGE = "10.30.0.80"
BENCH = "10.30.0.70"
PING_N = 1000

PERFILES = {  # valores de CLAUDE.md
    "fibra": dict(rtt=10, perdida=0.0, bajada=100, subida=50, ip_core="10.30.0.11"),
    "4g": dict(rtt=60, perdida=0.5, bajada=20, subida=5, ip_core="10.30.0.12"),
    "mala": dict(rtt=200, perdida=3.0, bajada=2, subida=1, ip_core="10.30.0.13"),
}


def sh(*args, timeout=180):
    r = subprocess.run(["docker", "compose", *args], cwd=RAIZ, text=True, encoding="utf-8",
                       errors="replace", capture_output=True, timeout=timeout)
    return r.stdout + r.stderr


def exe(servicio, comando, timeout=180):
    return sh("exec", "-T", servicio, "sh", "-c", comando, timeout=timeout)


def guardar(nombre, texto):
    (AQUI / nombre).write_text(texto, encoding="utf-8", newline="\n")


def cpu_de(contenedor, tras_s, salida):
    time.sleep(tras_s)
    r = subprocess.run(["docker", "stats", "--no-stream", "--format", "{{.CPUPerc}}", contenedor],
                       text=True, capture_output=True)
    salida.append(r.stdout.strip())


def ventana_kb(mbit, rtt_ms):
    """Ventana TCP = 2 x BDP (mínimo 64 KB). Basta para llenar el enlace y evita que
    la cola pfifo de 1000 paquetes acumule segundos de datos: con 1 Mbit/s son 12 s
    de espera y el canal de control de iperf3 no logra recibir los resultados."""
    bdp = mbit * 1e6 / 8 * rtt_ms / 1000
    return max(64, math.ceil(2 * bdp / 1024))


def iperf(isp, bajada, ventana):
    """iperf3 agente <-> bench. bajada=True usa -R (el servidor envía al agente)."""
    cpu = []
    hilo = threading.Thread(target=cpu_de, args=(f"chaski-isp-{isp}-1", 9, cpu))
    hilo.start()
    opciones = "-R" if bajada else ""
    crudo = exe(f"agente-{isp}", f"iperf3 -c {BENCH} {opciones} -w {ventana}K -t 15 -O 3 -J", timeout=90)
    hilo.join()
    sentido = "bajada" if bajada else "subida"
    guardar(f"{isp}-iperf-{sentido}.json", crudo)
    datos = json.loads(crudo)
    return datos["end"]["sum_received"]["bits_per_second"] / 1e6, cpu[0] if cpu else "?"


def dentro(valor, esperado, tol=0.10):
    return abs(valor - esperado) <= tol * esperado


def medir(isp, p):
    print(f"== {isp}", flush=True)
    r = {}
    exe(f"isp-{isp}", "sh /isp/perfil.sh")  # perfil por defecto (con pérdida)

    # 1) ping: RTT y pérdida (1000 paquetes cada 10 ms)
    txt = exe(f"agente-{isp}", f"ping -c {PING_N} -i 0.01 -q {EDGE}", timeout=120)
    guardar(f"{isp}-ping.txt", txt)
    tx, rx = map(int, re.search(r"(\d+) packets transmitted, (\d+) received", txt).groups())
    r["rtt"] = float(re.search(r"= [\d.]+/([\d.]+)/", txt).group(1))
    r["perdida"] = 100 * (tx - rx) / tx
    r["tx"], r["rx"] = tx, rx

    # 2) traceroute y TTL
    guardar(f"{isp}-traceroute.txt", exe(f"agente-{isp}", f"traceroute -n -q 3 -w 3 {EDGE}"))
    guardar(f"{isp}-ruta.txt", exe(f"agente-{isp}",
            f"ip route get {EDGE}; ping -c 1 -W 3 {EDGE} | grep -o 'ttl=[0-9]*'"))

    # 3) iperf3 con pérdida 0 (la pérdida haría que TCP no llene el enlace)
    exe(f"isp-{isp}", "sh /isp/perfil.sh --perdida 0")
    r["w_bajada"], r["w_subida"] = ventana_kb(p["bajada"], p["rtt"]), ventana_kb(p["subida"], p["rtt"])
    r["bajada"], r["cpu_bajada"] = iperf(isp, True, r["w_bajada"])
    r["subida"], r["cpu_subida"] = iperf(isp, False, r["w_subida"])
    exe(f"isp-{isp}", "sh /isp/perfil.sh")  # restaurar

    # 4) NAT: una petición HTTPS y la traducción en conntrack + lo que ve el edge
    exe(f"agente-{isp}", "curl -sk -o /dev/null https://tienda.g2.lab/api/productos", timeout=60)
    ct = exe(f"isp-{isp}", f"conntrack -L -p tcp --dport 443 2>/dev/null | grep {EDGE} | head -3")
    guardar(f"{isp}-conntrack.txt", ct)
    r["nat_ok"] = f"src=10.20." in ct and f"dst={p['ip_core']}" in ct
    time.sleep(2)  # el log del edge se vuelca cada 1 s
    log = exe("edge", "tail -n 50 /var/log/edge/acceso.log | grep productos | tail -1")
    r["edge_ve"] = log.split()[1] if log.strip() else "?"
    return r


def main():
    sys.stdout.reconfigure(encoding="utf-8")  # la consola de Windows usa cp1252
    if "iperf3" not in exe("bench", "pgrep -a iperf3 || true"):
        sh("exec", "-d", "bench", "iperf3", "-s")
        time.sleep(1)

    filas, res = [], {}
    for isp, p in PERFILES.items():
        m = medir(isp, p)
        res[isp] = m
        q = 1 - (1 - p["perdida"] / 100) ** 2          # pérdida de ida y vuelta
        margen = 1.96 * math.sqrt(q * (1 - q) / PING_N)
        perd_ok = abs(m["perdida"] / 100 - q) <= max(margen, 0.0005)
        ok = lambda b: "✅" if b else "❌"
        filas.append(
            f"| {isp} | {p['rtt']} | {m['rtt']:.2f} {ok(dentro(m['rtt'], p['rtt']))} "
            f"| {100*q:.2f} (±{100*margen:.2f}) | {m['perdida']:.2f} ({m['tx']-m['rx']}/{m['tx']}) {ok(perd_ok)} "
            f"| {p['bajada']} | {m['bajada']:.2f} {ok(dentro(m['bajada'], p['bajada']))} "
            f"| {p['subida']} | {m['subida']:.2f} {ok(dentro(m['subida'], p['subida']))} "
            f"| {ok(m['nat_ok'])} {m['edge_ve']} |")
        print(filas[-1], flush=True)

    tabla = "\n".join([
        f"# F03 — Esperado vs medido ({time.strftime('%d/%m/%Y %H:%M')})",
        "",
        "RTT y velocidad: ±10 %. Pérdida: intervalo binomial 95 % con 1000 pings. "
        "Velocidad = goodput TCP de iperf3 (15 s, sin los 3 primeros), con pérdida en 0 y ventana "
        "`-w` = 2×BDP (mín. 64 KB).",
        "",
        "| Perfil | RTT esp. (ms) | RTT medido | Pérdida esp. ida+vuelta (%) | Pérdida medida (%) "
        "| Bajada esp. | Bajada medida (Mbit/s) | Subida esp. | Subida medida (Mbit/s) | NAT (conntrack) / IP que ve el edge |",
        "|---|---|---|---|---|---|---|---|---|---|",
        *filas,
        "",
        "CPU del router durante iperf3 (tope 50 %): " + ", ".join(
            f"{i} bajada {m['cpu_bajada']} / subida {m['cpu_subida']}" for i, m in res.items()),
        "",
        "Ventanas iperf3 (KB, bajada/subida): " + ", ".join(
            f"{i} {m['w_bajada']}/{m['w_subida']}" for i, m in res.items()),
        "",
        "Datos en bruto: `<perfil>-ping.txt`, `-traceroute.txt`, `-ruta.txt`, `-iperf-*.json`, `-conntrack.txt`.",
    ])
    guardar("tabla.md", tabla + "\n")
    print(tabla)


if __name__ == "__main__":
    main()
