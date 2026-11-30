# F09 — E7 (HTTP/1.1 vs HTTP/2 vs HTTP/3) y análisis

## E7
- Página de 1 + 30 objetos. {H1, H2, H3} × {fibra, 4g, mala} × 10 repeticiones, **orden aleatorio** (evita que una variación de la laptop favorezca a un protocolo). Además, en la red mala: {0 %, 3 %} de pérdida.
- Hipótesis, escritas antes: sin pérdida H2 ≈ H3 (salvo el RTT que ahorra el handshake); con pérdida H2 sufre bloqueo de cabeza de línea y H3 no; H1 con 6 conexiones resiste mejor la pérdida que H2 con 1.
- Evidencia: en el pcap descifrado, un segmento TCP perdido y varios streams H2 detenidos; en QUIC, otros streams siguen avanzando. Gráfica de término de cada objeto.

## Cuidado con la interpretación
El **emisor** es nginx y su QUIC tiene su **propio control de congestión**, que no es el CUBIC del kernel. Una diferencia H2/H3 mezcla (a) bloqueo HOL, (b) control de congestión distinto y (c) QUIC en espacio de usuario. Averigua cuál usa la versión instalada (documentación/changelog de nginx.org), escríbelo en limitaciones y no atribuyas todo a HOL. **Rechazar la hipótesis también es un resultado válido.**

## Análisis (`analisis/`, Python con venv: pandas, scipy, matplotlib)
- Media/mediana e IC 95 % (bootstrap), prueba de Mann-Whitney H2 vs H3 por condición, tamaño del efecto.
- Figuras listas para el artículo (E2, E5, E6, E7): PDF y PNG, texto legible en dos columnas, en blanco y negro se distinguen.
- `python analisis/generar.py` regenera **todo** desde `resultados/`.

## Criterio de aceptación
90+ cargas completas, tabla con IC 95 %, ficha de E7 y todas las figuras regenerables con un comando.
