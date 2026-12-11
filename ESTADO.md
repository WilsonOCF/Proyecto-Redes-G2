# Estado del proyecto (memoria entre sesiones)

> Claude: actualiza este archivo al final de cada fase. Máximo 5 líneas por fase. Es lo primero que se lee en cada sesión nueva.

| Fase | Contenido | Estado | Fecha |
|---|---|---|---|
| F00 | Entorno y pruebas críticas | hecho | 29/11/2026 |
| F01 | Topología base, DNS, TLS, edge | hecho | 29/11/2026 |
| F02 | App tienda + PostgreSQL + balanceo | hecho | 30/11/2026 |
| F03 | Routers ISP: NAT + emulación | hecho | 30/11/2026 |
| F04 | CHASKI núcleo (H1/H2, capas, carga abierta) | hecho | 30/11/2026 |
| F05 | CHASKI HTTP/3 + página de 31 objetos | hecho | 30/11/2026 |
| F06 | Agentes + control + Prometheus + Grafana | hecho | 30/11/2026 |
| F07 | lab.py + capturas + E0 + E6 | hecho | 30/11/2026 |
| F08 | E5 + E2 | hecho (E2 pfifo bajo lo predicho) | 03/12/2026 |
| F09 | E7 + análisis | hecho (2 predicciones fallidas) | 03/12/2026 |
| F10 | Avance del artículo + repaso (HITO 04/12) | hecho | 03/12/2026 |
| F11 | E4 + E3 | hecho (2 predicciones fallidas) | 03/12/2026 |
| F12 | E8 + E1 + E9 | hecho E8 y E9; E1 lo hace el humano | 03/12/2026 |
| F13 | Menú "Profesor, elija la capa" | hecho | 03/12/2026 |
| F14 | Artículo final, tríptico, entregables, demo | hecho (faltan tareas del humano) | 04/12/2026 |

## Hechos medidos del entorno

Conclusión F00: **el diseño es viable tal cual.** Salidas en `resultados/f00/`.

| Prueba | Medición | ¿Sirve? |
|---|---|---|
| Kernel | `6.18.33.1-microsoft-standard-WSL2` | sí |
| RAM Windows | tras cerrar ChatGPT, el Administrador de tareas y Enlace móvil: 6,60 GB disponibles, carga 57 %. Antes: 4,74 GB | sí, pasa de 5 GB |
| Docker | 29.5.3, Compose 5.1.4, memoria del motor 7,57 GB, sin remoto git | sí, estaba encendido |
| netem delay 100 ms | esta pasada: 0,088 ms → 100,284 ms. Antes: 100,228 ms, 100,225 ms y 100,233 ms | sí |
| netem loss 10 % | esta pasada: 8,6 % (457/500). Antes: 8,8 %, 9 % y 9,2 % | sí, cerca de 10 % |
| htb + pfifo + fq_codel | las tres colas quedaron instaladas en `dummy0` | sí |
| ifb + mirred | filtro con 5 aciertos y `ifb0` transmitió 5 paquetes | sí |
| MASQUERADE y `--to-ports` | las dos reglas en nat | sí |
| conntrack | verificación: `-C` = 6 y `-L` muestra flujos | sí |
| ethtool | `tso`, `gso` y `gro` en off (salida 0) | sí |
| `ip_local_port_range` | 32768–60999 | medido |
| `tcp_tw_reuse` | 2 | medido |
| `tcp_syn_linear_timeouts` | 4 | medido |
| `somaxconn` | 4096 | medido |
| Congestión | en frío, tras reiniciar: `reno cubic`. Con el módulo ya cargado: `reno cubic bbr` | el módulo sí carga; no está listo al encender WSL |
| Timeouts conntrack (s) | close 10, close_wait 60, established 432000, fin_wait 120, last_ack 30, max_retrans 300, syn_recv 60, syn_sent 120, time_wait 120, unacknowledged 300 | medido |
| nginx | 1.31.10, `grep -o http_v3` imprime `http_v3` | sí |
| Wireshark en Windows | TShark 4.6.10, instalado; el reinicio no borró las pruebas | sí |

## Decisiones tomadas y por qué
- 29/11: Go se compila en Docker; `lab.py` reemplaza a make.
- 29/11: ancho de banda (HTB + cola) y retardo/pérdida (netem en IFB) van separados, para poder comparar pfifo con fq_codel.
- 29/11 F00: no hay plan B de VM, de IFB ni de Caddy. BBR no se omite: el módulo carga con `modprobe tcp_bbr` y el contenedor lo fija con `--sysctl` (un `sysctl -w` posterior choca con un sistema de archivos de solo lectura).
- 29/11 F00: el laboratorio corre en una sola laptop. Otra máquina es respaldo opcional, no un requisito. La presentación del 11/12 la hace todo el grupo.

- 29/11 F01: curl con HTTP/3 se compila en `bench` con ngtcp2 + GnuTLS (Alpine no trae ninguno). Edge con `ssl_ecdh_curve X25519:prime256v1` para un ServerHello pequeño. Las claves TLS viven en el volumen `certs`, no en el disco de Windows.
- 29/11 F01: en Git Bash usar `MSYS_NO_PATHCONV=1` para `docker compose exec ... /ruta`.
- 30/11 F02: `/api/buscar` = SHA-256 repetido, `BUSCAR_ITER=44000` (≈ 98 pet/s por backend). API en net-dc:8000; `/metrics` y `/admin/pausa` solo en net-mgmt:9100. Balanceo con `UPSTREAM`, límite con `LIMITE` (por defecto `off`; clave global `$server_name`, 429).
- 30/11 F03: routers con netem en IFB (RTT/2 + pérdida por sentido) y HTB + pfifo|fq_codel en la salida. Offloads apagados en agentes, routers, IFB, edge (imagen propia + `NET_ADMIN`) y bench. `lab.py` solo tiene `perfil`. Imagen `isp` en Alpine 3.23 (iperf3 3.17.1 daba segfault).
- 30/11 F03: iperf3 se mide con `-w` = 2×BDP (mín. 64 KB): sin eso, la cola pfifo de 1000 paquetes a 1 Mbit/s acumula ~12 s y iperf3 no recibe sus resultados.
- 30/11 F04: agentes = imagen `chaski/agente:f04` (herramientas de F03 + `chaski`), montan `/certs`, `/escenarios` (`chaski/escenarios`) y `/resultados`. Pruebas: `docker build --target pruebas chaski` (golang Debian por `-race`). En el límite `max_en_vuelo` la petición espera y se cuenta (`esperas_por_maximo`); su espera entra en `total_plan_ms`.
- 30/11 F04: `cierre: servidor` no envía `close_notify` tras la respuesta y espera el FIN; si lo enviara, nginx responde RST y su TIME_WAIT desaparece (medido).
- 30/11 F04: una fase que empezó y no terminó (p. ej. SYN sin respuesta) se mide hasta el instante del fallo, no como 0. En Git Bash, `PYTHONIOENCODING=utf-8` para que python escriba bien los acentos.

- 30/11 F05: h3 con quic-go v0.59.0 (go.mod/go.sum con `go mod tidy` en `golang:1.25`). `tcp_ms` vacío y `tls_ms` = handshake QUIC. `pagina`: h1 con `MaxConexiones` 6; h2 y h3 sin tope (se verifica que abran 1). El `Dial` de QUIC mide DNS y handshake; `httptrace` da un «TCP» falso en h3 y se ignora.
- 30/11 F06: agentes = imagen `chaski/agente:f06` (arrancan `chaski agente`, no `sleep`). `chaski-ctl` es un servicio aparte (imagen `chaski/ctl:f06`); `lab.py` aún no lo envuelve (F07). Cubetas Prometheus: 5 ms hasta 1 s y 100 ms hasta 10 s (290), no 2000. Panel generado con `python monitoreo/generar_panel.py`.
- 30/11 F07: `lab.py` = marco común (`experimento()` restaura perfiles siempre) + `e0`, `e6`, `capturar`. E6 mide con `chaski probe --conexion … --csv` en los agentes; matplotlib instalado en Windows para `analisis/e6.py`. La comprobación de BD de E0 inserta un pedido real en cada corrida.

## Problemas abiertos
- RAM de Windows con el lab F01 arriba: entre 0,65 y 2,18 GB libres (el lab solo usa ~30 MiB; el resto son otros programas). Hay que cerrar programas antes de F02+ (umbral F00: 5 GB).
- La capacidad por backend cambia con la carga total: 94–99 pet/s sola, 110–121 con las 3 a la vez (detrás del edge suman 345). Hipótesis sin verificar: Windows elige núcleos P o E para las CPU de WSL. En E8, medir la saturación en las mismas condiciones.
- Router: `docker stats` marca 0–2,6 % de CPU a 100 Mbit/s. Hipótesis: el reenvío (softirq) no se cobra al contenedor y `cpus: 0.5` no lo limita. Revisarlo si E2/E5 muestran al router como cuello de botella.
- RAM de Windows en F04: 2,98 GB libres (lab: 98 MiB). Sigue bajo el umbral de 5 GB: cerrar programas antes de E2/E5.
- El texto de los errores DNS de Go dice `on 127.0.0.11:53` aunque la consulta va a 10.30.0.53 (comprobado con tcpdump). Solo es el texto; no afecta a la medida.
- `bbr` no aparece al encender WSL. Tras el reinicio el valor fue `reno cubic`; `modprobe tcp_bbr` lo agrega. Hay que repetirlo en cada arranque. No se omite BBR en E5.

## Notas por fase

### F00 (29/11/2026)
- Criterio formal cumplido: tabla completa y conclusión «el diseño es viable tal cual». RAM nueva en `resultados/f00/ram-3.txt`.
- netem esta pasada: 0,088 ms → 100,284 ms. Pérdida pedida 10 %: medida 8,6 % (457/500).
- nginx 1.31.10 imprime `http_v3`. Git local, sin remoto. TShark 4.6.10.
- RAM ya pasa el umbral: 6,60 GB disponibles tras cerrar ChatGPT, el Administrador de tareas y Enlace móvil. Docker siguió abierto.
- El laboratorio queda cerrado en esta laptop. Una segunda máquina es solo respaldo. Presenta todo el grupo.

### F01 (29/11/2026, reverificada desde cero el 30/11)
- Criterio cumplido: `dig` → 10.30.0.80 (TTL 60). TLS1.3 + ALPN h2, `--http1.1` y `--http3-only` responden 200. Prueba: `sh resultados/f01/verificar.sh` → `verificacion-2.txt`.
- 6 servicios *healthy*. `certs` y `estaticos` son de un solo uso (salen con 0, sin healthcheck). RAM del lab: 24–31 MiB. Windows: entre 0,65 y 2,18 GB libres según el momento.
- Certificado ECDSA P-256 de 456–458 B (cada firma varía), solo la hoja. Primer datagrama QUIC del servidor: 1200 B (≤ 3600). Windows llega por 127.0.0.1:443 (HTTP/1.1, con `--ssl-no-revoke`).
- No cumple: net-fibra, net-4g y net-mala están declaradas, pero Docker no las crea hasta que un servicio las use (F03). `index.html` es base64 y se comprime al 70 % (gzip apagado, sin efecto en lo medido).

### F02 (30/11/2026, reverificada desde cero)
- Criterio cumplido (`sh resultados/f02/verificar.sh --desde-cero` → `verificacion-2.txt`): 10/10/10 por `X-Backend`, el pedido id 1 aparece en `pedidos` (BD recién creada: 200 productos, 0 pedidos).
- **Capacidad de un backend (0,5 CPU, `/api/buscar`): 97,18 / 98,25 / 99,19 / 97,48 / 97,50 pet/s** (CPU ≈ 50 %, p50 116–122 ms, p99 ≈ 390 ms). `/api/productos`: 3565 pet/s. `resultados/f02/capacidad.txt`.
- Keepalive: 32 120 peticiones dejan 27 TIME_WAIT (el edge recicla cada 1000 por `keepalive_requests`). BD detenida: el pedido da 503 en 2,006 s. `LIMITE=global`: 670 respuestas 200 y el resto 429.
- Sin demostrar: diferencia least_conn vs round_robin (ambos dan 10/10/10; queda para E9) y `LIMITE=porip` (E8). La pausa no retiene las peticiones que ya estaban en curso al empezar el segundo congelado. RAM del lab: 142 MiB.

### F03 (30/11/2026, reverificada con una 2.ª pasada)
- Criterio cumplido (`resultados/f03/tabla.md`; 1.ª pasada en `tabla-1.md`; esperado commiteado antes en `esperado.md`). RTT 10,47 / 60,46 / 200,49 ms (1.ª: 10,54 / 60,57 / 200,31). Pérdida en ping 0 / 0,90 / 5,90 % con 1000 pings (1.ª: 0 / 0,70 / 6,10; esperado 0 / 1,00 / 5,91).
- iperf3 con pérdida 0 (ventana 2×BDP): bajada 95,21 / 19,08 / 1,89 y subida 47,54 / 4,71 / 0,94 Mbit/s (94,0–95,6 % de la tasa; predicho 95–96 %: algunos algo por debajo, dentro de ±10 %).
- traceroute: salto 1 = router a ≈ RTT/2 y salto 2 = edge; TTL 63; 22 interfaces con offloads apagados; conntrack `src=10.20.x.10 → dst=10.30.0.1N`; el edge ve la IP del router. `--puertos 40000-40099` → puerto 40053.
- No demostrado: comportamiento de fq_codel vs pfifo bajo carga (E2) y si el límite de CPU del router frena el reenvío. RAM del lab: 68 MiB; Windows: 4,82 GB libres.

### F04 (30/11/2026, 4 pasadas; la última con el binario final)
- Criterio cumplido (`sh resultados/f04/verificar.sh` → `verificacion-4.txt`; esperados en `esperado.md` y `esperado-2.md`, commiteados antes). `go vet` + `go test -race`: 4 paquetes ok. probe en mala sin pérdida (40 probes): DNS 200,7–207,4, TCP 200,4–211,3 y TLS 201,5–213,4 ms; negocia HTTP/1.1 y HTTP/2.0.
- run 100/s × 30 s: **3000 filas** en las 4 pasadas (3000 `t_plan` distintos cada 10,0 ms, columnas exactas), 0 errores, p50 ≈ 12,1 ms. Extra en el lab: con `max_en_vuelo: 1`, 999 esperas registradas (p50 11,6 ms desde el envío y 3391 ms desde el plan); keylog descifrado con TShark; `timeout_conexion` real (TCP 1990 ms).
- Predicción fallida: TLS 36/40 bajo los 203 ms predichos (ClientHello de 1474 B + 818 B del servidor caben en el burst de 1600 B de HTB); 16/40 totales bajo 805 ms. Corregidos 2 errores de CHASKI: RST de nginx con `cierre: servidor` (ahora edge +40 TIME_WAIT, 0 RST) y fase interrumpida que marcaba 0 ms.
- Sin demostrar en el lab (solo pruebas unitarias): `sin_puertos`, `reset`, `timeout_respuesta`, `http_429`, `http_5xx` (E3/E4/E8). Limitaciones: `peso: 0` = 1; los agentes ven `ca.key` (volumen `certs`, solo lectura). HTTP/3 queda para F05.

### F05 (30/11/2026, verificada punto por punto con `sh resultados/f05/verificar.sh` → `verificacion.txt`)
- Cumplido: `go vet` + `go test -race` ok. `probe --proto h3` ok desde fibra / 4g / mala (QUIC 11,9–13,4 / 62,2–63,8 / 202,4–203,6 ms = 1 RTT). tcpdump en el agente muestra UDP 443 (2 datagramas de 1280 B salen, 1200 B vuelven) y conntrack de `isp-fibra` lista `dport=443` UDP. `pagina` 31/31 con h1, h2 y h3 en fibra y mala (3 reps × 6 combinaciones en la verificación, más 2 pasadas de 5 reps antes). `ss`: máximo 6 TCP en h1, 1 en h2, 0 en h3; el contador de CHASKI da 6 / 1 / 1.
- Predicción (`esperado.md`, commiteada antes). Fibra 80–250 ms: cumplida (h1 ≈160, h2 ≈128, h3 ≈131 ms). Mala 4–8 s: **falló** para h2 y h3. Medianas de 3 pasadas: h1 5,1 / 5,4 / 10,1 s; h2 11,1 / 10,8 / 10,4 s; h3 11,7 / 15,1 / 16,1 s. El rango por repetición es enorme (h1 4,4–14,1 s; h2 4,0–19,7 s; h3 3,8–19,3 s). Solo es estable que h3 fue el más lento en mala en las 3 pasadas; el orden h1 vs h2 no es fiable. No se ha medido por qué (hipótesis sin verificar: pérdida de 3 % por sentido + cola pfifo a 2 Mbit/s); queda para E5/E6.
- No cumple / sin demostrar: el criterio no pide `pagina` en 4g y no se corrió. El tcpdump se hizo en el agente y conntrack en el ISP (no hay conntrack en el agente de h3). No se probaron errores propios de QUIC (timeout de handshake, `CRYPTO_ERROR`) ni el aviso de buffer UDP (`rmem_max` = 4 MiB, quic-go no avisó). `probe` muestra 0,0 en TCP para h3 (en el CSV va vacío).

### F06 (30/11/2026, 2 pasadas en `resultados/f06/`; predicción en `esperado.md`, commiteada antes)
- Cumplido: un comando (`chaski-ctl lanzar --escenario /escenarios/f06-tres-perfiles.yaml`) lanza 60 s × 20 pet/s en fibra, 4g y mala a la vez: 1200 filas por agente en las dos pasadas, mismo `inicio_unix_ms`. Consultas de los paneles hechas a través de Grafana (`/api/ds/query`): 3 + 3 + 3 + 5 + 5 + 5 series; 7 objetivos de Prometheus *up*. Grafana anónimo: escritura = 403. mgmt aislado: `ip route get` = `dev mgmt0` y 0 paquetes a 7000/9100/9090/9113 en los 3 routers.
- RAM del lab: 253 MiB tras la 1.ª pasada y 273 MiB durante la 2.ª (`docker-stats-durante-carga.txt`), < 4 GB.
- p50 / p99 (ms), 1.ª pasada: fibra 45,0 / 47,4; 4g 246,0 / 5152,8; mala 1908,7 / 7172,1. 2.ª pasada: fibra 45,4 / 47,7; 4g 245,9 / 5034,0; mala 2924,5 / 7405,6. fibra y 4g repiten; mala varía mucho entre pasadas.
- **Predicción fallida:** mala p50 predicho 800–1100 ms (medido 1909 y 2925); errores 4g predicho 0 (medido 9 y 6); mala predicho 0–1 % (medido 3,4 % y 7,0 %: dns, timeout_conexion, y tls y timeout_respuesta en la 2.ª). Hipótesis sin verificar: 3 % de pérdida por sentido hace que muchas peticiones pierdan un paquete de DNS/SYN/TLS y esperen una retransmisión (≥ 1 s). Queda para E5/E6.
- Sin demostrar: no hay captura de pantalla del panel (solo consultas a través de Grafana); no se midió la dispersión real del inicio sincronizado (solo el mismo `inicio_unix_ms`); las latencias de mala no son estables entre pasadas; el panel «429 y 5xx» no tuvo datos porque no hubo respuestas así.

### F07 (30/11/2026; predicción en `experimentos/e6/ficha.md`, commiteada antes en 795358a)
- E0: **21/21 ✓** (`resultados/e0/checklist.md`). Dos corridas previas dieron 20/21 por un error de mi regex en la comprobación de BD; se descartaron.
- E6 (`resultados/e6/2026-11-30_03-55-43/`, 30 reps, pérdida 0 %): mala 804,5 / 622,4 / 201,0 ms (H1·H2 frío / H3 frío / reutilizada); 4g 244,6 / 185,0 / 61,1; fibra 44,0 / 34,3 / 10,8. Los 15 totales dentro de ±20 %; en RTT: 4,40 → 4,08 → 4,02 (frío H1/H2). Un componente fuera: QUIC en fibra 12,4 ms (predicho 8–12).
- Pcap (mala): ClientHello → ServerHello 200,9 / 200,6 / 200,7 ms; QUIC Initial → Handshake 200,7 ms. Anexo con 3 %: mediana 805 (H2) y 622 (H3); 23 % y 13 % de reps > 1 s (predicho ≈ 20 %).
- Sin demostrar: por qué H3 suma ≈ 18 ms en el 1.er byte (hipótesis: cifrado en espacio de usuario); falta que el humano abra el pcap en Wireshark y guarde 2 capturas de pantalla; no se midió caché DNS por separado.
- Reverificación (30/11): `lab.py capturar` genera pcap; tshark con el keylog descifra 3 respuestas HTTP/2 y 3 HTTP/3 con estado 200 en el pcap de E6; `go vet` + `go test -race` ok; perfiles restaurados (6 netem). **No se cumple del todo:** QUIC en fibra 12,4 ms (predicho 8–12) sin explicación medida con paquetes; faltan las 2 capturas de pantalla del humano.

### F08 (03/12/2026; predicciones en `experimentos/e5/ficha.md` y `e2/ficha.md`, commiteadas antes)
- E5 (`resultados/e5/2026-12-03_22-26-42/`, 5 reps intercaladas): mala 3 % CUBIC 0,38 Mbit/s (19 %, Mathis 0,41) y BBR 1,79 (89 %) = 4,7×; 0 % CUBIC 1,87 y BBR 1,82. **Las 4 dentro del rango.** ≈ 110 retransmisiones por descarga en ambos. CUBIC 0 % llena la pfifo de mala: RTT `ss` ≈ 5,3 s. BBR: pico de arranque ≈ 620 ms (se escribió < 500).
- E2 (`resultados/e2/2026-12-03_22-43-50/`, 4G con pérdida 0 %, 5 reps): ping 60,5 / **255,0** / 60,5 ms (sin carga / pfifo / fq_codel). **Predicción pfifo falló** (400–700 ms y ≥ 5×; medido 4,2×): backlog mediana 306, máx. 532, 0 descartes. fq_codel: 421–572 descartes CoDel, throughput 19,1 frente a 19,6 Mbit/s. CPU edge ≈ 0,5 %.
- Hipótesis sin verificar (E2): descargas de 5 MiB cortas + HyStart → la cola no se llena. Cambio en el edge: `/healthz` en 8081 y servidor 8082 `backlog=8` (para E4), zona `demo` (F13).
- Notas: BBR exige `modprobe tcp_bbr` tras cada arranque de WSL (`lab.py e5` lo hace). Análisis con `analisis/.venv` (pandas, scipy, matplotlib). Commits y push como WilsonOCF (`gh auth switch -u WilsonOCF`; remoto `destino`).

### F09 (03/12/2026; predicción en `experimentos/e7/ficha.md`, commiteada antes)
- E7 (`resultados/e7/2026-12-03_22-52-56/`, 120/120 cargas, orden aleatorio, semilla 2026): fibra H1/H2/H3 160 / 129 / 132 ms; 4g 948 / 749 / 771; mala 0 % 4430 / 3870 / **7814**; mala 3 % **4999** / 11 368 / 14 809 ms.
- Cumplido: H1 < H2 en mala 3 % (p = 0,0028, Cliff −0,80); H2 ≈ H3 en mala 3 % (p = 0,21). Fuera de rango: 4g H1 y H3, mala 0 % H1 y H3.
- **Fallidas:** HOL (15.º/total H3 0,82 > H2 0,56, p = 0,0017; se predijo lo contrario) y H3 en mala 0 % el doble que H2 (9/10 cargas con HTML en ≈ 1226 ms frente a 820). Hipótesis sin verificar: CC de nginx QUIC. pcap + keylog en mala 3 % guardados localmente (no en Git).

### F10 (03/12/2026)
- `articulo/main.pdf` 5 págs. (IEEEtran, `chaski/tex:1`): resumen, E0, E6, E5, E2, E7, discusión preliminar; `cifras.md` = cifra → archivo. `docs/repaso-test.md` 34 preguntas; `docs/demo-0412.md` con números medidos.
- Pendiente humano: nombres de integrantes en `main.tex`, verificar la referencia de Mathis y los títulos de RFC, capturas de Wireshark.
- Ojo al editar: el Bash de Claude Code convierte `\\` en `\` en comandos (rompió filas de tablas LaTeX); usar archivos escritos con Write.

### F11 (03/12/2026; predicciones en `experimentos/e4/ficha.md` y `e3/ficha.md`, commiteadas antes)
- E4 (`resultados/e4/2026-12-03_23-18-02/`): cliente-cierra **471/s** (28 232 TIME_WAIT, 95 308 `sin_puertos` en 5,8 ms, bloques de 30 s); servidor-cierra 1000/s, 0 errores, edge **14 005** TW (predicho ≈ 60 000: falló; hipótesis RFC 6191 sin verificar); reutilizar 1000/s. E4b: escalones 1/3 s (lineal 0) y 1/2 s (lineal 4); 39 % afectadas; ListenOverflows = SYN retransmitidos (1570).
- E3 (`resultados/e3/2026-12-03_23-31-30/`): 1100 conexiones → **1000 ESTABLISHED** (puertos 20000–20999) + 100 en SYN-SENT (`insert_failed`/`drop` > 0). Tasa 20/s: **3000/3000 sin fallos** con 1000 entradas TIME_WAIT en conntrack (predicho tope 8,3/s: falló; el kernel 6.18 reutiliza el TW de conntrack, era la «posible sorpresa» escrita antes).
- Arreglos: CHASKI acepta `http://` solo con h1 (imagen `chaski/agente:f06` reconstruida y agentes y ctl recreados); `chaski_junto_a` monta el volumen `chaski_certs`; `E3_SOCKETS` usa `poll()`. Dos corridas fallidas sin datos (E4 ×2, E3 ×1) se borraron.

### F12 (03/12/2026; predicciones en `experimentos/e8|e9|e1/ficha.md`, commiteadas antes)
- E8 (`resultados/e8/2026-12-03_23-36-57/`): **C = 350** (predicho 250–300: falló). Pico ×3 sin límite: 69,8 % de errores en el pico (8580 HTTP 500 + 7355 timeouts), p99 9,9 s, 36,6 % de errores después; colapso (atiende < C). Con límite: 69,8 % de 429 (11,8 ms), p99 71 ms, 0 % 5xx. Balanceo: round_robin p99 8,6 s (31,6 % a app-3) frente a least_conn p99 61 ms (21,3 %). Apps ≈ 50 % CPU (su tope).
- E9 (`resultados/e9/2026-12-03_23-47-32/`): CHASKI p99 0,92 s (cumple). wrk 4.2.0 p99 830 ms (predicho < 20 ms: **falló**, 1,1× y no ≥ 10×); wrk incoherente con Little (media 39,4 ms frente a ≈ 1,3 ms). Causa sin verificar. La demo no dirá «wrk miente».
- E1: no ejecutado (necesita fibra y 4G reales del humano; script `experimentos/e1/medir_vps.py`, análisis `analisis/e1.py`). Sin verificar: origen de los HTTP 500 de E8.

### F13 (03/12/2026)
- `python demo/menu.py` (127.0.0.1:8765) + `python lab.py demo <capa>`. Desde el 04/12 la página es la interfaz visual de `demo/web/` (camino con 5 paradas, animaciones, medición en vivo, vista «Lo que medimos»); el menú anterior sigue en `/clasico`. Criterio cumplido: 3 rondas × 5 botones = **15/15 ok** sin reiniciar; tiempos 43–46 / 13 / 30–33 / 7 / 53 s (enlace / red / transporte / seguridad / aplicación), todos ≤ 60 s. Tabla completa en `docs/explicaciones/F13.md`.
- `demo restaurar` deja perfiles de fábrica, CUBIC y edge. Zona `demo` de nginx = 315 r/s (0,9·C de E8).
- Pendiente humano: video de respaldo de cada botón y ensayos.

### F14 (04/12/2026)
- Artículo final `articulo/main.pdf` (6 págs.; E4, E3, E8, E9, discusión con tabla por capa, conclusiones; 5 RFC nuevos en la bibliografía). El avance del hito queda en `articulo/avance-0412.pdf`.
- Tríptico `triptico/triptico.pdf` (HTML → PDF con Edge, `python triptico/imprimir.py`). Entregables a–f en `entregables/` y `diagramas/`; `lab.py empaquetar` → 14 imágenes, ≈ 680 MB (fuera de Git).
- `docs/guion-final-1112.md`, `docs/preguntas-jurado.md` (40), `docs/checklist-1112.md`.
- **Pendiente humano:** (nombres ya puestos el 10/12) E1; verificar RFC y Mathis; capturas de Wireshark; probar el LEEME en otra laptop; ensayos y videos de respaldo.


### Mapa con zoom (10–11/12/2026)
- Nueva interfaz en `demo/web-mapa/`, servida por `demo/menu.py` en `/mapa` (`--mapa` la abre). La demo de siempre (`/`) no cambió.
- Mapa sencillo/técnico, 5 lugares que se abren con su animación, panel con «Medir en vivo», ⓘ / gráfica / profesor, tráfico en los cables, seguir un paquete y ficha de cada equipo.
- Probado el 11/12 con el laboratorio encendido: las 5 capas midieron en vivo desde `/mapa` (enlace 258→61 ms, red 100→130, transporte 0,34→1,68 Mbit/s, seguridad 804→622 ms, aplicación p99 9,8 s→559 ms). Ping, tracepath, DNS y HTTPS (h2 y h3) verificados desde las 3 casas.
