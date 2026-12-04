# F02 — App tienda, PostgreSQL y balanceo

**Objetivo:** tres backends reales en Go detrás del edge.

## Tareas
1. `db/`: PostgreSQL con tablas `productos` (≈200 filas) y `pedidos`. Configuración ligera (shared_buffers bajo).
2. `app/` en Go (solo biblioteca estándar + driver de Postgres + prometheus client):
   - `GET /api/productos` → JSON (≈2 KB)
   - `GET /api/buscar?q=` → gasta CPU de forma **controlada y configurable** (variable de entorno). Calibra para que **un backend con 0,5 CPU sature cerca de 100 peticiones/s**: así E8 se puede provocar desde los agentes sin saturar antes la red.
   - `POST /api/pedido` → INSERT en PostgreSQL (pool pequeño, tiempo máximo)
   - `/healthz`, `/metrics` (en mgmt), cabecera `X-Backend: app-N`
   - `POST /admin/pausa` (solo mgmt): congela las respuestas 1 s cada 10 s durante T segundos. Las tres apps deben alinearse al mismo reloj (p. ej. segundo múltiplo de 10). Se usa en E9; es más preciso que `docker pause`.
3. Edge: `least_conn` conmutable con `round_robin` (dos archivos de upstream, se elige con `lab.py` o variable), keepalive hacia backends, log de acceso con `$upstream_addr`, `$request_time`, `$status`, `$server_protocol`.
4. `limit_req` preparado pero **desactivado** por defecto.

## Trampas
- `limit_req` responde 503 por defecto: usar `limit_req_status 429`.
- Todos los usuarios de un ISP llegan con **la misma IP** por el NAT. Si la zona usa `$binary_remote_addr`, un barrio entero comparte límite. Para E8 usa una clave global (`$server_name`); menciona el efecto por IP como hallazgo sobre CGNAT.

## Criterio de aceptación
30 peticiones a `/api/productos` repartidas entre los 3 `X-Backend`; un pedido insertado visible en la BD; capacidad aproximada de un backend medida con wrk y anotada en `ESTADO.md`.
