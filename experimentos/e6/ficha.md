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

## Resultado medido
pendiente

## ¿Se cumplió?
pendiente

## Explicación de la diferencia
pendiente

## Limitaciones
pendiente
