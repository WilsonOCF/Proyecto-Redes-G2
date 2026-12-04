# b) Servicios disponibles en cada servidor

Laboratorio construido (`compose.yml`): 20 servicios, de los cuales 18 quedan en marcha (`certs` y `estaticos` son de un solo uso, y los de captura aparecen solo al capturar).

| Servidor (contenedor) | IP | Servicios | Puertos | Imagen |
|---|---|---|---|---|
| **edge** | 10.30.0.80 (core), 10.40.0.80 (dc), 10.50.0.80 (mgmt) | Nginx 1.31.10: HTTPS con **TLS 1.3** (certificado ECDSA P-256 de la CA del laboratorio); **ALPN** `h2`/`http/1.1`; **HTTP/3** (`listen 443 quic`, cabecera `Alt-Svc`); redirección 80 → 443; balanceo L7 (`least_conn` o `round_robin`) hacia 3 backends con keep-alive; límite de tasa `limit_req` con respuesta **429**; archivos estáticos (5 MiB y página de 31 objetos); `stub_status` | 80/tcp, 443/tcp, 443/udp (core); 8081/tcp HTTP en claro y 8082/tcp con `backlog=8` (solo core, para E4/E9); 8080/tcp `/estado` (solo mgmt) | `chaski/edge:f03` (nginx:mainline + ethtool) |
| **app-1, app-2, app-3** | 10.40.0.11–13 (dc), 10.50.0.41–43 (mgmt) | API «tienda» en Go: `GET /api/productos` (JSON), `GET /api/buscar` (CPU: SHA-256 repetido), `POST /api/pedido` (escribe en PostgreSQL), `/healthz`; en mgmt, `/metrics` (Prometheus) y `POST /admin/pausa` (E9) | 8000/tcp (dc), 9100/tcp (mgmt) | `chaski/app:f02` |
| **postgres** | 10.40.0.20 | PostgreSQL 16: tablas `productos` (200 filas) y `pedidos` | 5432/tcp | `postgres:16-alpine` |
| **coredns** | 10.30.0.53 | DNS autoritativo de la zona `g2.lab` (`tienda.g2.lab → 10.30.0.80`, TTL 60) | 53/udp, 53/tcp | `chaski/coredns:f01` |
| **isp-fibra, isp-4g, isp-mala** | 10.20.x.254 (usuarios) y 10.30.0.11–13 (core) | Router IPv4 con reenvío; **NAT** (MASQUERADE, rango de puertos configurable); emulación del enlace: `netem` (retardo y pérdida, en IFB) + HTB (ancho de banda) con cola `pfifo` o `fq_codel`; conntrack | — | `chaski/isp:f03` |
| **agente-fibra, agente-4g, agente-mala** | 10.20.x.10 (usuarios), 10.50.0.21–23 (mgmt) | Generador **CHASKI** (Go): `probe`, `run`, `pagina`, modo `agente` con API de control y `/metrics` | 7000/tcp y 9100/tcp (mgmt) | `chaski/agente:f06` |
| **bench** | 10.30.0.70 | Cliente de pruebas sin NAT: curl (con HTTP/3), dig, wrk, iperf3, tcpdump | — | `chaski/bench:f01` |
| **chaski-ctl** | 10.50.0.5 | Control de los agentes: lanza un escenario en los 3 a la vez | — | `chaski/ctl:f06` |
| **prometheus** | 10.50.0.90 | Recolección de métricas cada 2 s (7 objetivos) | 9090/tcp | `prom/prometheus:v3.5.0` |
| **nginx-exporter** | mgmt | Traduce `stub_status` del edge a métricas | 9113/tcp | `nginx/nginx-prometheus-exporter:1.4.2` |
| **grafana** | 10.50.0.30 | Panel «Radiografía por capas» (solo lectura anónima) | 3000/tcp (también en 127.0.0.1 de Windows) | `grafana/grafana:12.1.0` |
| **certs** (un solo uso) | — | Crea la CA del laboratorio y el certificado del edge (ECDSA P-256) en el volumen `certs` | — | `nginx:mainline` (openssl) |
| **estaticos** (un solo uso) | — | Crea los archivos aleatorios: `5MB.bin` y la página de 1 HTML + 30 objetos de 20 KiB | — | `nginx:mainline` |

Externo (no forma parte del laboratorio): **VPS** con HTTPS, usado solo para E1 (50 pings, tracert, 10 peticiones HTTPS).
