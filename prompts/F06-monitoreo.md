# F06 — Agentes, control y monitoreo en vivo

**Objetivo:** lanzar carga desde los 3 barrios a la vez y verla en Grafana.

## Tareas
1. `chaski agente`: servicio en cada agente (API en 10.50.0.2x:7000; `/metrics` en :9100). Endpoints: `POST /iniciar` (escenario), `POST /detener`, `GET /estado`, `GET /resultado`. Escucha **solo en mgmt**.
2. `chaski-ctl` (10.50.0.5): reparte un escenario a uno o varios agentes, con inicio sincronizado, recoge los resultados en `resultados/` y fusiona histogramas.
3. Métricas Prometheus: peticiones por perfil/proto/estado, errores por clase, histograma de latencia (planificada) con cubetas de 5 ms a 10 s, tiempo por capa (dns, tcp, tls, ttfb, transferencia), peticiones en vuelo.
4. Prometheus (scrape 2 s) + nginx exporter. Grafana **provisionado por archivo** (sin configuración manual), acceso anónimo de solo lectura en 127.0.0.1:3000. Panel "Radiografía por capas":
   tasa por perfil · p50/p99 por perfil · **barras apiladas por capa y perfil** · errores por clase · 429/5xx · CPU y peticiones por backend.

## Trampas
- Las métricas y el control viajan por net-mgmt; confirmar que **no** pasan por los routers emulados.
- Pocas etiquetas: no poner la URL completa como etiqueta.

## Criterio de aceptación
Un comando lanza 60 s de carga en los 3 perfiles; el panel muestra los tres con latencias claramente distintas; RAM total del laboratorio < 4 GB (anotar `docker stats --no-stream`).
