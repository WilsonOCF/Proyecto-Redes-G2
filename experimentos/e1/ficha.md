# E1 — Red real: calibración de los perfiles con el VPS

| Campo | Contenido |
|---|---|
| Capa | red (Internet real) |
| Pregunta | ¿se parecen nuestros perfiles emulados (fibra y 4G) a lo que se mide de verdad desde casa y desde el celular? |
| Cómo se provoca | **Lo ejecuta una persona del grupo** (necesita la fibra de casa y el 4G del celular): `python experimentos/e1/medir_vps.py --destino <VPS> --red fibra` y luego, compartiendo el 4G, `--red 4g`. Solo mediciones ligeras: 50 pings, `tracert`, 10 peticiones HTTPS espaciadas 1 s y, opcional, 1 descarga de ≤ 5 MB. **Nada de carga.** |
| Evidencia | `resultados/e1/<fecha>-<red>.json` (las IP públicas se enmascaran como `x.x.x.N`, y el dominio como `VPS`); `python analisis/e1.py resultados/e1` compara con los perfiles. |
| RFC | 792 (ICMP eco); 791 (IPv4, TTL, que usa traceroute); 8446 (TLS 1.3) |
| Calibración | Si el RTT real difiere en más de ±15 % del perfil, se crea un perfil calibrado (`python lab.py perfil 4g --rtt <medido> --perdida <medida>`) y se repiten **solo** E6 y E7 con él. Se guardan los dos perfiles (original y calibrado). |

## Predicción (escrita y commiteada ANTES de medir, 03/12/2026)
- La predicción depende de dónde esté el VPS. Si está fuera de Perú, **el RTT real será mucho mayor que los 10 ms del perfil «fibra»**: el perfil representa el tramo de acceso, no un servidor en otro continente. En ese caso la comparación justa es la **diferencia** 4G − fibra hacia el mismo VPS, que predigo en **+30 a +60 ms** (el tramo radio del 4G).
- Pérdida: fibra ≈ 0 % (0–1 de 50 pings); 4G entre 0 y 2 %.
- Jitter: 4G ≥ 3× el de fibra.
- TLS 1.3 negociado en las 10 peticiones; DNS + TCP + TLS + 1.er byte ≈ 4 RTT en frío, igual que en E6.

## Resultado medido
pendiente (requiere al humano con su fibra y su 4G)

## ¿Se cumplió?
pendiente
