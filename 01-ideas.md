# 01 — Estado del arte e ideas de proyecto (G2: Generador de tráfico web para probar servidor)

> **DECISIÓN FINAL (26/11/2026):** como el curso es de redes, se eligió la versión **"CHASKI — Radiografía por capas"**. Usa la misma base técnica de la idea A, pero cambia la pregunta central: *¿en qué capa del modelo TCP/IP se rompe el servidor bajo carga y cómo se demuestra con paquetes?* Hay un experimento por capa (enlace, red/NAT, transporte, TLS, HTTP), calibración con un VPS real y, como bonus, la demostración de *coordinated omission*. Salen la estadística avanzada (Hurst, KS) y la teoría de colas. El detalle está en `02-propuesta-recomendada.md`. Este archivo se conserva como registro del análisis de alternativas.

## 0. Suposiciones

- Equipo de 5 personas (si son 4, se fusionan los roles D y E; ver `05-plan-actividades.md`). Unas 30–40 h por persona entre el 27/11 y el 11/12/2026, unas 160–180 h en total.
- Laptops con Windows 11, 16 GB de RAM, sin GPU y con Docker Desktop sobre WSL2. En la laptop donde se preparó esto, el kernel de WSL2 es el **6.18.33** y trae `CONFIG_NET_SCH_NETEM=m`, `CONFIG_NET_SCH_TBF=m`, `CONFIG_NET_SCH_HTB=m` y `CONFIG_IFB=m`. Es decir, netem existe como módulo. Todavía hay que probarlo dentro de un contenedor (ver riesgos).
- Todo se ejecuta en un **laboratorio cerrado**: el generador solo apunta a servidores nuestros, levantados en Docker en nuestras propias máquinas.
- Hay que evitar solaparse con otros grupos: G7 hace balanceo SDN con Mininet, G10 QoS con jitter/pérdida y G12 firewall/DMZ con ataques. Para nosotros, netem y el rate limiting son **herramientas**, no el tema central.

---

## 1. Estado del arte (resumen para el artículo)

### 1.1 Herramientas existentes

| Herramienta | Lenguaje / motor | Modelo de carga | Protocolos | Fortaleza | Debilidad relevante |
|---|---|---|---|---|---|
| **ab / JMeter** | C / Java (hilos) | Cerrado (N usuarios concurrentes) | HTTP/1.1 (JMeter: plugins) | Clásicas, muy conocidas | Modelo cerrado; JMeter consume mucha memoria por hilo |
| **wrk** | C, epoll, scripts Lua | Cerrado (N conexiones fijas) | HTTP/1.1 | Muy eficiente | Sufre *coordinated omission*: subestima la cola de latencia |
| **wrk2** (Gil Tene) | C, fork de wrk | **Abierto**, tasa constante `-R` | HTTP/1.1 | Mide desde el instante *planificado* y usa HdrHistogram | Solo tasa constante, sin modelos estocásticos ni HTTP/2/3 |
| **k6** (Grafana) | Go, scripts JS | Abierto (`constant-arrival-rate`) y cerrado | HTTP/1.1, HTTP/2 (HTTP/3 no nativo a la fecha de consulta) | Buena ergonomía, se integra con Grafana | Llegadas deterministas o por rampas, no Poisson ni autosimilares |
| **Locust** | Python (gevent) | Cerrado (usuarios con `wait_time`), distribuido maestro/worker | HTTP/1.1 | Escenarios en Python, UI web | El GIL limita el rendimiento por worker; modelo cerrado |
| **Gatling** | Scala/Java/Kotlin/JS sobre Netty | Abierto y cerrado (*injection profiles*) | HTTP/1.1, HTTP/2 | Reportes HTML muy buenos | JVM pesada en una laptop |
| **Tsung** | Erlang | Sesiones probabilísticas con *think time*, distribuido | HTTP, WebSocket, XMPP, LDAP, BD | Pionero en carga distribuida multiprotocolo | Proyecto poco activo |
| **Vegeta** | Go | Abierto (tasa constante) | HTTP/1.1, HTTP/2 | Simple y preciso | Sin sesiones ni modelos realistas |
| **h2load** (nghttp2) | C | Cerrado/tasa | HTTP/1.1, HTTP/2, **HTTP/3** si se compila con ngtcp2 | Referencia para comparar versiones de HTTP | Benchmark puro, no modela usuarios |
| **D-ITG** | C++ | Distribuciones estocásticas de IDT y tamaño de paquete | Nivel de paquete (TCP/UDP/ICMP…) | Base académica (Botta et al., 2012) | Trabaja en L3/L4, no en sesiones HTTP |
| **TRex** (Cisco) | C++ con DPDK | Stateful/stateless L2–L7 | Muchos | Decenas de Gbps | Necesita NICs compatibles con DPDK; no es práctico en una laptop |
| **iperf3** | C | Flujo masivo | TCP/UDP | Línea base de capacidad de la red | No genera HTTP |

**Hueco que nadie cubre a la vez:** ninguna de estas herramientas combina (1) un modelo **abierto** con llegadas **estocásticas realistas** (Poisson para sesiones; ON/OFF de cola pesada para ráfagas), (2) medición **libre de coordinated omission**, (3) **HTTP/1.1, HTTP/2 y HTTP/3** con desglose de tiempos por capa (DNS → TCP → TLS → TTFB → transferencia) y (4) **perfiles de red emulados por generador**. Ese hueco es el aporte del proyecto.

### 1.2 Modelos de tráfico

- **Poisson (llegadas exponenciales):** adecuado para la **llegada de sesiones** iniciadas por usuarios humanos. Paxson y Floyd mostraron que las llegadas de sesiones de usuario se ajustan bien a Poisson, pero que el tráfico dentro de las sesiones es mucho más a ráfagas de lo que ese modelo predice.
- **Autosimilaridad y cola pesada:** el tráfico web es autosimilar, con parámetro de Hurst H ≈ 0,7–0,9 (Poisson tiene H = 0,5). Crovella y Bestavros lo atribuyen a la distribución de cola pesada de los tamaños de archivo y de los tiempos de inactividad. Una forma práctica de generarlo es **superponer fuentes ON/OFF con periodos Pareto** (1 < α < 2).
- **MMPP / ON-OFF de Markov:** modela ráfagas con pocos parámetros.
- **Popularidad Zipf y tamaños Pareto:** el modelo SURGE (Barford y Crovella) caracteriza el tamaño de los archivos, la popularidad, los objetos embebidos, la localidad temporal y los tiempos OFF de los usuarios.
- **Flash crowd:** subida brusca de la tasa (×10 en pocos segundos) por un evento legítimo. No es un ataque.
- **Abierto vs. cerrado (Schroeder et al., NSDI 2006):** en un sistema **cerrado**, cada usuario espera su respuesta antes de enviar la siguiente petición, así que el servidor lento se "autoprotege". En uno **abierto**, las llegadas no dependen de las respuestas. A la misma carga, el tiempo de respuesta medio del modelo abierto puede ser **un orden de magnitud mayor**. Internet se comporta como un sistema abierto o parcialmente abierto, y aun así casi todas las herramientas usan el modelo cerrado.

### 1.3 Coordinated omission (CO)

Término acuñado por Gil Tene. Si el generador solo envía la siguiente petición cuando llega la anterior (wrk, ab, JMeter), una pausa del servidor de 2 s produce **una sola** muestra lenta, cuando en un sistema abierto **todas** las peticiones que debían salir durante esos 2 s también se habrían retrasado. Como resultado, el p99 reportado puede ser 100–1000 veces menor que el real. **Corrección:** planificar cada petición en un instante teórico t₀ y medir `latencia = t_respuesta − t₀`, no `t_respuesta − t_envío_real`. Así lo hace wrk2, y además guarda los valores en HdrHistogram.

### 1.4 Métricas

- **Throughput** (peticiones/s y goodput en bytes/s), **tasa de error por clase** (timeout, conexión rechazada, 429, 5xx) y **latencia por percentiles** (p50, p90, p99, p99.9, máximo).
- Los percentiles **no se promedian**. Si hay varios generadores, se fusionan sus histogramas, lo que con HdrHistogram es exacto. Promediar los p99 de cada generador es un error frecuente.
- **Saturación** (método USE: utilización, saturación, errores): CPU del contenedor, peticiones en vuelo, cola del proxy.
- **Ley de Little** (L = λ·W): sirve para comprobar la coherencia de las mediciones.
- **Rodilla de la curva** latencia vs. carga: es el punto de quiebre o capacidad sostenible bajo un SLO, por ejemplo p99 < 300 ms con errores < 1 %.

### 1.5 Emulación de red

- **tc/netem (Linux):** retardo con jitter y distribución, pérdida (incluido el modelo Gilbert-Elliott para pérdida en ráfagas), duplicación, reordenamiento y límite de tasa. Funciona en **egress**. Para **ingress** se redirige el tráfico a una interfaz **IFB**. Para limitar el ancho de banda con más precisión se usa `tbf` o `htb`.
- **Mininet:** usa netem por debajo (TCLink). Encaja con SDN, pero G7 ya trabaja con Mininet.
- **NS-3:** simulación de eventos discretos. Incluye un modelo de tráfico HTTP 3GPP, y QUIC solo está disponible mediante módulos externos. Simula, pero no prueba un servidor real, y el tema pide justamente probar un servidor.

---

## 2. Ideas descartadas por demasiado simples o por no encajar

| Idea | Por qué se descarta |
|---|---|
| Correr JMeter o Locust contra Apache y graficar | Es justo lo que el profesor no quiere: no hay ingeniería propia |
| Script con `ab` o `curl` en bucle | Modelo cerrado, sufre CO y no tiene valor de investigación |
| Simulación pura en NS-3 de clientes y servidor HTTP | No prueba un servidor real y el modelo HTTP de NS-3 está muy simplificado |
| Generador de paquetes con TRex o pktgen | Requiere DPDK y NICs dedicadas; trabaja en L2–L4, no en "tráfico web" |
| Laboratorio de DoS (SYN flood, Slowloris) | Se solapa con G12 (firewall/DMZ con ataques) y plantea riesgo ético. Solo incluimos *flash crowd* legítimo con rate limiting |

---

## 3. Cuatro ideas con distinto nivel de reto

### Idea A — **CHASKI**: generador propio de modelo abierto, multiprotocolo y consciente de la red ⭐ (recomendada)

**Descripción.** Un generador escrito por el grupo en **Go**. Es de **modelo abierto**, genera llegadas **Poisson, ON/OFF Pareto (autosimilar) y flash crowd** y mide **sin coordinated omission**. Habla **HTTP/1.1, HTTP/2 y HTTP/3 (QUIC)** y desglosa el tiempo de cada petición por capa (DNS, TCP, TLS, TTFB, transferencia). Corre como **3 agentes distribuidos**, cada uno detrás de un perfil de red emulado con netem: *fibra*, *4G* y *red mala*. Ataca un servidor web propio en contenedores (Nginx con TLS 1.3/H2/H3 como balanceador, 3 backends y PostgreSQL) con límites de CPU y RAM. Tiene un **modo adaptativo** que busca la capacidad máxima bajo un SLO, y un dashboard en vivo con Prometheus y Grafana. Sus resultados se validan contra wrk, wrk2, k6 y h2load.

**Arquitectura.**
```
[chaski-ctl] --(REST/JSON)--> [agente-fibra]  [agente-4g]  [agente-mala]   (netem en cada uno)
                                     \             |            /
                         DNS (CoreDNS) + HTTPS (TCP 443) / QUIC (UDP 443)
                                                   v
                              [edge Nginx: TLS 1.3, H1/H2/H3, LB, rate limit]
                                     /             |            \
                                 [app-1]        [app-2]       [app-3]  --(TCP 5432)--> [PostgreSQL]
             Prometheus <-- /metrics de agentes, apps y nginx-exporter --> Grafana
```

**Tecnologías y lenguaje.** **Go**. Comparado con Rust tiene una curva de aprendizaje mucho más corta, lo que importa con dos semanas de plazo. Las goroutines dan concurrencia masiva (miles de peticiones en vuelo con poca RAM) sin lidiar con async ni lifetimes. La biblioteca estándar trae `net/http` con HTTP/2, y desde Go 1.24 `Transport.Protocols` permite forzar HTTP/1.1 o HTTP/2. También trae `net/http/httptrace`, que da los tiempos DNS/TCP/TLS/TTFB, y `crypto/tls` con TLS 1.3 y `KeyLogWriter` para descifrar en Wireshark. Fuera de la estándar, **quic-go** aporta el cliente HTTP/3 (`http3.Transport`), y existen `hdrhistogram-go` y `prometheus/client_golang`. k6, Vegeta y Caddy están escritos en Go, así que el lenguaje está probado para este uso. Python pierde por el GIL y por su precisión de planificación, que importa para medir sin CO. El análisis estadístico (KS, Hurst, gráficas) sí se hace en **Python** (pandas, scipy, matplotlib).

**Demo en vivo.** Topología funcionando; Wireshark con HTTP/2 y QUIC descifrados; Grafana con los 3 perfiles de red en paralelo; "la mentira de las herramientas" (wrk frente a CHASKI ante una pausa del servidor); el buscador de capacidad trazando la curva de rodilla; escalado de 1 a 3 backends; flash crowd con y sin rate limiting.

**Qué aprendemos de redes.** El handshake TCP (3 vías) y el control de congestión (CUBIC); TLS 1.3 en 1-RTT, ALPN y certificados X.509; QUIC (handshake combinado transporte+criptografía, streams independientes sin bloqueo HOL de TCP, UDP); diferencias entre HTTP/1.1, HTTP/2 y HTTP/3 (multiplexación, HPACK/QPACK); DNS; balanceo L7; rate limiting con 429; efecto de RTT, jitter, pérdida y ancho de banda; teoría de colas (Little, rodilla de la curva); naturaleza autosimilar del tráfico.

**Riesgos y mitigación.**
- **netem dentro de Docker Desktop/WSL2.** El módulo existe, pero hay que probar `tc` con `NET_ADMIN` el **primer día**. Hubo además un bug reportado de netem en kernels 6.18, así que hay que verificar que el retardo medido con `ping` coincida con el configurado. *Plan B:* VM Ubuntu Server en VirtualBox/Hyper-V con Docker Engine (4–6 GB). *Plan C:* Linux en una laptop con USB live o arranque dual.
- **HTTP/3 en Nginx:** el módulo `ngx_http_v3_module` es experimental. Hay que verificar `nginx -V | grep http_v3` en la imagen oficial. *Plan B:* Caddy como edge, que trae HTTP/3 activado por defecto.
- **El generador compite por CPU con el servidor** en la misma laptop. Mitigación: `cpuset` (núcleos separados) y límites bajos para el servidor bajo prueba (SUT) para que se sature él primero. Para la demo final se pueden usar **dos laptops unidas por cable o switch**.
- **Alcance:** hay un MVP cerrado para el 04/12 y todo lo demás es extra.

**Recursos estimados.** Unos 3–4 GB de RAM en contenedores: Nginx 50 MB, 3 apps × 60 MB, PostgreSQL 200 MB, Prometheus 400 MB, Grafana 200 MB, 3 agentes × 100–300 MB, CoreDNS 30 MB. CPU: 4 núcleos para el SUT, 4–6 para los generadores y el resto para monitoreo.

**Esfuerzo.** MVP ≈ 90 h; completo ≈ 160 h. Es **alto, pero terminable**.

---

### Idea B — **Gemelo de tráfico**: caracterización de logs reales y replay estadísticamente fiel

**Descripción.** Se capturan logs de acceso o pcap, o se usan trazas públicas clásicas como las de NASA-HTTP de 1995. Con ellas se caracteriza la carga: inter-llegadas, popularidad (Zipf), tamaños (Pareto), duración de sesiones y **exponente de Hurst** (R/S y varianza-tiempo). Luego se genera tráfico sintético con la "misma huella" y se valida estadísticamente: test KS, comparación de Hurst y de CDFs. Hay dos modos: *replay exacto* (mismas marcas de tiempo) y *replay estadístico* (misma distribución, otra semilla).

**Arquitectura.** Analizador en Python (pandas/scipy) → modelo en JSON → reproductor en Go → servidor web en Docker → captura → re-análisis para cerrar el ciclo.

**Lenguaje.** Python para el análisis y Go para el reproductor, por las mismas razones de precisión temporal que en la idea A.

**Demo.** Se ponen lado a lado el tráfico real y el sintético (CDFs y gráfico varianza-tiempo) y luego la carga reproducida contra el servidor.

**Qué se aprende.** Mucho de modelado y estadística de tráfico; menos de protocolos.

**Riesgos.** Es poco visual en vivo y depende de conseguir buenas trazas. Es más investigación que ingeniería.

**Recursos.** Bajos (< 2 GB).

**Esfuerzo.** ≈ 110 h.

**Veredicto:** muy buena como **módulo extra** de la idea A (modo `replay`), pero sola tiene poco "wow".

---

### Idea C — **Buscador de capacidad con control realimentado y autoescalado**

**Descripción.** El generador actúa como un controlador en lazo cerrado (escalones más búsqueda binaria, o AIMD/PID) que sube la tasa λ hasta que el p99 o los errores violan el SLO y así encuentra la capacidad sostenible. Encima se añade un **autoescalador** que lee Prometheus y agrega backends (`docker compose up --scale`) cuando el p99 sube. Se ajusta la **Ley de Escalabilidad Universal** (USL) a las mediciones para predecir la capacidad con N réplicas.

**Lenguaje.** Go para generador y autoescalador; Python para el ajuste de la USL.

**Demo.** Curva de rodilla en vivo; el autoescalador reacciona a un flash crowd.

**Qué se aprende.** Teoría de colas, balanceo y escalado horizontal; menos sobre protocolos de capa de transporte.

**Riesgos.** El autoescalado en una sola laptop es poco realista (todas las réplicas comparten CPU), y el ajuste fino del controlador consume tiempo.

**Recursos.** 3–5 GB.

**Esfuerzo.** ≈ 120 h.

**Veredicto:** su parte de **buscador de capacidad** entra en la idea A; el autoescalador queda como extra opcional.

---

### Idea D — **Arena de protocolos: HTTP/1.1 vs HTTP/2 vs HTTP/3 bajo redes emuladas**

**Descripción.** Un estudio experimental riguroso: la matriz {H1, H2, H3} × {LAN, fibra, 4G, red mala} × {carga baja, media}, con una página que tiene muchos objetos pequeños, medición por capas, 10 repeticiones e intervalos de confianza del 95 %. Las hipótesis vienen de la literatura: H3 gana con pérdida porque elimina el bloqueo HOL de TCP y tiene handshake en 1-RTT; H2 o H1 pueden ganar en LAN sin pérdida porque QUIC corre en espacio de usuario y cuesta más CPU. Opcionalmente se compara el control de congestión CUBIC vs BBR en TCP.

**Lenguaje.** Puede hacerse solo con h2load y curl más scripts, pero es mejor con un generador propio (por eso se integra en A).

**Demo.** Gráficas de la matriz y una ejecución corta en vivo bajo "red mala".

**Qué se aprende.** Es la idea más centrada en capas de transporte y aplicación.

**Riesgos.** Sola es "un benchmark", no un generador propio. Además el soporte de H3 en las herramientas es irregular.

**Recursos.** < 3 GB.

**Esfuerzo.** ≈ 80 h.

**Veredicto:** es **el experimento central** de la idea A.

---

## 4. Comparación y decisión

| Criterio (1–5) | A CHASKI | B Gemelo | C Capacidad | D Arena |
|---|---|---|---|---|
| Ambición / originalidad | **5** | 4 | 4 | 3 |
| Alineación con el curso (OSI, TCP, TLS, HTTP, DNS, balanceo, QoS) | **5** | 3 | 3 | 5 |
| Impacto visual en la demo | **5** | 2 | 4 | 3 |
| Viabilidad en 2 semanas | 4 (con MVP) | 4 | 3 | 5 |
| Riesgo técnico | Medio | Bajo | Medio | Bajo |
| Cubre los entregables a)–f) | **Sí, muy bien** | Parcial | Sí | Sí |

**Decisión: la idea A (CHASKI)**, que absorbe el **buscador de capacidad** de C y la **matriz de protocolos** de D como experimento central, y deja el **replay** de B como extra. El detalle está en `02-propuesta-recomendada.md`.

> El nombre: los *chaskis* eran los mensajeros del Tahuantinsuyo que corrían en relevos por el Qhapaq Ñan llevando mensajes de tambo en tambo. Es una buena metáfora de un generador distribuido de mensajes HTTP, y además tiene identidad peruana para el tríptico.
