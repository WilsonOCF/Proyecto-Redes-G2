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
