# F01 — Topología base, DNS, TLS y edge

**Objetivo:** `docker compose up -d` levanta redes, CoreDNS, edge Nginx con TLS 1.3 y H1/H2/H3, y 3 apps provisionales.

## Tareas
1. `compose.yml` con las 6 redes e IP fijas de `CLAUDE.md`, límites de RAM/CPU de la sección 2 de `02-propuesta-recomendada.md` y `cpuset` separados (servidor bajo prueba vs generadores). Publica puertos solo en `127.0.0.1`.
2. `dns/`: CoreDNS con zona `g2.lab` (`tienda.g2.lab → 10.30.0.80`, TTL 60).
3. `certs/`: script en contenedor que genera CA propia + certificado **ECDSA P-256** para `tienda.g2.lab` (con SAN).
4. `edge/`: nginx mainline. 443/tcp (TLS 1.3, ALPN h2 y http/1.1), 443/udp (`listen 443 quic reuseport; http3 on;`), `Alt-Svc`, redirección 80→443, `upstream` con keepalive, estáticos, `stub_status` en mgmt:8080. Añade **8081 en claro solo en net-core**, que se usará en E4.
5. Estáticos: `/estatico/5MB.bin`, y `/pagina/` con `index.html` (≈15 KB) + 30 objetos de 20 KB. Contenido **no comprimible** (aleatorio) y sin gzip.
6. Apps provisionales que respondan algo en :8000 (se reemplazan en F02).
7. Contenedor `bench` en net-core con curl (con HTTP/3 si la imagen lo trae), dig, wrk, tcpdump.

## Trampas
- El certificado debe ser **pequeño** (ECDSA, cadena corta): si supera 3× lo que envió el cliente, la protección anti-amplificación de QUIC (RFC 9000 §8.1) añade 1 RTT y arruina la predicción de E6.
- El primer orden de interfaces `eth0/eth1` **no está garantizado** cuando un contenedor tiene varias redes: identifica las interfaces por su IP, no por su nombre (o usa `interface_name` de Compose).
- `quic_gso off` para que las capturas muestren paquetes reales.

## Criterio de aceptación (pegar salida)
- `dig @10.30.0.53 tienda.g2.lab` desde bench → 10.30.0.80
- `curl -v --cacert` muestra TLSv1.3 y ALPN h2; con `--http1.1` también funciona; H3 responde (curl http3 o lo que haya; si no hay cliente, se valida en F05 y se anota).
- `docker compose ps`: todo *healthy*; RAM total anotada en `ESTADO.md`.
