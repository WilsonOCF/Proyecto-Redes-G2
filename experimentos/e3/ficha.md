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
pendiente

## ¿Se cumplió?
pendiente
