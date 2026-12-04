# E2 — Enlace: bufferbloat en el 4G (cola pfifo frente a fq_codel)

| Campo | Contenido |
|---|---|
| Capa | enlace (cola del router en el cuello de botella) |
| Pregunta | si unas descargas grandes saturan el enlace de 20 Mbit/s, ¿cuánto suben la latencia de las peticiones pequeñas y el ping? ¿Lo arregla una cola inteligente sin tocar el servidor? |
| Cómo se provoca | `python lab.py e2 --reps 5`. En `isp-4g`: RTT 60 ms, 20/5 Mbit/s y **pérdida 0 %** (ver nota). Desde `agente-4g`, durante 30 s: **4 descargas simultáneas** de 5 MiB en bucle (`curl --http1.1`, cada una con su conexión) + **peticiones pequeñas a 5/s** (`chaski run`, H2, conexión reutilizada, `/healthz`) + **ping** cada 0,2 s. Casos: sin carga · pfifo (1000 paquetes) · fq_codel. 5 repeticiones de 30 s. |
| Evidencia | `tc -s qdisc` de `isp-4g` cada segundo (backlog, descartes); RTT del ping y de las peticiones; `docker stats` del edge y las apps (CPU **baja**: el problema no es el servidor). |
| RFC | 7567 (recomendaciones de gestión de colas, AQM); 8289 (CoDel); 8290 (FQ-CoDel); 792 (ICMP eco) |
| Mitigación | fq_codel (o CAKE) en el router del cuello de botella |

**Nota sobre la pérdida:** con el 0,5 % del perfil 4G y 60 ms, Mathis limita cada flujo a ≈ (1460·8/0,06)·1,22/√0,005 ≈ 3,4 Mbit/s: 4 flujos no llenarían 20 Mbit/s y la cola nunca crecería. Por eso **E2 se mide con pérdida 0 %**; así se aísla el efecto de la cola.

## Predicción (escrita y commiteada ANTES de medir, 03/12/2026)

Cola pfifo llena: 1000 paquetes × 1514 B × 8 / 20 Mbit/s ≈ **606 ms** de espera.

| Caso | Ping (mediana) | Petición pequeña H2 (mediana) | backlog `tc` | Throughput total de las descargas |
|---|---|---|---|---|
| sin carga | **≈ 60 ms** (60–63) | ≈ 61 ms (60–65) | ≈ 0 | — |
| pfifo + 4 descargas | **≈ 660 ms** (60 + 600; rango 400–700) → ≈ **11×** | ≈ 660 ms (400–700) | cientos de paquetes, cerca de 1000; descartes > 0 | ≈ 19 Mbit/s |
| fq_codel + 4 descargas | **≈ 60–80 ms** | ≈ 61–90 ms | decenas de paquetes como mucho; descartes de CoDel > 0 | ≈ 19 Mbit/s (casi igual) |

- **Criterio de la fase:** con pfifo, la mediana del ping es **≥ 5× la de sin carga (≥ 300 ms)**; con fq_codel mejora de forma clara (cerca de la de sin carga).
- **Por qué fq_codel arregla:** separa cada flujo en su propia cola (el ping y la conexión de las peticiones pequeñas son flujos «ligeros» y salen primero) y CoDel descarta paquetes de los flujos grandes cuando su espera pasa de 5 ms durante 100 ms, para que CUBIC reduzca la ventana.
- **El servidor no es el problema:** CPU del edge < 20 % de su límite durante la carga.
- El throughput total casi no cambia entre pfifo y fq_codel: fq_codel no quita ancho de banda, solo quita **espera**.

## Resultado medido
Corrida `resultados/e2/2026-12-03_22-43-50/` (5 repeticiones de 30 s; tabla completa en `resumen.md`, figuras `e2-latencia` y `e2-cola`).

| Caso | Ping mediana (IC 95 %) | p90 | × sin carga | Petición H2 mediana | backlog mediana / máx. | descartes por rep. | bajada |
|---|---|---|---|---|---|---|---|
| sin carga | 60,5 ms (60,5–60,5) | 60,7 | 1,0× | 61,0 ms | 0 / 0 | 0 | — |
| pfifo + 4 descargas | **255,0 ms** (248,0–260,0) | 335,0 | **4,2×** | 252,8 ms | 306 / 532 paq. | **0** | 19,3–19,7 Mbit/s |
| fq_codel + 4 descargas | **60,5 ms** (60,4–60,5) | 60,9 | 1,0× | 61,0 ms | 5 / 299 paq. | 421–572 | 19,0–19,2 Mbit/s |

CPU del edge durante la carga: ≈ 0,5 % (`docker stats`); 0 errores en las peticiones pequeñas.

## ¿Se cumplió?
- **pfifo: NO se cumplió.** Se predijo ≈ 660 ms (400–700) y ≥ 5×; se midió 255 ms (4,2×). La cola **nunca se llenó**: backlog máximo 532 de 1000 paquetes y 0 descartes. La espera añadida (≈ 195 ms) sí corresponde a ≈ 300 paquetes en cola (300 × 1514 B × 8 / 20 Mbit/s ≈ 182 ms), así que la fórmula es correcta; lo que falló fue suponer que la cola llegaría a 1000.
- **Hipótesis (no verificada):** cada descarga es de solo 5 MiB (≈ 8 s a ≈ 5 Mbit/s por flujo) y luego se reinicia en una conexión nueva; CUBIC sale de *slow start* por HyStart al ver subir el RTT, y los flujos nunca llegan a la ventana necesaria para llenar 1000 paquetes. En E5, con un solo flujo largo sin pérdida, el RTT sí llegó a ≈ 5 s. Comprobarlo exigiría repetir con descargas largas (no se hizo).
- **fq_codel: SÍ se cumplió.** El ping vuelve exactamente al valor sin carga (60,5 ms) y CoDel descarta 421–572 paquetes por repetición, con casi el mismo throughput (≈ 19,1 frente a ≈ 19,6 Mbit/s).
- **Servidor no es el problema: SÍ** (CPU del edge ≈ 0,5 %).
- Conclusión honesta: el bufferbloat aparece (×4,2 en la latencia) y fq_codel lo elimina por completo, pero la magnitud fue menor que la predicha.
