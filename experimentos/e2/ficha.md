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
pendiente

## ¿Se cumplió?
pendiente
