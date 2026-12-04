# Repaso para el test del 04/12 — 34 preguntas con respuesta corta

Cada respuesta se apoya en lo que construimos o medimos. Entre paréntesis, el archivo con el dato.

## Red y NAT

1. **¿Qué hace un router con NAT (MASQUERADE)?** Cambia la IP de origen privada del usuario (10.20.x.10) por la suya (10.30.0.1N) y guarda la traducción en conntrack para deshacerla en la respuesta (RFC 3022). El edge nunca ve la IP del agente (`resultados/f03/tabla.md`, columna NAT).
2. **¿Qué es conntrack?** La tabla del kernel donde Linux guarda cada flujo (origen, destino, puertos, estado TCP) y su traducción NAT. `conntrack -L` la lista y `conntrack -C` la cuenta.
3. **¿Cuántas conexiones simultáneas caben detrás de un NAT con 1000 puertos hacia un mismo destino?** 1000: cada una necesita un puerto de salida distinto. Es la base de E3 (`experimentos/e3/ficha.md`).
4. **¿Qué muestra traceroute en el laboratorio?** Salto 1 = el router ISP (a ≈ RTT/2) y salto 2 = el edge, con TTL 63: se resta 1 por cada router (`resultados/f03/`).
5. **¿Por qué usamos redes privadas 10.x?** Son direcciones RFC 1918, no enrutables en Internet: el laboratorio no se mezcla con la red real.

## Enlace y colas

6. **¿Qué es el bufferbloat?** Una cola demasiado grande en el cuello de botella: el enlace no pierde paquetes, pero cada paquete espera cientos de ms detrás de los de otros. La latencia sube aunque el servidor esté libre (E2).
7. **¿Cuánto espera un paquete en una cola pfifo llena de 1000 paquetes a 20 Mbit/s?** 1000 × 1514 B × 8 / 20 Mbit/s ≈ 0,6 s. En E2 la cola llegó a ≈ 300 paquetes (≈ 0,18 s) y el ping subió de 60,5 a 255 ms; con fq_codel volvió a 60,5 ms (`resultados/e2/2026-12-03_22-43-50/resumen.md`).
8. **¿Qué hace fq_codel?** Separa cada flujo en su propia cola (los flujos pequeños, como el ping, salen primero) y CoDel descarta paquetes cuando la espera supera 5 ms durante 100 ms, para que TCP reduzca la ventana (RFC 8289 y 8290).
9. **¿Por qué el retardo (netem) y el ancho de banda (HTB) van separados en el router?** Para que la cola que crece sea la del cuello de botella (HTB + pfifo/fq_codel) y se pueda cambiar sin tocar el retardo. netem va en interfaces IFB, una por sentido.
10. **¿Por qué apagamos TSO, GSO y GRO?** Porque el kernel junta segmentos en paquetes de hasta 64 KB y netem descartaría un bloque entero en vez de un paquete de 1500 B.

## Transporte (TCP y QUIC)

11. **¿Cuánto cuesta el handshake de TCP?** 1 RTT (SYN → SYN-ACK; el ACK va con la petición). En la red mala, ≈ 200,7 ms (`resultados/e6/2026-11-30_03-55-43/resumen.md`).
12. **¿Qué es TIME_WAIT y quién lo sufre?** El estado en que queda quien cierra primero la conexión durante 2·MSL (60 s fijos en Linux), para que un segmento viejo no se confunda con una conexión nueva (RFC 9293). Ocupa el puerto: un cliente con 28 232 puertos efímeros solo puede abrir ≈ 470 conexiones nuevas/s hacia el mismo servidor (E4).
13. **¿Qué es el RTO inicial y por qué importa?** El tiempo que TCP espera antes de retransmitir un SYN sin respuesta: 1 s (RFC 6298). Si se pierde el SYN, la petición tarda ≥ 1 s más. En el anexo de E6 con 3 % de pérdida, el 23 % de las peticiones H2 en frío pasó de 1 s.
14. **¿Qué dice la fórmula de Mathis?** throughput ≈ (MSS/RTT)·1,22/√p. Con 1460 B, 200 ms y 3 % → 0,41 Mbit/s. Medimos 0,38 Mbit/s con CUBIC (`experimentos/e5/ficha.md`).
15. **¿Por qué CUBIC rinde tan poco con pérdida?** Interpreta cada pérdida como congestión y reduce la ventana (×0,7). Con una pérdida cada ≈ 33 segmentos, la ventana se quedó en 6–8 segmentos (E5).
16. **¿Por qué BBR rinde casi el nominal con la misma pérdida?** Porque no usa la pérdida como señal: estima el ancho de banda y el RTT mínimo y envía a ese ritmo. Medimos 1,79 Mbit/s (89 %), 4,7× más que CUBIC (E5).
17. **¿Quién decide el algoritmo de congestión?** El **emisor**. En una descarga es el servidor (el edge); por eso lo cambiamos allí y no en el cliente.
18. **¿Qué ventaja tiene QUIC en el handshake?** Junta el de transporte y el de TLS 1.3 en uno: 1 RTT en vez de 2. H3 en frío midió 3,11 RTT frente a 4,02 de H2 en la red mala (E6).
19. **¿QUIC va sobre TCP?** No: va sobre UDP (puerto 443) y hace él mismo la fiabilidad, el orden por stream y el control de congestión (RFC 9000 y 9002). En nginx 1.31.10 ese control es un CUBIC propio en espacio de usuario.

## Presentación y seguridad (TLS 1.3)

20. **¿Cuántos RTT cuesta TLS 1.3 y cuántos TLS 1.2?** TLS 1.3: 1 RTT (ClientHello → ServerHello + Finished). TLS 1.2: 2 RTT. En el pcap: ClientHello → ServerHello = 200,9 ms en la red mala (`evidencia-handshake.txt` de E6).
21. **¿Qué es ALPN?** Una extensión de TLS con la que cliente y servidor acuerdan el protocolo de aplicación (h2 o http/1.1) dentro del mismo handshake (RFC 7301).
22. **¿Cómo desciframos HTTP/2 y HTTP/3 en Wireshark?** CHASKI guarda las claves de sesión en un archivo *keylog* (formato SSLKEYLOGFILE). Wireshark lo usa para descifrar; sin él solo se ve tráfico cifrado.
23. **¿Por qué el certificado es ECDSA P-256?** Porque es pequeño (≈ 457 B) y la respuesta del servidor cabe en menos paquetes: menos riesgo de un RTT extra (F01).

## Aplicación (HTTP y DNS)

24. **¿Qué diferencia a HTTP/1.1, HTTP/2 y HTTP/3?** H1: una petición a la vez por conexión (el navegador abre hasta 6). H2: muchos streams en una conexión TCP (RFC 9113). H3: muchos streams sobre QUIC, cada uno independiente (RFC 9114).
25. **¿Qué es el bloqueo de cabeza de línea (HOL) en HTTP/2?** Si se pierde un segmento TCP, todos los streams esperan su retransmisión porque TCP entrega en orden. En QUIC solo espera el stream afectado. En E7 (red mala, 3 %) H3 **no** mostró esa ventaja: terminó la mitad de los objetos más tarde que H2 (fracción 0,82 frente a 0,56). La ventaja teórica depende de la implementación de QUIC (`experimentos/e7/ficha.md`).
26. **¿Para qué sirve la cabecera Alt-Svc?** Para que el servidor anuncie que también habla HTTP/3 (`h3=":443"`) y el cliente pueda probar QUIC la próxima vez (RFC 7838).
27. **¿Qué significa el código 429?** *Too Many Requests* (RFC 6585): el servidor rechaza rápido el exceso para proteger a los que sí atiende (E8).
28. **¿Por qué la consulta DNS cuesta 1 RTT en nuestras medidas?** Porque CoreDNS está detrás del router, y Go no guarda caché DNS: cada conexión nueva pregunta de nuevo por UDP 53 (RFC 1035).

## Método

29. **¿Por qué escribimos la predicción antes de medir y la commiteamos?** Para que no se pueda «ajustar» después: Git guarda la fecha. Si falla, se explica; por ejemplo, en E6 el handshake QUIC en fibra salió 12,4 ms (predicho 8–12).
30. **¿Por qué carga en modelo abierto?** En Internet los usuarios llegan sin esperar a que terminen los demás. Una herramienta de modelo cerrado (wrk) deja de enviar cuando el servidor se congela y esconde las respuestas lentas (*coordinated omission*, E9).

## Resultados del avance (para responder con números)

31. **¿Qué protocolo cargó más rápido la página en la red mala con pérdida?** HTTP/1.1, con 6 conexiones: 5,0 s frente a 11,4 s de HTTP/2 (Mann-Whitney p = 0,003). Cada pérdida solo frena a una de las 6 ventanas de congestión (E7).
32. **¿HTTP/3 fue mejor?** No en este laboratorio: 14,8 s en mala 3 % (sin diferencia significativa con H2) y el doble que H2 sin pérdida (7,8 frente a 3,9 s). La causa no está verificada; sospechamos del control de congestión de nginx QUIC (E7).
33. **¿Cuántas veces más rápido fue BBR que CUBIC con 3 % de pérdida?** 4,7 veces: 1,79 frente a 0,38 Mbit/s. Mathis predecía 0,41 Mbit/s para CUBIC (E5).
34. **¿Qué predicciones fallaron?** E2 (4,2× en vez de ≥ 5×), E7 (HOL al revés y H3 lento sin pérdida). Se reportan sin ajustar la predicción.

