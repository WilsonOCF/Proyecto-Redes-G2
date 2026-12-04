# Lista de verificación — mañana del 11/12 (presentación final)

## La noche anterior
- [ ] `git pull` en la laptop de la demo y en la de respaldo.
- [ ] Copiar `entregables/imagenes/` (≈ 680 MB) en un USB.
- [ ] Imprimir el tríptico: `triptico/triptico.pdf`, A4, doble cara, voltear por el borde corto, tamaño real.
- [ ] Imprimir o tener a mano `docs/preguntas-jurado.md` y `docs/guion-final-1112.md`.
- [ ] Videos de respaldo de los 5 botones en la laptop (y en el USB).
- [ ] Cargar la laptop. Desactivar actualizaciones automáticas de Windows.

## 1 hora antes
- [ ] Cerrar navegadores y programas pesados (hacen falta ≥ 3 GB de RAM libres).
- [ ] Abrir Docker Desktop y esperar a que diga *Engine running*.
- [ ] BBR (se pierde al reiniciar Windows):
  `docker run --rm --privileged --pid=host alpine:3.23 nsenter -t 1 -m -- modprobe tcp_bbr`
- [ ] `docker compose up -d --wait` y luego `python lab.py estado`: 18 contenedores en marcha.
- [ ] `python lab.py e0` → **21/21**. Si sale menos, `docker compose restart` y repetir.
- [ ] `python lab.py demo restaurar` → «perfiles, algoritmo de congestión y edge restaurados».

## 15 minutos antes
- [ ] `python demo/menu.py` y abrir http://127.0.0.1:8765. Toca las 5 paradas del camino: cada una debe mostrar su animación y el resultado grabado. Prueba también la vista «Lo que medimos». Si la interfaz nueva falla, el menú anterior sigue en http://127.0.0.1:8765/clasico.
- [ ] Probar **un** botón corto (Seguridad, ≈ 7 s) para calentar.
- [ ] Grafana en http://127.0.0.1:3000, panel «Radiografía por capas».
- [ ] Wireshark abierto con un pcap ya descifrado (keylog en *Preferencias → Protocols → TLS*).
- [ ] Pantalla del proyector duplicada y zoom del navegador al 125 %.

## Si algo falla en vivo
- Un botón tarda más de 90 s o da error: decir «este es el resultado grabado» y mostrar la tarjeta (tiene fecha) o el video.
- Docker no arranca: pasar a la laptop de respaldo (ya levantada) o usar los videos.
- Pregunta sin respuesta segura: «no lo medimos; nuestra hipótesis es …». Nunca inventar un número.
