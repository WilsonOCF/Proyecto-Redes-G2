# E5 — Transporte: 3 % de pérdida y control de congestión (CUBIC frente a BBR)

| Campo | Contenido |
|---|---|
| Capa | transporte (TCP: ventana de congestión, retransmisiones) |
| Pregunta | si se pierde el 3 % de los paquetes, ¿cuánto del ancho de banda nominal se aprovecha realmente? ¿Depende del algoritmo de congestión del **emisor**? |
| Cómo se provoca | `python lab.py e5 --reps 5`. Desde `agente-mala` (RTT 200 ms, 2 Mbit/s de bajada, cola pfifo): `curl --http1.1` de `https://tienda.g2.lab/estatico/5MB.bin` (5 MiB aleatorios). Casos: pérdida 0 % y 3 % por sentido × CUBIC y BBR. El emisor es el **edge**: el algoritmo se cambia solo en su espacio de red (`/proc/sys/net/ipv4/tcp_congestion_control` vía `nsenter`). |
| Evidencia | `ss -tin` en el edge cada 200 ms (cwnd, rtt, retrans) → gráfica de cwnd en el tiempo; pcap en el edge (solo cabeceras, 1.ª repetición de cada caso). En Wireshark: `tcp.analysis.retransmission`, `tcp.analysis.duplicate_ack`, `tcp.options.sack_le`; *Statistics → TCP Stream Graphs → Stevens*. |
| RFC | 9293 (TCP); 5681 (control de congestión: slow start, recuperación rápida); 6298 (RTO); 2018 (SACK); 9438 (CUBIC); BBR: draft-ietf-ccwg-bbr (no es RFC) |
| Mitigación | algoritmo basado en modelo (BBR) en el servidor, o un enlace con menos pérdida (corrección de errores en la capa de enlace) |

## Predicción (escrita y commiteada ANTES de medir, 03/12/2026)

**Fórmula de Mathis** (para Reno; CUBIC, con BDP pequeño, trabaja en su «región amigable con Reno», así que se parece):

throughput ≈ (MSS / RTT) · 1,22 / √p = (1460 B · 8 / 0,2 s) · 1,22 / √0,03 = 58 400 · 1,22 / 0,173 ≈ **0,41 Mbit/s** ≈ **21 % de los 2 Mbit/s**.

| Caso | Throughput predicho (Mbit/s) | Tiempo de 5 MiB | cwnd / RTT en `ss` |
|---|---|---|---|
| 0 %, CUBIC | **≈ 1,9** (1,8–1,95; F03 midió 1,89 con iperf3) | ≈ 22–24 s | la cwnd crece sin caídas; la cola pfifo (1000 paquetes ≈ 6 s a 2 Mbit/s) se llena: **el RTT de `ss` sube de 200 ms a más de 1 s** (bufferbloat) |
| 0 %, BBR | **≈ 1,9** (1,8–1,95) | ≈ 22–24 s | el RTT se queda cerca de 200–500 ms: BBR no llena la cola |
| 3 %, CUBIC | **≈ 0,41** (0,29–0,55, ±30 %) | ≈ 80–140 s | cwnd en **dientes de sierra**, cae a la mitad (×0,7 en CUBIC) en cada pérdida; RTT ≈ 200 ms (la cola no se llena) |
| 3 %, BBR | **≈ 1,7** (1,5–1,9) | ≈ 23–28 s | BBR v1 **no reduce** la ventana por pérdida (estima ancho de banda y RTT mínimo); solo retransmite |

- Retransmisiones: ≈ 3 % de los ≈ 3 700 segmentos de datos → **≈ 110 por descarga** en los dos algoritmos (CUBIC algo más si hay RTO).
- **Criterio de la fase:** con CUBIC y 3 %, throughput < 50 % del nominal (< 1 Mbit/s) y caídas de cwnd visibles en la gráfica.
- **Hallazgo que espero:** con la misma pérdida, BBR aprovecha ≈ 4× más que CUBIC. La capa de transporte (el algoritmo del servidor) decide, no el enlace.
- Riesgo: Mathis supone pérdidas aisladas; si caen varias en una ventana y salta el RTO (≥ 1 s según RFC 6298, mínimo 200 ms en Linux), CUBIC quedaría **por debajo** de 0,29. Si pasa, lo explico con el pcap.

## Resultado medido (`resultados/e5/2026-12-03_22-26-42/resumen.md`, 5 repeticiones intercaladas por caso)

| Caso | Throughput mediana (Mbit/s) | IC 95 % | % de 2 Mbit/s | Tiempo de 5 MiB (s) | Retransmisiones por descarga (`ss`) | RTT de `ss`: mediana / máx. (ms) | cwnd mediana (segmentos) |
|---|---|---|---|---|---|---|---|
| 0 %, CUBIC | **1,87** | 1,87–1,87 | 94 % | 23,0 | 0 | ≈ 1 700 / ≈ 5 300 | ≈ 410 |
| 0 %, BBR | **1,82** | 1,82–1,82 | 91 % | 23,7 | 0 | ≈ 250 / ≈ 620 | ≈ 77 |
| 3 %, CUBIC | **0,38** | 0,33–0,44 | **19 %** | 113,2 | 107–120 | ≈ 213 / 245–490 | **6–8** |
| 3 %, BBR | **1,79** | 1,75–1,83 | **89 %** | 24,0 | 90–122 | ≈ 225 / 333–628 | ≈ 61–76 |

- Con 3 % de pérdida, **BBR / CUBIC = 4,7×**. Mathis predice 0,41 Mbit/s; CUBIC midió 0,38 (−7 %).
- pcap del edge (1.ª repetición, solo cabeceras): 110 retransmisiones con CUBIC y 122 con BBR (`tcp.analysis.retransmission && tcp.srcport == 443`).
- Figuras: `e5-throughput.png` (barras con IC y la línea de Mathis) y `e5-cwnd.png` (arriba, cwnd con 3 %: CUBIC se queda en 5–10 segmentos con caídas; BBR oscila entre 40 y 80; abajo, RTT de los 4 casos).

## ¿Se cumplió?
**Sí, los cuatro casos caen dentro del rango predicho**, y el criterio de la fase también (CUBIC con 3 %: 19 % del nominal, < 50 %; caídas de cwnd visibles).
- Las retransmisiones (≈ 110 por descarga) coinciden con el 3 % de ≈ 3 700 segmentos.
- Lo que no se predijo con número, pero sí con signo: con 0 % y CUBIC, el RTT de `ss` subió hasta **≈ 5,3 s** (la cola pfifo de 1000 paquetes a 2 Mbit/s son ≈ 6 s): es el **bufferbloat** de E2 apareciendo en E5. BBR mantuvo el RTT en ≈ 250 ms, pero con picos de ≈ 620 ms al arrancar (fase *startup*), por encima de los 500 ms que se escribieron.

## Explicación
- **CUBIC** interpreta cada pérdida como congestión y reduce la ventana (×0,7). Con p = 3 % hay una pérdida cada ≈ 33 segmentos, así que la ventana nunca crece: se queda en 6–8 segmentos, ≈ 7 × 1448 B / 0,21 s ≈ 0,39 Mbit/s. Eso es exactamente lo que dice Mathis.
- **BBR** (v1, el del kernel) no usa la pérdida como señal: estima el ancho de banda del cuello y el RTT mínimo y envía a ese ritmo. Retransmite lo perdido, pero no frena: 89 % del nominal.
- **Conclusión para la pregunta del proyecto:** con un enlace con pérdidas, el cuello de botella no es el servidor ni el enlace (aprovecha < 20 %), sino el **control de congestión del emisor** (capa de transporte).

## Limitaciones
- BBR v1 no es «justo» con CUBIC cuando comparten un enlace; aquí hay un solo flujo, así que no se evaluó la equidad.
- La pérdida de `netem` es aleatoria e independiente; en redes reales suele ir en ráfagas.
