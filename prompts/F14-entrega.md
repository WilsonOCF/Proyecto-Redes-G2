# F14 — Entrega final

Hacer en 3 sesiones separadas: **(A)** artículo, **(B)** tríptico y entregables, **(C)** paquete y demo.

## A. Artículo final
Completar resultados, discusión (predicción vs medición, por qué fallaron las que fallaron), limitaciones (una sola laptop, red emulada, control de congestión de nginx QUIC, kernel WSL2) y conclusiones. Repetir la tabla `cifra → archivo`. Corregir las referencias marcadas `[VERIFICAR]`.

## B. Tríptico y entregables del enunciado
- Tríptico A4 de dos caras, imprimible: problema, esquema, experimentos por capa, 2–3 resultados con gráfica, conclusiones, integrantes.
- `entregables/` con un archivo por letra: **a)** diagrama (actualizar los `.drawio` a lo realmente construido), **b)** servicios por servidor, **c)** protocolos entre servidores, **d)** estándares/RFC por protocolo (comprobar cada número en rfc-editor.org), **e)** protocolo de pruebas con resultados, **f)** Docker en lugar de VM: imágenes + `LEEME.md` de instalación.

## C. Paquete y demo
- `docker save | gzip` de las imágenes propias; probar en **otra laptop** desde cero siguiendo solo el `LEEME.md`.
- Guion cronometrado de 12–15 min (sección 7 de `02-propuesta-recomendada.md`) con quién habla, y 40 preguntas del jurado con respuesta, agrupadas por capa.
- Lista de verificación de la mañana del 11/12.

## Lo que debe hacer el humano
Dos ensayos completos, video de respaldo de cada botón y simulacro de preguntas: cada integrante explica su capa sin ayuda.
