"""Imprime triptico.html a triptico.pdf (A4 apaisado, 2 caras) con Edge o Chrome sin ventana.

Uso:  python triptico/imprimir.py
Para imprimir en papel: doble cara, «voltear por el borde corto», tamaño real (100 %).
"""
import shutil
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
CANDIDATOS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    shutil.which("chromium") or "", shutil.which("google-chrome") or "",
]


def main():
    nav = next((c for c in CANDIDATOS if c and Path(c).exists()), None)
    if not nav:
        sys.exit("No encontré Edge ni Chrome. Abra triptico.html y use Imprimir → Guardar como PDF (A4 horizontal, sin márgenes).")
    pdf = AQUI / "triptico.pdf"
    subprocess.run([nav, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={pdf}", (AQUI / "triptico.html").as_uri()],
                   check=True, capture_output=True, timeout=120)
    print("listo:", pdf)


if __name__ == "__main__":
    main()
