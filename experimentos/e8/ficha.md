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

## Resultado medido
Corrida `resultados/e8/2026-12-03_23-36-57/` (`resumen.md`, CSV de CHASKI por caso, `cpu-*.txt`, figura `e8-pico`). Desde `agente-fibra`, H2 reutilizando conexión, `/api/buscar`.

**Rampa (20 s por escalón):** p99 = 20 / 18 / 20 / 34 / 42 / **88** / **3591** ms a 100 / 150 / 200 / 250 / 300 / **350** / **400** pet/s; 0 % de errores en todos. **C = 350 pet/s.**

**Pico ×3 (base 175, pico 1050 pet/s de t = 20 a 40 s, 60 s en total):**

| Caso | Antes del pico (errores) | Durante el pico | Después del pico (errores) | p99 de las correctas | CPU de cada app a mitad del pico |
|---|---|---|---|---|---|
| sin límite | 0 % | **69,8 % de errores**: 8580 HTTP 500 y 7355 `timeout_respuesta` en toda la corrida | **36,6 %** | **9899 ms** | 48–52 % (límite 50 %) |
| con límite (315 r/s) | 0 % | **69,8 % de 429**, 0 % de 5xx; cada 429 en **11,8 ms** de media | 0 % (1 de 3500) | **71 ms** | 42–47 % |

En el caso sin límite, las respuestas correctas por segundo **caen por debajo de C** durante el pico (≈ 100–250/s frente a 350) y no se recuperan hasta ≈ 20 s después de que termina (figura `e8-pico`).

**Balanceo con app-3 a 0,2 CPU (210 pet/s durante 40 s):**

| Algoritmo | p50 | p99 | Errores | Reparto app-1 / app-2 / app-3 | % a app-3 |
|---|---|---|---|---|---|
| round_robin | 16 ms | **8597 ms** | 15,58 % | 2801 / 2800 / 2589 | 31,6 % |
| least_conn | 15 ms | **61 ms** | 0 % | 3291 / 3319 / 1791 | **21,3 %** |

## ¿Se cumplió?
- **C: NO** (predicho 250–300, medido **350**). El sistema aguantó más de lo predicho a partir de F02 (≈ 345 en saturación). La capacidad por backend cambia con la carga total (problema abierto de F02), y el criterio «p99 < 300 ms» todavía se cumple a 350 (88 ms). A 400 el p99 salta a 3,6 s sin errores: es una cola, no un fallo.
- **Pico sin límite: SÍ.** p99 ≥ 5 s (9,9 s), muchos `timeout_respuesta` y **errores después del pico** (36,6 %) mientras se vacía la cola. No se predijeron los **HTTP 500** (8580); su origen exacto no se verificó (la app responde 500 ante errores de la base de datos que no son de tiempo). Lo más importante: **con sobrecarga el servidor atiende menos que su capacidad** (colapso por congestión), no «al máximo».
- **Pico con límite: SÍ.** 69,8 % de 429 durante el pico (predicho 65–70 %), cada 429 en ≈ 1 RTT (11,8 ms), p99 de los atendidos 71 ms (< 300) y 0 % de 5xx. (Sobre los 60 s completos son 52,3 %, porque el minuto incluye 40 s sin pico.)
- **Balanceo: SÍ.** round_robin reparte casi a tercios (31,6 % a app-3) y el p99 sube a 8,6 s; least_conn le manda 21,3 % (predicho 20–25 %) y el p99 baja a 61 ms.
- **Cuello de botella = CPU de las apps:** cada una en ≈ 50 % (su límite de 0,5 CPU) a mitad del pico; edge 10–12 %, agente 22 %.
