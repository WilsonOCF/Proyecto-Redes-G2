"""Comandos del laboratorio CHASKI (solo biblioteca estándar de Python).

F03 trajo `perfil`; F07 el marco común (up, down, estado, capturar, e0, e6); F08 trae e5 y e2; F09 e7; F11 e4 y e3; F12 e8 y e9.

    python lab.py up | down | estado
    python lab.py capturar <servicio> <segundos> [filtro]   # tcpdump en el espacio de red del servicio
    python lab.py e0                                         # lista ✓/✗ → resultados/e0/checklist.md
    python lab.py e6 [--reps 30]                             # costo de DNS+TCP+TLS frente a QUIC
    python lab.py e5 [--reps 5]                              # 3 % de pérdida: CUBIC frente a BBR
    python lab.py e2 [--reps 5]                              # bufferbloat en el 4G: pfifo frente a fq_codel
    python lab.py e7 [--reps 10]                             # H1 frente a H2 frente a H3 (página de 31 objetos)
    python lab.py e4 [--dur 180]                             # TIME_WAIT y cola de aceptación llena
    python lab.py e3 [--dur 150]                             # agotamiento de puertos del NAT
    python lab.py e8                                         # pico ×3, límite de tasa (429) y balanceo
    python lab.py e9                                         # coordinated omission: wrk frente a CHASKI
    python lab.py demo enlace|red|transporte|seguridad|aplicacion|restaurar   # versión corta (menú F13)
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
import threading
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


# ---------------------------------------------------------------- utilidades (F08)

def id_contenedor(servicio):
    idc = compose("ps", "-q", servicio, capturar=True).strip()
    if not idc:
        sys.exit(f"el servicio {servicio} no está encendido")
    return idc


def fijar_cc(algoritmo):
    """Cambia el control de congestión SOLO en el espacio de red del edge (el emisor de las descargas).
    En el kernel de WSL el módulo tcp_bbr no está cargado al encender: se carga aquí."""
    subprocess.run(["docker", "run", "--rm", "--privileged", "--pid=host", "alpine:3.23",
                    "nsenter", "-t", "1", "-m", "--", "modprobe", "tcp_bbr"], capture_output=True, env=ENV)
    pid = subprocess.run(["docker", "inspect", "-f", "{{.State.Pid}}", id_contenedor("edge")],
                         capture_output=True, text=True).stdout.strip()
    r = subprocess.run(["docker", "run", "--rm", "--privileged", "--pid=host", "alpine:3.23",
                        "nsenter", "-t", pid, "-n", "--", "sh", "-c",
                        f"echo {algoritmo} > /proc/sys/net/ipv4/tcp_congestion_control && "
                        "cat /proc/sys/net/ipv4/tcp_congestion_control"],
                       capture_output=True, text=True, env=ENV)
    if r.stdout.strip() != algoritmo:
        sys.exit(f"no pude fijar {algoritmo} en el edge: {r.stdout} {r.stderr}")


class Muestreo:
    """Bucle de shell en un contenedor auxiliar que comparte la red de un servicio.
    Escribe en `archivo` cada `cada` segundos: «t=<uptime>» y la salida de `comando`.
    Dura como máximo `segundos` (así no queda nada corriendo si algo falla)."""

    def __init__(self, servicio, comando, archivo, segundos, cada=0.2):
        self.archivo = open(archivo, "w", encoding="utf-8")
        self.nombre = f"chaski-muestreo-{servicio}-{int(time.time() * 1000)}"
        bucle = (f"fin=$(( $(cut -d. -f1 /proc/uptime) + {int(segundos)} )); "
                 f"while [ $(cut -d. -f1 /proc/uptime) -lt $fin ]; do "
                 f"echo \"t=$(cut -d' ' -f1 /proc/uptime)\"; {comando}; sleep {cada}; done")
        self.p = subprocess.Popen(["docker", "run", "--rm", "--name", self.nombre, "--network",
                                   f"container:{id_contenedor(servicio)}", "--cap-add", "NET_ADMIN",
                                   "--entrypoint", "sh", "chaski/agente:f06", "-c", bucle],
                                  stdout=self.archivo, stderr=subprocess.STDOUT, env=ENV)

    def parar(self):
        subprocess.run(["docker", "rm", "-f", self.nombre], capture_output=True, env=ENV)
        try:
            self.p.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.p.kill()
        self.archivo.close()


def en_fondo(servicio, comando, archivo):
    """`docker compose exec` en segundo plano; la salida va a un archivo. Devuelve el proceso."""
    f = open(archivo, "w", encoding="utf-8")
    p = subprocess.Popen(["docker", "compose", "exec", "-T", servicio, "sh", "-c", comando], cwd=RAIZ,
                         stdout=f, stderr=subprocess.STDOUT, env=ENV)
    p.archivo = f
    return p


def esperar(*procesos, timeout=600):
    for p in procesos:
        try:
            p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            p.kill()
        p.archivo.close()


def analizar(script, carpeta):
    """Corre un script de analisis/ con el Python del venv (pandas, scipy) si existe."""
    py = RAIZ / "analisis" / ".venv" / "Scripts" / "python.exe"
    subprocess.run([str(py) if py.exists() else sys.executable, str(RAIZ / "analisis" / script), str(carpeta)], cwd=RAIZ)


CURL_W = "%{size_download} %{time_connect} %{time_appconnect} %{time_starttransfer} %{time_total} %{http_code}"


# ---------------------------------------------------------------- E5

E5_CASOS = [("0", "cubic"), ("0", "bbr"), ("3", "cubic"), ("3", "bbr")]


def cmd_e5(a):
    with experimento("e5", f"python lab.py e5 --reps {a.reps}") as carpeta:
        filas = ["caso,perdida,cc,rep,bytes,t_connect,t_tls,t_ttfb,t_total,http"]
        try:
            for rep in range(1, a.reps + 1):              # casos intercalados: una deriva de la laptop no favorece a uno
                for perdida, cc in E5_CASOS:
                    caso = f"p{perdida}-{cc}"
                    aplicar("mala", ["--perdida", perdida])
                    fijar_cc(cc)
                    print(f"  rep {rep}: pérdida {perdida} %, {cc}", flush=True)
                    ss = Muestreo("edge", "ss -tin state established dst 10.30.0.13 '( sport = :443 )'",
                                  carpeta / f"ss-{caso}-r{rep}.txt", 400, cada=0.2)
                    cap = None
                    if rep == 1:                          # pcap solo de cabeceras en la 1.ª repetición
                        cap = Captura("edge", carpeta / f"edge-{caso}.pcap",
                                      "-s 96 host 10.30.0.13 and tcp port 443")
                    try:
                        rc, o = ejecutar("agente-mala",
                                         f"curl -s --http1.1 --cacert /certs/ca.crt --max-time 400 -o /dev/null "
                                         f"-w '{CURL_W}' https://tienda.g2.lab/estatico/5MB.bin", timeout=420)
                    finally:
                        if cap:
                            cap.parar()
                        ss.parar()
                    filas.append(f"{caso},{perdida},{cc},{rep}," + ",".join(o.split()))
                    print(f"    {o}", flush=True)
                    (carpeta / "descargas.csv").write_text("\n".join(filas) + "\n", encoding="utf-8")
        finally:
            fijar_cc("cubic")                             # el edge vuelve a su algoritmo por defecto
    analizar("e5.py", carpeta)


# ---------------------------------------------------------------- E2

E2_CASOS = [("sin-carga", "pfifo", False), ("pfifo", "pfifo", True), ("fq_codel", "fq_codel", True)]


def cmd_e2(a):
    dur = 30
    with experimento("e2", f"python lab.py e2 --reps {a.reps}") as carpeta:
        rel = f"/resultados/e2/{carpeta.name}"
        for rep in range(1, a.reps + 1):
            for caso, cola, carga in E2_CASOS:
                aplicar("4g", ["--perdida", "0", "--cola", cola])
                print(f"  rep {rep}: {caso}", flush=True)
                tc = Muestreo("isp-4g", "tc -s qdisc show dev $(ip -o -4 addr show | awk '$4 ~ /^10.20.2./ {print $2}') parent 1:10",
                              carpeta / f"tc-{caso}-r{rep}.txt", dur + 8, cada=1)
                descargas = None
                if carga:   # 4 descargas en bucle, cada una con su conexión TCP; arrancan 3 s antes para llenar la cola
                    bucle = (f"fin=$(( $(date +%s) + {dur + 4} )); for i in 1 2 3 4; do "
                             f"( while [ $(date +%s) -lt $fin ]; do resto=$(( fin - $(date +%s) )); "
                             f"curl -s --http1.1 --cacert /certs/ca.crt -o /dev/null --max-time $resto "
                             f"-w \"$i %{{size_download}} %{{time_total}}\\n\" https://tienda.g2.lab/estatico/5MB.bin; done ) & "
                             f"done; wait")
                    descargas = en_fondo("agente-4g", bucle, carpeta / f"descargas-{caso}-r{rep}.txt")
                    time.sleep(3)
                ping = en_fondo("agente-4g", f"ping -i 0.2 -w {dur} 10.30.0.80", carpeta / f"ping-{caso}-r{rep}.txt")
                sondeo = en_fondo("agente-4g", f"chaski run --escenario /escenarios/e2-sondeo.yaml "
                                               f"--salida {rel}/sondeo-{caso}-r{rep}", carpeta / f"sondeo-{caso}-r{rep}.log")
                time.sleep(dur / 2)
                if carga and rep == 1:        # CPU del servidor en plena carga (debe ser baja)
                    st = subprocess.run(["docker", "stats", "--no-stream", "--format",
                                         "{{.Name}} {{.CPUPerc}} {{.MemUsage}}"], capture_output=True, text=True)
                    (carpeta / f"cpu-{caso}.txt").write_text(st.stdout, encoding="utf-8")
                esperar(ping, sondeo, *( [descargas] if descargas else [] ), timeout=dur + 60)
                tc.parar()
    analizar("e2.py", carpeta)


# ---------------------------------------------------------------- E7

E7_CONDICIONES = [("fibra", "normal"), ("4g", "normal"), ("mala", "p0"), ("mala", "p3")]
PAGINA_RE = re.compile(r"^\s*1\s+([\d.]+)\s+([\d.]+)\s+(\d+)/31\s+(\d+)\s+(\d+)", re.M)


def _pagina(perfil, cond, proto, rel, nombre, keylog=None):
    cmd = (f"chaski pagina --proto {proto} --reps 1 --perfil {perfil}-{cond} --timeout 120s "
           f"--salida {rel}/{nombre}")
    if keylog:
        cmd += f" --keylog {rel}/{keylog}"
    rc, o = ejecutar(f"agente-{perfil}", cmd, timeout=600)
    m = PAGINA_RE.search(o)
    return rc, o, m


def cmd_e7(a):
    import random
    cargas = [(p, c, proto, k) for p, c in E7_CONDICIONES for proto in ("h1", "h2", "h3") for k in range(1, a.reps + 1)]
    random.Random(2026).shuffle(cargas)        # orden aleatorio con semilla fija (se puede repetir igual)
    with experimento("e7", f"python lab.py e7 --reps {a.reps}") as carpeta:
        rel = f"/resultados/e7/{carpeta.name}"
        filas = ["orden,perfil,condicion,proto,rep,rc,total_ms,html_ms,objetos_ok,conexiones,bytes"]
        perdida_mala = "3"                     # perfil por defecto de la red mala
        for i, (perfil, cond, proto, k) in enumerate(cargas, 1):
            if perfil == "mala":
                quiero = "0" if cond == "p0" else "3"
                if quiero != perdida_mala:
                    aplicar("mala", ["--perdida", quiero])
                    perdida_mala = quiero
            rc, o, m = _pagina(perfil, cond, proto, rel, f"{perfil}-{cond}-{proto}-{k:02d}")
            v = m.groups() if m else ("", "", "0", "0", "0")
            filas.append(f"{i},{perfil},{cond},{proto},{k},{rc}," + ",".join(v))
            print(f"  {i:3d}/{len(cargas)} {perfil}-{cond} {proto} rep {k}: total {v[0]} ms, {v[2]}/31", flush=True)
            (carpeta / "cargas.csv").write_text("\n".join(filas) + "\n", encoding="utf-8")

        # Evidencia de HOL: 1 carga H2 y 1 H3 en mala con 3 %, con pcap y keylog en el agente
        print("  captura pcap + keylog en mala con 3 %", flush=True)
        aplicar("mala", ["--perdida", "3"])
        cap = Captura("agente-mala", carpeta / "mala3-hol.pcap", "host 10.30.0.80")
        try:
            for proto in ("h2", "h3"):
                rc, o, m = _pagina("mala", "p3", proto, rel, f"captura-mala-p3-{proto}", keylog="mala3-keylog.log")
                (carpeta / f"captura-{proto}.txt").write_text(o + "\n", encoding="utf-8")
        finally:
            cap.parar()
    analizar("e7.py", carpeta)


# ---------------------------------------------------------------- utilidades (F11)

def escenario(carpeta, nombre, **campos):
    """Escribe un escenario YAML en la carpeta de resultados (montada como /resultados en los agentes)."""
    lineas = [f"nombre: {nombre}"]
    for k, v in campos.items():
        if k == "carga":
            lineas.append("carga:")
            lineas += [f"  {ck}: {cv}" for ck, cv in v.items()]
        elif k == "rutas":
            lineas.append("rutas:")
            lineas += [f"  - {{ ruta: {r}, peso: 1 }}" for r in v]
        else:
            lineas.append(f"{k}: {v}")
    (carpeta / f"{nombre}.yaml").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    exp = carpeta.parent.name
    return f"/resultados/{exp}/{carpeta.name}/{nombre}.yaml"


def chaski_junto_a(servicio, argumentos, timeout=900):
    """Corre `chaski ...` en un contenedor que comparte la red de `servicio` (p. ej. bench, que no tiene chaski)."""
    cmd = ["docker", "run", "--rm", "--network", f"container:{id_contenedor(servicio)}",
           # chaski siempre carga la CA del laboratorio (volumen «certs» del proyecto «chaski» de compose.yml)
           "-v", f"{RAIZ / 'resultados'}:/resultados", "-v", "chaski_certs:/certs:ro",
           "--ulimit", "nofile=65536:65536", "--entrypoint", "chaski", "chaski/agente:f06", *argumentos]
    r = subprocess.run(cmd, capture_output=True, text=True, env=ENV, timeout=timeout, encoding="utf-8", errors="replace")
    return r.returncode, (r.stdout + r.stderr).strip()


def en_red_de(servicio, comando, privilegiado=False, timeout=120):
    """`sh -c comando` en un contenedor auxiliar (con ss, nstat, tc) dentro de la red de `servicio`."""
    extra = ["--privileged"] if privilegiado else ["--cap-add", "NET_ADMIN"]
    r = subprocess.run(["docker", "run", "--rm", "--network", f"container:{id_contenedor(servicio)}", *extra,
                        "--entrypoint", "sh", "chaski/agente:f06", "-c", comando],
                       capture_output=True, text=True, env=ENV, timeout=timeout, encoding="utf-8", errors="replace")
    return (r.stdout + r.stderr).strip()


def sysctl_en(servicio, clave, valor):
    """Escribe un sysctl de red en el espacio de red de un servicio (vía nsenter, sin reiniciarlo)."""
    pid = subprocess.run(["docker", "inspect", "-f", "{{.State.Pid}}", id_contenedor(servicio)],
                         capture_output=True, text=True).stdout.strip()
    ruta = "/proc/sys/" + clave.replace(".", "/")
    r = subprocess.run(["docker", "run", "--rm", "--privileged", "--pid=host", "alpine:3.23", "nsenter", "-t", pid,
                        "-n", "--", "sh", "-c", f"echo {valor} > {ruta} && cat {ruta}"],
                       capture_output=True, text=True, env=ENV)
    return r.stdout.strip()


# ---------------------------------------------------------------- E4

def cmd_e4(a):
    import threading
    with experimento("e4", f"python lab.py e4 --dur {a.dur}") as carpeta:
        base = dict(url="http://10.30.0.80:8081", proto="h1", perfil="bench", max_en_vuelo=5000,
                    timeout="5s", timeout_conexion="5s", rutas=["/healthz"])
        # --- E4a: TIME_WAIT. Tres casos; entre uno y otro se esperan 65 s para que venzan los TIME_WAIT.
        casos = [("cliente-cierra", dict(conexion="nueva", cierre="cliente"), a.dur),
                 ("servidor-cierra", dict(conexion="nueva", cierre="servidor"), 60),
                 ("reutilizar", dict(conexion="reutilizar"), 60)]
        print("  E4a: tcp_tw_reuse =", en_red_de("bench", "cat /proc/sys/net/ipv4/tcp_tw_reuse"),
              "| puertos:", en_red_de("bench", "cat /proc/sys/net/ipv4/ip_local_port_range"), flush=True)
        for nombre, extra, dur in casos:
            print(f"  E4a {nombre}: 1000/s durante {dur} s", flush=True)
            esc = escenario(carpeta, f"e4a-{nombre}", **base, **extra,
                            carga=dict(tipo="constante", tasa=1000, duracion=f"{dur}s"),
                            salida=f"/resultados/e4/{carpeta.name}/e4a-{nombre}")
            tw_cli = Muestreo("bench", "ss -tan state time-wait | tail -n +2 | wc -l", carpeta / f"tw-bench-{nombre}.txt", dur + 10, cada=1)
            tw_srv = Muestreo("edge", "ss -tan state time-wait | tail -n +2 | wc -l", carpeta / f"tw-edge-{nombre}.txt", dur + 10, cada=1)
            cap = Captura("bench", carpeta / f"e4a-{nombre}.pcap", "-s 96 -c 2000 tcp port 8081") if nombre != "reutilizar" else None
            try:
                rc, o = chaski_junto_a("bench", ["run", "--escenario", esc], timeout=dur + 300)
                (carpeta / f"e4a-{nombre}.log").write_text(o + "\n", encoding="utf-8")
            finally:
                if cap:
                    cap.parar()
                tw_cli.parar()
                tw_srv.parar()
            print("    " + " | ".join(l for l in o.splitlines() if "correctas" in l or "errores" in l)[:200], flush=True)
            print("    esperando 65 s a que venzan los TIME_WAIT", flush=True)
            time.sleep(65)

        # --- E4b: cola de aceptación (backlog=8 en el puerto 8082) + edge congelado 2 s de cada 5 s
        nstat = "nstat -az TcpExtListenOverflows TcpExtListenDrops TcpExtTCPReqQFullDrop | tail -n +2"
        for lineales in ("0", "4"):
            print(f"  E4b: tcp_syn_linear_timeouts = {sysctl_en('bench', 'net.ipv4.tcp_syn_linear_timeouts', lineales)}", flush=True)
            esc = escenario(carpeta, f"e4b-lineal{lineales}", url="http://10.30.0.80:8082", proto="h1", perfil="bench",
                            conexion="nueva", cierre="cliente", max_en_vuelo=5000, timeout="30s", timeout_conexion="30s",
                            rutas=["/healthz"], carga=dict(tipo="constante", tasa=50, duracion="60s"),
                            salida=f"/resultados/e4/{carpeta.name}/e4b-lineal{lineales}")
            antes = en_red_de("edge", nstat)
            cap = Captura("bench", carpeta / f"e4b-lineal{lineales}.pcap", "-s 96 tcp port 8082 and tcp[tcpflags] & tcp-syn != 0")
            parar = threading.Event()
            pausas = []

            def congelar():
                edge = id_contenedor("edge")
                t0 = time.time()
                while not parar.is_set() and time.time() - t0 < 62:
                    time.sleep(3)
                    if parar.is_set():
                        break
                    subprocess.run(["docker", "pause", edge], capture_output=True)
                    pausas.append(round(time.time() - t0, 2))
                    time.sleep(2)
                    subprocess.run(["docker", "unpause", edge], capture_output=True)
            hilo = threading.Thread(target=congelar)
            try:
                hilo.start()
                rc, o = chaski_junto_a("bench", ["run", "--escenario", esc], timeout=400)
            finally:
                parar.set()
                hilo.join()
                subprocess.run(["docker", "unpause", id_contenedor("edge")], capture_output=True)
                cap.parar()
            despues = en_red_de("edge", nstat)
            (carpeta / f"e4b-lineal{lineales}.log").write_text(
                o + f"\n\n## nstat del edge antes\n{antes}\n## nstat del edge después\n{despues}\n## pausas (s desde el inicio)\n{pausas}\n",
                encoding="utf-8")
            print(f"    pausas: {len(pausas)}; nstat después: {despues.replace(chr(10), ' | ')}", flush=True)
        print("  tcp_syn_linear_timeouts vuelve a", sysctl_en("bench", "net.ipv4.tcp_syn_linear_timeouts", "4"))
    analizar("e4.py", carpeta)


# ---------------------------------------------------------------- E3

E3_SOCKETS = r'''
import socket, select, sys, time, json
n, destino, espera = int(sys.argv[1]), (sys.argv[2], int(sys.argv[3])), float(sys.argv[4])
socks, t0 = [], time.time()
for i in range(n):
    s = socket.socket(); s.setblocking(False); s.connect_ex(destino); socks.append(s)
    time.sleep(0.002)                      # 500/s: no saturar la cola del router
pend, ok, fallo = {s.fileno(): s for s in socks}, [], []
sondeo = select.poll()                     # poll y no select: select no acepta descriptores > 1023
for fd in pend:
    sondeo.register(fd, select.POLLOUT)
limite = time.time() + (float(sys.argv[5]) if len(sys.argv) > 5 else 20)   # cubre los reintentos de SYN
while pend and time.time() < limite:
    for fd, _ in sondeo.poll(500):
        s = pend.pop(fd, None)
        if s is None:
            continue
        sondeo.unregister(fd)
        (ok if s.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR) == 0 else fallo).append(s)
print(json.dumps({"pedidas": n, "establecidas": len(ok), "fallidas": len(fallo), "sin_respuesta": len(pend),
                  "segundos": round(time.time() - t0, 1)}), flush=True)
time.sleep(espera)                         # se mantienen abiertas mientras lab.py mira conntrack
'''


def cmd_e3(a):
    with experimento("e3", "python lab.py e3") as carpeta:
        aplicar("fibra", ["--puertos", "20000-20999"])
        (carpeta / "sockets.py").write_text(E3_SOCKETS, encoding="utf-8")
        # --- principal: 1100 conexiones simultáneas que se quedan abiertas
        print("  E3 principal: 1100 conexiones simultáneas por isp-fibra (1000 puertos)", flush=True)
        ejecutar("isp-fibra", "conntrack -F; conntrack -S | head -3")
        cap_usr = Captura("isp-fibra", carpeta / "isp-fibra-principal.pcap", "-s 96 -c 3000 tcp port 8081 and tcp[tcpflags] & tcp-syn != 0")
        f = open(carpeta / "sockets-salida.txt", "w", encoding="utf-8")
        p = subprocess.Popen(["docker", "run", "--rm", "--network", f"container:{id_contenedor('agente-fibra')}",
                              "--ulimit", "nofile=4096:4096", "-v", f"{carpeta}:/e3", "python:3.12-alpine",
                              "python", "/e3/sockets.py", "1100", "10.30.0.80", "8081", "25"], stdout=f, stderr=subprocess.STDOUT)
        time.sleep(28)                             # 2,2 s de conexiones + 20 s de espera de los SYN
        foto = {
            "conntrack -C": ejecutar("isp-fibra", "conntrack -C")[1],
            "conntrack ESTABLISHED a :8081": ejecutar("isp-fibra", "conntrack -L -p tcp --dport 8081 2>/dev/null | grep -c ESTABLISHED")[1],
            "puertos traducidos (mín, máx, distintos)": ejecutar("isp-fibra",
                "conntrack -L -p tcp --dport 8081 2>/dev/null | grep ESTABLISHED | grep -o 'dst=10.30.0.11 sport=8081 dport=[0-9]*' | cut -d= -f4 | sort -n | uniq | awk 'NR==1{m=$1} {M=$1; n++} END{print m, M, n}'")[1],
            "conntrack -S": ejecutar("isp-fibra", "conntrack -S")[1],
            "agente: ESTAB / SYN-SENT": en_red_de("agente-fibra", "echo $(ss -tn state established dst 10.30.0.80 | tail -n +2 | wc -l) / $(ss -tn state syn-sent dst 10.30.0.80 | tail -n +2 | wc -l)"),
        }
        p.wait(timeout=120)
        f.close()
        cap_usr.parar()
        texto = "\n".join(f"## {k}\n{v}" for k, v in foto.items())
        (carpeta / "principal.txt").write_text(texto + "\n\n## salida de sockets.py\n" +
                                               (carpeta / "sockets-salida.txt").read_text(encoding="utf-8"), encoding="utf-8")
        print("    " + (carpeta / "sockets-salida.txt").read_text(encoding="utf-8").strip(), flush=True)
        print("    " + " | ".join(f"{k}: {v.splitlines()[0] if v else ''}" for k, v in foto.items() if k != "conntrack -S"), flush=True)

        # --- variante de tasa y mitigación
        aplicar("fibra", ["--puertos", "20000-20999"])     # vacía conntrack
        rel = f"/resultados/e3/{carpeta.name}"
        for nombre, extra, dur in (("tasa-nueva", dict(conexion="nueva", cierre="cliente"), a.dur),
                                   ("tasa-reutilizar", dict(conexion="reutilizar"), 60)):
            print(f"  E3 {nombre}: 20/s durante {dur} s", flush=True)
            esc = escenario(carpeta, f"e3-{nombre}", url="http://10.30.0.80:8081", proto="h1", perfil="fibra",
                            max_en_vuelo=2000, timeout="10s", timeout_conexion="10s", rutas=["/healthz"], **extra,
                            carga=dict(tipo="constante", tasa=20, duracion=f"{dur}s"), salida=f"{rel}/e3-{nombre}")
            ct = Muestreo("isp-fibra", "conntrack -C; conntrack -L -p tcp --dport 8081 2>/dev/null | grep -c TIME_WAIT",
                          carpeta / f"conntrack-{nombre}.txt", dur + 20, cada=2)
            try:
                rc, o = ejecutar("agente-fibra", f"chaski run --escenario {esc}", timeout=dur + 300)
            finally:
                ct.parar()
            (carpeta / f"e3-{nombre}.log").write_text(o + "\n", encoding="utf-8")
            ejecutar("isp-fibra", "true")
            (carpeta / f"conntrack-S-{nombre}.txt").write_text(ejecutar("isp-fibra", "conntrack -S")[1] + "\n", encoding="utf-8")
            print("    " + " | ".join(l for l in o.splitlines() if "correctas" in l or "errores" in l)[:200], flush=True)
            aplicar("fibra", ["--puertos", "20000-20999"])
    analizar("e3.py", carpeta)


# ---------------------------------------------------------------- utilidades (F12)

def recrear_edge(upstream="least_conn", limite="off"):
    """Vuelve a crear el edge con otro balanceo (UPSTREAM) o límite de tasa (LIMITE) de compose.yml."""
    env = {**ENV, "UPSTREAM": upstream, "LIMITE": limite}
    r = subprocess.run(["docker", "compose", "up", "-d", "--wait", "--no-deps", "edge"], cwd=RAIZ,
                       capture_output=True, text=True, env=env)
    if r.returncode != 0:
        sys.exit("no se pudo recrear el edge: " + r.stderr[-400:])
    time.sleep(2)


def fijar_tasa_limite(tasa):
    """Cambia la tasa de la zona «global» de limit_req en edge/nginx.conf y recarga nginx. Devuelve la anterior."""
    conf = RAIZ / "edge" / "nginx.conf"
    texto = conf.read_text(encoding="utf-8")
    m = re.search(r"(zone=global:1m\s+rate=)(\d+)r/s", texto)
    anterior = int(m.group(2))
    conf.write_text(texto[:m.start(2)] + str(int(tasa)) + texto[m.end(2):], encoding="utf-8")
    ejecutar("edge", "nginx -t 2>&1 | tail -1 && nginx -s reload")
    time.sleep(2)
    return anterior


def resumen_run(csv_ruta):
    """(peticiones, p99 de las correctas en ms desde el instante planificado, % de errores) de un CSV de chaski run."""
    import csv as _csv
    filas = list(_csv.DictReader(open(csv_ruta, encoding="utf-8")))
    buenas = sorted(float(f["total_plan_ms"]) for f in filas if f["estado"] == "200" and not f["error"])
    p99 = buenas[int(0.99 * (len(buenas) - 1))] if buenas else float("inf")
    return len(filas), p99, 100 * (len(filas) - len(buenas)) / max(len(filas), 1)


def contadores_backends():
    """Peticiones /api/buscar atendidas por cada app (contador de Prometheus en su /metrics, red mgmt)."""
    out = {}
    for n, ip in (("app-1", "10.50.0.41"), ("app-2", "10.50.0.42"), ("app-3", "10.50.0.43")):
        _, o = ejecutar("chaski-ctl", f"curl -s http://{ip}:9100/metrics | grep 'tienda_peticion_segundos_count' | grep buscar")
        out[n] = sum(float(x) for x in re.findall(r"\}\s+([\d.e+]+)", o))
    return out


# ---------------------------------------------------------------- E8

def cmd_e8(a):
    with experimento("e8", "python lab.py e8") as carpeta:
        rel = f"/resultados/e8/{carpeta.name}"
        base = dict(url="https://tienda.g2.lab", proto="h2", conexion="reutilizar", perfil="fibra", max_en_vuelo=20000,
                    timeout="10s", rutas=["/api/buscar"])

        def correr(nombre, carga):
            esc = escenario(carpeta, nombre, **base, carga=carga, salida=f"{rel}/{nombre}")
            rc, o = ejecutar("agente-fibra", f"chaski run --escenario {esc}", timeout=600)
            (carpeta / f"{nombre}.log").write_text(o + "\n", encoding="utf-8")
            return resumen_run(carpeta / f"{nombre}.csv")

        # (0) rampa → capacidad C
        print("  rampa: 100 → 400 pet/s, escalones de 20 s", flush=True)
        C, filas = 100, ["tasa,peticiones,p99_ms,errores_pct"]
        for tasa in range(100, 401, 50):
            n, p99, err = correr(f"rampa-{tasa}", dict(tipo="constante", tasa=tasa, duracion="20s"))
            filas.append(f"{tasa},{n},{p99:.1f},{err:.2f}")
            print(f"    {tasa}/s: p99 {p99:.0f} ms, errores {err:.2f} %", flush=True)
            if p99 < 300 and err < 1:
                C = tasa
            time.sleep(5)
        (carpeta / "rampa.csv").write_text("\n".join(filas) + "\n", encoding="utf-8")
        (carpeta / "capacidad.txt").write_text(f"C = {C} pet/s\n", encoding="utf-8")
        print(f"  capacidad C = {C} pet/s", flush=True)
        pico = dict(tipo="pico", base=int(0.5 * C), max=3 * C, inicio="20s", duracion_pico="20s", duracion="60s")

        # (1) pico sin límite, con docker stats a mitad del pico
        def pico_con_cpu(nombre):
            import threading
            def foto():
                time.sleep(30)
                st = subprocess.run(["docker", "stats", "--no-stream", "--format", "{{.Name}} {{.CPUPerc}}"],
                                    capture_output=True, text=True).stdout
                (carpeta / f"cpu-{nombre}.txt").write_text(st, encoding="utf-8")
            h = threading.Thread(target=foto)
            h.start()
            r = correr(nombre, pico)
            h.join()
            return r
        print(f"  pico sin límite: base {pico['base']}, pico {pico['max']} pet/s durante 20 s", flush=True)
        print("    ", pico_con_cpu("pico-sin-limite"), flush=True)
        time.sleep(20)

        # (2) pico con límite global ≈ 0,9·C
        anterior = fijar_tasa_limite(int(0.9 * C))
        try:
            recrear_edge(limite="global")
            print(f"  pico con limit_req global = {int(0.9 * C)} r/s", flush=True)
            print("    ", pico_con_cpu("pico-con-limite"), flush=True)
        finally:
            fijar_tasa_limite(anterior)
            recrear_edge()
        time.sleep(20)

        # (3) balanceo con app-3 lenta
        app3 = id_contenedor("app-3")
        subprocess.run(["docker", "update", "--cpus", "0.2", app3], capture_output=True)
        try:
            for up in ("round_robin", "least_conn"):
                recrear_edge(upstream=up)
                antes = contadores_backends()
                nombre = f"balanceo-{up}"
                print(f"  {nombre}: {int(0.6 * C)} pet/s durante 40 s, app-3 con 0,2 CPU", flush=True)
                r = correr(nombre, dict(tipo="constante", tasa=int(0.6 * C), duracion="40s"))
                despues = contadores_backends()
                reparto = {k: int(despues[k] - antes[k]) for k in antes}
                (carpeta / f"reparto-{up}.txt").write_text(json.dumps(reparto) + "\n", encoding="utf-8")
                print(f"    {r}  reparto {reparto}", flush=True)
                time.sleep(15)
        finally:
            subprocess.run(["docker", "update", "--cpus", "0.5", app3], capture_output=True)
            recrear_edge()
    analizar("e8.py", carpeta)


# ---------------------------------------------------------------- E9

def cmd_e9(a):
    with experimento("e9", "python lab.py e9") as carpeta:
        for ip in ("10.50.0.41", "10.50.0.42", "10.50.0.43"):
            ejecutar("chaski-ctl", f"curl -s -X POST 'http://{ip}:9100/admin/pausa?t=200'")
        try:
            print("  wrk: 10 conexiones, 60 s (modelo cerrado)", flush=True)
            rc, o = ejecutar("bench", "wrk -t1 -c10 -d60s --latency http://10.30.0.80:8081/api/productos", timeout=120)
            (carpeta / "wrk.txt").write_text(o + "\n", encoding="utf-8")
            print("    " + " | ".join(l.strip() for l in o.splitlines() if "99%" in l or "Requests/sec" in l or "Latency" in l), flush=True)
            print("  CHASKI: 200 pet/s constantes, 60 s (modelo abierto)", flush=True)
            esc = escenario(carpeta, "chaski-200", url="http://10.30.0.80:8081", proto="h1", conexion="reutilizar",
                            perfil="bench", max_en_vuelo=5000, timeout="10s", rutas=["/api/productos"],
                            carga=dict(tipo="constante", tasa=200, duracion="60s"),
                            salida=f"/resultados/e9/{carpeta.name}/chaski-200")
            rc, o = chaski_junto_a("bench", ["run", "--escenario", esc], timeout=300)
            (carpeta / "chaski-200.log").write_text(o + "\n", encoding="utf-8")
        finally:
            for ip in ("10.50.0.41", "10.50.0.42", "10.50.0.43"):
                ejecutar("chaski-ctl", f"curl -s -X POST 'http://{ip}:9100/admin/pausa?t=0'")
    analizar("e9.py", carpeta)


# ---------------------------------------------------------------- F13: versiones cortas para el menú de la demo

DEMO_INFO = {
    "enlace": dict(titulo="Enlace: bufferbloat en el 4G (E2)",
                   pregunta="Si unas descargas llenan el enlace de 20 Mbit/s, ¿qué le pasa al ping de otro usuario?",
                   prediccion="Cola pfifo de 1000 paquetes a 20 Mbit/s ≈ 600 ms de espera → el ping sube de 60 ms a varios cientos. Con fq_codel vuelve cerca de 60 ms.",
                   evidencia=["tc -s qdisc (backlog y descartes) en isp-4g", "Wireshark: icmp  (columna frame.time_delta_displayed)"],
                   rfc="RFC 7567 (AQM), RFC 8289 (CoDel), RFC 8290 (FQ-CoDel)", mitigacion="Cola fq_codel en el router del cuello de botella",
                   antes="ping con cola pfifo", despues="ping con fq_codel", unidad="ms"),
    "red": dict(titulo="Red: el NAT se queda sin puertos (E3)",
                pregunta="Si el router NAT solo tiene 100 puertos, ¿cuántas conexiones simultáneas caben?",
                prediccion="Exactamente 100. Las demás: el router descarta el SYN y el usuario ve un timeout (no un rechazo).",
                evidencia=["conntrack -L / conntrack -S en isp-fibra", "Wireshark en el agente: tcp.flags.syn==1 && tcp.analysis.retransmission"],
                rfc="RFC 3022 (NAT), RFC 5382 (NAT y TCP), RFC 6888 (CGN)", mitigacion="Reutilizar la conexión (HTTP/2): muchas peticiones, una sola traducción",
                antes="conexiones establecidas (de 130)", despues="peticiones correctas por 1 conexión H2 (de 130)", unidad=""),
    "transporte": dict(titulo="Transporte: 3 % de pérdida, CUBIC frente a BBR (E5)",
                       pregunta="Con 3 % de pérdida en un enlace de 2 Mbit/s, ¿cuánto se aprovecha?",
                       prediccion="Mathis: (1460·8/0,2)·1,22/√0,03 ≈ 0,41 Mbit/s con CUBIC (≈ 20 %). BBR no frena por pérdida: cerca de 2 Mbit/s.",
                       evidencia=["ss -tin en el edge (cwnd, retrans)", "Wireshark: tcp.analysis.retransmission; Statistics → TCP Stream Graphs → Stevens"],
                       rfc="RFC 5681, RFC 9438 (CUBIC), RFC 6298 (RTO)", mitigacion="Algoritmo de congestión del servidor: BBR",
                       antes="CUBIC", despues="BBR", unidad="Mbit/s"),
    "seguridad": dict(titulo="Presentación/seguridad: costo de TLS 1.3 frente a QUIC (E6)",
                      pregunta="En una red con RTT de 200 ms, ¿cuánto tarda la primera petición?",
                      prediccion="H2: DNS + TCP + TLS 1.3 + HTTP = 4 RTT ≈ 800 ms. H3 junta transporte y TLS: 3 RTT ≈ 600 ms. Reutilizando: 1 RTT ≈ 200 ms.",
                      evidencia=["Wireshark: tls.handshake.type == 1 || tls.handshake.type == 2", "quic.long.packet_type == 0 || quic.long.packet_type == 2"],
                      rfc="RFC 8446 (TLS 1.3), RFC 9000 y 9001 (QUIC), RFC 9114 (HTTP/3)", mitigacion="Reutilizar la conexión; HTTP/3",
                      antes="H2 en frío", despues="H3 en frío", unidad="ms"),
    "aplicacion": dict(titulo="Aplicación: pico ×3 y límite de tasa (E8)",
                       pregunta="Si llega un pico de 3 veces la capacidad, ¿qué ven los usuarios que sí entran?",
                       prediccion="Sin límite: colas y p99 de varios segundos. Con limit_req (≈ 0,9·C): el exceso recibe 429 al instante y el p99 de los atendidos baja de 300 ms.",
                       evidencia=["Grafana: panel «429 y 5xx» y latencia", "Wireshark (descifrado): http2.headers.status == 429"],
                       rfc="RFC 6585 §4 (429), RFC 9110", mitigacion="limit_req en el borde (y más backends)",
                       antes="p99 sin límite", despues="p99 con límite", unidad="ms"),
}


def _mediana(v):
    v = sorted(v)
    return v[len(v) // 2] if v else float("nan")


# ---------------------------------------------------------------- eventos en vivo para la interfaz (demo/web)
# Mientras una demo mide, se emiten líneas «@@{json}» por stderr. demo/menu.py las lee y la página dibuja
# lo que pasa detrás: pings, fila del router, puertos del NAT, ventana de congestión, paquetes y respuestas.
# Solo se emiten si menu.py pone CHASKI_EVENTOS=1; `python lab.py demo <capa>` en la terminal no cambia.
_T0 = time.time()


def evento(tipo, **datos):
    if os.environ.get("CHASKI_EVENTOS"):
        print("@@" + json.dumps({"t": round(time.time() - _T0, 2), "tipo": tipo, **datos}, ensure_ascii=False),
              file=sys.stderr, flush=True)


def fase(clave, texto, problema=False, extra=None, **nodos):
    """Empieza una etapa de la demo. `nodos` = qué hace cada equipo (casa, router, tienda) en esta etapa."""
    evento("fase", id=clave, texto=texto, problema=problema, nodos=nodos, **(extra or {}))


class Vigia:
    """Corre un comando que va imprimiendo líneas y pasa cada línea a `al_leer` desde un hilo aparte.
    Cada comando vigía lleva su propio límite de tiempo dentro del contenedor: nada queda colgado."""

    def __init__(self, argv, al_leer, al_parar=None):
        self.p = subprocess.Popen(argv, cwd=RAIZ, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                                  encoding="utf-8", errors="replace", env=ENV)
        self.al_parar = al_parar
        self.hilo = threading.Thread(target=self._leer, args=(al_leer,), daemon=True)
        self.hilo.start()

    def _leer(self, al_leer):
        for linea in self.p.stdout:
            with contextlib.suppress(Exception):     # una línea rara no debe tumbar la demo
                al_leer(linea.rstrip())

    def esperar(self, timeout):
        with contextlib.suppress(subprocess.TimeoutExpired):
            self.p.wait(timeout=timeout)
        self.parar()

    def parar(self):
        with contextlib.suppress(Exception):
            self.p.terminate()
            self.p.wait(timeout=5)
        self.hilo.join(timeout=3)
        if self.al_parar:
            with contextlib.suppress(Exception):
                self.al_parar()


def vigia(servicio, comando, al_leer, al_parar=None):
    return Vigia(["docker", "compose", "exec", "-T", servicio, "sh", "-c", comando], al_leer, al_parar)


def cada(pausa, segundos, comando):
    """Shell: repite `comando` cada `pausa` s durante como mucho `segundos` s."""
    return f"fin=$(( $(date +%s) + {segundos} )); while [ $(date +%s) -lt $fin ]; do {comando}; sleep {pausa}; done"


def _ping_mediana(servicio, n):
    """Mediana de n pings al edge. Cada respuesta sale como evento en cuanto llega."""
    tiempos = []

    def leer(linea):
        m = re.search(r"time=([\d.]+)", linea)
        if m:
            tiempos.append(float(m.group(1)))
            evento("dato", serie="ping", y=tiempos[-1])
    vigia(servicio, f"ping -c {n} -i 0.2 10.30.0.80", leer).esperar(n + 30)
    return _mediana(tiempos)


def _vigia_cola(isp, segundos):
    """Paquetes esperando en la fila del router (backlog de tc), cada 0,5 s."""
    def leer(linea):
        m = re.search(r"backlog \S+ (\d+)p", linea)
        if m:
            evento("dato", serie="cola", y=int(m.group(1)))
    return vigia(f"isp-{isp}", cada(0.5, segundos, "tc -s qdisc show | grep -m1 -A3 ' 10: ' | grep -o 'backlog [^r]*'"), leer)


def _vigia_conntrack(segundos):
    """Traducciones activas en la tabla del NAT de isp-fibra (conntrack -C), cada 0,3 s."""
    def leer(linea):
        if linea.strip().isdigit():
            evento("dato", serie="conntrack", y=int(linea))
    return vigia("isp-fibra", cada(0.3, segundos, "conntrack -C"), leer)


def _vigia_ss(segundos):
    """Ventana de congestión, bytes confirmados y retransmisiones de la descarga, vistos en el edge cada 0,25 s.
    La imagen del edge no trae `ss`: se usa la del ISP dentro del espacio de red del edge (solo lectura)."""
    nombre = "chaski-vigia-ss"
    subprocess.run(["docker", "rm", "-f", nombre], capture_output=True)
    imagen = subprocess.run(["docker", "inspect", "-f", "{{.Config.Image}}", id_contenedor("isp-mala")],
                            capture_output=True, text=True).stdout.strip()
    muestra, previo = {}, {"sock": False}

    def leer(linea):
        if linea == "@":                                  # fin de una muestra: se emite la descarga más grande
            if muestra:
                evento("dato", serie="cwnd", y=muestra["cwnd"])
                evento("dato", serie="kb", y=round(muestra["bytes"] / 1024))
                evento("dato", serie="retrans", y=muestra["retrans"])
            muestra.clear()
            return
        if "10.30.0.13:" in linea:                        # la conexión viene de la red mala (NAT de isp-mala)
            previo["sock"] = True
            return
        if previo["sock"] and "cwnd:" in linea:
            previo["sock"] = False
            b = re.search(r"bytes_acked:(\d+)", linea)
            r = re.search(r"retrans:\d+/(\d+)", linea)
            bytes_ = int(b.group(1)) if b else 0
            if bytes_ >= muestra.get("bytes", -1):
                muestra.update(cwnd=int(re.search(r"cwnd:(\d+)", linea).group(1)), bytes=bytes_,
                               retrans=int(r.group(1)) if r else 0)
    return Vigia(["docker", "run", "--rm", "--name", nombre, "--network", f"container:{id_contenedor('edge')}",
                  "--entrypoint", "sh", imagen, "-c",
                  cada(0.25, segundos, "echo @; ss -tin state established '( sport = :443 )'")], leer,
                 al_parar=lambda: subprocess.run(["docker", "rm", "-f", nombre], capture_output=True))


def _vigia_paquetes(segundos):
    """Paquetes reales entre el agente de la red mala y la tienda (tcpdump en isp-mala, lado del usuario).
    Los ACK vacíos no se emiten: no son un viaje nuevo y llenarían el dibujo."""
    def leer(linea):
        m = re.match(r"(\d+\.\d+) IP (\S+) > (\S+): (.*)", linea)
        if not m:
            return
        ts, origen, destino, resto = m.groups()
        ida = origen.startswith("10.20.3.10.")
        puerto = (destino if ida else origen).rstrip(":").rsplit(".", 1)[1]
        largo = re.search(r"length (\d+)", resto)
        n = int(largo.group(1)) if largo else 0
        if puerto == "53":
            que = "DNS"
        elif "UDP" in resto:
            que = "QUIC"
        else:
            f = re.search(r"Flags \[([^\]]*)\]", resto)
            flags = f.group(1) if f else ""
            if "S" in flags:
                que = "SYN" if ida else "SYN-ACK"
            elif "F" in flags or "R" in flags:
                que = "cierre"
            elif n == 0:
                return
            else:
                que = "TLS/HTTP"
        evento("paquete", ts=float(ts), dir="ida" if ida else "vuelta", que=que, bytes=n)
    return vigia("isp-mala", f"timeout {segundos} tcpdump -l -n -tt -i usr0 'host 10.20.3.10 and (port 443 or port 53)'",
                 leer, al_parar=lambda: ejecutar("isp-mala", "pkill tcpdump"))


def _vigia_respuestas(segundos):
    """Respuestas del edge a /api/buscar por segundo (200, 429, otras) y espera media de las 200,
    leídas en vivo del registro de acceso. Las líneas salen en orden de hora, así que un segundo
    está completo cuando aparece el siguiente."""
    cubetas = {}

    def emitir(seg):
        ok, r429, otras, rt = cubetas.pop(seg)
        evento("dato", serie="respuestas", ok=ok, r429=r429, otras=otras, rt=round(1000 * rt / ok) if ok else None)

    def leer(linea):
        m = re.match(r'(\S+) \S+ "[A-Z]+ (\S+)[^"]*" (\d{3}) .*rt=([\d.]+)', linea)
        if not m or "/api/buscar" not in m.group(2):
            return
        seg = m.group(1)
        for viejo in sorted(s for s in cubetas if s < seg):
            emitir(viejo)
        c = cubetas.setdefault(seg, [0, 0, 0, 0.0])
        if m.group(3) == "200":
            c[0] += 1
            c[3] += float(m.group(4))
        elif m.group(3) == "429":
            c[1] += 1
        else:
            c[2] += 1

    def final():
        for s in sorted(cubetas):
            emitir(s)
    return vigia("edge", f"timeout {segundos} tail -n0 -F /var/log/edge/acceso.log", leer, al_parar=final)


def demo_enlace(carpeta):
    aplicar("4g", ["--perdida", "0", "--cola", "pfifo"])
    evento("nota", texto="isp-4g: perfil 4G (60 ms, 20 Mbit/s), sin pérdida, cola pfifo")
    fase("base", "Ping sin carga", casa="solo ping", router="fila vacía", tienda="responde el ping")
    base = _ping_mediana("agente-4g", 20)
    evento("resultado", id="base", texto=f"mediana {base:.1f} ms")
    res = {}
    for cola in ("pfifo", "fq_codel"):
        aplicar("4g", ["--perdida", "0", "--cola", cola])
        evento("nota", texto=f"isp-4g: tc qdisc → {cola}")
        fase(cola, f"4 descargas + ping, cola {'normal (pfifo)' if cola == 'pfifo' else 'inteligente (fq_codel)'}",
             problema=(cola == "pfifo"), casa="4 descargas + ping", router=f"cola {cola}", tienda="envía 5 MB × 4")
        fila = _vigia_cola("4g", 25)
        bucle = ("fin=$(( $(date +%s) + 15 )); for i in 1 2 3 4; do ( while [ $(date +%s) -lt $fin ]; do "
                 "curl -s --http1.1 --cacert /certs/ca.crt -o /dev/null --max-time 15 https://tienda.g2.lab/estatico/5MB.bin; "
                 "done ) & done; wait")
        p = en_fondo("agente-4g", bucle, carpeta / f"demo-descargas-{cola}.txt")
        evento("nota", texto="agente-4g: 4 × curl https://tienda.g2.lab/estatico/5MB.bin durante 15 s")
        time.sleep(3)
        res[cola] = _ping_mediana("agente-4g", 50)
        res[f"backlog_{cola}"] = ejecutar("isp-4g", "tc -s qdisc show | grep -m1 -A3 ' 10: ' | grep -o 'backlog [^r]*'")[1]
        esperar(p, timeout=40)
        fila.parar()
        evento("resultado", id=cola, texto=f"mediana {res[cola]:.1f} ms ({res[cola] / base:.1f}×)")
    aplicar("4g", [])
    evento("nota", texto="isp-4g: perfil restaurado")
    return res["pfifo"], res["fq_codel"], [f"ping sin carga: {base:.1f} ms", f"pfifo: {res['pfifo']:.1f} ms ({res['pfifo'] / base:.1f}×), {res['backlog_pfifo']}",
                                           f"fq_codel: {res['fq_codel']:.1f} ms ({res['fq_codel'] / base:.1f}×), {res['backlog_fq_codel']}"]


def demo_red(carpeta):
    aplicar("fibra", ["--puertos", "20000-20099"])
    evento("nota", texto="isp-fibra: NAT con solo 100 puertos (20000-20099), tabla conntrack vacía")
    fase("nat", "130 conexiones a la vez, 100 puertos en el NAT", problema=True,
         casa="abre 130 conexiones", router="NAT: 100 puertos", tienda="acepta todas")
    tabla = _vigia_conntrack(40)
    (carpeta / "sockets.py").write_text(E3_SOCKETS, encoding="utf-8")
    evento("nota", texto="agente-fibra: sockets.py abre 130 conexiones TCP al puerto 8081 del edge")
    r = subprocess.run(["docker", "run", "--rm", "--network", f"container:{id_contenedor('agente-fibra')}",
                        "--ulimit", "nofile=4096:4096", "-v", f"{carpeta}:/e3", "python:3.12-alpine",
                        "python", "/e3/sockets.py", "130", "10.30.0.80", "8081", "1", "8"], capture_output=True, text=True)
    m = re.search(r"\{.*\}", r.stdout)
    d = json.loads(m.group(0)) if m else {"establecidas": float("nan"), "sin_respuesta": float("nan")}
    ct = ejecutar("isp-fibra", "conntrack -C")[1]
    tabla.parar()
    evento("resultado", id="nat", texto=f"{d['establecidas']} establecidas, {d['sin_respuesta']} sin respuesta")
    aplicar("fibra", ["--puertos", "20000-20099"])   # vacía conntrack: las 130 cerradas quedan en TIME_WAIT 120 s
    evento("nota", texto="isp-fibra: tabla conntrack vaciada")
    fase("h2", "130 peticiones por 1 sola conexión HTTP/2", casa="1 conexión, 130 peticiones",
         router="NAT: 100 puertos", tienda="responde por la misma conexión")
    tabla = _vigia_conntrack(60)
    evento("nota", texto="agente-fibra: chaski probe --proto h2 --conexion reutilizar --repetir 130")
    _, o = ejecutar("agente-fibra", "chaski probe --proto h2 --conexion reutilizar --repetir 130 "
                                    f"--csv /resultados/demo/{carpeta.name}/red-h2.csv", timeout=120)
    tabla.parar()
    filas = (carpeta / "red-h2.csv").read_text(encoding="utf-8").splitlines()[1:] if (carpeta / "red-h2.csv").exists() else []
    ok = sum(1 for f in filas if f.split(",")[-2] == "200")
    evento("resultado", id="h2", texto=f"{ok} de 130 correctas")
    aplicar("fibra", [])
    return d["establecidas"], ok, [f"130 conexiones con 100 puertos: {d['establecidas']} establecidas, {d['sin_respuesta']} SYN sin respuesta",
                                   f"conntrack -C en isp-fibra: {ct}", f"130 peticiones por 1 conexión H2: {ok} correctas"]


def demo_transporte(carpeta):
    aplicar("mala", ["--perdida", "3"])
    evento("nota", texto="isp-mala: red mala (200 ms, 2 Mbit/s) con 3 % de pérdida por sentido")
    v = {}
    try:
        for cc in ("cubic", "bbr"):
            fijar_cc(cc)
            evento("nota", texto=f"edge: net.ipv4.tcp_congestion_control = {cc}")
            fase(cc, f"Descarga de 1 MiB con {cc.upper()}", problema=(cc == "cubic"),
                 casa="descarga 1 MiB", router="pierde 3 %", tienda=f"envía con {cc.upper()}")
            ss = _vigia_ss(100)
            _, o = ejecutar("agente-mala", "curl -s --http1.1 --cacert /certs/ca.crt -r 0-1048575 -o /dev/null --max-time 90 "
                                           f"-w '%{{size_download}} %{{time_appconnect}} %{{time_total}}' https://tienda.g2.lab/estatico/5MB.bin", timeout=120)
            ss.parar()
            b, tls, tot = (float(x) for x in o.split())
            v[cc] = b * 8 / (tot - tls) / 1e6
            evento("resultado", id=cc, texto=f"{v[cc]:.2f} Mbit/s en {tot - tls:.1f} s")
    finally:
        fijar_cc("cubic")
        aplicar("mala", [])
    return v["cubic"], v["bbr"], [f"1 MiB con 3 % de pérdida: CUBIC {v['cubic']:.2f} Mbit/s, BBR {v['bbr']:.2f} Mbit/s ({v['bbr'] / v['cubic']:.1f}×)",
                                  "Mathis (CUBIC): 0,41 Mbit/s"]


def demo_seguridad(carpeta):
    aplicar("mala", ["--perdida", "0"])
    evento("nota", texto="isp-mala: red mala (200 ms de ida y vuelta) sin pérdida; tcpdump en isp-mala")
    t = {}
    paquetes = _vigia_paquetes(60)
    time.sleep(1)                                      # que tcpdump ya esté escuchando
    textos = {"h2": ("Primera visita con HTTP/2 (3 veces)", "DNS → TCP → TLS → HTTP", "HTTP/2 sobre TLS 1.3"),
              "h3": ("Primera visita con HTTP/3 (3 veces)", "DNS → QUIC+TLS → HTTP", "HTTP/3 sobre QUIC"),
              "reut": ("Visitas reutilizando la conexión (4 veces)", "1 conexión abierta", "HTTP/2, ya conectado")}
    try:
        for nombre, proto, extra, n in (("h2", "h2", "", 3), ("h3", "h3", "", 3), ("reut", "h2", "--conexion reutilizar", 4)):
            texto, casa, tienda = textos[nombre]
            fase(nombre, texto, problema=(nombre == "h2"), casa=casa, router="200 ms por viaje", tienda=tienda)
            evento("nota", texto=f"agente-mala: chaski probe --proto {proto} {extra} --repetir {n}".replace("  ", " "))
            ejecutar("agente-mala", f"chaski probe --proto {proto} {extra} --repetir {n} --csv /resultados/demo/{carpeta.name}/seg-{nombre}.csv", timeout=60)
            filas = (carpeta / f"seg-{nombre}.csv").read_text(encoding="utf-8").splitlines()[1:]
            if nombre == "reut":
                filas = filas[1:]
            ms = [float(f.split(",")[8]) for f in filas if f.split(",")[9] == "200"]
            for x in ms:
                evento("dato", serie="visita", y=x)
            t[nombre] = _mediana(ms)
            evento("resultado", id=nombre, texto=f"mediana {t[nombre]:.0f} ms ≈ {t[nombre] / 200:.1f} viajes de 200 ms")
            time.sleep(0.5)
    finally:
        paquetes.parar()
        aplicar("mala", [])
    return t["h2"], t["h3"], [f"H2 en frío: {t['h2']:.0f} ms ({t['h2'] / 200:.2f} RTT)", f"H3 en frío: {t['h3']:.0f} ms ({t['h3'] / 200:.2f} RTT)",
                              f"H2 reutilizada: {t['reut']:.0f} ms ({t['reut'] / 200:.2f} RTT)"]


def demo_aplicacion(carpeta):
    caps = sorted((RAIZ / "resultados" / "e8").glob("20*/capacidad.txt"))
    C = int(re.search(r"(\d+)", caps[-1].read_text()).group(1)) if caps else 250
    conf = RAIZ / "edge" / "nginx.conf"
    texto = conf.read_text(encoding="utf-8")
    conf.write_text(re.sub(r"(zone=demo:1m\s+rate=)\d+r/s", rf"\g<1>{int(0.9 * C)}r/s", texto), encoding="utf-8")
    ejecutar("edge", "nginx -s reload")
    evento("nota", texto=f"edge: límite de tasa en /demo-limitada/ = {int(0.9 * C)} r/s (0,9 · C); nginx -s reload")
    respuestas = _vigia_respuestas(70)
    time.sleep(2)
    v, lineas = {}, [f"capacidad C = {C} pet/s (E8); pico de {3 * C} pet/s durante 10 s; límite {int(0.9 * C)} r/s"]
    carga = dict(tipo="pico", base=int(0.5 * C), max=3 * C, inicio="3s", duracion_pico="10s", duracion="15s")
    try:
        for nombre, ruta in (("sin", "/api/buscar"), ("con", "/demo-limitada/api/buscar")):
            if nombre == "sin":
                fase("sin", f"Pico de {3 * C} visitas/s sin portero", problema=True, extra=dict(carga=carga, capacidad=C),
                     casa=f"{int(0.5 * C)} → {3 * C} visitas/s", router="fibra", tienda=f"atiende ~{C}/s")
            else:
                fase("con", f"Mismo pico con portero ({int(0.9 * C)}/s)", extra=dict(carga=carga, capacidad=C),
                     casa=f"{int(0.5 * C)} → {3 * C} visitas/s", router="fibra", tienda=f"portero: {int(0.9 * C)}/s, resto 429")
            esc = escenario(carpeta, f"pico-{nombre}", url="https://tienda.g2.lab", proto="h2", conexion="reutilizar", perfil="fibra",
                            max_en_vuelo=20000, timeout="10s", rutas=[ruta], carga=carga,
                            salida=f"/resultados/demo/{carpeta.name}/pico-{nombre}")
            evento("nota", texto=f"agente-fibra: chaski run (pico {int(0.5 * C)} → {3 * C}/s, 15 s) a {ruta}")
            ejecutar("agente-fibra", f"chaski run --escenario {esc}", timeout=120)
            n, p99, err = resumen_run(carpeta / f"pico-{nombre}.csv")
            f429 = sum(1 for l in (carpeta / f"pico-{nombre}.csv").read_text(encoding="utf-8").splitlines()[1:] if l.split(",")[6] == "429")
            v[nombre] = p99
            lineas.append(f"{'sin' if nombre == 'sin' else 'con'} límite: p99 atendidos {p99:.0f} ms, errores {err:.1f} % (429: {100 * f429 / max(n, 1):.1f} %)")
            evento("resultado", id=nombre, texto=f"p99 de los atendidos {p99:.0f} ms; errores {err:.1f} %")
            time.sleep(5)
    finally:
        respuestas.parar()
    return v["sin"], v["con"], lineas


def cmd_demo(a):
    if a.capa == "restaurar":
        restaurar_perfiles()
        fijar_cc("cubic")
        subprocess.run(["docker", "unpause", id_contenedor("edge")], capture_output=True)
        print(json.dumps({"ok": True, "mensaje": "perfiles, algoritmo de congestión y edge restaurados"}, ensure_ascii=False))
        return
    carpeta = RAIZ / "resultados" / "demo" / ahora()
    carpeta.mkdir(parents=True)
    t0 = time.time()
    funcion = {"enlace": demo_enlace, "red": demo_red, "transporte": demo_transporte,
               "seguridad": demo_seguridad, "aplicacion": demo_aplicacion}[a.capa]
    try:
        antes, despues, lineas = funcion(carpeta)
        ok = True
    except Exception as e:                      # el menú muestra el error y ofrece el resultado grabado
        antes, despues, lineas, ok = float("nan"), float("nan"), [f"error: {e}"], False
        evento("nota", texto=f"error: {e}")
        restaurar_perfiles()
    res = {**DEMO_INFO[a.capa], "capa": a.capa, "ok": ok, "valor_antes": antes, "valor_despues": despues, "detalle": lineas,
           "fecha": datetime.now().strftime("%d/%m/%Y %H:%M:%S"), "duracion_s": round(time.time() - t0, 1),
           "carpeta": str(carpeta.relative_to(RAIZ))}
    texto = json.dumps(res, ensure_ascii=False, indent=1)
    (carpeta / f"{a.capa}.json").write_text(texto, encoding="utf-8")
    evento("fin", ok=ok)
    if ok:
        (RAIZ / "resultados" / "demo" / f"{a.capa}-ultimo.json").write_text(texto, encoding="utf-8")
    print(texto)


# ---------------------------------------------------------------- F14: imágenes comprimidas (entregable f)

def imagenes_del_lab():
    texto = compose("config", "--images", capturar=True)
    return sorted({l.strip() for l in texto.splitlines() if l.strip()} | {"alpine:3.23", "python:3.12-alpine"})


def cmd_empaquetar(_):
    destino = RAIZ / "entregables" / "imagenes"
    destino.mkdir(parents=True, exist_ok=True)
    for img in imagenes_del_lab():
        archivo = destino / (img.replace("/", "_").replace(":", "_") + ".tar.gz")
        print(f"  {img} → {archivo.name}", flush=True)
        save = subprocess.Popen(["docker", "save", img], stdout=subprocess.PIPE)
        import gzip
        with gzip.open(archivo, "wb", compresslevel=6) as g:
            shutil.copyfileobj(save.stdout, g)
        save.wait()
    print(f"listo: {destino.relative_to(RAIZ)}")


def cmd_cargar(_):
    import gzip
    for archivo in sorted((RAIZ / "entregables" / "imagenes").glob("*.tar.gz")):
        print(f"  docker load < {archivo.name}", flush=True)
        with gzip.open(archivo, "rb") as g:
            subprocess.run(["docker", "load"], stdin=g, check=True)


def main():
    for flujo in (sys.stdout, sys.stderr):          # consolas de Windows en cp1252: que ✓ y las tildes no rompan
        flujo.reconfigure(encoding="utf-8", errors="replace")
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
    e5 = sub.add_parser("e5", help="3 %% de pérdida: CUBIC frente a BBR (descarga de 5 MiB en la red mala)")
    e5.add_argument("--reps", type=int, default=5)
    e5.set_defaults(func=cmd_e5)
    e2 = sub.add_parser("e2", help="bufferbloat en el 4G: pfifo frente a fq_codel")
    e2.add_argument("--reps", type=int, default=5)
    e2.set_defaults(func=cmd_e2)
    e7 = sub.add_parser("e7", help="H1 frente a H2 frente a H3: página de 31 objetos")
    e7.add_argument("--reps", type=int, default=10)
    e7.set_defaults(func=cmd_e7)
    e4 = sub.add_parser("e4", help="TIME_WAIT (1000 conexiones/s desde bench) y cola de aceptación llena")
    e4.add_argument("--dur", type=int, default=180, help="segundos del caso principal de E4a")
    e4.set_defaults(func=cmd_e4)
    e3 = sub.add_parser("e3", help="agotamiento de puertos del NAT (isp-fibra con 1000 puertos)")
    e3.add_argument("--dur", type=int, default=150, help="segundos de la variante de tasa")
    e3.set_defaults(func=cmd_e3)
    sub.add_parser("e8", help="pico ×3, límite de tasa (429) y balanceo").set_defaults(func=cmd_e8)
    sub.add_parser("e9", help="coordinated omission: wrk frente a CHASKI").set_defaults(func=cmd_e9)
    sub.add_parser("empaquetar", help="docker save | gzip de todas las imágenes → entregables/imagenes").set_defaults(func=cmd_empaquetar)
    sub.add_parser("cargar", help="docker load de entregables/imagenes/*.tar.gz").set_defaults(func=cmd_cargar)
    dm = sub.add_parser("demo", help="versión corta (≤ 60 s) de una capa, para el menú de F13")
    dm.add_argument("capa", choices=[*DEMO_INFO, "restaurar"])
    dm.set_defaults(func=cmd_demo)

    a = p.parse_args()
    a.func(a)


if __name__ == "__main__":
    main()
