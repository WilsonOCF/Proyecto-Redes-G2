# 05 — Plan de actividades (27/11 → 11/12/2026) · Propuesta final "Radiografía por capas"

## 1. Roles (cada persona es responsable de al menos una capa)

| Rol | Responsabilidad | Experimentos que lidera |
|---|---|---|
| **A — Generador CHASKI** · *líder técnico* | Go: clientes H1/H2/H3, modos de conexión, desglose por capa (`httptrace`), clasificación de errores, carga abierta, HDR, agentes y `chaski-ctl` | E9 (bonus) y apoyo en todos |
| **B — Transporte y seguridad** | TCP (handshake, TIME_WAIT, RTO, cwnd), TLS 1.3, QUIC; Wireshark con descifrado; `ss`, `nstat` | **E4, E5, E6** |
| **C — Infraestructura y red** | Docker Compose, plan de direcciones, routers con NAT, netem/tbf/fq_codel, Nginx (TLS, H3, balanceo, 429), CoreDNS, app Go + PostgreSQL | **E0, E2, E3, E8** |
| **D — Monitoreo y análisis** | Prometheus, Grafana (panel por capas y menú "elija la capa"), scripts `make eX`, gráficas en Python | **E7** y análisis de todos |
| **E — Investigación y validación real** · *coordinación* | Papers, tabla de RFC, calibración con el VPS (fibra y 4G reales), artículo IEEE, tríptico, guion de la demo | **E1** |

**Si son 4 personas:** E absorbe las tareas de D relacionadas con gráficas y el artículo, y D se encarga de Grafana y de E7.

## 2. Mínimo funcional (obligatorio para el 04/12)

1. `docker compose up` levanta la topología completa: edge, 2–3 apps, PostgreSQL, CoreDNS, 3 routers ISP, 3 agentes, Prometheus y Grafana.
2. CHASKI funciona con **H1, H2 y H3**, conexión nueva o reutilizada, y **desglose por capa**.
3. Panel de Grafana en vivo: tasa, latencia por perfil y barras por capa.
4. Experimentos **E0, E2, E5, E6 y E7** ejecutados, con predicción, medición y captura de Wireshark (4 capas cubiertas).
5. Borrador del artículo: introducción, estado del arte, arquitectura y primeros resultados.

**Extras, en orden de prioridad** (se cortan desde abajo si falta tiempo):
1. E4 (TIME_WAIT y escalones de 1 s / 3 s).
2. E8 (pico de visitas + 429 + balanceo).
3. E1 (calibración con el VPS).
4. E3 (agotamiento del NAT).
5. Menú "Profesor, elija la capa".
6. E9 (bonus *coordinated omission*).
7. Variante con 2 laptops.

## 3. Cronograma diario

| Día | A — Generador | B — Transporte/TLS | C — Infraestructura | D — Monitoreo | E — Investigación |
|---|---|---|---|---|---|
| **Jue 26/11** (noche) | Instalar Go; *Tour of Go* | Instalar Wireshark; repasar el handshake TCP y TLS 1.3 | **Prueba crítica:** netem dentro de un contenedor + `nginx -V \| grep http_v3` | Instalar Docker y Python | Imprimir las 2 hojas y las fichas de los papers |
| **Vie 27/11** | Presentación del pre-proyecto (todos). Después: repositorio, cliente H1/H2 con desglose por capa | Leer RFC 9293 §3.5–3.8 y RFC 6298 | Compose: redes, IP fijas, edge con TLS 1.3 | Prometheus + Grafana | Overleaf (IEEE); `ping`, `mtr` y `traceroute` al VPS desde fibra y 4G |
| **Sáb 28/11** | Cliente H3 (quic-go); modos de conexión | Archivo de claves TLS → Wireshark descifrando H2 | Routers ISP: forwarding, NAT, netem en las dos interfaces | Panel v1 (tasa, latencia por perfil) | Estado del arte (secciones I–II) |
| **Dom 29/11** | Carga abierta (constante/Poisson) + métricas | Guía de filtros de Wireshark por experimento | CoreDNS; app Go + PostgreSQL; 3 backends | Panel de barras por capa | Tabla de RFC del artículo |
| **Lun 30/11** | **Integración de punta a punta** (todos): agente → router → edge → app → BD | | | | |
| **Mar 01/12** | Clasificación de errores; agentes + `chaski-ctl` | **E6** (predicción de 4 vs 3 RTT y medición) | **E0** (lista de verificación) | Scripts `make e0`, `make e6` | Redactar el método (predicción → evidencia → RFC) |
| **Mié 02/12** | Escenario "página" (1 HTML + 30 objetos) | **E5** (pérdida del 3 %, cwnd, retransmisiones) | **E2** (saturación del 4G, pfifo vs fq_codel) | **E7** (H1/H2/H3 × redes) | Escribir resultados de E0 y E6 |
| **Jue 03/12** | Congelar el mínimo funcional | Capturas para el artículo | Congelar el compose; `compose.lite.yml` | Gráficas | **Avance del artículo** listo; repasar para el test |
| **Vie 04/12** | **Hito: avance del artículo + test + demo del mínimo funcional** (todos). Anotar las observaciones del profesor | | | | |
| **Sáb 05/12** | Carga con pico (para E8) | **E4a** (TIME_WAIT, tope de ≈ 470/s) | Rate limiting (429), `least_conn` | Menú "elija la capa" (botones → scripts) | Aplicar las observaciones al artículo |
| **Dom 06/12** | Soporte a E4 y E3 | **E4b** (cola de aceptación pequeña, escalones de 1 s y 3 s) | **E3** (NAT con rango de puertos reducido) | Análisis de E2, E5 y E7 con IC | **E1** (comparar el VPS real con los perfiles; ajustar netem) |
| **Lun 07/12** | **E9** bonus (wrk vs CHASKI) | Repetir E5 y E7 con los perfiles calibrados | **E8** (pico, balanceo y 429) | Análisis de E3, E4 y E8 | Discusión de resultados |
| **Mar 08/12** | Corrección de errores y pulido | Paquete de capturas de la demo (filtros preparados) | Variante de 2 laptops (si hay tiempo) | Figuras finales | Artículo completo; borrador del tríptico |
| **Mié 09/12** | **Congelamiento del código** + ensayo 1 de la demo (cronometrado) | | | Exportar imágenes (`docker save \| gzip`) | Tríptico final |
| **Jue 10/12** | Ensayo 2 + **video de respaldo de cada botón** + revisión del artículo; simulacro de preguntas: cada persona explica su capa | | | | |
| **Vie 11/12** | **Presentación final: "Profesor, elija la capa"** | | | | |

```mermaid
gantt
  title CHASKI — Radiografía por capas (G2)
  dateFormat  YYYY-MM-DD
  axisFormat  %d/%m
  section Hitos
  Pre-proyecto + papers         :milestone, 2026-11-27, 0d
  Avance + test (mínimo funcional) :milestone, 2026-12-04, 0d
  Presentación final            :milestone, 2026-12-11, 0d
  section Infraestructura
  Topología, routers, NAT, netem :2026-11-27, 4d
  Rate limit, NAT reducido, 2 laptops :2026-12-05, 4d
  section Generador
  H1/H2/H3 + capas + agentes     :2026-11-27, 5d
  Pico, página, bonus            :2026-12-02, 6d
  section Experimentos
  E0 E2 E5 E6 E7                 :2026-12-01, 3d
  E1 E3 E4 E8 E9                 :2026-12-05, 3d
  section Documentación
  Artículo                       :2026-11-27, 12d
  Tríptico + ensayos             :2026-12-08, 3d
```

## 4. Estimación de esfuerzo

| Bloque | Horas |
|---|---|
| Aprendizaje (Go, Linux networking, TCP/TLS/QUIC, Wireshark, Docker) | 35 |
| Infraestructura y red | 30 |
| Generador CHASKI (versión enfocada) | 30 |
| Experimentos E0–E9 (predicción, ejecución, capturas) | 35 |
| Monitoreo, análisis y gráficas | 15 |
| Artículo, tríptico, papers, demo y ensayos | 25 |
| **Total** | **≈ 170 h**, unas 34 h por persona en 5 personas |

## 5. Forma de trabajo

- Repositorio en GitHub con ramas por funcionalidad y PR revisado por otra persona.
- Daily de 10 minutos: qué hice, qué haré, qué me bloquea.
- **Ficha por experimento** (plantilla común): capa · predicción con cálculo · comando para provocarlo · evidencia (captura y filtro de Wireshark) · RFC · mitigación · resultado. Estas fichas alimentan directamente el artículo y el tríptico.
- **IA:** úsenla para aprender y revisar. Cada integrante debe poder explicar su capa sin ayuda.

## 6. Checklist del 27/11

- [ ] Las **2 hojas** (`04-preproyecto-2-hojas.md`, exportadas a PDF o Word) con los nombres.
- [ ] Las **6 publicaciones** (`03-papers.md`), con una ficha por paper.
- [ ] El **esquema** (incluido en las 2 hojas; versión gráfica: el Mermaid de `02` renderizado en mermaid.live).
- [ ] Este **plan de actividades**.
- [ ] (Si se puede) captura de la prueba de netem funcionando y un `traceroute` real al VPS.
- [ ] Las **preguntas para el profesor**: ¿le parece bien el enfoque por capas? ¿Docker en lugar de VMs? ¿Podemos usar el VPS solo para calibrar? ¿Qué evaluará el test del 04/12 y qué formato debe tener el artículo? ¿Simular pérdida de paquetes se cruza con el tema de G10?
