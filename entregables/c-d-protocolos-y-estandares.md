# c) Protocolo de comunicación entre servidores y d) estándares de cada protocolo

## c) Quién habla con quién y con qué protocolo

| Origen → Destino | Servicio | Aplicación | Presentación / seguridad | Transporte | Red |
|---|---|---|---|---|---|
| agente → coredns | resolver `tienda.g2.lab` | DNS | — | UDP 53 (TCP 53 si la respuesta se trunca) | IPv4, NAT en el router ISP |
| agente → edge | tienda web | HTTP/1.1 · HTTP/2 · HTTP/3 | TLS 1.3 + ALPN (en HTTP/3, TLS va dentro de QUIC) | TCP 443 · QUIC sobre UDP 443 | IPv4, NAT en el router ISP |
| bench → edge | pruebas sin NAT (E4, E9) | HTTP/1.1 en claro | — | TCP 8081 / 8082 | IPv4 |
| edge → app-N | API de la tienda (proxy inverso) | HTTP/1.1 con keep-alive | JSON | TCP 8000 | IPv4 (net-dc) |
| app-N → postgres | consultas y pedidos | protocolo frontend/backend de PostgreSQL v3 | — | TCP 5432 | IPv4 (net-dc) |
| chaski-ctl → agentes | lanzar escenarios | HTTP (REST) | JSON | TCP 7000 | IPv4 (net-mgmt) |
| prometheus → agentes, apps, exporter | métricas | HTTP `GET /metrics` | formato de exposición de Prometheus (texto) | TCP 9100 / 9113 | IPv4 (net-mgmt) |
| grafana → prometheus | paneles | HTTP (PromQL) | JSON | TCP 9090 | IPv4 (net-mgmt) |
| laptop → VPS (E1) | calibración | ICMP Echo; traceroute; HTTPS | TLS 1.3 | ICMP · UDP/ICMP (TTL) · TCP 443 | IPv4 en Internet real |

## d) Estándar de cada protocolo

| Capa | Protocolo / mecanismo | Estándar | Dónde se ve en el proyecto |
|---|---|---|---|
| Aplicación | Semántica HTTP (métodos, códigos) | RFC 9110 | todas las peticiones; 5xx en E8 |
| Aplicación | HTTP/1.1 | RFC 9112 | E4, E7, E9 |
| Aplicación | HTTP/2 | RFC 9113 | E6, E7, E8 |
| Aplicación | HTTP/3 | RFC 9114 | E6, E7 |
| Aplicación | HPACK (cabeceras H2) · QPACK (cabeceras H3) | RFC 7541 · RFC 9204 | E7 |
| Aplicación | Alt-Svc (anuncio de HTTP/3) | RFC 7838 | E0 |
| Aplicación | Código 429 Too Many Requests | RFC 6585 §4 | E8 |
| Aplicación | DNS | RFC 1034 · RFC 1035 | E0, E6 |
| Aplicación | PostgreSQL v3 · formato de Prometheus | documentación oficial (no son RFC) | E0 (pedido en la BD), F06 |
| Presentación | TLS 1.3 | RFC 8446 | E0, E6 |
| Presentación | ALPN | RFC 7301 | E0 |
| Presentación | Certificados X.509 | RFC 5280 | F01 |
| Presentación | JSON | RFC 8259 | API de la tienda |
| Transporte | TCP (handshake, cierre, TIME_WAIT) | RFC 9293 | E4, E6 |
| Transporte | Temporizador de retransmisión (RTO inicial de 1 s) | RFC 6298 | E4b, E5 |
| Transporte | Control de congestión · CUBIC | RFC 5681 · RFC 9438 | E5 |
| Transporte | SACK | RFC 2018 | E5 (pcap) |
| Transporte | Reutilizar TIME_WAIT con marcas de tiempo | RFC 6191 | E4 |
| Transporte | Puertos efímeros | RFC 6335 | E4 |
| Transporte | UDP | RFC 768 | DNS, QUIC |
| Transporte | QUIC · QUIC con TLS · pérdida y congestión en QUIC | RFC 9000 · RFC 9001 · RFC 9002 | E6, E7 |
| Red | IPv4 · ICMP | RFC 791 · RFC 792 | E0, E1, E2 |
| Red | Direcciones privadas | RFC 1918 | toda la topología |
| Red | NAT · NAT para TCP · NAT para UDP · CGN | RFC 3022 · RFC 5382 · RFC 4787 · RFC 6888 | E3 |
| Enlace / colas | Recomendaciones de AQM · CoDel · FQ-CoDel | RFC 7567 · RFC 8289 · RFC 8290 | E2 |
| Enlace | Ethernet y puentes (bridges de Docker) | IEEE 802.3 · IEEE 802.1D | toda la topología |

Nota: BBR (E5) no es un RFC; su especificación es un borrador del IETF (grupo CCWG). La fórmula de Mathis viene de Mathis *et al.*, ACM CCR 27(3), 1997.

**Pendiente antes de la entrega:** abrir cada número en rfc-editor.org y confirmar el título (tarea del grupo; no se hizo una búsqueda web desde el laboratorio).
