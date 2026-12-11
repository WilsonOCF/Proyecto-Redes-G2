"""Menú «Profesor, elija la capa» (F13).

    python demo/menu.py          → abre http://127.0.0.1:8765
    python demo/menu.py --mapa   → abre http://127.0.0.1:8765/mapa (interfaz del mapa con zoom)

Solo biblioteca estándar. Escucha SOLO en 127.0.0.1. El navegador no envía comandos: elige una
capa de una lista fija y este programa ejecuta `python lab.py demo <capa>` (nada de texto libre).
Si el laboratorio falla, la página muestra el último resultado grabado, con su fecha visible.
"""
import contextlib
import json
import os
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
    "/detras.js": ("detras.js", "text/javascript; charset=utf-8"),
}
MAPA = Path(__file__).resolve().parent / "web-mapa"
ARCHIVOS_MAPA = {                   # interfaz del mapa con zoom (/mapa), también lista fija
    "/mapa": ("index.html", "text/html; charset=utf-8"),
    "/mapa/": ("index.html", "text/html; charset=utf-8"),
    "/mapa/mapa.css": ("mapa.css", "text/css; charset=utf-8"),
    "/mapa/mapa.js": ("mapa.js", "text/javascript; charset=utf-8"),
    "/mapa/dentro.js": ("dentro.js", "text/javascript; charset=utf-8"),
}


# Lo que pasa detrás, en vivo: lab.py emite líneas «@@{json}» por stderr mientras mide (CHASKI_EVENTOS=1).
# Aquí se juntan en VIVO y la página las pide cada medio segundo con GET /api/eventos?desde=N.
VIVO = {"id": 0, "capa": None, "corriendo": False, "eventos": []}


def ejecutar(capa):
    VIVO.update(id=VIVO["id"] + 1, capa=capa, corriendo=True, eventos=[])
    p = subprocess.Popen([sys.executable, str(RAIZ / "lab.py"), "demo", capa], cwd=RAIZ, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
                         env={**os.environ, "PYTHONIOENCODING": "utf-8", "MSYS_NO_PATHCONV": "1", "CHASKI_EVENTOS": "1"})
    errores = []

    def leer_eventos():
        for linea in p.stderr:
            if linea.startswith("@@"):
                with contextlib.suppress(json.JSONDecodeError):
                    VIVO["eventos"].append(json.loads(linea[2:]))
            else:
                errores.append(linea)
    hilo = threading.Thread(target=leer_eventos, daemon=True)
    hilo.start()
    vigilante = threading.Timer(300, p.kill)        # nada de demos colgadas
    vigilante.start()
    salida = p.stdout.read().strip()                # stderr lo lee solo el hilo de eventos
    p.wait()
    vigilante.cancel()
    hilo.join(timeout=5)
    VIVO["corriendo"] = False
    error = "".join(errores)[-500:]
    inicio = salida.find("{")
    try:
        res = json.loads(salida[inicio:]) if inicio >= 0 else {"ok": False, "detalle": [error]}
    except json.JSONDecodeError:
        return {"ok": False, "detalle": [salida[-500:], error]}
    guardar_eventos(capa, res)
    return res


def guardar_eventos(capa, res):
    """Los eventos se guardan junto al resultado: así la página puede repetir la última medición paso a paso."""
    if not VIVO["eventos"] or not res.get("carpeta"):
        return
    texto = json.dumps(VIVO["eventos"], ensure_ascii=False)
    with contextlib.suppress(OSError):
        (RAIZ / res["carpeta"] / "eventos.json").write_text(texto, encoding="utf-8")
        if res.get("ok"):
            (RAIZ / "resultados" / "demo" / f"{capa}-ultimo-eventos.json").write_text(texto, encoding="utf-8")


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
        elif u.path in ARCHIVOS_MAPA:                # mapa con zoom (demo/web-mapa)
            nombre, tipo = ARCHIVOS_MAPA[u.path]
            self._archivo(MAPA / nombre, tipo)
        elif u.path == "/clasico":                   # menú anterior, de respaldo
            self._archivo(Path(__file__).parent / "menu.html", "text/html; charset=utf-8")
        elif u.path == "/api/grabado":
            capa = parse_qs(u.query).get("capa", [""])[0]
            if capa not in CAPAS:
                return self._json({"error": "capa desconocida"}, 400)
            self._json(grabado(capa) or {"ok": False, "detalle": ["no hay resultado grabado"]})
        elif u.path == "/api/eventos":               # lo que pasa detrás de la medición en curso
            try:
                desde = max(0, int(parse_qs(u.query).get("desde", ["0"])[0]))
            except ValueError:
                desde = 0
            self._json({"id": VIVO["id"], "capa": VIVO["capa"], "corriendo": VIVO["corriendo"],
                        "eventos": VIVO["eventos"][desde:], "total": len(VIVO["eventos"])})
        elif u.path == "/api/eventos-grabados":      # los de la última medición correcta de esa capa
            capa = parse_qs(u.query).get("capa", [""])[0]
            ruta = RAIZ / "resultados" / "demo" / f"{capa}-ultimo-eventos.json"
            if capa not in CAPAS:
                return self._json({"error": "capa desconocida"}, 400)
            self._json(json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else [])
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
        webbrowser.open(f"http://127.0.0.1:{PUERTO}" + ("/mapa" if "--mapa" in sys.argv else ""))
    servidor.serve_forever()
