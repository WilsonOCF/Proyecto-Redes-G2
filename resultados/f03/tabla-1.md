# F03 — Esperado vs medido (30/11/2026 00:57)

RTT y velocidad: ±10 %. Pérdida: intervalo binomial 95 % con 1000 pings. Velocidad = goodput TCP de iperf3 (15 s, sin los 3 primeros), con pérdida en 0 y ventana `-w` = 2×BDP (mín. 64 KB).

| Perfil | RTT esp. (ms) | RTT medido | Pérdida esp. ida+vuelta (%) | Pérdida medida (%) | Bajada esp. | Bajada medida (Mbit/s) | Subida esp. | Subida medida (Mbit/s) | NAT (conntrack) / IP que ve el edge |
|---|---|---|---|---|---|---|---|---|---|
| fibra | 10 | 10.54 ✅ | 0.00 (±0.00) | 0.00 (0/1000) ✅ | 100 | 95.14 ✅ | 50 | 47.46 ✅ | ✅ 10.30.0.11 |
| 4g | 60 | 60.57 ✅ | 1.00 (±0.62) | 0.70 (7/1000) ✅ | 20 | 18.94 ✅ | 5 | 4.78 ✅ | ✅ 10.30.0.12 |
| mala | 200 | 200.31 ✅ | 5.91 (±1.46) | 6.10 (61/1000) ✅ | 2 | 1.89 ✅ | 1 | 0.94 ✅ | ✅ 10.30.0.13 |

CPU del router durante iperf3 (tope 50 %): fibra bajada 0.00% / subida 0.00%, 4g bajada 2.60% / subida 0.00%, mala bajada 0.00% / subida 0.00%

Ventanas iperf3 (KB, bajada/subida): fibra 245/123, 4g 293/74, mala 98/64

Datos en bruto: `<perfil>-ping.txt`, `-traceroute.txt`, `-ruta.txt`, `-iperf-*.json`, `-conntrack.txt`.
