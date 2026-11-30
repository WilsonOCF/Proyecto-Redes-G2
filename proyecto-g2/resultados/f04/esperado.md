# F04 — Valores esperados (escritos y commiteados ANTES de medir)

## 1. `chaski probe` desde agente-mala (RTT 200 ms, pérdida 0, 2/1 Mbit/s)

Cada fase de la conexión cuesta **1 RTT** más lo que tarda en "salir" por el enlace lento:

| Fase | Qué viaja | Predicción |
|---|---|---|
| DNS | consulta UDP (~75 B a 1 Mbit/s ≈ 0,6 ms) + respuesta (~110 B a 2 Mbit/s ≈ 0,5 ms) | **200–203 ms** |
| TCP | SYN → SYN-ACK (~74 B cada uno) | **200–202 ms** |
| TLS 1.3 | ClientHello (~300 B ≈ 2,4 ms) → ServerHello…Finished (~1,3 KB ≈ 5 ms) + firma ECDSA | **203–212 ms** |
| Primer byte `/healthz` | GET → respuesta que nginx genera sin la app | **200–205 ms** |
| Total | DNS + TCP + TLS + primer byte + transferencia | **≈ 4 RTT = 805–825 ms** |

- Con `--proto h2` las mismas cifras (TLS 1.3 sigue siendo 1 RTT; el cliente Go no espera los SETTINGS del servidor para enviar la petición).
- El protocolo negociado coincide con el pedido (`HTTP/1.1` y `HTTP/2.0`). La conexión no es reutilizada.
- Criterio de la fase: DNS ≈ TCP ≈ TLS ≈ 200 ms. Tolerancia propuesta: ±10 % (180–220 ms).

## 2. `chaski run` a 100 pet/s constante durante 30 s (agente-fibra, `/api/productos`, `reutilizar`)

- Planificador determinista: instantes 0, 10, 20 … 29 990 ms → **exactamente 3000 filas** (criterio: 3000 ± 1).
- 0 errores: la ruta aguanta ~3565 pet/s (F02) y 100 pet/s es < 3 % de eso.
- Retraso del despachador (`t_envio − t_plan`): p99 < 5 ms. Por eso `total_plan_ms` ≈ `total_envio_ms`.
- Latencia con fibra (RTT 10 ms) y conexión reutilizada: p50 entre 10 y 15 ms.
- Tope de peticiones en vuelo no alcanzado (0 esperas).
