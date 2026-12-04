# E4 — Resultado (generado por analisis/e4.py)

## E4a — TIME_WAIT (1000 conexiones nuevas/s desde bench, sin NAT)

Tope predicho: 28 232 puertos / 60 s = 471 conexiones/s.

| Caso | Peticiones | Éxitos | Errores (tipo: n) | Éxitos/s (media) | Éxitos/s desde t = 60 s | TIME_WAIT máx. cliente | TIME_WAIT máx. edge |
|---|---|---|---|---|---|---|---|
| cliente-cierra | 180000 | 84692 | sin_puertos: 95308 | 471 | 471 | 28232 | 7 |
| servidor-cierra | 60000 | 60000 | 0 | 1000 | — | 1 | 14005 |
| reutilizar | 60000 | 60000 | 0 | 1000 | — | 1 | 65 |

Éxitos por segundo en `cliente-cierra` (cada 5 s): t=0: 1000, t=5: 1000, t=10: 1000, t=15: 1000, t=20: 1000, t=25: 1000, t=30: 0, t=35: 0, t=40: 0, t=45: 0, t=50: 0, t=55: 0, t=60: 397, t=65: 1000, t=70: 1000, t=75: 1000, t=80: 1000, t=85: 1000, t=90: 278, t=95: 0, t=100: 0, t=105: 0, t=110: 0, t=115: 0, t=120: 0, t=125: 395, t=130: 1000, t=135: 1000, t=140: 1000, t=145: 1000, t=150: 998, t=155: 0, t=160: 0, t=165: 0, t=170: 0, t=175: 0

## E4b — cola de aceptación (backlog = 8) con el edge congelado 2 s de cada 5 s (50 conexiones/s, 60 s)

| tcp_syn_linear_timeouts | Peticiones | Errores | < 0,5 s | ≈ 1 s (0,5–1,5) | ≈ 2 s (1,5–2,5) | ≈ 3 s (2,5–3,5) | > 3,5 s | SYN retransmitidos (pcap) | nstat del edge (después − antes) |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 3000 | 0 | 1825 | 564 | 108 | 503 | 0 | 1570 | ListenOverflows +1570, ListenDrops +1570, TCPReqQFullDrop +0 |
| 4 | 3000 | 0 | 1829 | 555 | 616 | 0 | 0 | 1571 | ListenOverflows +1571, ListenDrops +1571, TCPReqQFullDrop +0 |
