# F05 — CHASKI HTTP/3 y carga de página

**Objetivo:** añadir `h3` con quic-go y el escenario "página" (1 HTML + 30 objetos) para H1, H2 y H3.

## Tareas
1. Cliente H3 con `quic-go/http3.Transport`, **directo** a UDP 443 (sin esperar `Alt-Svc`), con el mismo resolver DNS y keylog. Sin 0-RTT.
2. Desglose H3: DNS, **QUIC (transporte+TLS juntos)**, primer byte, transferencia. En el CSV, `tcp_ms` vacío y `tls_ms` = handshake QUIC (documentarlo). Instrumentar en el `Dial`, porque `httptrace` no cubre QUIC por completo.
3. `chaski pagina --proto h1|h2|h3 --reps N`: descarga `index.html`, después los 30 objetos en paralelo; mide tiempo total de página y tiempo de término de cada objeto.
   - H1: máximo 6 conexiones (`MaxConnsPerHost`). H2: **una** conexión. H3: **una** conexión. Conexiones nuevas en cada repetición.
4. Verificar el buffer UDP (aviso de quic-go sobre `rmem_max`) y anotarlo.

## Criterio de aceptación
`probe --proto h3` funciona desde los tres agentes; con `conntrack`/tcpdump se ve UDP 443; `pagina` descarga 31/31 objetos con los tres protocolos en fibra y en mala; comprobado que H2 usa 1 conexión TCP y H1 usa 6.
