# E3 — Resultado (generado por analisis/e3.py)

## Principal: 1100 conexiones simultáneas, 1000 puertos de NAT

- sockets.py: pedidas 1100, **establecidas 1000**, fallidas 0, sin respuesta tras 20 s 100.
- conntrack ESTABLISHED a :8081: `1000`
- puertos traducidos (mín, máx, distintos): `20000 20999 1000`
- agente: ESTAB / SYN-SENT: `1000 / 100`
- conntrack -C: `1000`
- conntrack -S (suma de CPU): found=147566, invalid=0, insert=0, insert_failed=1000, drop=1000, early_drop=0, clash_resolve=0

## Variante de tasa (20 conexiones nuevas/s) y mitigación

| Caso | Peticiones | Éxitos | Errores (tipo: n) | Éxitos/s desde t = 60 s | conntrack máx. | TIME_WAIT máx. en conntrack |
|---|---|---|---|---|---|---|
| tasa-nueva | 3000 | 3000 | 0 | 20,0 | 1000 | 1000 |
| tasa-reutilizar | 1200 | 1200 | 0 | — | 3 | 2 |
