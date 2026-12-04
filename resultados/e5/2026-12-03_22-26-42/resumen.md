# E5 — Resultado (generado por analisis/e5.py)

Descarga de 5 MiB por H1 desde agente-mala (RTT 200 ms, 2 Mbit/s). Throughput = bytes·8 / (t_total − t_tls). Mathis: 0,41 Mbit/s.

| Caso | n | completas | Throughput mediana (Mbit/s) | IC 95 % | % del nominal | Tiempo mediana (s) | Retrans. por descarga (ss) | Retrans. en pcap (rep 1) | Predicción (Mbit/s) | ¿Dentro? |
|---|---|---|---|---|---|---|---|---|---|---|
| 0 %, CUBIC | 5 | 5 | 1,87 | 1,87–1,87 | 94 % | 23,0 | 0, 0, 0, 0, 0 | 0 | 1,80–1,95 | sí |
| 0 %, BBR | 5 | 5 | 1,82 | 1,82–1,82 | 91 % | 23,7 | 0, 0, 0, 0, 0 | 0 | 1,80–1,95 | sí |
| 3 %, CUBIC | 5 | 5 | 0,38 | 0,33–0,44 | 19 % | 113,2 | 110, 110, 112, 107, 120 | 110 | 0,29–0,55 | sí |
| 3 %, BBR | 5 | 5 | 1,79 | 1,75–1,83 | 89 % | 24,0 | 122, 118, 117, 90, 118 | 122 | 1,50–1,90 | sí |

Valores por repetición (Mbit/s):

- 0 %, CUBIC: 1,874, 1,874, 1,874, 1,874, 1,874
- 0 %, BBR: 1,818, 1,818, 1,818, 1,818, 1,817
- 3 %, CUBIC: 0,391, 0,445, 0,340, 0,379, 0,334
- 3 %, BBR: 1,750, 1,831, 1,773, 1,831, 1,790

Con 3 % de pérdida, BBR / CUBIC = 4,7×.
