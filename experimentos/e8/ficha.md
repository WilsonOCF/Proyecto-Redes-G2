# E8 — Aplicación (servicio): pico ×3, límite de tasa (429) y balanceo

| Campo | Contenido |
|---|---|
| Capa | aplicación (el servicio: Nginx + backends) |
| Pregunta | si llega un pico de 3 veces la capacidad, ¿qué ven los usuarios? ¿Un límite de tasa protege a los que sí entran? ¿Importa el algoritmo de balanceo cuando un backend es más lento? |
| Cómo se provoca | `python lab.py e8`. Desde `agente-fibra` (100 Mbit/s: el enlace no es el cuello), `/api/buscar` (CPU: SHA-256 repetido, F02). (0) **Rampa** de 100 a 400 pet/s en escalones de 20 s → capacidad **C** = mayor tasa con p99 < 300 ms y errores < 1 %. (1) **Pico** 60 s: base 0,5·C, pico de 3·C durante 20 s, sin límite. (2) El mismo pico con `limit_req` global a ≈ 0,9·C (`burst` + `nodelay`, responde 429). (3) Balanceo con **app-3 lenta** (`cpus` 0,5 → 0,2): `round_robin` frente a `least_conn` a ≈ 0,6·C. |
| Evidencia | CSV de CHASKI (p50/p99 de los atendidos, 429, 5xx, timeouts); `X-Backend` por respuesta (reparto); `docker stats` (CPU por backend y del agente); Grafana (paneles de tasa, latencia y «429 y 5xx»). |
| RFC | 9110 (semántica HTTP, §15.6 5xx); 6585 §4 (429 Too Many Requests); 9113 (H2: una conexión, muchos streams) |
| Mitigación | límite de tasa en el borde (429 rápido en vez de colas), más backends, `least_conn` |

## Predicción (escrita y commiteada ANTES de medir, 03/12/2026)

Dato previo (F02): un backend con 0,5 CPU da ≈ 97 pet/s en `/api/buscar`; los 3 a la vez, detrás del edge, ≈ 345 pet/s en saturación.

| Caso | Predicción |
|---|---|
| Rampa | **C ≈ 250–300 pet/s** (por debajo de los 345 de saturación: cerca de ella el p99 pasa de 300 ms) |
| Pico sin límite (3·C ≈ 800–900 pet/s durante 20 s) | la demanda supera la capacidad en ≈ 500 pet/s → se acumulan ≈ 10 000 peticiones en cola; la latencia sube durante el pico hasta el **timeout de 10 s** de CHASKI: **p99 ≥ 5 s**, muchos `timeout_respuesta`; los errores siguen un rato **después** del pico (hay que vaciar la cola) |
| Pico con límite global (≈ 0,9·C) | ≈ **65–70 % de 429** durante el pico (1 − 0,9·C / 3·C), cada 429 en ≈ 1 RTT (≈ 11 ms); los atendidos con **p99 < 300 ms** y **5xx < 1 %** |
| Balanceo con app-3 lenta (≈ 0,6·C) | `round_robin` da 1/3 a cada una; app-3 con 0,2 CPU (≈ 40 pet/s) recibe más de lo que puede → su cola crece → **p99 global > 1 s**. `least_conn` le manda menos (≈ 20–25 % en vez de 33 %) → **p99 < 300 ms** |

- El cuello de botella **no** es el enlace (fibra, 100 Mbit/s; cada respuesta pesa poco) ni la CPU del agente: se mostrará con `docker stats`.

