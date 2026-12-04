# f) Docker en lugar de VMs — cómo instalar y levantar el laboratorio desde cero

El enunciado pide «VMs comprimidas, si usó». **No usamos VMs:** todo el laboratorio son contenedores Docker. En su lugar entregamos las **imágenes comprimidas** (`docker save | gzip`) y este instructivo. Un contenedor comparte el kernel del anfitrión, así que arranca en segundos y ocupa poca RAM: el laboratorio completo usa ≈ 300 MB (`resultados/f06/docker-stats-durante-carga.txt`).

## Requisitos
- Windows 10/11 con **Docker Desktop** (motor WSL2) o Linux con Docker Engine ≥ 25 y Compose v2.
- 8 GB de RAM (≥ 3 GB libres), 10 GB de disco.
- Python 3.10 o superior (solo biblioteca estándar para `lab.py`).
- Opcional: Wireshark (para abrir los pcap) y TShark.

## Las imágenes comprimidas
`python lab.py empaquetar` crea `entregables/imagenes/` con 14 archivos `.tar.gz`, ≈ 680 MB en total (03/12/2026). Las más grandes son grafana (199 MB), prometheus (123 MB) y postgres (115 MB). **No se suben a Git** (pesan demasiado; `.gitignore`): se entregan en USB o en una carpeta compartida, junto con el repositorio.

## Opción A: desde las imágenes comprimidas (sin Internet)
```powershell
cd proyecto-g2
python lab.py cargar              # docker load de entregables/imagenes/*.tar.gz
docker compose up -d --wait       # o: python lab.py up
python lab.py e0                  # 21 comprobaciones ✓/✗
```

## Opción B: construyendo las imágenes (con Internet)
```powershell
cd proyecto-g2
docker compose build              # compila CHASKI y la app en Go dentro de Docker (no hace falta instalar Go)
docker compose up -d --wait
python lab.py e0
```

## Después de cada reinicio de Windows
```powershell
docker run --rm --privileged --pid=host alpine:3.23 nsenter -t 1 -m -- modprobe tcp_bbr   # BBR para E5 (lab.py e5 lo hace solo)
python lab.py estado
```

## Comandos principales
| Comando | Qué hace |
|---|---|
| `python lab.py up` / `down` / `estado` | enciende, apaga y muestra el laboratorio |
| `python lab.py perfil 4g --perdida 0 --cola fq_codel` | cambia la emulación de un router; `perfil restaurar` vuelve a los valores de fábrica |
| `python lab.py e0` … `e9` | ejecuta un experimento completo; los datos quedan en `resultados/eN/<fecha-hora>/` |
| `python lab.py demo <capa>` | versión corta (≤ 60 s) de cada capa |
| `python demo/menu.py` | menú «Profesor, elija la capa» en http://127.0.0.1:8765 |
| `analisis\.venv\Scripts\python analisis/generar.py` | regenera todas las tablas y figuras desde `resultados/` |
| Grafana | http://127.0.0.1:3000 (panel «Radiografía por capas», solo lectura) |

## Problemas conocidos
- **Pocos GB libres de RAM:** cerrar navegadores y otras apps antes de E2, E5 y E7.
- **Git Bash convierte rutas** como `/certs/ca.crt`: usar `MSYS_NO_PATHCONV=1` o PowerShell.
- **Scripts `.sh` con CRLF** fallan dentro de los contenedores: el repositorio fuerza LF con `.gitattributes`.
