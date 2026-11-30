# F04 — CHASKI núcleo: HTTP/1.1, HTTP/2, desglose por capa y carga abierta

**Objetivo:** el binario `chaski` en Go, legible y con pruebas. HTTP/3 queda para F05.

## Comandos
- `chaski probe --proto h1|h2 --url ...` → una petición y tabla de tiempos por capa: DNS, TCP, TLS, primer byte, transferencia, total.
- `chaski run --escenario archivo.yaml` → carga; escribe CSV por petición + JSON resumen.

## Requisitos
1. **Protocolo** con `http.Transport.Protocols` (Go ≥ 1.24). Verificar que el protocolo negociado sea el pedido y fallar si no.
2. **Modos de conexión:** `nueva` (una por petición), `reutilizar`, `por-usuario`.
3. **Desglose** con `net/http/httptrace`.
4. **Carga abierta:** constante, Poisson (semilla fija) y pico {base, max, inicio, duración}. Cada petición tiene un instante planificado; se guardan **dos** latencias: desde el instante planificado (la correcta) y desde el envío real. Si se alcanza el máximo de peticiones en vuelo, se registra; no se descarta en silencio.
5. **Histogramas HDR**; p50/p90/p99/p99.9/máx. Nunca promediar percentiles: fusionar histogramas.
6. **Clasificación de errores:** dns, timeout de conexión, rechazada, sin puertos (`EADDRNOTAVAIL`), reset, timeout de respuesta, tls, http 429, http 5xx, otro.
7. `--keylog` (`tls.Config.KeyLogWriter`) para Wireshark.
8. CSV: `t_plan, t_envio, perfil, proto, conexion, ruta, estado, error, dns_ms, tcp_ms, tls_ms, ttfb_ms, transf_ms, total_envio_ms, total_plan_ms, bytes, reutilizada`.
9. Paquetes pequeños: `internal/carga`, `internal/cliente`, `internal/medida`, `internal/escenario`. Pruebas unitarias del planificador, de la clasificación de errores y de la fusión de histogramas. `go vet` y `go test -race` dentro de Docker.

## Trampas
- **DNS:** Docker intercepta con 127.0.0.11. CHASKI debe usar un `net.Resolver` propio (`PreferGo`, `Dial` a 10.30.0.53:53) para que la consulta pase por el router emulado, y el nombre con punto final o sin dominios de búsqueda.
- **Cierre activo (E4):** `DisableKeepAlives` manda `Connection: close` y **cierra primero el servidor**, así que el TIME_WAIT queda en el lado equivocado. El modo `nueva` debe ofrecer `cierre: cliente` (petición con keep-alive, leer el cuerpo y cerrar el socket desde CHASKI) y `cierre: servidor`.
- Leer siempre el cuerpo completo antes de cerrar, o el tiempo de transferencia será falso y podría enviarse RST.

## Criterio de aceptación
Pruebas en verde; `probe` desde `agente-mala` (con pérdida 0) muestra DNS≈TCP≈TLS≈ 200 ms cada uno; `run` a 100/s constante durante 30 s produce 3000 ±1 filas.
