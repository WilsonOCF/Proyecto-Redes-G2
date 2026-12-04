# E3 — Red: agotamiento de puertos del NAT

| Campo | Contenido |
|---|---|
| Capa | red (NAT / conntrack del router ISP) |
| Pregunta | si muchos usuarios salen por la misma IP pública (como en el CGNAT de una operadora móvil), ¿cuántas conexiones caben? ¿Qué ve el usuario cuando no caben? |
| Cómo se provoca | `python lab.py e3`. `isp-fibra` con `MASQUERADE --to-ports 20000-20999` (**1000 puertos**). **Principal (determinista):** desde `agente-fibra` se abren **1100 conexiones TCP simultáneas** a `10.30.0.80:8081` y se mantienen abiertas. **Variante de tasa:** CHASKI a 20 conexiones nuevas/s durante 150 s, `cierre: cliente`. **Mitigación:** la misma tasa con `conexion: reutilizar`. |
| Evidencia | `conntrack -C` y `conntrack -L` (puertos traducidos 20000–20999), `conntrack -S` (`insert_failed`, `drop`); en el agente, `ss` con conexiones en SYN-SENT; pcap en los dos lados del router: el SYN entra por la interfaz del usuario y no sale por la del core. |
| RFC | 3022 (NAT tradicional); 5382 (comportamiento de NAT para TCP); 6888 (CGN); 9293 (SYN y retransmisión) |
| Mitigación | reutilizar conexiones (HTTP/2, keep-alive): muchas peticiones, una sola traducción; ampliar el rango de puertos |

## Predicción (escrita y commiteada ANTES de medir, 03/12/2026)

### Principal: conexiones simultáneas
- Todas van al mismo destino (10.30.0.80:8081) con la misma IP de salida (10.30.0.11), así que cada una necesita **un puerto distinto** del rango: caben **exactamente 1000**.
- Resultado esperado: **1000 conexiones ESTABLISHED** y **100 fallan**. La n.º 1001 en adelante: el router no encuentra puerto libre y **descarta el SYN**; el cliente lo retransmite (1 s, 2 s, …) y termina en **timeout de conexión** (no en «rechazada»: no llega ningún RST).
- `conntrack -L` en `isp-fibra`: 1000 entradas con `sport` traducido entre 20000 y 20999; `conntrack -S`: `insert_failed` o `drop` > 0.

### Variante de tasa
- Cada conexión cerrada deja su entrada de conntrack en TIME_WAIT durante `nf_conntrack_tcp_timeout_time_wait` = **120 s** (F00). Tope ≈ 1000 / 120 s ≈ **8,3 conexiones nuevas/s**.
- A 20/s: los 1000 puertos se agotan a los ≈ 50 s; después, en régimen, solo ≈ 8,3/s tienen éxito (≈ **58 % de fallos** en esa parte).
- **Posible sorpresa (se medirá y se reportará tal cual):** desde 2023, netfilter puede **desalojar** una entrada en cierre (TIME_WAIT/CLOSE) cuando un puerto nuevo choca con ella. Si el kernel 6.18 lo hace, el tope de 8,3/s **no aparece** y la variante de tasa no falla. Mi predicción principal es que el tope **sí** aparece; si no, lo explico.
- **Mitigación:** con `reutilizar`, 20 peticiones/s usan 1 sola conexión → 1 sola traducción → 0 fallos.

## Resultado medido
Corrida `resultados/e3/2026-12-03_23-31-30/` (`resumen.md`, `principal.txt`, `sockets-salida.txt`, `conntrack-*.txt`; pcap de los SYN en `isp-fibra`, no se sube). Router `isp-fibra` con NAT limitado a los puertos 20000–20999.

**Principal (1100 conexiones simultáneas que se quedan abiertas):**
- `sockets.py`: pedidas 1100, **establecidas 1000**, fallidas (RST) **0**, **sin respuesta tras 20 s: 100**.
- `conntrack` en `isp-fibra`: **1000** entradas ESTABLISHED hacia :8081, con puertos traducidos **20000 a 20999 (1000 distintos)**; `conntrack -C` = 1000.
- En el agente: 1000 ESTABLISHED / **100 SYN-SENT** (el SYN sigue reintentándose).
- `conntrack -S`: `insert_failed` = 1000 y `drop` = 1000 (contadores acumulados desde que arrancó el router; incluyen un intento anterior que falló por un error del script, sin datos).

**Variante de tasa (20 conexiones nuevas/s, 150 s) y mitigación:**

| Caso | Peticiones | Éxitos | Errores | Éxitos/s desde t = 60 s | conntrack máx. | TIME_WAIT máx. en conntrack |
|---|---|---|---|---|---|---|
| tasa-nueva | 3000 | **3000** | **0** | **20,0** | 1000 | 1000 |
| tasa-reutilizar | 1200 | 1200 | 0 | — | 3 | 2 |

## ¿Se cumplió?
- **Principal: SÍ, exacto.** Caben 1000 conexiones (una por puerto) y las 100 restantes no fallan con RST: el router descarta su SYN (`insert_failed`/`drop` > 0) y el cliente se queda reintentando (SYN-SENT), como se predijo. El servidor no tiene ningún problema: el límite está en la **capa de red del router**.
- **Variante de tasa: la predicción principal NO se cumplió; pasó la «posible sorpresa» escrita antes de medir.** Se predijo un tope de ≈ 8,3/s y ≈ 58 % de fallos después de t ≈ 50 s. Se midió **20/s sin un solo fallo durante 150 s**, aunque conntrack llegó a **1000 entradas, todas en TIME_WAIT**: los 1000 puertos estaban «ocupados» por conexiones cerradas y aun así las nuevas salían. Conclusión: el kernel 6.18 **reutiliza** (desaloja) una entrada TIME_WAIT de conntrack cuando hace falta su puerto para una conexión nueva, así que el TIME_WAIT de conntrack **no** limita la tasa. No se identificó con paquetes qué parte de netfilter lo hace (queda como explicación pendiente).
- **Mitigación `reutilizar`: SÍ** (1200/1200 con 3 entradas de conntrack como máximo).
- Lección para la demo: **lo que agota el NAT son las conexiones abiertas a la vez, no la tasa de conexiones cortas** (en este kernel).

