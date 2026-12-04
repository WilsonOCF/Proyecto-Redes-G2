# Pre-proyecto — Grupo G2

**Universidad Nacional Mayor de San Marcos — Facultad de Ingeniería de Sistemas e Informática**
**Curso:** Redes y Comunicaciones · **Docente:** Juan Carlos Gonzales Suárez · **Semestre:** 2026-II
**Tema asignado:** Generador de tráfico web para probar servidor
**Integrantes:** _________________ · _________________ · _________________ · _________________ · _________________
**Fecha:** 27/11/2026

## Título

**CHASKI: generador de tráfico web para la radiografía por capas de un servidor bajo carga, con HTTP/1.1, HTTP/2 y HTTP/3 sobre redes emuladas**

## 1. Problema y justificación

Cuando un sitio web recibe muchas visitas y "se cae", lo habitual es culpar al servidor. Sin embargo, una visita web atraviesa varias capas: resolución DNS, conexión TCP, negociación TLS y, por último, la petición HTTP. Además viaja por enlaces con capacidad limitada, por routers con colas y por equipos NAT con un número finito de puertos. **El cuello de botella puede aparecer en cualquiera de esas capas**, y cada una deja una huella distinta en los paquetes: SYN retransmitidos, ventanas de congestión que se reducen, colas que crecen o respuestas 429.

Las herramientas de prueba de carga más usadas (JMeter, ab, wrk) reportan sobre todo tiempos de respuesta y tasa de peticiones, pero **no explican en qué capa se origina el problema**. Algunas incluso subestiman las respuestas lentas por la forma en que generan la carga, un fenómeno conocido como *coordinated omission*. A esto se suma que hoy conviven tres versiones de HTTP con transportes distintos (TCP en HTTP/1.1 y HTTP/2, QUIC sobre UDP en HTTP/3) y que los usuarios acceden desde redes muy diferentes. La literatura sobre generadores de carga (Curiel y Pont, 2018; Jiang y Hassan, 2015; Adeleke et al., 2023) y sobre el rendimiento de QUIC (Kakhki et al., 2019; Shreedhar et al., 2022) muestra que las condiciones de red cambian radicalmente los resultados.

Por eso proponemos **construir nuestro propio generador de tráfico** y usarlo como instrumento para **provocar, medir y explicar capa por capa** el comportamiento de un servidor web bajo carga, con evidencia a nivel de paquete y referencia a los estándares (RFC).

## 2. Objetivos

**General.** Diseñar e implementar un generador de tráfico web y un laboratorio de red emulada que permitan identificar, demostrar con evidencia de paquetes y mitigar los cuellos de botella de un servidor web en cada capa del modelo TCP/IP.

**Específicos.**
1. Implementar en Go el generador CHASKI con soporte de HTTP/1.1, HTTP/2 (sobre TLS 1.3/TCP) y HTTP/3 (sobre QUIC), con medición del tiempo de cada capa (DNS, TCP, TLS, primer byte) y modos de conexión nueva o reutilizada.
2. Implementar en Docker una topología con un servidor web de tres capas (Nginx con balanceo y limitación de tasa, tres backends y PostgreSQL), un DNS propio y tres routers con NAT que emulan redes de fibra, 4G y de mala calidad mediante *tc/netem*.
3. Calibrar los perfiles de red emulados con mediciones reales sobre Internet hacia un servidor VPS propio.
4. Ejecutar experimentos por capa (enlace, red, transporte, presentación y aplicación): predecir el resultado con la teoría, provocarlo, medirlo, evidenciarlo en Wireshark y aplicar una mitigación.
5. Documentar los servicios, protocolos y estándares involucrados, y presentar los resultados en un artículo.

## 3. Alcance

**Incluye:** el generador CHASKI, el servidor de prueba, la emulación de red, el monitoreo en tiempo real (Prometheus y Grafana), las capturas en Wireshark con TLS y QUIC descifrados, y la calibración con un VPS propio usando solo mediciones ligeras.
**No incluye:** ataques de denegación de servicio, pruebas contra servidores ajenos ni pruebas de carga sobre Internet real. Las pruebas de carga se realizan **únicamente en el laboratorio local**.

## 4. Esquema real a implementar

```
  net-fibra 10.20.1.0/24     net-4g 10.20.2.0/24       net-mala 10.20.3.0/24
  [agente-fibra .10]         [agente-4g .10]           [agente-mala .10]      <- generador CHASKI (Go)
          |                         |                          |
  [isp-fibra .254]           [isp-4g .254]             [isp-mala .254]        <- router + NAT + netem
   RTT 10ms, 0%, 100Mb        RTT 60ms, 0.5%, 20Mb      RTT 200ms, 3%, 2Mb
          \_________________________|__________________________/
                                    |
  net-core 10.30.0.0/24 ("Internet")   [CoreDNS .53]     [bench/wrk .70]
                                    |
                 [edge Nginx .80]  443/tcp TLS1.3 HTTP/1.1-HTTP/2 · 443/udp QUIC HTTP/3
                                    |  balanceo L7 + limitación de tasa (429)
  net-dc 10.40.0.0/24     [app-1 .11]  [app-2 .12]  [app-3 .13]  --TCP 5432-->  [PostgreSQL .20]

  net-mgmt 10.50.0.0/24 (gestión): control de CHASKI · Prometheus · Grafana
  Externo: VPS propio (Contabo) <- ping / traceroute / HTTPS desde fibra y 4G reales (calibración)
```

| Servidor | Servicios | Protocolos (estándar) |
|---|---|---|
| edge (Nginx) | HTTPS, HTTP/3, balanceo, limitación de tasa | HTTP/1.1 (RFC 9112), HTTP/2 (RFC 9113), HTTP/3 (RFC 9114), semántica HTTP (RFC 9110), TLS 1.3 (RFC 8446), TCP (RFC 9293), QUIC (RFC 9000), 429 (RFC 6585) |
| app-1..3 | API de la tienda | HTTP/1.1 sobre TCP; JSON (RFC 8259) |
| PostgreSQL | Base de datos | Protocolo frontend/backend v3 sobre TCP |
| CoreDNS | DNS de la zona `g2.lab` | DNS (RFC 1034/1035) sobre UDP (RFC 768) |
| Routers isp-x | Enrutamiento, NAT, emulación del enlace | IPv4 (RFC 791), NAT (RFC 3022, RFC 5382), ICMP (RFC 792), FQ-CoDel (RFC 8290) |

**Hardware:** laptops con 16 GB de RAM (Windows 11 + Docker Desktop), un celular con datos 4G para la calibración y un VPS propio.
**Software:** Docker, Go 1.24+ con quic-go, Nginx 1.25+, PostgreSQL, CoreDNS, Prometheus, Grafana, Wireshark, herramientas de red de Linux (iproute2/tc, iptables, conntrack, ss), wrk, Python para las gráficas y Overleaf para el artículo en formato IEEE.

## 5. Protocolo de pruebas por capas (resumen)

Cada prueba sigue la secuencia **predicción teórica → provocar → medir → evidencia en paquetes → explicación con el RFC → mitigación**.

| Capa | Experimento | Predicción | Evidencia |
|---|---|---|---|
| Todas | E0: verificación de servicios y protocolos | Todo operativo | `dig`, `curl -v`, Wireshark |
| Red (real) | E1: calibración con el VPS | Perfil emulado ≈ red real (±15 %) | `ping`, `mtr`, `traceroute` |
| Enlace | E2: saturación del enlace 4G | Las colas del router disparan la latencia (*bufferbloat*); fq_codel la reduce | `tc -s qdisc`, RTT bajo carga |
| Red | E3: agotamiento de puertos del NAT | Tope = puertos ÷ tiempo de vida de la traducción | `conntrack`, SYN sin respuesta |
| Transporte | E4: TIME_WAIT y cola de conexiones | ≈ 470 conexiones nuevas por segundo; escalones de latencia en 1 s y 3 s por retransmisión del SYN | `ss`, `nstat`, Wireshark |
| Transporte | E5: pérdida del 3 % | CUBIC reduce la ventana y cae el throughput | Retransmisiones, gráfico de Stevens |
| Presentación | E6: costo de DNS, TCP y TLS 1.3 vs QUIC | ≈ 4 RTT con TCP+TLS frente a ≈ 3 RTT con QUIC | Desglose por capa, handshakes en Wireshark |
| Aplicación | E7: HTTP/1.1 vs HTTP/2 vs HTTP/3 | Con pérdida, HTTP/2 sufre bloqueo de cabeza de línea y HTTP/3 no | Streams en Wireshark |
| Aplicación | E8: pico de visitas, balanceo y límite de tasa | Respuestas 429 ordenadas en lugar de caídas | Grafana, códigos HTTP |

## 6. Plan de actividades (detalle en `05-plan-actividades.md`)

| Fechas | Actividad | Hito |
|---|---|---|
| 27/11 | Presentación del pre-proyecto y de los papers; prueba de netem y HTTP/3 en las laptops | Pre-proyecto aprobado |
| 28/11 – 01/12 | Topología en Docker (edge, apps, BD, DNS, routers ISP); CHASKI con HTTP/1.1, /2 y /3 y desglose por capa | Primera prueba de punta a punta |
| 01/12 – 03/12 | Experimentos E0, E2, E5, E6, E7; paneles de Grafana; borrador del artículo | Mínimo funcional |
| 04/12 | Avance del artículo y test | Demostración del avance |
| 05/12 – 08/12 | E1 (VPS), E3, E4, E8, bonus de *coordinated omission*; análisis y gráficas | Resultados completos |
| 09/12 – 10/12 | Congelamiento, artículo final, tríptico, ensayos, video de respaldo | Listo |
| 11/12 | Presentación final: "Profesor, elija la capa" | Entrega |

**Roles:** (A) generador CHASKI; (B) transporte y seguridad (TCP, TLS, QUIC, Wireshark); (C) infraestructura y red (Docker, routers, NAT, Nginx, DNS); (D) monitoreo y análisis; (E) calibración con el VPS, investigación, artículo y tríptico.

## Referencias principales

[1] M. Curiel, A. Pont, *IEEE Commun. Surveys Tuts.*, 20(2), 2018. [2] Z. M. Jiang, A. E. Hassan, *IEEE Trans. Softw. Eng.*, 41(11), 2015. [3] O. A. Adeleke, N. Bastin, D. Gurkan, *ACM Comput. Surv.*, 55(2), 2023. [4] A. Botta, A. Dainotti, A. Pescapè, *Comput. Netw.*, 56(15), 2012. [5] A. Molavi Kakhki et al., *Commun. ACM*, 62(7), 2019. [6] T. Shreedhar et al., *IEEE Trans. Netw. Service Manag.*, 19(2), 2022.
