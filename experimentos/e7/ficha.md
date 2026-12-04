# E7 — Aplicación: HTTP/1.1 frente a HTTP/2 frente a HTTP/3 (página de 31 objetos)

| Campo | Contenido |
|---|---|
| Capa | aplicación (HTTP) sobre transporte (TCP o QUIC) |
| Pregunta | ¿qué versión de HTTP carga antes una página real en cada red? Con pérdida, ¿H2 sufre bloqueo de cabeza de línea (HOL) y H3 no? |
| Cómo se provoca | `python lab.py e7 --reps 10`. Desde `agente-<perfil>`: `chaski pagina --proto h1\|h2\|h3` (1 HTML de ≈ 15 KB + 30 objetos de 20 KiB ≈ 630 KB; H1 con hasta 6 conexiones, H2 y H3 con 1). Condiciones: fibra, 4g (perfil normal, 0,5 % de pérdida), mala con 0 % y mala con 3 %. **Orden aleatorio** de las 120 cargas (semilla fija). |
| Evidencia | CSV por objeto (`fin_ms` = cuándo terminó cada objeto); pcap con keylog en mala 3 % (1 carga H2 y 1 H3). Wireshark: `tcp.analysis.retransmission` y, en H2 descifrado, `http2.streamid` (varios streams esperan al segmento perdido); en H3, `quic.stream.stream_id` (los demás streams siguen). |
| RFC | 9112 (HTTP/1.1), 9113 (HTTP/2; §5 multiplexación), 9114 (HTTP/3), 9000 (QUIC; §2 streams independientes), 9002 (pérdida y congestión de QUIC) |
| Mitigación | con pérdida: H1 con varias conexiones o H3; sin pérdida: H2/H3 (menos handshakes) |

## Antes de medir: qué control de congestión usa cada uno (importa para interpretar)
- **H1 y H2 (TCP):** CUBIC del kernel del edge (`tcp_congestion_control = cubic`).
- **H3 (QUIC):** lo implementa **nginx en espacio de usuario**, no el kernel. En la versión instalada (nginx 1.31.10) el binario de depuración `nginx-debug` contiene los mensajes `quic congestion ack cubic`, `ack reno` y `ack ss`: su QUIC usa **CUBIC propio** (con región «Reno»). Se comprobó con `grep -a "quic congestion" /usr/sbin/nginx-debug` (03/12/2026).
- Por eso una diferencia H2/H3 mezcla (a) HOL, (b) dos implementaciones distintas de CUBIC y (c) el costo de QUIC en espacio de usuario. No se atribuirá todo a HOL.

## Predicción (escrita y commiteada ANTES de medir, 03/12/2026)

Datos previos que se usan: F05 (verificación, 3 pasadas de 3 reps) dio en fibra h1 ≈ 160, h2 ≈ 128, h3 ≈ 131 ms, y en mala con 3 % unas medianas de 5–10 s (h1), ≈ 11 s (h2) y 12–16 s (h3), con una dispersión enorme.

Página ≈ 630 KB ≈ 5,0 Mbit. Tiempo ≈ handshakes (4 RTT en H1/H2, 3 en H3) + transferencia (rondas de slow start o ancho de banda).

| Condición | H1 (6 conex.) | H2 (1 conex.) | H3 (1 conex. QUIC) | Hipótesis principal |
|---|---|---|---|---|
| fibra (10 ms, 100 Mbit/s) | ≈ 160 ms (120–200) | ≈ 130 ms (100–170) | ≈ 130 ms (100–170) | H2 ≈ H3 < H1 (H1 hace 6 handshakes y reparte la página en 6 slow start) |
| 4g (60 ms, 20 Mbit/s, 0,5 %) | 450–800 ms | 450–800 ms | 400–750 ms | H3 ≈ H2 − 1 RTT (60 ms) |
| mala 0 % (200 ms, 2 Mbit/s) | ≈ 3,7 s (3,2–4,3) | ≈ 3,7 s (3,2–4,3) | ≈ 3,5 s (3,0–4,1) | el ancho de banda manda (5 Mbit / 1,9 Mbit/s ≈ 2,7 s + handshakes): los tres casi iguales; H3 ahorra 1 RTT |
| mala 3 % | **4–8 s** | **8–15 s** | **8–17 s** | **H1 < H2**: 6 conexiones = 6 ventanas; una pérdida solo frena a 1/6 de la página. **H3 no gana a H2** en el total: QUIC también usa CUBIC con 1 sola conexión (Mathis ≈ 0,41 Mbit/s → 5 Mbit en ≈ 12 s). |

- **Prueba estadística:** Mann-Whitney H2 frente a H3 por condición (α = 0,05) y tamaño del efecto (delta de Cliff). Predigo **sin diferencia significativa** en mala 3 % para el tiempo total, y H1 significativamente más rápido que H2 en mala 3 %.
- **Dónde sí espero ver HOL:** en el **momento en que terminan los objetos**, no en el total. Con H2 los objetos terminan «a saltos» (todos esperan la retransmisión); con H3 terminan más repartidos. Medida: tiempo hasta el 15.º objeto (mitad de la página) dividido entre el total. Predigo que esa fracción es **menor en H3 que en H2** en mala 3 %.
- Si en mala 3 % H3 sale más lento que H2 (como en F05), no lo atribuyo a HOL: son las otras dos causas (CUBIC distinto y QUIC en espacio de usuario). Rechazar la hipótesis también es un resultado válido.

## Resultado medido
pendiente

## ¿Se cumplió?
pendiente
