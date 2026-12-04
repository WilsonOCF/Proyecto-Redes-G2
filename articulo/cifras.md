# Cifra → archivo (cada número del artículo y de dónde sale)

Regla del proyecto: ninguna cifra sin origen. Si una cifra no está aquí, no va en el artículo.

| Sección | Cifra | Archivo de origen |
|---|---|---|
| Arquitectura | nginx 1.31.10; kernel 6.18 (WSL2) | `resultados/f00/` y `resultados/e5/2026-12-03_22-26-42/entorno.json` |
| Arquitectura | quic-go v0.59.0 | `chaski/go.mod` |
| Tabla de perfiles | RTT 10,47 / 60,46 / 200,49 ms | `resultados/f03/tabla.md` |
| Tabla de perfiles | pérdida ping 0 / 0,90 / 5,90 %; esperado 1,00 y 5,91 % | `resultados/f03/tabla.md` |
| Tabla de perfiles | bajada 95,21 / 19,08 / 1,89; subida 47,54 / 4,71 / 0,94 Mbit/s | `resultados/f03/tabla.md` |
| E0 | 21 de 21 comprobaciones | `resultados/e0/checklist.md` |
| E6 | 804,5 / 622,4 / 201,0 ms en mala; 4,02 / 3,11 / 1,01 RTT; 4,40 RTT en fibra | `resultados/e6/2026-11-30_03-55-43/resumen.md` |
| E6 | ClientHello → ServerHello 200,9 ms; QUIC Initial → Handshake 200,7 ms | `resultados/e6/2026-11-30_03-55-43/evidencia-handshake.txt` |
| E6 | QUIC en fibra 12,4 ms (pred. 8–12) | `resultados/e6/2026-11-30_03-55-43/resumen.md` |
| E5 | Mathis 0,41 Mbit/s | cálculo en `experimentos/e5/ficha.md` |
| E5 | 1,87 / 1,82 / 0,38 / 1,79 Mbit/s e IC 95 % | `resultados/e5/2026-12-03_22-26-42/resumen.md` |
| E5 | 19 % y 89 % del nominal; BBR/CUBIC = 4,7× | `resultados/e5/2026-12-03_22-26-42/resumen.md` |
| E5 | ≈ 110 retransmisiones por descarga; cwnd 6–8 (CUBIC 3 %) | `resultados/e5/2026-12-03_22-26-42/resumen.md` y `ss-p3-*.txt` (cálculo en `experimentos/e5/ficha.md`) |
| E5 | RTT de `ss` hasta ≈ 5,3 s con CUBIC sin pérdida | `resultados/e5/2026-12-03_22-26-42/ss-p0-cubic-r*.txt` |
| E2 | cola llena ≈ 606 ms; predicción 400–700 ms y ≥ 5× | cálculo en `experimentos/e2/ficha.md` |
| E2 | ping 60,5 / 255,0 / 60,5 ms, IC 95 %, 4,2× | `resultados/e2/2026-12-03_22-43-50/resumen.md` |
| E2 | petición H2 252,8 ms con pfifo | `resultados/e2/2026-12-03_22-43-50/resumen.md` |
| E2 | backlog 306 / 532 paquetes, 0 descartes (pfifo); 421–572 descartes (fq_codel) | `resultados/e2/2026-12-03_22-43-50/resumen.md` (de `tc-*.txt`) |
| E2 | ≈ 300 paq. ≈ 182 ms | cálculo: 300 × 1514 × 8 / 20 Mbit/s |
| E2 | throughput 19,1 frente a 19,6 Mbit/s; CPU del edge ≈ 0,5 % | `resultados/e2/2026-12-03_22-43-50/resumen.md` (de `descargas-*.txt` y `cpu-*.txt`) |
| E7 | medianas H1/H2/H3 por condición, IC 95 % | `resultados/e7/2026-12-03_22-52-56/resumen.md` |
| E7 | Mann-Whitney p y delta de Cliff (0,0028 / −0,80; 0,21; 0,0017) | `resultados/e7/2026-12-03_22-52-56/resumen.md` |
| E7 | fracción 15.º objeto/total 0,82 frente a 0,56 | `resultados/e7/2026-12-03_22-52-56/resumen.md` |
| E7 | HTML 1226 frente a 820 ms en H3 mala; 9 de 10 cargas lentas | `resultados/e7/2026-12-03_22-52-56/cargas.csv` (columna `html_ms`) |
| Resumen | 21/21; ≈ 4 y ≈ 3 RTT; 4,7×; 4,2×; 5,0 frente a 11,4 s | `resultados/e0/checklist.md`, E6, E5, E2, E7 (filas de arriba) |
| E4 | 471 conexiones/s; 84 692 éxitos; 95 308 `sin_puertos` en 5,8 ms; 28 232 TIME_WAIT | `resultados/e4/2026-12-03_23-18-02/resumen.md`; 5,8 ms = mediana de `total_envio_ms` de las filas `sin_puertos` de `e4a-cliente-cierra.csv` |
| E4 | escalones 1/3 s y 1/2 s; 39 % afectadas; ListenOverflows 1570 | `resultados/e4/2026-12-03_23-18-02/resumen.md` |
| E4 | edge 14 005 TIME_WAIT | `resultados/e4/2026-12-03_23-18-02/tw-edge-servidor-cierra.txt` |
| E3 | 1000 establecidas, puertos 20000–20999, 100 SYN-SENT | `resultados/e3/2026-12-03_23-31-30/resumen.md` y `principal.txt` |
| E3 | 3000/3000 a 20/s con 1000 TIME_WAIT en conntrack | `resultados/e3/2026-12-03_23-31-30/resumen.md` |
| E8 | C = 350; p99 88 ms y 3591 ms | `resultados/e8/2026-12-03_23-36-57/resumen.md` |
| E8 | 69,8 % de errores / de 429 en el pico; 36,6 % después; 429 en 11,8 ms | cálculo por ventanas (0–20, 20–40, 40–60 s de `t_plan`) en `pico-sin-limite.csv` y `pico-con-limite.csv`, descrito en `experimentos/e8/ficha.md` |
| E8 | p99 9,9 s y 71 ms; least_conn 61 ms (21,3 %) frente a 8,6 s (31,6 %); CPU apps ≈ 50 % | `resultados/e8/2026-12-03_23-36-57/resumen.md` |
| E9 | CHASKI p99 0,92 s; wrk p99 830 ms, media 39,4 ms, 7901 pet/s | `resultados/e9/2026-12-03_23-47-32/resumen.md` y `wrk.txt` |
| Tabla por capa | todas sus cifras | filas de arriba |

