# 40 preguntas probables del jurado, con respuesta (11/12)

Respuestas cortas, con el número y el archivo de donde sale. Cada integrante domina su capa; todos dominan «General» y «Método».

## General (5)
1. **¿Cuál es la respuesta a su pregunta?** En accesos lentos o con pérdida, el problema aparece antes en enlace, red y transporte que en el servidor. Ejemplo: en E2 el edge estaba al 0,5 % de CPU y el ping subía 4,2×. Solo en E8, con la carga ya dentro del servidor, la CPU de las apps llegó a su tope (50 %).
2. **¿Qué aporta CHASKI frente a JMeter, k6 o wrk?** Separa el tiempo por capa (DNS, TCP/QUIC, TLS, primer byte), habla H1, H2 y H3, mide desde el instante planificado (carga abierta) y clasifica cada error por capa (`sin_puertos`, `timeout_conexion`, `reset`, `tls`, `http_429`…).
3. **¿Por qué Docker y no máquinas virtuales?** Los contenedores comparten el kernel: el laboratorio completo usa ≈ 300 MB de RAM y arranca en segundos en una laptop. Cada contenedor tiene su propia pila de red (namespace), así que los routers hacen NAT y colas reales de Linux.
4. **¿Qué tan realista es una red emulada?** `netem` reproduce retardo y pérdida, y HTB el ancho de banda. Los perfiles se midieron: RTT 10,5 / 60,5 / 200,5 ms (F03). Lo que no imita bien es la pérdida en ráfagas. E1 (calibración con un VPS real) lo hace el grupo.
5. **¿Por qué el nombre CHASKI?** Los chaskis eran los mensajeros del Tahuantinsuyo que llevaban mensajes por relevos: como los paquetes por los saltos de una red.

## Enlace y colas (5)
6. **¿Qué es el bufferbloat?** Una cola demasiado grande en el cuello de botella. No se pierden paquetes, pero cada uno espera detrás de los demás. Medido en E2: ping de 60,5 a 255 ms con 306 paquetes en cola.
7. **¿Por qué no llegó a 600 ms, como predijeron?** La cola nunca se llenó (máximo 532 de 1000 paquetes, sin descartes). La espera medida sí corresponde a la cola observada: ≈ 300 paquetes ≈ 182 ms. Hipótesis no verificada: descargas cortas y HyStart de CUBIC.
8. **¿Qué hace fq_codel?** Da una cola a cada flujo (el ping sale primero) y CoDel descarta paquetes cuando la espera pasa de 5 ms durante 100 ms, para que TCP frene. Con fq_codel el ping volvió a 60,5 ms, con 421–572 descartes por repetición.
9. **¿fq_codel le quita velocidad a las descargas?** Casi nada: 19,1 frente a 19,6 Mbit/s. Quita espera, no ancho de banda.
10. **¿Por qué apagaron TSO, GSO y GRO?** Porque el kernel junta segmentos en bloques de hasta 64 KB, y netem descartaría un bloque entero en vez de un paquete de 1500 B.

## Red y NAT (7)
11. **¿Cuántas conexiones simultáneas caben detrás de un NAT con 1000 puertos?** 1000, hacia un mismo destino: cada una necesita un puerto propio. En E3 se establecieron exactamente 1000, con los puertos 20000 a 20999.
12. **¿Qué le pasa a la conexión 1001?** El router no encuentra puerto y descarta el SYN (`insert_failed`, `drop` en `conntrack -S`). No envía RST, así que el usuario ve un timeout y no un rechazo. En E3 hubo 100 en SYN-SENT.
13. **¿Y si las conexiones son cortas?** Predijimos un tope de 8,3/s (1000 puertos / 120 s de TIME_WAIT en conntrack). Medimos 20/s sin fallos: el kernel 6.18 reutiliza esas entradas. Lo que agota el NAT son las conexiones simultáneas.
14. **¿Cómo se mitiga?** Reutilizando la conexión: con HTTP/2, 130 peticiones viajan por 1 sola traducción (botón Red de la demo). También se puede ampliar el rango de puertos o tener más IP públicas (CGN, RFC 6888).
15. **¿Qué es conntrack?** La tabla del kernel donde Linux guarda cada flujo y su traducción NAT. `conntrack -L` la lista y `conntrack -C` la cuenta.
16. **¿Por qué el edge nunca ve la IP del usuario?** Por el MASQUERADE: el router cambia 10.20.x.10 por su IP 10.30.0.1x. El edge solo ve la IP del router.
17. **¿Qué muestra traceroute en el laboratorio?** Salto 1 = router ISP y salto 2 = edge, con TTL 63 (se resta 1 por router).

## Transporte (9)
18. **¿Por qué un solo cliente no pasa de 471 conexiones nuevas por segundo?** Quien cierra primero deja el par de puertos 60 s en TIME_WAIT (RFC 9293). Con 28 232 puertos efímeros: 28 232 / 60 ≈ 470/s. Medido: 471/s y 28 232 sockets en TIME_WAIT (E4).
19. **¿Para qué sirve el TIME_WAIT?** Para que un paquete retrasado de una conexión vieja no se confunda con una conexión nueva que use los mismos puertos, y para poder repetir el último ACK.
20. **¿Por qué el error «sin puertos» es tan rápido?** `connect()` falla en el propio cliente (EADDRNOTAVAIL) sin enviar nada: 5,8 ms de mediana.
21. **¿Qué pasa si la cola de aceptación del servidor se llena?** El SYN se descarta (`ListenOverflows`) y el cliente lo repite. Los retrasos caen en escalones de 1 y 3 s (RFC 6298) o de 1 y 2 s con `tcp_syn_linear_timeouts` (Linux ≥ 6.5). Ambos se midieron en E4b, con 0 errores.
22. **¿Por qué con 3 % de pérdida se usa solo el 19 % del enlace?** CUBIC reduce la ventana en cada pérdida (cwnd de 6 a 8 segmentos). La fórmula de Mathis da 0,41 Mbit/s y medimos 0,38.
23. **¿Por qué BBR no sufre?** No usa la pérdida como señal: mide el ancho de banda y el RTT mínimo. Con el mismo número de retransmisiones (≈ 110), llegó a 1,79 Mbit/s (89 %).
24. **¿Entonces siempre BBR?** No necesariamente: BBR v1 puede ser injusto con flujos CUBIC y llenar colas. Sin pérdida, los dos dan casi lo mismo (1,87 frente a 1,82).
25. **¿Qué es la ley de Little y dónde la usaron?** N = λ·W: conexiones en vuelo = tasa × latencia media. Con ella vimos que los números de wrk en E9 no cuadran (10 / 7901 ≈ 1,3 ms, pero wrk dice 39 ms).
26. **¿Qué es SACK?** Confirmación selectiva (RFC 2018): el receptor avisa qué bloques le llegaron, y el emisor retransmite solo lo que falta. Se ve en el pcap de E5.

## Seguridad / presentación (5)
27. **¿Cuántos RTT cuesta la primera petición HTTPS?** DNS + TCP + TLS 1.3 + HTTP = 4 RTT. En la red mala, 804,5 ms (E6).
28. **¿Qué ahorra QUIC?** Junta el handshake de transporte y el de TLS: 3 RTT, 622,4 ms. Reutilizando la conexión: 1 RTT, 201 ms.
29. **¿Cómo ven HTTP/2 y HTTP/3 en Wireshark si van cifrados?** CHASKI guarda las claves de sesión (formato SSLKEYLOGFILE) y Wireshark las usa para descifrar. Los keylogs no se suben a Git.
30. **¿Qué es ALPN?** Una extensión de TLS (RFC 7301) en la que cliente y servidor acuerdan el protocolo de aplicación (`h2` o `http/1.1`) dentro del handshake, sin un RTT extra.
31. **¿Cómo sabe el navegador que hay HTTP/3?** Por la cabecera `Alt-Svc: h3=":443"` (RFC 7838) que envía el edge.

## Aplicación (6)
32. **¿Por qué HTTP/1.1 ganó a HTTP/2 en la red mala?** H1 abre 6 conexiones TCP, es decir, 6 ventanas de congestión: una pérdida frena solo una. H2 usa 1 conexión y cada pérdida frena la página entera: 5,0 frente a 11,4 s (p = 0,003).
33. **¿Por qué HTTP/3 no ganó?** QUIC también usa una sola conexión con control de congestión (en nginx, uno propio en espacio de usuario). En mala 3 %, H3 ≈ H2 (p = 0,21), y sin pérdida tardó el doble (7,8 s). La causa no está verificada.
34. **¿Qué es el bloqueo de cabeza de línea?** En H2 sobre TCP, un segmento perdido detiene todos los streams hasta que se retransmite. QUIC lo evita por stream, pero en E7 no lo vimos (fracción 0,82 frente a 0,56).
35. **¿Cuál es la capacidad del servidor?** C = 350 pet/s en `/api/buscar`, con p99 < 300 ms. A 400 pet/s el p99 salta a 3,6 s (E8).
36. **¿Por qué un límite de tasa que rechaza el 70 % es bueno?** Sin límite, el servidor colapsa: 69,8 % de errores, p99 de 9,9 s, y atiende menos de 350/s. Con límite, los atendidos tienen un p99 de 71 ms y los rechazados reciben un 429 en 11,8 ms.
37. **¿Round robin o least_conn?** Con un backend lento, least_conn: le manda el 21,3 % (y no el 31,6 %), y el p99 baja de 8,6 s a 61 ms.

## Método (3)
38. **¿Cómo prueban que no acomodaron las predicciones?** Cada predicción está en un commit anterior al de su medición (`git log -- experimentos/`). Siete fallaron total o parcialmente y están publicadas como fallidas.
39. **¿Por qué mediana, bootstrap y Mann-Whitney?** Las latencias tienen colas largas: la media la mueve un solo valor. El bootstrap da el IC 95 % sin suponer normalidad, y Mann-Whitney compara órdenes con pocas muestras. La delta de Cliff dice cuánto difieren.
40. **¿Qué es la *coordinated omission*?** Un generador cerrado deja de enviar mientras espera, y no cuenta a los usuarios que habrían llegado durante una pausa. CHASKI mide desde el instante planificado y vio un p99 de 0,92 s con pausas de 1 s. Nuestro wrk no mostró la diferencia esperada, y lo reportamos.
