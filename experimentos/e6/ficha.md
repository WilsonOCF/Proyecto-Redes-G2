# E6 — Costo de DNS + TCP + TLS 1.3 frente a QUIC

| Campo | Contenido |
|---|---|
| Capa | aplicación (DNS), transporte (TCP/QUIC) y sesión (TLS 1.3) |
| Pregunta | ¿cuántos RTT cuesta llegar al primer byte de una petición pequeña, y cuánto se ahorra con QUIC o con una conexión reutilizada? |
| Cómo se provoca | `python lab.py e6 --reps 30`. Desde `agente-<perfil>`: `chaski probe --url https://tienda.g2.lab/healthz`, una conexión nueva por repetición (frío) o una sola conexión (reutilizada, se descarta la 1.ª). Perfiles: fibra, 4g y mala con **pérdida 0 %**. Anexo: mala con 3 % por sentido. Se restauran los perfiles al terminar. |
| Evidencia | CSV por caso; pcap en el agente de mala con keylog; en Wireshark `tls.handshake.type == 1 \|\| tls.handshake.type == 2` (TCP) y `quic.long.packet_type == 0 \|\| quic.long.packet_type == 2` (Initial / Handshake); en la columna `frame.time_delta_displayed` se lee el RTT entre paquetes. |
| RFC | 1035 §4.2.1 (consulta DNS sobre UDP); 9293 §3.5 (handshake de 3 vías); 8446 §2 (1-RTT) y Ap. B; 9000 §7 y 9001 §4 (handshake QUIC con TLS 1.3 integrado); 9114 §3 (H3) |
| Mitigación | conexión reutilizada y caché DNS en el cliente |

## Predicción (escrita y commiteada ANTES de medir, 30/11/2026)

Cada ida y vuelta cuesta 1 RTT. Componentes (mediana de 30), con ±20 %:

| Caso | DNS | TCP | TLS / QUIC | 1.er byte (petición → respuesta) | **Total** |
|---|---|---|---|---|---|
| H1 y H2 en frío | 1 RTT | 1 RTT | 1 RTT | 1 RTT | **4 RTT** |
| H3 en frío (sin Alt-Svc previo, directo a UDP 443) | 1 RTT | — | 1 RTT (QUIC+TLS) | 1 RTT | **3 RTT** |
| H2 reutilizada | — | — | — | 1 RTT | **1 RTT** |
| H3 reutilizada | — | — | — | 1 RTT | **1 RTT** |

Valores en ms (rango ±20 %):

| Perfil | RTT | H1/H2 frío (4 RTT) | H3 frío (3 RTT) | Reutilizada (1 RTT) |
|---|---|---|---|---|
| fibra | 10 | 40 (32–48) | 30 (24–36) | 10 (8–12) |
| 4g | 60 | 240 (192–288) | 180 (144–216) | 60 (48–72) |
| mala | 200 | **800 (640–960)** | **600 (480–720)** | **200 (160–240)** |

- Cada componente (DNS, TCP, TLS, 1.er byte) ≈ 1 RTT. «Transferencia» ≈ 0 (la respuesta `ok\n` cabe en un paquete).
- Ahorro de H3 frente a H1/H2 en frío = 1 RTT (falta el handshake TCP separado). Ahorro de reutilizar = 3 RTT (frío) o 2 RTT (H3).
- En **fibra** es donde más riesgo hay de fallar: con RTT de 10 ms, la CPU del cliente y del servidor (firmas ECDSA, intercambio de claves) pueden sumar 1–3 ms por fase y sacar el valor del ±20 %. Si falla, se explica con paquetes.
- ClientHello (≈1,5 KB) por la subida de 1 Mbit/s tardaría ≈12 ms en serializarse, pero la ráfaga de HTB (1600 B) lo absorbe (F04): **no predigo** sobrecosto de ancho de banda en mala.
- **Anexo, mala con 3 % de pérdida por sentido:** la **mediana** se mantiene en ≈ 800–850 ms, porque ≈ 78 % de las repeticiones (0,97^8, ≈ 8 paquetes) no pierden ninguno. Espero un ~20 % de repeticiones > 1 s (SYN retransmitido a 1 s; consulta DNS perdida: espera de 5 s del resolver de Go). Por eso se reporta la mediana y el p90, no el promedio.
- En el pcap: ClientHello → ServerHello ≈ 1 RTT (200 ms en mala); Initial del cliente → Handshake del servidor ≈ 1 RTT; el servidor no manda más de 3×1200 B antes de validar al cliente.

## Resultado medido (`resultados/e6/2026-11-30_03-55-43/resumen.md`, 30 repeticiones, pérdida 0 %, medianas en ms)

| Perfil | H1 frío | H2 frío | H3 frío | H2 reutilizada | H3 reutilizada |
|---|---|---|---|---|---|
| fibra (10) | 44,0 (4,40 RTT) | 44,2 | 34,3 (3,43 RTT) | 10,8 | 10,8 |
| 4g (60) | 244,6 (4,08 RTT) | 244,6 | 185,0 (3,08 RTT) | 61,1 | 60,8 |
| mala (200) | 804,5 (4,02 RTT) | 804,8 | 622,4 (3,11 RTT) | 201,0 | 200,9 |

Por componente en mala: DNS 200,9 · TCP 200,7 · TLS 201,8 · 1.er byte 200,7 (H1/H2); H3: DNS 201,0 · QUIC 202,5 · 1.er byte 218,6.
Pcap (red mala): ClientHello → ServerHello = 200,9 / 200,6 / 200,7 ms; QUIC Initial → Handshake del servidor = 200,7 ms (`evidencia-handshake.txt`).
Anexo con 3 % de pérdida: H2 frío mediana 805, p90 1206, máx. 2030, 23 % de reps > 1 s; H3 frío mediana 622, p90 1033, máx. 6502, 13 % > 1 s.

## ¿Se cumplió?
Sí: los 15 totales caen dentro de ±20 %. De los componentes, 1 queda fuera: **QUIC en fibra = 12,4 ms** (predicho 10, rango 8–12; +24 %). En el anexo la mediana se mantuvo (805 y 622 ms). Falló parcialmente el ~20 % de reps > 1 s: H2 23 % (cumple), H3 13 % (menos de lo predicho).

## Explicación de la diferencia
- El exceso son pocos ms fijos, no RTT adicionales: en fibra 44 ms = 40 + ≈4 ms de CPU (4 fases con ≈1 ms cada una: firma ECDSA, X25519, cifrado). Por eso la «regla de los RTT» se cumple mejor cuanto mayor es el RTT (4,40 → 4,08 → 4,02).
- QUIC en fibra tarda 12,4 ms y el 1.er byte de H3 en mala 218,6 ms (+18 ms sobre 200): H3 hace más trabajo en el cliente (quic-go cifra cada paquete en espacio de usuario). **Esta explicación es una hipótesis; no se midió** (no hay perfil de CPU).
- H3 tuvo menos reps lentas que lo predicho (13 % frente a ~20 %): con 30 muestras la diferencia no es concluyente; no se investigó.
- Ahorro medido: H3 frente a H1/H2 = 1 RTT (la fase TCP desaparece); reutilizar ahorra 3 RTT (H2) o 2 RTT (H3).

## Limitaciones
- DNS sin caché en el cliente (Go no cachea): la «mitigación de caché DNS» se deduce (el reutilizado no tiene fase DNS), no se midió por separado.
- Cada petición H3 en frío va directo a UDP 443; un navegador real primero usa H2, ve Alt-Svc y recién entonces cambia a H3 (no medido).
- Petición de 3 bytes: no mide transferencia ni ventana de congestión (eso es E5).
- 4g con pérdida 0 % para aislar el RTT (el perfil real tiene 0,5 %); solo el anexo usa la pérdida de la red mala.
- El pcap tiene solo 3 conexiones H2 y 3 H3 (capturas, no las 30). Pendiente del humano: abrirlo en Wireshark con el keylog y tomar 2 capturas de pantalla.
