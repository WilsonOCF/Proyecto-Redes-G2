"""Menú «Profesor, elija la capa» (F13).

    python demo/menu.py          → abre http://127.0.0.1:8765

Solo biblioteca estándar. Escucha SOLO en 127.0.0.1. El navegador no envía comandos: elige una
capa de una lista fija y este programa ejecuta `python lab.py demo <capa>` (nada de texto libre).
Si el laboratorio falla, la página muestra el último resultado grabado, con su fecha visible.
"""
import json
import subprocess
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

RAIZ = Path(__file__).resolve().parent.parent
CAPAS = ["enlace", "red", "transporte", "seguridad", "aplicacion", "restaurar"]
PUERTO = 8765
candado = threading.Lock()          # una demo a la vez
WEB = Path(__file__).resolve().parent / "web"
ARCHIVOS = {                        # lo único que se sirve como archivo (nada de rutas libres)
    "/": ("index.html", "text/html; charset=utf-8"),
    "/estilo.css": ("estilo.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/escenas.js": ("escenas.js", "text/javascript; charset=utf-8"),
}


def ejecutar(capa):
    r = subprocess.run([sys.executable, str(RAIZ / "lab.py"), "demo", capa], cwd=RAIZ, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=300,
                       env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8", "MSYS_NO_PATHCONV": "1"})
    salida = r.stdout.strip()
    inicio = salida.find("{")
    try:
        return json.loads(salida[inicio:]) if inicio >= 0 else {"ok": False, "detalle": [r.stderr[-500:]]}
    except json.JSONDecodeError:
        return {"ok": False, "detalle": [salida[-500:], r.stderr[-500:]]}


def grabado(capa):
    ruta = RAIZ / "resultados" / "demo" / f"{capa}-ultimo.json"
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else None


class Manejador(BaseHTTPRequestHandler):
    def _json(self, datos, codigo=200):
        cuerpo = json.dumps(datos, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def _archivo(self, ruta, tipo):
        cuerpo = ruta.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(cuerpo)

    def do_GET(self):
        u = urlparse(self.path)
        if u.path in ARCHIVOS:                       # interfaz nueva (demo/web): lista fija de archivos
            nombre, tipo = ARCHIVOS[u.path]
            self._archivo(WEB / nombre, tipo)
        elif u.path == "/clasico":                   # menú anterior, de respaldo
            self._archivo(Path(__file__).parent / "menu.html", "text/html; charset=utf-8")
        elif u.path == "/api/grabado":
            capa = parse_qs(u.query).get("capa", [""])[0]
            if capa not in CAPAS:
                return self._json({"error": "capa desconocida"}, 400)
            self._json(grabado(capa) or {"ok": False, "detalle": ["no hay resultado grabado"]})
        elif u.path == "/api/info":
            sys.path.insert(0, str(RAIZ))
            import lab
            self._json(lab.DEMO_INFO)
        else:
            self._json({"error": "no existe"}, 404)

    def do_POST(self):
        u = urlparse(self.path)
        capa = parse_qs(u.query).get("capa", [""])[0]
        if u.path != "/api/ejecutar" or capa not in CAPAS:      # lista fija: nada de comandos libres
            return self._json({"error": "petición no permitida"}, 400)
        if not candado.acquire(blocking=False):
            return self._json({"ok": False, "detalle": ["ya hay una demo en marcha"]}, 409)
        try:
            self._json(ejecutar(capa))
        finally:
            candado.release()

    def log_message(self, fmt, *args):
        sys.stderr.write("[menú] " + fmt % args + "\n")


if __name__ == "__main__":
    servidor = ThreadingHTTPServer(("127.0.0.1", PUERTO), Manejador)
    print(f"Menú en http://127.0.0.1:{PUERTO}  (Ctrl+C para salir)")
    if "--sin-navegador" not in sys.argv:
        webbrowser.open(f"http://127.0.0.1:{PUERTO}")
    servidor.serve_forever()
