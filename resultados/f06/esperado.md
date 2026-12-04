# F06: predicción (escrita y commiteada ANTES de medir)

Escenario `f06-tres-perfiles`: 20 pet/s por perfil, 60 s, h2, conexión nueva (DNS + TCP + TLS 1.3 + petición) → 1200 peticiones por agente.

## Latencia desde el plan (mediana)
Con conexión nueva hay ~4 viajes de ida y vuelta (DNS, TCP, TLS, petición). Respuesta de ~2 KB, servidor rápido (/api/productos).
- fibra (RTT 10 ms): p50 entre 35 y 70 ms.
- 4g (RTT 60 ms): p50 entre 240 y 330 ms.
- mala (RTT 200 ms): p50 entre 800 y 1100 ms. p99 entre 1,2 y 5 s (3 % de pérdida por sentido: una pérdida cuesta un RTO ≥ 1 s).
- Orden claro: fibra < 4g < mala, con al menos 3× entre cada par de p50.

## Resultados y errores
- 1200 filas por agente (3600 en total). Errores: 0 en fibra y 4g; en mala 0–1 % (timeouts de 10 s improbables).
- Capas en el panel (media por petición): en cada perfil dns ≈ tcp ≈ tls ≈ ttfb ≈ 1 RTT; la transferencia es pequeña (< 1 RTT) salvo en mala (bajada a 2 Mbit/s).

## Control
- Inicio sincronizado: los tres agentes reportan el mismo `inicio_unix_ms`.
- Aislamiento: durante la carga, tcpdump en isp-fibra/4g/mala no ve paquetes a los puertos 7000, 9100, 9090 ni 9113 (net-mgmt es otra red directa).
- Fusión: el histograma fusionado tiene n = suma de los tres n (≈ 3600) y su p99 está cerca del p99 de mala (que es el mayor).

## Recursos
- RAM total del laboratorio (docker stats): menos de 4 GB (estimo 0,6–1,2 GB).
- Cardinalidad: menos de 1500 series por agente (~290 cubetas × 1 perfil/proto + fases).
