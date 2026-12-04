# Guion de la presentación final (11/12) — 12 a 15 minutos

Roles: **I1** enlace · **I2** red · **I3** transporte · **I4** seguridad · **I5** aplicación (los mismos del tríptico). Todos los números salen de `resultados/` (ver `articulo/cifras.md`).

| Min | Quién | Qué se dice / qué se hace | En pantalla |
|---|---|---|---|
| 0:00–1:00 | I1 | Pregunta: «Cuando una web se cae por exceso de visitas, ¿se cae el servidor… o la red? ¿En qué capa?». En una frase: construimos un generador de tráfico (CHASKI) y un laboratorio con tres redes para responderla con paquetes. | portada del tríptico / título del artículo |
| 1:00–2:30 | I2 | Esquema real: 3 agentes → 3 routers ISP con NAT y emulación → edge Nginx → 3 apps → PostgreSQL; red de gestión aparte. `docker compose ps` (18 contenedores en marcha); `python lab.py e0` ya guardado: **21/21**. | `diagramas/figura2-esquema-de-red.drawio`, `resultados/e0/checklist.md` |
| 2:30–3:30 | I4 | Grafana en vivo con los 3 perfiles a la vez (`chaski-ctl lanzar`). Frase: «La red mala no hace más lento al servidor: multiplica los RTT de cada capa». E6: **804,5 ms = 4 RTT** en frío con H2 y **622,4 ms** con H3. | Grafana «Radiografía por capas», figura `e6-capas` |
| 3:30–10:30 | todos | **«Profesor, elija la capa»**: `python demo/menu.py` → http://127.0.0.1:8765. En pantalla está «el camino» con 5 paradas. El profesor elige 2 o 3 paradas (o teclas 1–5). En cada una: (0) se muestra la animación con «El problema» y «La solución»; (1) el responsable **lee la predicción** (paso 2 de la pantalla) antes de pulsar; (2) pulsa «Medir en el laboratorio» (o Enter); (3) lee antes/después; (4) muestra la evidencia (Wireshark o comando); (5) dice el RFC y la mitigación. Cada botón tarda ≤ 60 s (tiempos en `docs/explicaciones/F13.md`). | menú; Wireshark con los pcap ya abiertos |
| 10:30–12:00 | I3 + I5 | Resultados que no estaban en el botón elegido, con su número: E5 **4,7×** BBR frente a CUBIC; E2 **255 → 60,5 ms** con fq_codel; E7 H1 **5,0 s** frente a H2 **11,4 s**; E4 **471/s**; E8 con límite p99 **71 ms** frente a **9,9 s** sin límite. | tabla por capa del artículo (Tabla «Resumen por capa») |
| 12:00–13:00 | I3 | **Lo que falló** (decirlo nosotros antes de que pregunten): E2 4,2× y no 5×; E7 H3 no ganó y sin pérdida tardó el doble; E4 servidor 14 005 TIME_WAIT y no 60 000; E3 no hubo tope de tasa; E9 wrk no ocultó las pausas. «La predicción se commitea antes; si falla, se reporta». | `entregables/e-protocolo-de-pruebas.md` (columna ¿Se cumplió?) |
| 13:00–14:00 | I1 | Conclusión: en accesos lentos o con pérdida, el problema aparece antes en enlace, red y transporte que en el servidor; solo en E8 fue el servidor, y la mejor mitigación fue de red/aplicación (429, least_conn). | conclusiones del tríptico |
| 14:00–15:00 | todos | Preguntas (ver `docs/preguntas-jurado.md`). | — |

**Qué botón preparar según lo que elija el profesor** (tarjetas en el menú):
- **Enlace (≈ 43 s):** ping con 4 descargas, pfifo frente a fq_codel. Evidencia: `tc -s qdisc dev usr0` en `isp-4g` (backlog).
- **Red (≈ 14 s):** NAT con 100 puertos y 130 conexiones → 100 establecidas, 30 SYN sin respuesta; mitigación: 130 peticiones por 1 conexión H2. Evidencia: `conntrack -C`.
- **Transporte (≈ 33 s):** 1 MiB con 3 % de pérdida, CUBIC frente a BBR. Evidencia: Wireshark `tcp.analysis.retransmission`.
- **Seguridad (≈ 7 s):** primera petición H2 frente a H3 frente a reutilizada en la red mala. Evidencia: ClientHello → ServerHello a 200 ms.
- **Aplicación (≈ 54 s):** pico ×3 en `/api/buscar` frente a `/demo-limitada/` con 429.

**Plan B** (si algo falla en vivo): cada tarjeta muestra el **último resultado grabado** con su fecha («Resultado grabado el …»). Además, video de respaldo de cada botón (lo graba el grupo) y una segunda laptop con todo levantado.

**No decir:** «wrk miente» (E9 no lo demostró); «HTTP/3 siempre es más rápido» (E7 dice lo contrario en este laboratorio).
