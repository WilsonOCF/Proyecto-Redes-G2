# F13 — Menú "Profesor, elija la capa"

**Objetivo:** página local con 5 botones (Enlace · Red · Transporte · Presentación/Seguridad · Aplicación).

## Tareas
1. `demo/menu.py` (biblioteca estándar, **escucha solo en 127.0.0.1**) + una página HTML sin dependencias de Internet. Ejecuta **únicamente** una lista fija de comandos de `lab.py` (nada de texto libre del navegador hacia la consola).
2. Cada botón muestra: pregunta · **predicción** (con cálculo) · "Provocar" · medición en vivo · evidencia (filtro de Wireshark y comando) · RFC · "Mitigar" · comparación antes/después.
3. Versión **corta** de cada experimento: ≤ 60 s por botón (E4 con rango reducido, E5 con archivo más pequeño, etc.), más `Restaurar todo`.
4. Modo respaldo: si el laboratorio no responde, muestra los resultados guardados, **con el rótulo visible "resultado grabado el …"**.
5. Letra grande y contraste para proyector; panel de Grafana en modo kiosco al lado.

## Criterio de aceptación
Los 5 botones ejecutados 3 veces seguidas sin reiniciar nada; `Restaurar` deja los perfiles originales; tiempos anotados.
