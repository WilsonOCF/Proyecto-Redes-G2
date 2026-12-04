# E8 — Resultado (generado por analisis/e8.py)

## Rampa (`/api/buscar`, H2, desde agente-fibra)

| Tasa (pet/s) | Peticiones | p99 (ms) | Errores (%) |
|---|---|---|---|
| 100 | 2000 | 20 | 0,00 |
| 150 | 3000 | 18 | 0,00 |
| 200 | 4000 | 20 | 0,00 |
| 250 | 5000 | 34 | 0,00 |
| 300 | 6000 | 42 | 0,00 |
| 350 | 7000 | 88 | 0,00 |
| 400 | 8000 | 3591 | 0,00 |

**C = 350 pet/s** (mayor tasa con p99 < 300 ms y errores < 1 %).

## Pico ×3 durante 20 s

| Caso | Peticiones | Correctas | p50 (ms) | p99 de las correctas (ms) | 429 (%) | 5xx (%) | Todos los errores (tipo: n) |
|---|---|---|---|---|---|---|---|
| pico-sin-limite | 28000 | 12052 | 2706 | 9899 | 0,0 | 30,64 | http_5xx: 8580, timeout_respuesta: 7355, otro: 11, reset: 2 |
| ↳ CPU a mitad del pico | chaski-agente-fibra-1 21.90%; chaski-edge-1 12.33%; chaski-app-1-1 51.62%; chaski-app-3-1 48.51%; chaski-app-2-1 48.89% | | | | | | |
| pico-con-limite | 28000 | 13349 | 15 | 71 | 52,3 | 0,00 | http_429: 14651 |
| ↳ CPU a mitad del pico | chaski-edge-1 10.62%; chaski-agente-fibra-1 22.30%; chaski-app-1-1 42.07%; chaski-app-3-1 46.62%; chaski-app-2-1 47.14% | | | | | | |

## Balanceo con app-3 lenta (0,2 CPU en vez de 0,5)

| Algoritmo | Peticiones | p50 (ms) | p99 (ms) | errores (%) | reparto app-1 / app-2 / app-3 | % a app-3 |
|---|---|---|---|---|---|---|
| round_robin | 8400 | 16 | 8597 | 15,58 | 2801 / 2800 / 2589 | 31,6 % |
| least_conn | 8400 | 15 | 61 | 0,00 | 3291 / 3319 / 1791 | 21,3 % |
