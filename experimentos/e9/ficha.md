# E9 (bonus) — Medición: *coordinated omission* (wrk frente a CHASKI)

| Campo | Contenido |
|---|---|
| Capa | aplicación / método de medición |
| Pregunta | si el servidor se congela 1 s de cada 10 s, ¿qué p99 reporta una herramienta de **modelo cerrado** (wrk) y qué p99 reporta una de **modelo abierto** que mide desde el instante planificado (CHASKI)? |
| Cómo se provoca | `python lab.py e9`. Las 3 apps en modo pausa (`POST /admin/pausa?t=…`: congelan `/api/*` durante el segundo cuyo valor Unix es múltiplo de 10). (1) wrk desde `bench`: 10 conexiones, 1 hilo, 60 s, `/api/productos`. (2) CHASKI desde la red de `bench`: 200 pet/s constantes durante 60 s, H1 reutilizando conexiones. Ambos por HTTP en claro (puerto 8081), sin NAT. |
| Evidencia | salida de `wrk --latency`; CSV de CHASKI con `total_envio_ms` (desde el envío) y `total_plan_ms` (desde el instante planificado). |
| Referencias | Schroeder, Wierman y Harchol-Balter (NSDI 2006), «Open versus closed»; README de wrk2 y charla de Gil Tene sobre *coordinated omission* (fuentes técnicas, no académicas) |
| Mitigación | medir con carga abierta y desde el instante planificado (lo que hace CHASKI, o wrk2) |

## Predicción (escrita y commiteada ANTES de medir, 03/12/2026)

- **CHASKI (desde el instante planificado):** el 10 % del tiempo está congelado; las peticiones planificadas en ese segundo esperan entre 0 y 1 s (uniforme) → el p90 está en el borde y el **p99 ≈ 0,9 s** (rango 0,8–1,0 s). El p50 queda en pocos ms (`/api/productos` responde en ≈ 1–3 ms).
- **wrk (modelo cerrado):** cada una de las 10 conexiones espera su respuesta antes de enviar otra; durante la pausa solo hay **10 peticiones lentas** por pausa (6 pausas en 60 s → ≈ 60 muestras lentas) entre cientos de miles de rápidas → **p99 de pocos ms** (< 20 ms). Su máximo sí será ≈ 1 s.
- **Diferencia de p99 ≥ 10×** (criterio de la propuesta).
- CHASKI «desde el envío» (`total_envio_ms`) también verá ≈ 0,9 s, porque con carga abierta las peticiones se envían a tiempo aunque el servidor esté congelado (no espera a las anteriores).

## Resultado medido
Corrida `resultados/e9/2026-12-03_23-47-32/` (`resumen.md`, `wrk.txt`, CSV de CHASKI). Las 3 apps se congelan el segundo que termina en 0 de cada 10 (6 pausas de 1 s en 60 s); `/api/productos` por `edge:8081` desde `bench`.

| Herramienta | Peticiones | p50 | p75 | p90 | p99 | máx. |
|---|---|---|---|---|---|---|
| wrk 4.2.0 (10 conexiones, modelo cerrado) | 474 259 (7901/s) | 0,6 ms | 20,8 ms | 45,9 ms | **830,0 ms** | 1030 ms |
| CHASKI 200/s, desde el envío | 12 000 | 1,0 ms | 1,1 ms | 14,4 ms | **915,8 ms** | 1026 ms |
| CHASKI 200/s, desde el instante planificado | 12 000 | 1,7 ms | 2,0 ms | 17,5 ms | **916,9 ms** | 1028 ms |

wrk además informa una latencia media de **39,4 ms** y 9 timeouts; CHASKI, 0 errores.

## ¿Se cumplió?
- **CHASKI: SÍ.** p99 = 0,92 s (predicho 0,8–1,0 s), p50 de pocos ms, y «desde el envío» ≈ «desde el plan» (915,8 frente a 916,9 ms): con carga abierta cada petición sale a su hora aunque el servidor esté congelado.
- **wrk: NO.** Se predijo p99 < 20 ms y se midió **830 ms**; la diferencia fue **1,1×, no ≥ 10×**. La demostración de *coordinated omission* **no salió** con esta medición.
- **Los números de wrk no son coherentes entre sí, y no se sabe por qué.** Con 10 conexiones y una petición en vuelo por conexión, la ley de Little da una latencia media de 10 / 7901 ≈ **1,3 ms**, pero wrk informa **39,4 ms**. Además, para que el p99 sea 830 ms, ≈ 4700 peticiones tendrían que tardar más de 0,83 s, y con 10 conexiones y 6 pausas solo pueden quedar atrapadas ≈ 60. No se verificó qué cuenta wrk como «latencia» en esta versión, y no se ajusta la predicción. Para la demo **no** se usará la frase «wrk miente»; se mostrará el p99 de CHASKI explicado con el instante planificado.
