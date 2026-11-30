# Estado del proyecto (memoria entre sesiones)

> Claude: actualiza este archivo al final de cada fase. Máximo 5 líneas por fase. Es lo primero que se lee en cada sesión nueva.

| Fase | Contenido | Estado | Fecha |
|---|---|---|---|
| F00 | Entorno y pruebas críticas | pendiente | |
| F01 | Topología base, DNS, TLS, edge | pendiente | |
| F02 | App tienda + PostgreSQL + balanceo | pendiente | |
| F03 | Routers ISP: NAT + emulación | pendiente | |
| F04 | CHASKI núcleo (H1/H2, capas, carga abierta) | pendiente | |
| F05 | CHASKI HTTP/3 + página de 31 objetos | pendiente | |
| F06 | Agentes + control + Prometheus + Grafana | pendiente | |
| F07 | lab.py + capturas + E0 + E6 | pendiente | |
| F08 | E5 + E2 | pendiente | |
| F09 | E7 + análisis | pendiente | |
| F10 | Avance del artículo + repaso (HITO 04/12) | pendiente | |
| F11 | E4 + E3 | pendiente | |
| F12 | E8 + E1 + E9 | pendiente | |
| F13 | Menú "Profesor, elija la capa" | pendiente | |
| F14 | Artículo final, tríptico, entregables, demo | pendiente | |

## Hechos medidos del entorno
(los llena F00: kernel, qdiscs disponibles, rango de puertos, versión de nginx…)

## Decisiones tomadas y por qué
- 29/11: Go se compila en Docker; `lab.py` reemplaza a make.
- 29/11: ancho de banda (HTB + cola) y retardo/pérdida (netem en IFB) van separados, para poder comparar pfifo con fq_codel.

## Problemas abiertos
(ninguno)

## Notas por fase
