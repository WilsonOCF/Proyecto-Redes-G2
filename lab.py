"""Comandos del laboratorio CHASKI (solo biblioteca estándar de Python).

F03 trajo `perfil`; F07 trae el marco común (up, down, estado, capturar, e0, e6). e1..e9 llegan en sus fases.

    python lab.py up | down | estado
    python lab.py capturar <servicio> <segundos> [filtro]   # tcpdump en el espacio de red del servicio
    python lab.py e0                                         # lista ✓/✗ → resultados/e0/checklist.md
    python lab.py e6 [--reps 30]                             # costo de DNS+TCP+TLS frente a QUIC
    python lab.py perfil fibra|4g|mala [--rtt MS] [--perdida PCT] [--bajada MBIT]
                                       [--subida MBIT] [--cola pfifo|fq_codel] [--puertos A-B]
    python lab.py perfil restaurar     # los tres routers vuelven a su perfil de CLAUDE.md
    python lab.py perfil ver           # muestra las colas tc de los tres routers

Lo que no se indica toma el valor por defecto del perfil (no el valor actual).
"""
import argparse
import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
ISPS = ("fibra", "4g", "mala")
ENV = {**os.environ, "MSYS_NO_PATHCONV": "1"}   # Git Bash no debe traducir /certs/... a rutas de Windows
RTT = {"fibra": 10, "4g": 60, "mala": 200}      # ms, de CLAUDE.md
TSHARK = shutil.which("tshark") or r"C:\Program Files\Wireshark\tshark.exe"


def compose(*args, capturar=False):
    """Ejecuta `docker compose ...` desde la carpeta del proyecto."""
    cmd = ["docker", "compose", *args]
    r = subprocess.run(cmd, cwd=RAIZ, text=True, capture_output=capturar, env=ENV)
    if r.returncode != 0:
        if capturar:
            sys.stderr.write(r.stderr)
        sys.exit(f"falló: {' '.join(cmd)}")
    return r.stdout if capturar else ""


def aplicar(isp, opciones):
    compose("exec", "-T", f"isp-{isp}", "sh", "/isp/perfil.sh", *opciones)


def cmd_perfil(a):
    if a.isp == "restaurar":
        for isp in ISPS:
            aplicar(isp, [])
        return
    if a.isp == "ver":
        for isp in ISPS:
            print(f"--- isp-{isp}")
            print(compose("exec", "-T", f"isp-{isp}", "sh", "-c",
                          "tc qdisc show | grep -E 'netem|htb|pfifo|fq_codel'", capturar=True), end="")
        return
    opciones = []
    for nombre in ("rtt", "perdida", "bajada", "subida", "cola", "puertos"):
        valor = getattr(a, nombre)
        if valor is not None:
            opciones += [f"--{nombre}", str(valor)]
    aplicar(a.isp, opciones)


# ---------------------------------------------------------------- utilidades (F07)

def ejecutar(servicio, comando, timeout=120):
    """Corre `sh -c comando` dentro de un servicio. Devuelve (código, salida stdout+stderr)."""
    r = subprocess.run(["docker", "compose", "exec", "-T", servicio, "sh", "-c", comando], cwd=RAIZ,
                       text=True, capture_output=True, env=ENV, timeout=timeout, encoding="utf-8", errors="replace")
    return r.returncode, (r.stdout + r.stderr).strip()


def ahora():
    return datetime.now().strftime("%Y-%m-%d_%H-%M-%S")


def cmd_up(_):
    compose("up", "-d", "--wait")


def cmd_down(_):
    compose("down")


def cmd_estado(_):
    print(compose("ps", "-a", "--format", "table {{.Service}}\t{{.Status}}", capturar=True), end="")


class Captura:
    """tcpdump en un contenedor aparte que comparte el espacio de red del servicio indicado."""

    def __init__(self, servicio, pcap, filtro=""):
        self.pcap = Path(pcap).resolve()
        self.pcap.parent.mkdir(parents=True, exist_ok=True)
        idc = compose("ps", "-q", servicio, capturar=True).strip()
        if not idc:
            sys.exit(f"el servicio {servicio} no está encendido")
        self.nombre = f"chaski-cap-{servicio}-{int(time.time())}"
        cmd = ["docker", "run", "-d", "--rm", "--name", self.nombre, "--network", f"container:{idc}",
               "--cap-add", "NET_RAW", "--cap-add", "NET_ADMIN", "-v", f"{self.pcap.parent}:/out",
               "--entrypoint", "tcpdump", "chaski/agente:f06", "-i", "any", "-s", "0", "-U",
               "-w", f"/out/{self.pcap.name}", *filtro.split()]
        r = subprocess.run(cmd, text=True, capture_output=True, env=ENV)
        if r.returncode != 0:
            sys.exit("no arrancó tcpdump: " + r.stderr.strip())
        for _ in range(30):                          # espera a que tcpdump diga «listening»
            logs = subprocess.run(["docker", "logs", self.nombre], text=True, capture_output=True).stderr
            if "listening" in logs:
                break
            time.sleep(0.2)

    def parar(self):
        time.sleep(0.5)                              # deja que lleguen los últimos paquetes
        subprocess.run(["docker", "stop", "-t", "3", self.nombre], capture_output=True, env=ENV)


def cmd_capturar(a):
    carpeta = RAIZ / "resultados" / "capturas"
    pcap = carpeta / f"{a.servicio}-{ahora()}.pcap"
    c = Captura(a.servicio, pcap, a.filtro or "")
    print(f"capturando {a.segundos} s en {a.servicio} → {pcap.relative_to(RAIZ)}")
    time.sleep(a.segundos)
    c.parar()
    print(f"{pcap.stat().st_size} bytes")


def restaurar_perfiles():
    for isp in ISPS:
        aplicar(isp, [])


def instantaneas(carpeta, etiqueta):
    """Guarda ss/tc/nstat/conntrack de agentes, routers y edge (evidencia del estado de red)."""
    pedidos = []
    for p in ISPS:
        pedidos += [(f"agente-{p}", "ss -tan | head -40; echo; nstat -a | head -60"),
                    (f"isp-{p}", "tc -s qdisc | head -60; echo; conntrack -L 2>/dev/null | head -40; conntrack -C")]
    pedidos.append(("edge", "ss -s"))
    with open(carpeta / f"red-{etiqueta}.txt", "w", encoding="utf-8") as f:
        for servicio, cmd in pedidos:
            f.write(f"##### {servicio}: {cmd}\n{ejecutar(servicio, cmd)[1]}\n\n")


def guardar_entorno(carpeta, comando):
    def corto(servicio, cmd):
        return ejecutar(servicio, cmd)[1].splitlines()[:1]

    def local(*cmd):
        r = subprocess.run(cmd, capture_output=True, text=True, cwd=RAIZ, env=ENV)
        return (r.stdout + r.stderr).strip().splitlines()[:1]
    perfiles = {}
    for p in ISPS:
        perfiles[p] = ejecutar(f"isp-{p}", "tc qdisc show | grep -E 'netem|htb|pfifo|fq_codel'")[1].splitlines()
    info = {
        "fecha": datetime.now().isoformat(timespec="seconds"),
        "comando": comando,
        "kernel": corto("bench", "uname -r"),
        "docker": local("docker", "--version"),
        "compose": local("docker", "compose", "version", "--short"),
        "nginx": corto("edge", "nginx -v"),
        "curl_bench": corto("bench", "curl --version | head -1"),
        "git": local("git", "rev-parse", "--short", "HEAD"),
        "python": sys.version.split()[0],
        "cc_tcp": corto("agente-mala", "sysctl -n net.ipv4.tcp_congestion_control"),
        "perfiles_tc": perfiles,
    }
    (carpeta / "entorno.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")


@contextlib.contextmanager
def experimento(nombre, comando):
    """Marco común: restaura perfiles → carpeta con fecha → (el experimento) → restaura SIEMPRE."""
    restaurar_perfiles()
    carpeta = RAIZ / "resultados" / nombre / ahora()
    carpeta.mkdir(parents=True)
    print(f"[{nombre}] resultados en {carpeta.relative_to(RAIZ)}")
    guardar_entorno(carpeta, comando)
    try:
        yield carpeta
        instantaneas(carpeta, "final")
    finally:
        restaurar_perfiles()
        print(f"[{nombre}] perfiles restaurados")


# ---------------------------------------------------------------- E0

def _bench(cmd):
    return ejecutar("bench", cmd)


def _comprobaciones():
    """Lista (nombre, función) → la función devuelve (ok, detalle)."""
    CA, U = "--cacert /certs/ca.crt", "https://tienda.g2.lab"

    def curl_ver(opcion, esperado):
        def f():
            _, o = _bench(f"curl -s {CA} {opcion} -o /dev/null -w '%{{http_code}} %{{http_version}}' {U}/healthz")
            return o == f"200 {esperado}", o
        return f

    def dns():
        _, o = _bench("dig +short @10.30.0.53 tienda.g2.lab")
        return o == "10.30.0.80", o

    def tcp():
        rc, o = _bench("nc -zv -w3 10.30.0.80 443 2>&1")
        return rc == 0, o.splitlines()[-1] if o else ""

    def tls13():
        _, o = _bench("echo | openssl s_client -connect 10.30.0.80:443 -servername tienda.g2.lab -CAfile /certs/ca.crt -tls1_3 2>&1")
        ok = "TLSv1.3" in o and "Verify return code: 0" in o
        return ok, ", ".join(l.strip() for l in o.splitlines() if "Protocol" in l or "Verify return" in l)[:90]

    def alpn():
        _, o = _bench("echo | openssl s_client -connect 10.30.0.80:443 -servername tienda.g2.lab -CAfile /certs/ca.crt -alpn h2 2>&1")
        l = [x.strip() for x in o.splitlines() if "ALPN protocol" in x]
        return bool(l) and l[0].endswith("h2"), l[0] if l else "sin ALPN"

    def altsvc():
        _, o = _bench(f"curl -sI {CA} {U}/ | grep -i '^alt-svc' | tr -d '\\r'")
        return 'h3=":443"' in o, o

    def redireccion():
        _, o = _bench("curl -s -o /dev/null -w '%{http_code} %{redirect_url}' http://tienda.g2.lab/")
        return o.startswith("301 https://tienda.g2.lab"), o

    def balanceo():
        _, o = _bench(f"for i in $(seq 30); do curl -s {CA} -D - -o /dev/null {U}/api/productos | grep -i '^x-backend'; done | tr -d '\\r' | sort | uniq -c")
        n = re.findall(r"(\d+) x-backend: (app-\d)", o, re.I)
        return len(n) == 3 and all(int(c) == 10 for c, _ in n), " / ".join(f"{b}={c}" for c, b in n)

    def bd():
        _, o = _bench(f"curl -s {CA} -X POST -H 'Content-Type: application/json' -d '{{\"producto_id\":42,\"cantidad\":1}}' -w ' HTTP %{{http_code}}' {U}/api/pedido")
        m = re.search(r'"id":(\d+).*HTTP 201', o, re.S)
        if not m:
            return False, o[:90]
        _, f = ejecutar("postgres", f"psql -U tienda -d tienda -tAc \"SELECT count(*) FROM pedidos WHERE id={m.group(1)}\"")
        return f.strip() == "1", f"pedido id {m.group(1)} guardado en PostgreSQL (filas: {f.strip()})"

    def nat():
        ejecutar("agente-fibra", "curl -s --cacert /certs/ca.crt -o /dev/null https://tienda.g2.lab/healthz")
        _, o = ejecutar("isp-fibra", "conntrack -L 2>/dev/null | grep 'dst=10.30.0.80' | grep 'dport=443' | tail -1")
        ok = "src=10.20.1.10" in o and "dst=10.30.0.11" in o
        return ok, o[:110]

    def ruta(p, n):
        def f():
            _, r = ejecutar(f"agente-{p}", "ip route get 10.30.0.80 | head -1")
            _, t = ejecutar(f"agente-{p}", "traceroute -n -q1 -w2 -m2 10.30.0.80 | tail -n +2")
            salto1 = t.splitlines()[0].split()[1] if t else "?"
            return f"via 10.20.{n}.254" in r and salto1 == f"10.20.{n}.254", f"{r.split(' uid')[0]} | salto 1: {salto1}"
        return f

    def rtt(p):
        def f():
            _, o = ejecutar(f"agente-{p}", "ping -c 5 -i 0.2 10.30.0.80 | tail -1")
            m = re.search(r"= [\d.]+/([\d.]+)/", o)
            v = float(m.group(1)) if m else -1
            return abs(v - RTT[p]) <= 0.2 * RTT[p], f"{v:.1f} ms (esperado {RTT[p]} ±20 %)"
        return f

    def prom():
        _, o = ejecutar("chaski-ctl", "curl -s http://10.50.0.90:9090/api/v1/targets")
        up, down = o.count('"health":"up"'), o.count('"health":"down"')
        return up == 7 and down == 0, f"{up} objetivos up, {down} down"

    def grafana():
        _, o = ejecutar("chaski-ctl", "curl -s http://10.50.0.30:3000/api/health")
        return '"database": "ok"' in o, o.replace("\n", " ")[:80]

    def grafana_win():
        try:
            with urllib.request.urlopen("http://127.0.0.1:3000/api/health", timeout=5) as r:
                return r.status == 200, f"HTTP {r.status} desde Windows (127.0.0.1:3000)"
        except Exception as e:
            return False, str(e)[:80]
    return [
        ("DNS (tienda.g2.lab → 10.30.0.80)", dns), ("TCP (puerto 443 abre)", tcp), ("TLS 1.3 con la CA del lab", tls13),
        ("ALPN negocia h2", alpn), ("HTTP/1.1", curl_ver("--http1.1", "1.1")), ("HTTP/2", curl_ver("--http2", "2")),
        ("HTTP/3", curl_ver("--http3-only", "3")), ("Alt-Svc anuncia h3", altsvc), ("Redirección 80 → 443", redireccion),
        ("Balanceo entre 3 backends (10/10/10)", balanceo), ("Base de datos (POST /api/pedido)", bd),
        ("NAT (conntrack en isp-fibra)", nat),
        ("Ruta fibra pasa por su router", ruta("fibra", 1)), ("Ruta 4g pasa por su router", ruta("4g", 2)),
        ("Ruta mala pasa por su router", ruta("mala", 3)),
        ("RTT fibra", rtt("fibra")), ("RTT 4g", rtt("4g")), ("RTT mala", rtt("mala")),
        ("Prometheus: 7 objetivos up", prom), ("Grafana responde (red mgmt)", grafana), ("Grafana responde (Windows)", grafana_win),
    ]


def cmd_e0(a):
    fallas = 0
    with experimento("e0", "python lab.py e0") as carpeta:
        filas = []
        for nombre, f in _comprobaciones():
            try:
                ok, detalle = f()
            except Exception as e:                    # una comprobación rota cuenta como ✗
                ok, detalle = False, f"error: {e}"
            fallas += (not ok)
            print(f"  {'✓' if ok else '✗'} {nombre}: {detalle}")
            filas.append((ok, nombre, detalle))
        md = [f"# E0 — Verificación funcional ({datetime.now():%d/%m/%Y %H:%M})", "",
              f"**{len(filas) - fallas} de {len(filas)} comprobaciones en ✓.**", "",
              "| | Comprobación | Evidencia (salida real) |", "|---|---|---|"]
        md += [f"| {'✓' if ok else '✗'} | {n} | {d.replace('|', '/')} |" for ok, n, d in filas]
        (carpeta / "checklist.md").write_text("\n".join(md) + "\n", encoding="utf-8")
        destino = RAIZ / "resultados" / "e0" / "checklist.md"
        shutil.copy(carpeta / "checklist.md", destino)
        print(f"checklist: {destino.relative_to(RAIZ)}  ({len(filas) - fallas}/{len(filas)})")
    sys.exit(1 if fallas else 0)


# ---------------------------------------------------------------- E6

def _probe(perfil, carpeta, etiqueta, proto, repeticiones, reutilizar=False, keylog=None):
    rel = f"/resultados/e6/{carpeta.name}"
    cmd = (f"chaski probe --proto {proto} --repetir {repeticiones} --url https://tienda.g2.lab/healthz "
           f"--conexion {'reutilizar' if reutilizar else 'nueva'} --csv {rel}/{perfil}-{etiqueta}.csv")
    if keylog:
        cmd += f" --keylog {rel}/{keylog}"
    rc, o = ejecutar(f"agente-{perfil}", cmd, timeout=1200)
    (carpeta / f"{perfil}-{etiqueta}.txt").write_text(o + "\n", encoding="utf-8")
    if rc != 0:
        print(f"    aviso: probe {perfil}/{etiqueta} salió con {rc}: {o.splitlines()[-1][:100] if o else ''}")


def evidencia_handshake(carpeta):
    """Tiempos entre ClientHello → ServerHello y QUIC Initial → Handshake, leídos del pcap."""
    pcap, kl = carpeta / "mala-handshake.pcap", carpeta / "mala-keylog.log"
    if not Path(TSHARK).exists():
        print("    tshark no encontrado: se omite la lectura del pcap")
        return
    cmd = [TSHARK, "-r", str(pcap), "-o", f"tls.keylog_file:{kl}",
           "-Y", "tls.handshake.type == 1 || tls.handshake.type == 2 || quic.long.packet_type == 0 || quic.long.packet_type == 2",
           "-T", "fields", "-e", "frame.number", "-e", "frame.time_relative", "-e", "ip.src", "-e", "ip.dst",
           "-e", "tls.handshake.type", "-e", "quic.long.packet_type", "-e", "udp.length"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    sal = ["# Handshakes en la red mala (RTT 200 ms, pérdida 0 %), leídos del pcap con tshark",
           "# nº trama | segundos desde el inicio | origen | destino | tipo TLS (1=ClientHello 2=ServerHello) | tipo QUIC largo (0=Initial 2=Handshake) | udp.length",
           "", r.stdout.strip()]
    (carpeta / "evidencia-handshake.txt").write_text("\n".join(sal) + "\n", encoding="utf-8")


def cmd_e6(a):
    with experimento("e6", f"python lab.py e6 --reps {a.reps}") as carpeta:
        n = a.reps
        for perfil in ISPS:
            aplicar(perfil, ["--perdida", "0"])      # solo RTT, sin pérdida (ver ficha)
            print(f"  perfil {perfil}: RTT {RTT[perfil]} ms, pérdida 0 %")
            for proto in ("h1", "h2", "h3"):
                _probe(perfil, carpeta, f"{proto}-frio", proto, n)
            for proto in ("h2", "h3"):
                _probe(perfil, carpeta, f"{proto}-reutilizada", proto, n + 1, reutilizar=True)   # la 1.ª abre y se descarta
            aplicar(perfil, [])
        instantaneas(carpeta, "tras-mediciones")

        # Captura con keylog en la red mala (RTT 200 ms, pérdida 0): 3 conexiones nuevas H2 y 3 H3
        print("  captura pcap + keylog en la red mala")
        aplicar("mala", ["--perdida", "0"])
        cap = Captura("agente-mala", carpeta / "mala-handshake.pcap", "host 10.30.0.80 or port 53")
        try:
            _probe("mala", carpeta, "captura-h2", "h2", 3, keylog="mala-keylog.log")
            _probe("mala", carpeta, "captura-h3", "h3", 3, keylog="mala-keylog.log")
        finally:
            cap.parar()
            aplicar("mala", [])
        evidencia_handshake(carpeta)

        # Anexo: mala con el 3 % de pérdida por sentido de CLAUDE.md, conexiones nuevas H2 y H3
        print("  anexo: mala con 3 % de pérdida")
        for proto in ("h2", "h3"):
            _probe("mala", carpeta, f"anexo3-{proto}-frio", proto, n)
    subprocess.run([sys.executable, str(RAIZ / "analisis" / "e6.py"), str(carpeta)], cwd=RAIZ)


def main():
    p = argparse.ArgumentParser(description="Laboratorio CHASKI")
    sub = p.add_subparsers(dest="comando", required=True)

    pf = sub.add_parser("perfil", help="cambia la emulación de red de un router ISP")
    pf.add_argument("isp", choices=[*ISPS, "restaurar", "ver"])
    pf.add_argument("--rtt", type=float, help="RTT total en ms (se reparte mitad y mitad)")
    pf.add_argument("--perdida", type=float, help="pérdida por sentido en %%")
    pf.add_argument("--bajada", type=float, help="Mbit/s hacia el usuario")
    pf.add_argument("--subida", type=float, help="Mbit/s desde el usuario")
    pf.add_argument("--cola", choices=["pfifo", "fq_codel"])
    pf.add_argument("--puertos", help="rango de puertos del NAT, p. ej. 40000-40099")
    pf.set_defaults(func=cmd_perfil)

    sub.add_parser("up", help="enciende el laboratorio").set_defaults(func=cmd_up)
    sub.add_parser("down", help="apaga el laboratorio").set_defaults(func=cmd_down)
    sub.add_parser("estado", help="muestra los servicios").set_defaults(func=cmd_estado)
    cp = sub.add_parser("capturar", help="tcpdump en el espacio de red de un servicio")
    cp.add_argument("servicio")
    cp.add_argument("segundos", type=int)
    cp.add_argument("filtro", nargs="?", default="", help="filtro BPF, p. ej. 'udp port 443'")
    cp.set_defaults(func=cmd_capturar)
    sub.add_parser("e0", help="verificación funcional ✓/✗").set_defaults(func=cmd_e0)
    e6 = sub.add_parser("e6", help="costo de DNS+TCP+TLS 1.3 frente a QUIC")
    e6.add_argument("--reps", type=int, default=30)
    e6.set_defaults(func=cmd_e6)

    a = p.parse_args()
    a.func(a)


if __name__ == "__main__":
    main()
