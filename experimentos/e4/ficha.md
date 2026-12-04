# E4 — Transporte: TIME_WAIT (E4a) y cola de aceptación llena (E4b)

| Campo | Contenido |
|---|---|
| Capa | transporte (TCP: puertos efímeros, TIME_WAIT, cola de aceptación, retransmisión de SYN) |
| Pregunta | (a) ¿cuántas conexiones nuevas por segundo puede abrir **un solo cliente** hacia el mismo servidor antes de quedarse sin puertos? (b) Si el servidor no acepta a tiempo, ¿qué latencia ve el cliente? |
| Cómo se provoca | `python lab.py e4`. **E4a:** CHASKI en un contenedor que comparte la red de `bench` (net-core, **sin NAT**) hace 1000 conexiones nuevas/s durante 180 s a `http://10.30.0.80:8081/healthz`, y cierra el cliente (`cierre: cliente`). Contraste: `cierre: servidor` y `conexion: reutilizar`. **E4b:** puerto 8082 del edge con `backlog=8`; el edge se congela (`docker pause`) 2 s de cada 5 s mientras CHASKI abre 50 conexiones nuevas/s durante 60 s, con `tcp_syn_linear_timeouts` = 0 y = 4 en el cliente. |
| Evidencia | `ss -tan state time-wait \| wc -l` cada segundo; errores `sin_puertos` (EADDRNOTAVAIL) de CHASKI por segundo; `nstat` (`TcpExtListenOverflows`, `TcpExtListenDrops`, `TcpRetransSegs`); histograma de latencias con escalones; pcap: SYN retransmitidos (`tcp.flags.syn==1 && tcp.analysis.retransmission`) y quién manda el primer FIN. |
| RFC | 9293 §3.6 (cierre, TIME_WAIT = 2·MSL; Linux fija 60 s); 6335 (puertos efímeros); 6298 (RTO inicial de 1 s, duplicación); 6191 (reutilizar TIME_WAIT con marcas de tiempo) |
| Mitigación | conexiones persistentes (keep-alive, HTTP/2); que cierre el servidor; ampliar el rango de puertos; `somaxconn` y backlog mayores |

## Predicción (escrita y commiteada ANTES de medir, 03/12/2026)

**Datos de F00:** `ip_local_port_range` = 32768–60999 → **28 232 puertos**; `tcp_tw_reuse` = 2 (solo loopback: aquí **no** se reutilizan); TIME_WAIT en Linux = 60 s fijo; `tcp_syn_linear_timeouts` = 4.

### E4a — TIME_WAIT
- Tope sostenido = 28 232 / 60 s ≈ **470 conexiones nuevas/s** (±15 %: 400–540).
- A 1000/s los puertos se agotan en 28 232 / 1000 ≈ **28 s**. Después **no se libera ningún puerto hasta t = 60 s** (cuando vencen los primeros TIME_WAIT), y entonces se liberan a 1000/s durante otros 28 s. Espero un patrón **«a bloques»** con periodo de 60 s: ≈ 28 s con ≈ 1000 éxitos/s y ≈ 32 s con ≈ 0 éxitos/s.
- En 180 s: éxitos ≈ 3 × 28 232 ≈ **84 700** (≈ 470/s de media); el resto falla con `sin_puertos` (≈ 95 000), y falla **rápido** (EADDRNOTAVAIL sale de `connect()` sin enviar nada).
- `ss state time-wait` en el cliente se estanca en ≈ **28 200**.
- **Contraste `cierre: servidor`:** el TIME_WAIT pasa al edge; el cliente no se queda sin puertos → ≈ 1000/s sin errores; el edge acumula ≈ 60 000 TIME_WAIT (1000/s × 60 s).
- **Mitigación (`reutilizar`):** 1000/s sin errores con unas pocas conexiones; TIME_WAIT ≈ 0.

### E4b — cola de aceptación y SYN retransmitidos
- Con el edge congelado, la cola se llena con `backlog + 1` = 9 conexiones; los SYN siguientes se descartan (`ListenOverflows` y `ListenDrops` suben) y el cliente los retransmite.
- **`tcp_syn_linear_timeouts = 0`** (clásico, RFC 6298): reintentos a 1 s, 3 s, 7 s del primer SYN → latencias en escalones **≈ 1 s y ≈ 3 s** (con pausas de 2 s, casi ninguna llega a 7 s).
- **`tcp_syn_linear_timeouts = 4`** (Linux ≥ 6.5, el valor por defecto aquí): los 4 primeros reintentos van cada 1 s → escalones **≈ 1 s y ≈ 2 s** (y 3 s si alguna cae justo al inicio de la pausa).
- Fuera de las pausas: latencia ≈ RTT de net-core (< 2 ms).
- Fracción de conexiones afectadas ≈ 2 s / 5 s ≈ **40 %**.

## Resultado medido
pendiente

## ¿Se cumplió?
pendiente
