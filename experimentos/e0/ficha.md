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
| Resultado medido | pendiente |
| ¿Se cumplió? | pendiente |
| Explicación de la diferencia | pendiente |
| Limitaciones | pendiente |
