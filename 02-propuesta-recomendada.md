# 02 — Propuesta final: **CHASKI — Radiografía por capas de un servidor web bajo carga**

> **Pregunta central:** cuando llega mucho tráfico web a un servidor, **¿en qué capa del modelo TCP/IP aparece primero el problema, por qué ocurre y cómo se demuestra con paquetes reales?**

## 1. La idea en palabras sencillas

- Montamos una **mini-Internet en Docker**: una tienda online (Nginx + 3 servidores de aplicación + base de datos), un DNS y **3 "barrios" de usuarios** (fibra, 4G y red mala). Cada barrio sale por un router que emula su tipo de conexión.
- Programamos en Go nuestro propio **generador de tráfico, CHASKI**. Envía visitas con HTTP/1.1, HTTP/2 o HTTP/3 y mide **cuánto tarda cada capa** de cada visita: DNS, TCP, TLS, primer byte y transferencia.
- Con él **llevamos la red al límite, una capa a la vez** (enlace, red, transporte, seguridad y aplicación). En cada experimento **predecimos con teoría** lo que va a pasar, lo **provocamos**, lo **medimos** y lo **demostramos en Wireshark** citando el RFC correspondiente.
- **Validación con Internet real:** con mediciones hacia nuestro VPS (desde fibra de casa y desde 4G del celular) calibramos los perfiles de red simulados.
- **Bonus de 1 minuto:** demostramos que una herramienta famosa (wrk) **esconde las respuestas lentas** y CHASKI no (*coordinated omission*).

**Por qué es la mejor opción para este curso:** cerca del 90 % del proyecto es redes. Cada resultado se explica con una capa, un protocolo y su RFC, que es exactamente lo que piden los entregables a)–e).

---

## 2. Diagrama esquemático (entregable a)

```mermaid
flowchart LR
  subgraph F["net-fibra 10.20.1.0/24"]
    A1["agente-fibra<br/>CHASKI · 10.20.1.10"]
  end
  subgraph G["net-4g 10.20.2.0/24"]
    A2["agente-4g<br/>CHASKI · 10.20.2.10"]
  end
  subgraph M["net-mala 10.20.3.0/24"]
    A3["agente-mala<br/>CHASKI · 10.20.3.10"]
  end

  A1 --> R1["isp-fibra (router + NAT)<br/>netem: RTT 10 ms, 0 %, 100/50 Mbit/s"]
  A2 --> R2["isp-4g (router + NAT)<br/>netem: RTT 60 ms, 0,5 %, 20/5 Mbit/s"]
  A3 --> R3["isp-mala (router + NAT)<br/>netem: RTT 200 ms, 3 %, 2/1 Mbit/s"]

  subgraph C["net-core 10.30.0.0/24 — 'Internet'"]
    DNS["CoreDNS 10.30.0.53<br/>DNS 53/udp,tcp"]
    BENCH["bench (wrk) 10.30.0.70"]
    EDGE["edge · Nginx 10.30.0.80<br/>443/tcp TLS 1.3 H1/H2 · 443/udp QUIC H3<br/>balanceador L7 + límite de tasa"]
  end
  R1 & R2 & R3 --> C

  subgraph D["net-dc 10.40.0.0/24 — centro de datos"]
    APP1["app-1 (Go) :8000"]
    APP2["app-2 (Go) :8000"]
    APP3["app-3 (Go) :8000"]
    PG[("PostgreSQL :5432")]
  end
  EDGE -- "HTTP/1.1 keep-alive" --> APP1 & APP2 & APP3
  APP1 & APP2 & APP3 -- "PG v3 / TCP" --> PG

  subgraph O["net-mgmt 10.50.0.0/24 — gestión fuera de banda"]
    CTL["chaski-ctl"]
    PROM["Prometheus"]
    GRAF["Grafana"]
  end
  CTL -. "REST/JSON" .-> A1 & A2 & A3
  PROM -. "HTTP /metrics" .-> A1 & A2 & A3 & APP1 & EDGE
  GRAF -. "PromQL" .-> PROM

  VPS["VPS real (Contabo)<br/>solo mediciones ligeras:<br/>ping, traceroute, HTTPS"]
  CASA["Fibra de casa / 4G del celular"] -. "Internet real" .-> VPS
```

**Decisiones de diseño (para defenderlas ante el profesor):**

- **Un router por "ISP" con NAT.** Aplica netem en sus dos interfaces: la que mira al agente emula la bajada y la que mira al core emula la subida. El NAT reproduce el CGNAT de las operadoras móviles y es la base del experimento de capa de red.
- **Red de gestión aparte (`net-mgmt`).** Las métricas y el control no pasan por los enlaces emulados, así que no contaminan las mediciones.
- **CPU separada** (`cpuset`): núcleos distintos para el servidor y para los generadores.
- **VPS fuera del laboratorio.** Solo se usa para calibrar la simulación con datos reales, nunca para pruebas de carga.

### Nodos

| # | Contenedor | Rol | Redes | Límites |
|---|---|---|---|---|
| 1–3 | `agente-fibra / -4g / -mala` | Generador CHASKI | net-isp-x + mgmt | 1 CPU, 256 MB |
| 4–6 | `isp-fibra / -4g / -mala` | Router + NAT + netem | net-isp-x + core | 0,5 CPU, 64 MB |
| 7 | `coredns` | DNS de la zona `g2.lab` | core | 64 MB |
| 8 | `edge` | Nginx: TLS 1.3, H1/H2/H3, balanceo, límite de tasa, estáticos | core + dc + mgmt | 1 CPU, 256 MB |
| 9–11 | `app-1..3` | API "tienda" en Go | dc + mgmt | 0,5 CPU, 128 MB |
| 12 | `postgres` | Base de datos | dc | 512 MB |
| 13 | `bench` | wrk (para el bonus) | core | 1 CPU |
| 14–16 | `chaski-ctl`, `prometheus`, `grafana` | Control y monitoreo | mgmt | ~1 GB en total |
| (17) | `captura` | tshark junto al edge o a un router | — | opcional |

Total aproximado: 2,5–3,5 GB de RAM.

---

## 3. Servicios por servidor (entregable b)

| Servidor | Servicios | Puertos |
|---|---|---|
| **edge (Nginx ≥ 1.25)** | HTTPS con **TLS 1.3**; ALPN `h2`/`http/1.1`; **HTTP/3** (`listen 443 quic`, cabecera `Alt-Svc`); redirección desde el 80; balanceo `least_conn` hacia 3 backends; `limit_req` que responde **429**; archivos estáticos (pequeños y grandes); `stub_status` | 80/tcp, 443/tcp, 443/udp, 8080 (mgmt) |
| **app-1..3 (Go)** | `GET /api/productos` (JSON), `GET /api/buscar` (usa CPU), `POST /api/pedido` (escribe en PostgreSQL), `/metrics`, `/healthz` | 8000/tcp |
| **postgres** | Tablas de productos y pedidos | 5432/tcp |
| **coredns** | Zona `g2.lab`: `tienda.g2.lab → 10.30.0.80`, TTL configurable | 53/udp, 53/tcp |
| **isp-x** | Reenvío IP, NAT (MASQUERADE), emulación de enlace (netem/tbf), gestión de colas (pfifo vs **fq_codel**) | — |
| **agentes CHASKI** | Generación de tráfico; API de control; métricas | 7000, 9100 (mgmt) |
| **prometheus / grafana** | Series de tiempo y paneles en vivo | 9090 / 3000 |
| **VPS (externo)** | Nginx con HTTPS (certificado Let's Encrypt), destino de `ping`, `traceroute` y `mtr` | 443, ICMP |

---

## 4. Protocolos entre servidores (entregable c) y estándares (entregable d)

| Origen → Destino | Aplicación | Presentación | Transporte | Red |
|---|---|---|---|---|
| agente → coredns | DNS | — | UDP 53 (TCP si la respuesta se trunca) | IPv4 + NAT |
| agente → edge | HTTP/1.1 · HTTP/2 · HTTP/3 | TLS 1.3 + ALPN (TLS integrado en QUIC para H3) | TCP 443 · QUIC/UDP 443 | IPv4 + NAT |
| edge → app-N | HTTP/1.1 keep-alive | JSON | TCP 8000 | IPv4 |
| app-N → postgres | Protocolo frontend/backend de PostgreSQL v3 | — | TCP 5432 | IPv4 |
| ctl → agentes; Prometheus → todos | HTTP (REST, `/metrics`) | JSON / formato de exposición de Prometheus | TCP | IPv4 (mgmt) |
| laptop → VPS (calibración) | HTTPS, ICMP Echo, traceroute (UDP/ICMP con TTL creciente) | TLS 1.3 | TCP/UDP | IPv4 en Internet real |

✔ = número verificado con búsqueda web durante la investigación. El resto son RFC estables; revisar en rfc-editor.org al citar.

| Capa | Protocolo / mecanismo | Estándar | Experimento donde aparece |
|---|---|---|---|
| Aplicación | Semántica HTTP; caché | **RFC 9110** ✔, **9111** ✔ | E7, E8 |
| | HTTP/1.1 · HTTP/2 · HTTP/3 | **RFC 9112** ✔ · **9113** ✔ · **9114** ✔ | E7 |
| | HPACK · QPACK | RFC 7541 · **RFC 9204** ✔ | E7 |
| | Alt-Svc · código 429 | RFC 7838 · RFC 6585 | E0, E8 |
| | DNS | RFC 1034 / 1035 | E0, E6 |
| | PostgreSQL v3 · métricas de Prometheus | Documentación oficial (no son RFC) | — |
| Presentación | TLS 1.3 · ALPN · X.509 · JSON | **RFC 8446** ✔ · RFC 7301 · RFC 5280 · RFC 8259 | E6 |
| Transporte | TCP (handshake, TIME_WAIT) | **RFC 9293** ✔ | E4 |
| | Temporizador de retransmisión (RTO inicial de 1 s) | RFC 6298 | E4, E5 |
| | Control de congestión · CUBIC | RFC 5681 · **RFC 9438** ✔ | E5 |
| | UDP · QUIC · QUIC-TLS · pérdidas en QUIC | RFC 768 · **RFC 9000** ✔ · RFC 9001 · RFC 9002 | E6, E7 |
| Red | IPv4 · ICMP · direcciones privadas | RFC 791 · RFC 792 · RFC 1918 | E0, E1 |
| | NAT · comportamiento NAT para TCP y UDP · CGN | RFC 3022 · RFC 5382 / RFC 4787 · RFC 6888 | E3 |
| Enlace / colas | Ethernet y bridges virtuales; CoDel / FQ-CoDel | IEEE 802.3 / 802.1D; RFC 8289 / RFC 8290 | E2 |

---

## 5. CHASKI (el generador), versión enfocada en redes

Está escrito en **Go**: es fácil de aprender, maneja miles de conexiones simultáneas y trae en su biblioteca estándar las piezas de red que necesitamos.

| Función | Para qué sirve en redes | Cómo |
|---|---|---|
| **Elegir el protocolo**: H1, H2 o H3 | Comparar TCP frente a QUIC y HTTP/1.1 frente a 2 y 3 | `net/http` (`Transport.Protocols`, Go ≥ 1.24) y `quic-go` (`http3.Transport`) |
| **Elegir el tipo de conexión**: nueva por petición, reutilizada o una por usuario | Provocar handshakes, TIME_WAIT y agotamiento de puertos | Configuración del Transport |
| **Desglose por capa** de cada petición | Ver cuánto pesa cada capa: DNS, TCP, TLS, primer byte, transferencia | `net/http/httptrace` |
| **Clasificar los errores** (timeout de conexión, `connection refused`, "no se puede asignar la dirección", reset, 429, 5xx) | Cada tipo de error apunta a una capa distinta | Análisis de los errores de Go |
| **Carga en modelo abierto**: tasa constante, Poisson o pico repentino | Las visitas llegan como en Internet, sin esperar a las anteriores | Planificador con instantes teóricos |
| **Medir desde el instante planificado** con histogramas HDR | No esconder las respuestas lentas (base del bonus E9) | `hdrhistogram-go` |
| **Archivo de claves TLS** | Descifrar HTTP/2 y HTTP/3 en Wireshark | `tls.Config.KeyLogWriter` |
| **Métricas en vivo** | Paneles de Grafana | `prometheus/client_golang` |

**Escenario de ejemplo:**

```yaml
objetivo: https://tienda.g2.lab
protocolo: h2            # h1 | h2 | h3
conexion: nueva          # nueva | reutilizar
carga: {modelo: poisson, tasa: 300}   # o: constante | pico {base, max, duracion}
mezcla: {estatico: 0.7, productos: 0.2, buscar: 0.07, pedido: 0.03}
duracion: 60s
agentes: [fibra, 4g, mala]
```

---

## 6. Protocolo de pruebas por capas (entregable e)

Todos los experimentos siguen el mismo método: **1) predicción teórica → 2) provocar → 3) medir con CHASKI y Grafana → 4) evidencia en paquetes o comandos → 5) explicar con el RFC → 6) mitigar y volver a medir.**

| ID | Capa | Qué rompemos | Predicción teórica | Evidencia (Wireshark / comandos) | Mitigación | Criterio de éxito |
|---|---|---|---|---|---|---|
| **E0** | Todas | Nada: verificación funcional | DNS, TLS 1.3, H1/H2/H3 y balanceo funcionan | `dig`, `curl -v`, `chaski probe --h3`; Wireshark: SYN/SYN-ACK/ACK, ClientHello con TLS 1.3, QUIC Initial | — | 100 % de la lista en verde |
| **E1** | Red (Internet real) | Nada: **calibración** con el VPS | Los perfiles de 4G y fibra se parecen a los reales | `ping`, `mtr` y `traceroute` al VPS desde fibra y desde 4G; descarga HTTPS ligera | Ajustar netem con esos datos | RTT del perfil a ±15 % del medido; `traceroute` explicado salto a salto |
| **E2** | Enlace / colas | Saturar el enlace del 4G (20 Mbit/s) descargando archivos grandes | Con el enlace lleno, la cola del router crece y **la latencia de las peticiones pequeñas se dispara** aunque el servidor esté libre (*bufferbloat*) | `tc -s qdisc` (cola y descartes); RTT con y sin carga; CPU del servidor baja | Cambiar la cola del router a **fq_codel** | La latencia bajo carga aumenta ≥ 5× con pfifo y baja de forma significativa con fq_codel |
| **E3** | Red (NAT) | Muchos usuarios detrás de un solo router con NAT y conexiones nuevas, con el rango de puertos del NAT reducido (p. ej. 1000) | Puertos del NAT ÷ tiempo de vida de cada traducción = **tope de conexiones nuevas por segundo**. Al superarlo, los SYN no salen | Tabla de conexiones del NAT (`conntrack -C`), SYN sin respuesta en Wireshark, errores de conexión en CHASKI | Reutilizar conexiones (keep-alive / HTTP/2) o ampliar el rango de puertos | Tope medido a ±20 % del calculado; el fallo desaparece al reutilizar conexiones |
| **E4** | Transporte (TCP) | **(a)** Una conexión nueva por petición desde un solo cliente. **(b)** Cola de aceptación pequeña en el servidor | **(a)** Quien cierra primero la conexión queda en TIME_WAIT (RFC 9293), así que CHASKI cierra activamente. ≈ 28 232 puertos efímeros ÷ 60 s de TIME_WAIT ≈ **470 conexiones nuevas por segundo** como máximo hacia el mismo destino; después aparece el error "no se puede asignar la dirección". Si cierra el servidor, el TIME_WAIT se acumula del lado del servidor: también se muestra. **(b)** Los SYN descartados se retransmiten a 1 s y 3 s (RTO inicial = 1 s, RFC 6298), así que **la latencia muestra escalones en ~1 s y ~3 s** | `ss -s` y `ss -tan state time-wait`; `nstat` (ListenOverflows / ListenDrops); en Wireshark, `tcp.analysis.retransmission` sobre SYN; histograma con picos en 1 s y 3 s | keep-alive; ajustar `somaxconn` y el backlog | Tope a ±15 % de 470/s; escalones visibles en el histograma |
| **E5** | Transporte (control de congestión) | Red mala con 3 % de pérdida y descarga de 5 MB | Cada pérdida hace que **CUBIC reduzca la ventana de congestión**, y el throughput cae muy por debajo del ancho de banda nominal | Wireshark: retransmisiones, ACK duplicados, gráfico de Stevens/tcptrace; `ss -ti` (cwnd, rtt, retrans) | Comparar con 0 % de pérdida (y BBR si el kernel lo trae) | Throughput con pérdida < 50 % del nominal; caídas de cwnd visibles |
| **E6** | Presentación (TLS) + DNS | Cada visita con conexión nueva vs reutilizada, en red mala (RTT de 200 ms) | En frío: **DNS (1 RTT) + TCP (1) + TLS 1.3 (1) + HTTP (1) ≈ 4 RTT ≈ 800 ms**. Con QUIC, transporte y TLS van en un solo handshake: **≈ 3 RTT ≈ 600 ms**. Con conexión reutilizada: ≈ 1 RTT | Barras por capa de CHASKI; Wireshark: ClientHello/ServerHello frente a QUIC Initial/Handshake | Keep-alive, reanudación TLS, TTL de DNS mayor | Cada componente medido a ±20 % de la predicción |
| **E7** | Aplicación (HTTP) | Página con 1 HTML + 30 objetos con HTTP/1.1 (6 conexiones), HTTP/2 (1 conexión) y HTTP/3; en LAN, 4G y red mala | Sin pérdida, H2 ≈ H3. Con pérdida, **H2 sufre bloqueo de cabeza de línea (HOL)** en TCP, porque un paquete perdido frena todos los objetos, y **H3 no**, porque QUIC tiene streams independientes | Wireshark con HTTP/2 y HTTP/3 descifrados: streams detenidos frente a streams que siguen avanzando | — | Hipótesis aceptada o rechazada con 10 repeticiones e intervalo de confianza del 95 % (rechazar también es un resultado válido) |
| **E8** | Aplicación (servicio) | Pico repentino ×3 de la capacidad del servidor durante 20 s | Sin protección: colas, timeouts y errores 5xx. Con límite de tasa: el exceso recibe **429** rápido y los usuarios atendidos siguen bien. El balanceo `least_conn` reparte mejor que `round_robin` | Grafana: p99, 429, 5xx, CPU por backend; Wireshark: respuestas 429 | `limit_req`; pasar de 1 a 3 backends | Con límite: p99 de los atendidos < 300 ms y 5xx < 1 % |
| **E9** | Bonus (medición) | Pausa de los backends 1 s cada 10 s, a 200 visitas por segundo | wrk reporta un p99 de pocos ms (esconde las lentas); CHASKI reporta ≈ 0,9 s | Pantalla dividida wrk vs CHASKI | — | Diferencia ≥ 10× entre ambos |

**Prioridad:** E0, E2, E5, E6 y E7 forman el **mínimo funcional** (cubren enlace, transporte, presentación y aplicación). E3, E4, E8 y E1 se agregan después. E9 es el bonus.

**Valores a confirmar el día 1** (dependen del kernel de Docker Desktop): el rango de puertos efímeros (`sysctl net.ipv4.ip_local_port_range`), si `fq_codel` y `tcp_bbr` están disponibles, y los tiempos de conntrack. Las predicciones se ajustan a lo que se mida; **predecir, medir y explicar la diferencia** también es parte del trabajo.

---

## 7. Guion de la demo final: "Profesor, elija la capa" (12–15 min)

| Min | Qué pasa |
|---|---|
| 0–1 | Pregunta inicial: *"Cuando un servidor se cae por exceso de visitas, ¿se cae el servidor… o se cae la red? ¿En qué capa?"* |
| 1–3 | Esquema real en pantalla; `docker compose ps`; `dig`; `curl -v` con TLS 1.3, ALPN y `Alt-Svc: h3`; **traceroute real a nuestro VPS** frente al perfil 4G simulado (E1) |
| 3–4 | Grafana en vivo: los 3 barrios al mismo tiempo, con barras de tiempo por capa (DNS/TCP/TLS/HTTP). *"La red mala no hace más lento al servidor: multiplica los RTT en cada capa."* |
| 4–11 | **Momento wow:** en pantalla hay un **menú con 5 botones** (Enlace · Red · Transporte · Seguridad · Aplicación). **El profesor elige 2 o 3 botones.** En cada uno: (1) escribimos la predicción en la pizarra, por ejemplo *"470 conexiones/s"* o *"escalones a 1 s y 3 s"*; (2) lanzamos el escenario; (3) Grafana muestra el quiebre; (4) Wireshark muestra **el paquete exacto** donde falla; (5) aplicamos la mitigación y se recupera |
| 11–12 | Bonus: *"La herramienta famosa miente"*, con wrk frente a CHASKI (E9) |
| 12–14 | Tabla resumen: capa → síntoma → evidencia → RFC → mitigación |
| 14–15 | Conclusión y preguntas |

**Plan B:** video grabado de cada botón, resultados guardados en `resultados/` y una segunda laptop con todo ya levantado.

---

## 8. Ruta de aprendizaje (≈ 20 h por persona)

| Tema | Recurso | Horas |
|---|---|---|
| Go básico y concurrencia | *A Tour of Go* + *Go by Example* | 8 (A, B) |
| Docker: redes, IP fijas, `cap_add`, `sysctls`, `cpuset` | Documentación de Docker Compose | 3 (C) |
| Linux networking: `ip route`, `iptables` NAT, `conntrack`, `tc` netem/tbf/fq_codel, `ss`, `nstat` | Páginas `man` + práctica guiada con IA | 5 (B, C) |
| TCP a fondo: handshake, TIME_WAIT, RTO, cwnd, CUBIC | RFC 9293 (secciones 3.5–3.8), RFC 6298, RFC 5681 | 4 (B, todos) |
| TLS 1.3 y QUIC | RFC 8446 §2 (resumen del handshake), RFC 9000 §1–7 | 3 (B) |
| HTTP/1.1, /2, /3 y bloqueo HOL | RFC 9113 §5, RFC 9114 §1–2, artículo de APNIC sobre HOL | 2 (todos) |
| Wireshark: filtros `tcp.analysis.*`, `tls`, `quic`, `http2`, `http3`; descifrado con archivo de claves; gráficos de Stevens | Documentación de Wireshark | 3 (B, D) |
| Nginx: TLS, HTTP/3, `upstream`, `limit_req` | nginx.org | 2 (C) |
| Prometheus + Grafana | Documentación oficial | 3 (D) |

**Regla:** cada integrante debe poder explicar **sin ayuda** su capa, con su predicción, su evidencia y su RFC. El profesor preguntará.

---

## 9. Riesgos y planes B

| Riesgo | Mitigación |
|---|---|
| netem no funciona en Docker Desktop/WSL2 (el kernel 6.18 trae `sch_netem` como módulo, pero hay un bug reportado en esa versión) | Probarlo **el primer día**. Plan B: VM Ubuntu con Docker Engine (6 GB) |
| La imagen oficial de Nginx no trae HTTP/3 | `nginx -V` el primer día. Plan B: Caddy |
| `fq_codel`, `bbr` o `conntrack` no disponibles en el kernel | Verificar el primer día; si falta, se omite esa mitigación y se explica en teoría |
| El generador y el servidor compiten por CPU | `cpuset`; vigilar la CPU del agente; variante con 2 laptops |
| El proveedor del VPS interpreta el tráfico como abuso | Solo mediciones ligeras (ping, traceroute, pocas peticiones). **Nunca pruebas de carga contra el VPS** |
| Falta de tiempo | Mínimo funcional cerrado al 04/12 (E0, E2, E5, E6, E7) |

## 10. Correspondencia con los entregables

| Entregable | Dónde |
|---|---|
| a) Diagrama | §2 |
| b) Servicios | §3 |
| c) Protocolos | §4 (primera tabla) |
| d) Estándares | §4 (segunda tabla) |
| e) Protocolo de pruebas | §6 |
| f) VMs | Se usa Docker: se entregan `docker-compose.yml`, Dockerfiles e imágenes exportadas (`docker save \| gzip`). Si se activa el plan B, la VM se entrega en `.ova` |

## 11. Fuentes técnicas

- wrk2 y *coordinated omission*: https://github.com/giltene/wrk2
- Nginx HTTP/3: https://nginx.org/docs/http/ngx_http_v3_module.html · https://quic.nginx.org/readme.html
- Go `Transport.Protocols`: https://go.dev/src/net/http/http.go · quic-go: https://pkg.go.dev/github.com/quic-go/quic-go/http3
- RFC de HTTP: https://developer.mozilla.org/en-US/docs/Web/HTTP/Resources_and_specifications · RFC 9438: https://www.rfc-editor.org/rfc/rfc9438.html
- Bloqueo HOL en HTTP/2 vs HTTP/3: https://blog.apnic.net/2022/11/30/http-3-and-quic-prioritization-and-head-of-line-blocking/
- netem en WSL2: https://learn.microsoft.com/en-us/answers/questions/48142/wsl2-qdisc-netem-support · bug en 6.18: https://lkml.iu.edu/2511.2/04729.html
