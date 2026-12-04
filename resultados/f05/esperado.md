# F05: predicción (escrita y commiteada ANTES de medir)

Página: index.html (~15 KB) + 30 objetos de 20 KiB = ~630 KB en total.

## probe h3 (handshake QUIC = transporte + TLS en 1 RTT)
- fibra (RTT 10 ms): DNS ≈ 10 ms, QUIC ≈ 10–14 ms, primer byte ≈ 10–13 ms.
- mala (RTT 200 ms, sin pérdida en probe): DNS ≈ 200–210, QUIC ≈ 200–215 (1 RTT, no 2 como TCP+TLS = 400), primer byte ≈ 200–215 ms.
- Con 3 % de pérdida por sentido: algunas repeticiones de QUIC tardarán ≥ 1 PTO extra (≥ 400 ms más).

## pagina (tiempo total, mediana)
- fibra: H1, H2 y H3 entre 80 y 250 ms (la transferencia a 100 Mbit/s son ~50 ms). H3 ≈ H2 o ~1 RTT menos.
- mala (2 Mbit/s): cota física 630 KB·8/2 Mbit/s ≈ 2,5 s. Predicción: H1 ≈ 4–8 s, H2 ≈ 4–8 s, H3 ≈ 4–8 s.
  Con 3 % de pérdida por sentido ningún protocolo baja de 2,5 s; no predigo cuál gana (H1 con 6 conexiones sufre menos por una pérdida; H2/H3 con una sola sufren más).
## Conexiones
- H1 abre 6 conexiones TCP (6 puertos de origen distintos) hacia 10.30.0.80:443; H2 abre 1; H3 usa 1 flujo UDP.
- 31/31 objetos con 200 en los tres protocolos, en fibra y en mala (la pérdida solo retrasa).
## Buffer UDP
- quic-go avisará de que `net.core.rmem_max` es pequeño (WSL suele traer 212992 y quic-go quiere ~7,5 MB).
