# E0 — Verificación funcional (30/11/2026 03:59)

**21 de 21 comprobaciones en ✓.**

| | Comprobación | Evidencia (salida real) |
|---|---|---|
| ✓ | DNS (tienda.g2.lab → 10.30.0.80) | 10.30.0.80 |
| ✓ | TCP (puerto 443 abre) | 10.30.0.80 (10.30.0.80:443) open |
| ✓ | TLS 1.3 con la CA del lab | Protocol: TLSv1.3, Verify return code: 0 (ok) |
| ✓ | ALPN negocia h2 | ALPN protocol: h2 |
| ✓ | HTTP/1.1 | 200 1.1 |
| ✓ | HTTP/2 | 200 2 |
| ✓ | HTTP/3 | 200 3 |
| ✓ | Alt-Svc anuncia h3 | alt-svc: h3=":443"; ma=86400 |
| ✓ | Redirección 80 → 443 | 301 https://tienda.g2.lab/ |
| ✓ | Balanceo entre 3 backends (10/10/10) | app-1=10 / app-2=10 / app-3=10 |
| ✓ | Base de datos (POST /api/pedido) | pedido id 3 guardado en PostgreSQL (filas: 1) |
| ✓ | NAT (conntrack en isp-fibra) | tcp      6 119 TIME_WAIT src=10.20.1.10 dst=10.30.0.80 sport=49610 dport=443 src=10.30.0.80 dst=10.30.0.11 spo |
| ✓ | Ruta fibra pasa por su router | 10.30.0.80 via 10.20.1.254 dev isp0 src 10.20.1.10 / salto 1: 10.20.1.254 |
| ✓ | Ruta 4g pasa por su router | 10.30.0.80 via 10.20.2.254 dev isp0 src 10.20.2.10 / salto 1: 10.20.2.254 |
| ✓ | Ruta mala pasa por su router | 10.30.0.80 via 10.20.3.254 dev isp0 src 10.20.3.10 / salto 1: 10.20.3.254 |
| ✓ | RTT fibra | 10.5 ms (esperado 10 ±20 %) |
| ✓ | RTT 4g | 61.0 ms (esperado 60 ±20 %) |
| ✓ | RTT mala | 200.6 ms (esperado 200 ±20 %) |
| ✓ | Prometheus: 7 objetivos up | 7 objetivos up, 0 down |
| ✓ | Grafana responde (red mgmt) | {   "database": "ok",   "version": "12.1.0",   "commit": "ccd7b6ce7ea6184b8c7eb1 |
| ✓ | Grafana responde (Windows) | HTTP 200 desde Windows (127.0.0.1:3000) |
