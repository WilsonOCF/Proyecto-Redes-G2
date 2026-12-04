"""E1 — Calibración con el VPS real (lo ejecuta una persona, en Windows, desde fibra y desde 4G).

Uso (PowerShell, dentro de proyecto-g2):
    python experimentos/e1/medir_vps.py --destino MI-VPS.ejemplo.com --red fibra
    (cambiar al 4G del celular compartido por Wi-Fi o USB)
    python experimentos/e1/medir_vps.py --destino MI-VPS.ejemplo.com --red 4g

Qué hace (SOLO mediciones ligeras, nunca carga):
  - 50 pings (1 por segundo)          → RTT mín/mediana/p90, jitter y pérdida
  - tracert -d -h 20                  → saltos (las IP públicas se enmascaran)
  - 10 conexiones HTTPS espaciadas 1 s → DNS, TCP, TLS y primer byte por separado
  - opcional: 1 descarga de ≤ 5 MB con --descarga URL
Guarda resultados/e1/<fecha>-<red>.json SIN IP públicas (ni la del VPS ni la de la casa).
Solo biblioteca estándar.
"""
import argparse
import json
import re
import socket
import ssl
import statistics
import subprocess
import time
import urllib.request
from datetime import datetime
from ipaddress import ip_address
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent.parent


def enmascarar(texto):
    """Cambia cada IPv4 pública por x.x.x.<último octeto>: no se guardan IP públicas."""
    def cambio(m):
        try:
            ip = ip_address(m.group(0))
        except ValueError:
            return m.group(0)
        return m.group(0) if ip.is_private or ip.is_loopback else "x.x.x." + m.group(0).split(".")[-1]
    return re.sub(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", cambio, texto)


def pings(destino, n):
    r = subprocess.run(["ping", "-n", str(n), destino], capture_output=True, text=True, encoding="cp850", errors="replace")
    rtts = [float(x) for x in re.findall(r"(?:tiempo|time)[=<]\s*(\d+)\s*ms", r.stdout, re.I)]
    perdidos = n - len(rtts)
    jitter = statistics.mean(abs(a - b) for a, b in zip(rtts[1:], rtts)) if len(rtts) > 1 else float("nan")
    q = sorted(rtts)
    return {"enviados": n, "recibidos": len(rtts), "perdida_pct": 100 * perdidos / n,
            "rtt_min": min(rtts, default=None), "rtt_mediana": statistics.median(rtts) if rtts else None,
            "rtt_p90": q[int(0.9 * (len(q) - 1))] if q else None, "jitter_ms": jitter}


def https(destino, ruta, n):
    filas = []
    ctx = ssl.create_default_context()
    for i in range(n):
        t0 = time.perf_counter()
        ip = socket.getaddrinfo(destino, 443, socket.AF_INET, socket.SOCK_STREAM)[0][4][0]
        t1 = time.perf_counter()
        s = socket.create_connection((ip, 443), timeout=10)
        t2 = time.perf_counter()
        tls = ctx.wrap_socket(s, server_hostname=destino)
        t3 = time.perf_counter()
        tls.sendall(f"GET {ruta} HTTP/1.1\r\nHost: {destino}\r\nConnection: close\r\nUser-Agent: chaski-e1\r\n\r\n".encode())
        tls.recv(1)
        t4 = time.perf_counter()
        version = tls.version()
        tls.close()
        filas.append({"dns_ms": 1000 * (t1 - t0), "tcp_ms": 1000 * (t2 - t1), "tls_ms": 1000 * (t3 - t2),
                      "primer_byte_ms": 1000 * (t4 - t3), "tls": version})
        time.sleep(1)
    med = {k: statistics.median(f[k] for f in filas) for k in ("dns_ms", "tcp_ms", "tls_ms", "primer_byte_ms")}
    return {"repeticiones": filas, "medianas": med}


def descarga(url):
    t0 = time.perf_counter()
    with urllib.request.urlopen(url, timeout=120) as r:
        datos = r.read(5 * 1024 * 1024)
    seg = time.perf_counter() - t0
    return {"bytes": len(datos), "segundos": seg, "mbit_s": len(datos) * 8 / seg / 1e6}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--destino", required=True, help="dominio o IP del VPS (no se guarda en el resultado)")
    ap.add_argument("--red", required=True, choices=["fibra", "4g"])
    ap.add_argument("--ruta", default="/", help="ruta HTTPS a pedir (10 veces)")
    ap.add_argument("--descarga", help="URL de un archivo de ≤ 5 MB en el VPS (opcional)")
    a = ap.parse_args()
    print(f"[E1] red {a.red}: 50 pings (≈ 50 s)…")
    res = {"red": a.red, "fecha": datetime.now().isoformat(timespec="seconds"), "ping": pings(a.destino, 50)}
    print("[E1] tracert…")
    tr = subprocess.run(["tracert", "-d", "-h", "20", a.destino], capture_output=True, text=True, encoding="cp850", errors="replace")
    res["tracert"] = enmascarar(tr.stdout).replace(a.destino, "VPS").splitlines()
    print("[E1] 10 peticiones HTTPS espaciadas…")
    res["https"] = https(a.destino, a.ruta, 10)
    if a.descarga:
        print("[E1] 1 descarga…")
        res["descarga"] = descarga(a.descarga)
    destino = RAIZ / "resultados" / "e1" / f"{datetime.now():%Y-%m-%d_%H-%M-%S}-{a.red}.json"
    destino.parent.mkdir(parents=True, exist_ok=True)
    texto = enmascarar(json.dumps(res, indent=1, ensure_ascii=False)).replace(a.destino, "VPS")
    destino.write_text(texto, encoding="utf-8")
    p = res["ping"]
    print(f"[E1] RTT mediana {p['rtt_mediana']} ms, jitter {p['jitter_ms']:.1f} ms, pérdida {p['perdida_pct']:.1f} % → {destino}")


if __name__ == "__main__":
    main()
