# E2 — Resultado (generado por analisis/e2.py)

4G con pérdida 0 %, RTT 60 ms, 20/5 Mbit/s. Ping cada 0,2 s y peticiones H2 a 5/s durante 30 s por repetición.

| Caso | reps | Ping mediana (ms) | IC 95 % | p90 | × sin carga | Petición H2 mediana (ms) | p90 | errores | backlog mediana (paq.) | máx. | descartes por rep. | bajada medida (Mbit/s) | Predicción ping | ¿Dentro? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| sin carga | 5 | 60,5 | 60,5–60,5 | 60,7 | 1,0× | 61,0 | 61,4 | 0 | 0 | 0 | 0, 0, 0, 0, 0 | 0,0, 0,0, 0,0, 0,0, 0,0 | 60–63 | sí |
| pfifo + 4 descargas | 5 | 255,0 | 248,0–260,0 | 335,0 | 4,2× | 252,8 | 337,3 | 0 | 306 | 532 | 0, 0, 0, 0, 0 | 19,6, 19,7, 19,7, 19,3, 19,7 | 400–700 | no |
| fq_codel + 4 descargas | 5 | 60,5 | 60,4–60,5 | 60,9 | 1,0× | 61,0 | 61,4 | 0 | 5 | 299 | 465, 567, 535, 421, 572 | 19,2, 19,1, 19,2, 19,1, 19,0 | 60–80 | sí |

CPU con carga (pfifo + 4 descargas, `docker stats`): chaski-edge-1 0.53% 29.7MiB / 256MiB; chaski-app-1-1 0.02% 18.52MiB / 128MiB; chaski-app-3-1 0.17% 9.375MiB / 128MiB; chaski-app-2-1 0.00% 9.957MiB / 128MiB; chaski-postgres-1 0.01% 31.11MiB / 512MiB

CPU con carga (fq_codel + 4 descargas, `docker stats`): chaski-edge-1 0.55% 30.52MiB / 256MiB; chaski-app-1-1 0.35% 18.23MiB / 128MiB; chaski-app-3-1 2.36% 9.637MiB / 128MiB; chaski-app-2-1 0.12% 9.668MiB / 128MiB; chaski-postgres-1 0.06% 30.56MiB / 512MiB
