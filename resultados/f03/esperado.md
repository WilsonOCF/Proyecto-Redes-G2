# F03 — Valores esperados (escritos y commiteados ANTES de medir)

Perfiles de `CLAUDE.md`. El RTT se reparte mitad y mitad; la pérdida se aplica **por sentido**.

| Perfil | RTT ping | Pérdida en ping (ida y vuelta) | Bajada iperf3 | Subida iperf3 |
|---|---|---|---|---|
| fibra | 10 ms (9–11) | 0 % | 100 Mbit/s (90–110) | 50 Mbit/s (45–55) |
| 4g | 60 ms (54–66) | 1−(1−0,005)² = **1,00 %** (0,38–1,62) | 20 Mbit/s (18–22) | 5 Mbit/s (4,5–5,5) |
| mala | 200 ms (180–220) | 1−(1−0,03)² = **5,91 %** (4,45–7,37) | 2 Mbit/s (1,8–2,2) | 1 Mbit/s (0,9–1,1) |

- Tolerancias de RTT y velocidad: ±10 % (lo pide la fase).
- Tolerancia de pérdida: intervalo binomial del 95 % con 1000 pings, ±1,96·√(p(1−p)/1000).
- Velocidad: iperf3 mide *goodput* TCP. HTB cuenta la trama entera (14 B de Ethernet + 20 IP + 32 TCP con timestamps), así que **predigo ≈ 95–96 % de la tasa configurada** (1448/1514). Queda dentro del ±10 %. Se mide con la pérdida en 0 y luego se restaura.
- RTT base sin emulación: < 0,2 ms (F00 midió 0,088 ms), despreciable frente a 10 ms.
- `traceroute` desde el agente: salto 1 = `10.20.x.254` con ≈ RTT/2 (la sonda solo cruza la IFB de subida antes de que el router responda); salto 2 = `10.30.0.80` con ≈ RTT.
- Respuestas de ping del edge con **TTL 63** (64 − 1 salto). `ip route get 10.30.0.80` → `via 10.20.x.254`.
- `conntrack -L` en el router: original `src=10.20.x.10 dst=10.30.0.80`, respuesta `src=10.30.0.80 dst=10.30.0.1N` (IP del router en net-core).
- El edge registra `$remote_addr` = IP del router (10.30.0.11/12/13), no la del agente.
