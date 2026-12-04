# E9 — Resultado (generado por analisis/e9.py)

Apps congeladas 1 s de cada 10 s. `/api/productos` por HTTP en claro (8081) desde bench.

| Herramienta | Peticiones | p50 (ms) | p75 | p90 | p99 | máx. |
|---|---|---|---|---|---|---|
| wrk (10 conexiones, modelo cerrado) | 474259 | 0,6 | 20,8 | 45,9 | 830,0 | 1030 |
| CHASKI 200/s, desde el envío | 12000 | 1,0 | 1,1 | 14,4 | 915,8 | 1026 |
| CHASKI 200/s, desde el instante planificado | 12000 | 1,7 | 2,0 | 17,5 | 916,9 | 1028 |

wrk: 7901 pet/s. Errores de CHASKI: 0.
p99 CHASKI (plan) / p99 wrk = 1×.
