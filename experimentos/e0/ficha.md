# E0 — Verificación funcional

| Campo | Contenido |
|---|---|
| Capa | todas (smoke test) |
| Pregunta | ¿cada pieza del laboratorio hace lo que dice, antes de medir nada? |
| Predicción | **Los 17 puntos salen ✓.** F01–F06 ya se verificaron uno por uno; no espero fallas. Si algo falla será un efecto de RAM/arranque (p. ej. `bbr` ausente), no de diseño. |
| Cómo se provoca | `python lab.py e0` (cada comprobación es un comando real; el resultado va a `resultados/e0/checklist.md`) |
| Evidencia | salida del comando de cada fila (se guarda en `resultados/e0/<fecha-hora>/`) |
| RFC | 1035 (DNS), 9293 (TCP), 8446 (TLS 1.3), 7301 (ALPN), 9112/9113/9114 (HTTP/1.1, 2, 3), 7838 (Alt-Svc), 9110 §15.4 (redirección) |
| Mitigación | no aplica |
| Resultado medido | **21 de 21 en ✓** (`resultados/e0/checklist.md`; 17 puntos de la lista + 3 RTT + 1 Grafana desde Windows). RTT: 10,5 / 61,0 / 200,6 ms. |
| ¿Se cumplió? | Sí. (Predije «17 puntos»; la lista real quedó en 21 porque separé las 3 rutas, añadí el RTT de cada perfil y Grafana desde Windows.) |
| Explicación de la diferencia | Dos corridas previas dieron 20/21: el fallo era mi comprobación de BD (el regex no cruzaba el salto de línea), no el laboratorio. Se corrigió y se descartaron esas dos carpetas. |
| Limitaciones | La comprobación de BD inserta un pedido real cada vez. No incluye BBR ni la carga bajo estrés. Prometheus solo cuenta 7 objetivos *up*, no revisa que haya datos. |
