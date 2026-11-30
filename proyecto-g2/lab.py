"""Comandos del laboratorio CHASKI (solo biblioteca estándar de Python).

F03 implementa `perfil`. El resto de comandos (up, down, estado, e0..e9, capturar) llega en F07.

    python lab.py perfil fibra|4g|mala [--rtt MS] [--perdida PCT] [--bajada MBIT]
                                       [--subida MBIT] [--cola pfifo|fq_codel] [--puertos A-B]
    python lab.py perfil restaurar     # los tres routers vuelven a su perfil de CLAUDE.md
    python lab.py perfil ver           # muestra las colas tc de los tres routers

Lo que no se indica toma el valor por defecto del perfil (no el valor actual).
"""
import argparse
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
ISPS = ("fibra", "4g", "mala")


def compose(*args, capturar=False):
    """Ejecuta `docker compose ...` desde la carpeta del proyecto."""
    cmd = ["docker", "compose", *args]
    r = subprocess.run(cmd, cwd=RAIZ, text=True, capture_output=capturar)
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

    a = p.parse_args()
    a.func(a)


if __name__ == "__main__":
    main()
