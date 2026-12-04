# F04 — Valores esperados de las comprobaciones extra (antes de medir)

Requisitos que solo tenían pruebas unitarias o no se habían probado en el laboratorio.

## A. Tope de peticiones en vuelo (requisito 4)
`max_en_vuelo: 1`, 200 pet/s constante durante 5 s, agente-fibra, `/api/productos`, `reutilizar`.
- Con una sola petición a la vez y ≈12 ms cada una (F04: p50 12,1 ms), caben ≈ 80 pet/s, no 200.
- Se planifican **1000** y salen **1000** (no se descarta ninguna). El CSV tiene **1000 filas**.
- `esperas_por_maximo` > 900 (casi todas encuentran el hueco ocupado).
- La prueba dura ≈ 1000 × 12 ms ≈ 12 s (no 5 s).
- Latencia desde el envío: p50 ≈ 12 ms. **Latencia desde el plan: p99 de varios segundos** (la última se planificó en 5 s y sale en ≈12 s, así que espera ≈ 7 s). Es la diferencia que oculta la omisión coordinada.

## B. `--keylog` con Wireshark (requisito 7)
Captura en agente-fibra + keylog de `probe --proto h2`; tshark (Windows) con `tls.keylog_file`:
- Sin keylog: solo se ve `TLSv1.3 Application Data`.
- Con keylog: aparecen las tramas HTTP/2 `HEADERS` con `:path /healthz` y `:status 200`.

## C. Timeout de conexión en el laboratorio (requisito 6)
Regla temporal en isp-fibra que descarta los SYN hacia el puerto 444 del edge; `probe --url https://tienda.g2.lab:444/ --timeout 2s`:
- Clase **`timeout_conexion`**; DNS ≈ 10 ms; total ≈ 2000 ms + DNS. Tras quitar la regla, el puerto 444 vuelve a dar `rechazada`.
