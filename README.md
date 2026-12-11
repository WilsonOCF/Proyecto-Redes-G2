<p align="center">
  <img src="docs/img/banner.svg" alt="CHASKI: cuando una web se pone lenta, ¿se cae el servidor o se cae el camino?" width="100%">
</p>

<p align="center">
  <img alt="Docker Compose" src="https://img.shields.io/badge/laboratorio-Docker%20Compose-2B57A6?style=flat-square">
  <img alt="Go" src="https://img.shields.io/badge/generador-Go-19213A?style=flat-square">
  <img alt="nginx con HTTP/3" src="https://img.shields.io/badge/borde-nginx%20%C2%B7%20TLS%201.3%20%C2%B7%20HTTP%2F3-2F7A4A?style=flat-square">
  <img alt="Python" src="https://img.shields.io/badge/an%C3%A1lisis-Python-D99A0B?style=flat-square">
  <img alt="Experimentos" src="https://img.shields.io/badge/experimentos-E0%E2%80%93E9-6E3A9E?style=flat-square">
  <img alt="Fases" src="https://img.shields.io/badge/fases-14%2F14-B0103A?style=flat-square">
</p>

<p align="center">
  <b>Proyecto del curso Redes y Comunicaciones, UNMSM 2026-II, grupo G2.</b><br>
  Tema: <i>generador de tráfico web para probar un servidor</i>.
</p>

---

## La pregunta

> **Cuando llega mucho tráfico web a un servidor, ¿en qué capa de TCP/IP aparece primero el problema, y cómo se demuestra con paquetes?**

Cuando una página «se cae», casi todos culpan al servidor. Montamos una red completa en contenedores, con casas, routers de internet y una tienda en línea, y le mandamos tráfico con **CHASKI**, un generador que escribimos en Go. Después medimos, capa por capa, **dónde se pierde el tiempo de verdad**.

**La respuesta corta:** en casi todo el camino, el culpable **no** fue el servidor.

<p align="center">
  <img src="docs/img/ui-camino.png" alt="Interfaz de la demo: el camino de tu casa a la tienda con cinco paradas" width="90%">
</p>

## Lo que encontramos

Cada número sale de un archivo en [`resultados/`](resultados/). La predicción de cada experimento se escribió y se guardó en Git **antes** de medir.

| | Parada | Qué provocamos | Qué medimos | Cómo se arregla |
|:-:|---|---|---|---|
| 🟨 | **Enlace** · [E2](experimentos/e2/ficha.md) | 4 descargas llenan un enlace 4G | El ping sube de **60,5 ms a 255 ms**, con el servidor al 0,5 % de CPU | Cola inteligente `fq_codel`: vuelve a 60,5 ms |
| 🟩 | **Red** · [E3](experimentos/e3/ficha.md) | 1100 conexiones por un NAT con 1000 puertos | Entran **1000**; las otras 100 se quedan sin respuesta (ni siquiera un error) | Reutilizar la conexión (HTTP/2) |
| 🟦 | **Transporte** · [E5](experimentos/e5/ficha.md) | Red mala con 3 % de pérdida | CUBIC: **0,38 Mbit/s** de 2 (el 19 %) | BBR: 1,79 Mbit/s, **4,7 veces más** |
| 🟦 | **Transporte** · [E4](experimentos/e4/ficha.md) | 1000 conexiones nuevas por segundo | Solo **471 por segundo**: cada puerto queda 60 s en `TIME_WAIT` | Reutilizar: 1000 por segundo sin errores |
| 🟪 | **Seguridad** · [E6](experimentos/e6/ficha.md) | Primera visita con 200 ms por viaje | HTTP/2: **805 ms** (4 viajes); HTTP/3: 622 ms (3 viajes) | Conexión reutilizada: 201 ms (1 viaje) |
| 🟥 | **Aplicación** · [E7](experimentos/e7/ficha.md) | Página de 31 archivos en la red mala | HTTP/1.1 **5,0 s**; HTTP/2 11,4 s; HTTP/3 14,8 s | Con pérdida, varias conexiones aguantan mejor |
| 🟥 | **Servidor** · [E8](experimentos/e8/ficha.md) | Pico de 3 veces la capacidad (350/s) | Sin control: esperan **9,9 s** y fallan 7 de cada 10 | Límite de tasa (429): esperan **0,07 s** |

> Solo cuando llegaron **tres veces más visitas** de las que la tienda aguanta, el servidor fue el problema. Y aun así, lo que más ayudó no fue un servidor más grande, sino un portero que dice «vuelva en un rato».

### Las predicciones que fallaron (y las dejamos así)

No ajustamos ninguna predicción después de medir. Estas fallaron, y cada ficha explica por qué:

- **E7:** esperábamos que HTTP/3, sin bloqueo de cabeza de línea, repartiera la llegada de los archivos mejor que HTTP/2. Pasó lo contrario: 0,82 frente a 0,56.
- **E3:** a 20 conexiones/s esperábamos un tope de unas 8,3 por segundo en el NAT. Entraron las 20 por segundo sin un solo fallo durante 150 s: el kernel reutilizó las entradas en cierre. Era la «posible sorpresa» que habíamos anotado antes de medir.
- **E4:** esperábamos unos 60 000 sockets en `TIME_WAIT` en el borde. Hubo 14 005.
- **E8:** estimamos una capacidad de 250 a 300 peticiones/s. Fue 350.
- **E9:** esperábamos que `wrk` (modelo cerrado) mostrara un p99 de pocos ms, 10 veces menor que el de CHASKI. Marcó 830 ms, cerca de los 916 ms de CHASKI, y sus números no cuadran con la ley de Little: lo dejamos como problema abierto.

## La demo en vivo

`python demo/menu.py` abre una página para presentar en clase:
- **Las paradas:** se elige una de las cinco del camino.
- **La animación:** muestra el problema y la solución.
- **La predicción:** se lee antes de medir.
- **Medir:** el botón **«Medir en el laboratorio»** corre la prueba de verdad.

Mientras mide, el panel **«Lo que pasa detrás»** dibuja en vivo lo que el laboratorio va contando: el esquema casa → router → tienda, las etapas de la prueba y un gráfico que crece con datos reales.

<table>
  <tr>
    <td width="50%"><img src="docs/img/vivo-enlace.png" alt="Enlace: cada punto es un ping real; sube a 264 ms con la cola normal y vuelve a 60 ms con fq_codel"></td>
    <td width="50%"><img src="docs/img/vivo-aplicacion.png" alt="Aplicación: respuestas por segundo, sin portero y con portero"></td>
  </tr>
  <tr>
    <td><b>Enlace.</b> Cada punto es un ping real. Con la cola normal sube hasta varios cientos de ms; con <code>fq_codel</code> vuelve a 60 ms.</td>
    <td><b>Aplicación.</b> Respuestas por segundo. Sin portero, la tienda se ahoga (rojo); con portero, lo que sobra recibe 429 al instante (amarillo).</td>
  </tr>
  <tr>
    <td><img src="docs/img/vivo-seguridad.png" alt="Seguridad: paquetes reales capturados con tcpdump, dibujados viaje por viaje"></td>
    <td><img src="docs/img/vivo-transporte.png" alt="Transporte: ventana de congestión de CUBIC frente a BBR con 3 % de pérdida"></td>
  </tr>
  <tr>
    <td><b>Seguridad.</b> Paquetes reales capturados con <code>tcpdump</code> en el router: DNS, SYN, TLS… viaje por viaje.</td>
    <td><b>Transporte.</b> Ventana de congestión leída con <code>ss</code>. Cada ✕ es un paquete reenviado: CUBIC frena y BBR no.</td>
  </tr>
</table>

| De dónde sale cada dato del panel | Herramienta | Dónde |
|---|---|---|
| Pings | `ping` | agente-4g |
| Paquetes en la fila del router | `tc -s qdisc` | isp-4g |
| Conexiones anotadas en el NAT | `conntrack -C` | isp-fibra |
| Ventana de congestión y reenvíos | `ss -tin` | espacio de red del edge |
| Paquetes de la primera visita | `tcpdump` | isp-mala |
| Respuestas por segundo (200 / 429 / otras) | registro de acceso de nginx | edge |

Si el laboratorio falla en plena presentación, el enlace **«Ver la última medición paso a paso»** repite la última medición grabada con los mismos datos.

### El mapa con zoom (`/mapa`)

`python demo/menu.py --mapa` abre una segunda interfaz, en una página aparte: http://127.0.0.1:8765/mapa. Es toda la red en un mapa que se puede acercar. Cada problema está marcado en el lugar donde ocurre: el router 4G, el NAT de la fibra, el cable de la red mala, la puerta (nginx) y la tienda.

- **Vista sencilla o técnica.** Un botón cambia entre 3 zonas (casas, internet, centro de datos) y los 17 contenedores con sus 6 subredes e IP.
- **Los números 1 a 5** (o las teclas 1–5) llevan la cámara hasta el equipo, que «se abre». Adentro hay una animación de lo que pasa (la fila, la tabla NAT, el cable que pierde paquetes, los saludos, el portero) y un panel con la pregunta, *El problema / La solución* y el número antes → después.
- **▶ Medir en vivo** corre la misma prueba de `python lab.py demo <capa>` en el laboratorio. Los iconos ⓘ, gráfica y 🎓 agrandan el recuadro y muestran la explicación, todas las mediciones y lo que hay que mirar en Wireshark.
- **Tráfico:** los cables se ponen gruesos y rojos según la etapa que se está midiendo.
- **Seguir un paquete:** recorre el camino casa → router → DNS → puerta → tienda y muestra las 5 capas del paquete (HTTP, TLS, TCP, IP, Ethernet). En cada salto resalta la capa que cambia.
- **Ficha del equipo:** al tocar un equipo se ve su configuración (netem → HTB → cola, NAT, interfaces), tomada de `compose.yml` y `isp/perfil.sh`.

<table>
  <tr>
    <td width="50%"><img src="docs/img/mapa/1-sencilla.png" alt="Mapa sencillo: casas, internet y centro de datos con los 5 lugares numerados"></td>
    <td width="50%"><img src="docs/img/mapa/2-tecnica.png" alt="Mapa técnico: 17 contenedores, 6 subredes e IP"></td>
  </tr>
  <tr>
    <td><b>Vista sencilla.</b> Los 5 lugares donde se pierde el tiempo.</td>
    <td><b>Vista técnica.</b> Los mismos equipos con sus subredes, IP e interfaces.</td>
  </tr>
  <tr>
    <td><img src="docs/img/mapa/3-enlace.png" alt="Dentro del router 4G: la fila de paquetes y el ping"></td>
    <td><img src="docs/img/mapa/4-enlace-info.png" alt="El recuadro crece y muestra qué pasa, qué hace el laboratorio y la solución"></td>
  </tr>
  <tr>
    <td><b>Dentro del router 4G.</b> La fila se llena y el ping (punto azul) espera detrás.</td>
    <td><b>ⓘ</b> El recuadro crece: lo que ves, lo que hace el laboratorio y la solución.</td>
  </tr>
  <tr>
    <td><img src="docs/img/mapa/5-enlace-grafica.png" alt="Todas las mediciones del ping, por etapa"></td>
    <td><img src="docs/img/mapa/6-aplicacion.png" alt="La tienda con el portero (límite de tasa)"></td>
  </tr>
  <tr>
    <td><b>Gráfica.</b> Cada punto es un ping real: sin carga, cola normal y <code>fq_codel</code>.</td>
    <td><b>Aplicación.</b> Con portero, lo que sobra recibe 429 y los que entran esperan poco.</td>
  </tr>
  <tr>
    <td><img src="docs/img/mapa/7-ficha.png" alt="Ficha del router 4G con su configuración"></td>
    <td><img src="docs/img/mapa/8-paquete.png" alt="Seguir un paquete: el router cambia la IP de origen (NAT)"></td>
  </tr>
  <tr>
    <td><b>Ficha del equipo.</b> Cómo trata el router lo que baja a la casa.</td>
    <td><b>Seguir un paquete.</b> En el router solo cambia la capa de red: el NAT pone su IP.</td>
  </tr>
</table>

Los números del mapa salen de `resultados/demo/<capa>-ultimo.json`, la última medición real. Las capturas son del 11/12/2026, con el laboratorio encendido.

### Comandos para probar la red a mano

Los contenedores son equipos de verdad, con IP, rutas y herramientas (`ping`, `tracepath`, `dig`, `curl`, `tcpdump`):

```powershell
docker compose exec agente-4g sh                  # entrar a la «casa con 4G»
  ip route                                        # puerta de enlace: el router 10.20.2.254
  ping -c 4 10.30.0.80                            # ≈ 60 ms (perfil 4G); en agente-fibra ≈ 10 ms, en agente-mala ≈ 200 ms
  tracepath -n 10.30.0.80                         # pasa por el router y llega a la tienda
  dig +short tienda.g2.lab @10.30.0.53            # el DNS del laboratorio: 10.30.0.80
  curl -k https://tienda.g2.lab/api/productos     # la tienda por HTTPS
docker compose exec isp-4g tc qdisc show          # la fila y el retardo del router
docker compose exec isp-4g iptables -t nat -S     # el NAT (MASQUERADE)
```

## Cómo está armado el laboratorio

Todo corre en **Docker Compose**, en una sola laptop. Cada «casa» sale a internet por un router que emula una conexión distinta con `netem` y `HTB`, y todas llegan a la misma tienda.

```mermaid
flowchart LR
  subgraph casas["Las casas (agentes CHASKI)"]
    AF["agente-fibra<br/>10.20.1.10"]
    A4["agente-4g<br/>10.20.2.10"]
    AM["agente-mala<br/>10.20.3.10"]
  end
  subgraph isps["Los routers de internet (NAT + emulación)"]
    IF["isp-fibra<br/>10 ms · 100 Mbit/s"]
    I4["isp-4g<br/>60 ms · 0,5 % · 20 Mbit/s"]
    IM["isp-mala<br/>200 ms · 3 % · 2 Mbit/s"]
  end
  subgraph dc["La tienda (centro de datos)"]
    E["edge · nginx<br/>TLS 1.3 · H1/H2/H3<br/>10.30.0.80"]
    APP["app-1 · app-2 · app-3<br/>(Go)"]
    DB[("postgres")]
  end
  DNS["coredns<br/>tienda.g2.lab"]
  MON["prometheus + grafana"]
  AF --> IF --> E
  A4 --> I4 --> E
  AM --> IM --> E
  IF -.-> DNS
  E --> APP --> DB
  MON -.-> E
```

| Perfil | Ida y vuelta | Pérdida (por sentido) | Bajada / subida |
|---|---|---|---|
| fibra | 10 ms | 0 % | 100 / 50 Mbit/s |
| 4g | 60 ms | 0,5 % | 20 / 5 Mbit/s |
| mala | 200 ms | 3 % | 2 / 1 Mbit/s |

### CHASKI, el generador

[`chaski/`](chaski/) está escrito en Go y se compila dentro de Docker, así que no hace falta instalar Go.
- **Carga en modelo abierto:** las visitas llegan a su hora, aunque el servidor vaya lento.
- **Medición desde el instante planificado:** la latencia se cuenta desde que la visita *debía* salir, no desde que salió. Así no se esconde la cola de espera (*coordinated omission*, ver [E9](experimentos/e9/ficha.md)).
- **Protocolos:** HTTP/1.1, HTTP/2 y HTTP/3, con conexión nueva o reutilizada.
- **Comandos:**
  - `probe`: unas pocas peticiones con el detalle de cada fase (DNS, TCP, TLS, primer byte).
  - `run`: un escenario de carga en YAML.
  - `pagina`: una página completa con sus archivos.
  - `agente`: un agente que recibe órdenes de `chaski-ctl`.

## Gráficas

<table>
  <tr>
    <td width="50%"><img src="analisis/figuras/e2-latencia.png" alt="E2: latencia del ping con pfifo y con fq_codel"></td>
    <td width="50%"><img src="analisis/figuras/e5-cwnd.png" alt="E5: ventana de congestión de CUBIC y BBR"></td>
  </tr>
  <tr>
    <td align="center"><b>E2</b> · bufferbloat: pfifo frente a fq_codel</td>
    <td align="center"><b>E5</b> · ventana de congestión con 3 % de pérdida</td>
  </tr>
  <tr>
    <td><img src="analisis/figuras/e6-capas.png" alt="E6: tiempo de la primera visita por capas"></td>
    <td><img src="analisis/figuras/e8-pico.png" alt="E8: pico de tres veces la capacidad con y sin límite"></td>
  </tr>
  <tr>
    <td align="center"><b>E6</b> · cuánto cuesta cada saludo (DNS, TCP, TLS, QUIC)</td>
    <td align="center"><b>E8</b> · pico ×3 con y sin límite de tasa</td>
  </tr>
</table>

Todas las gráficas están en [`analisis/figuras/`](analisis/figuras/). Los intervalos de confianza se calcularon por *bootstrap*, y las comparaciones con Mann-Whitney y delta de Cliff.

## Ponerlo en marcha

**Requisitos:**
- Docker Desktop (WSL2) o Docker Engine ≥ 25 con Compose v2.
- 8 GB de RAM.
- Python 3.10 o superior: `lab.py` solo usa la biblioteca estándar.

```powershell
git clone https://github.com/WilsonOCF/Proyecto-Redes-G2.git
cd Proyecto-Redes-G2
docker compose build          # compila CHASKI y la app dentro de Docker
python lab.py up              # enciende el laboratorio
python lab.py e0              # 21 comprobaciones ✓/✗
python demo/menu.py           # abre la demo en http://127.0.0.1:8765
python demo/menu.py --mapa    # o el mapa con zoom: http://127.0.0.1:8765/mapa
```

| Comando | Qué hace |
|---|---|
| `python lab.py up` · `down` · `estado` | enciende, apaga y muestra el laboratorio |
| `python lab.py perfil 4g --cola fq_codel` | cambia la emulación de un router (`perfil restaurar` la deja como al inicio) |
| `python lab.py e2` … `e9` | corre un experimento completo y guarda todo en `resultados/eN/<fecha>/` |
| `python lab.py demo <capa>` | versión corta (≤ 60 s) de una parada: `enlace`, `red`, `transporte`, `seguridad`, `aplicacion` |
| `python lab.py capturar <servicio>` | `tcpdump` en el espacio de red de un contenedor, para abrir en Wireshark |
| `python lab.py empaquetar` · `cargar` | guarda o carga las imágenes comprimidas, para usarlo sin internet |

Instrucciones completas, incluso sin internet: [`entregables/f-LEEME-docker.md`](entregables/f-LEEME-docker.md).

## Qué hay en el repositorio

```text
compose.yml            todo el laboratorio en un archivo
lab.py                 comandos: up, down, perfil, e0…e9, demo, capturar
chaski/                el generador de tráfico (Go): probe, run, pagina, agente
edge/ app/ db/ dns/    la tienda: nginx, 3 réplicas en Go, PostgreSQL, CoreDNS
isp/                   los routers: netem, HTB, NAT con conntrack
monitoreo/             Prometheus y Grafana
experimentos/eN/       predicción (antes de medir) y ficha con el resultado
resultados/eN/         CSV, JSON y salidas de cada corrida
analisis/              gráficas e intervalos de confianza (Python)
demo/                  la interfaz para presentar: web/ (camino) y web-mapa/ (mapa con zoom), HTML, CSS y JS sin dependencias
articulo/              artículo en LaTeX (IEEEtran)
triptico/              tríptico para la exposición
docs/                  guion, preguntas del jurado y una explicación por fase
```

## Cómo trabajamos

- **No inventamos datos.** Todo número del artículo, las fichas y las gráficas sale de un archivo en `resultados/`. Lo que no se midió dice «pendiente».
- **Predicción primero.** Cada predicción se commitea antes de medir. Si falla, se reporta y se explica; no se corrige después.
- **Carga solo en el laboratorio.** Contra servidores reales solo hicimos `ping`, `tracert` y unas pocas peticiones HTTPS.
- **Una explicación por fase.** Cada una de las 14 fases tiene una página en [`docs/explicaciones/`](docs/explicaciones/): qué se hizo, por qué y con qué comando se demuestra.

## Estándares que se ven en el laboratorio

| Capa | RFC |
|---|---|
| Enlace | RFC 7567 (AQM), RFC 8289 (CoDel), RFC 8290 (FQ-CoDel) |
| Red | RFC 3022 (NAT), RFC 5382 (NAT y TCP), RFC 6888 (CGN) |
| Transporte | RFC 9293 (TCP), RFC 5681, RFC 6298 (RTO), RFC 9438 (CUBIC), RFC 6191 (TIME_WAIT) |
| Seguridad | RFC 8446 (TLS 1.3), RFC 9000 y 9001 (QUIC) |
| Aplicación | RFC 9110, RFC 9113 (HTTP/2), RFC 9114 (HTTP/3), RFC 6585 (429) |

---

<p align="center">
  <sub>«Chaski» eran los mensajeros del Tahuantinsuyo que corrían el Qhapaq Ñan llevando recados de posta en posta.<br>
  Este CHASKI lleva peticiones web por un camino con cinco paradas y mide en cuál se demora.</sub>
</p>
