# E6 — Resumen (2026-11-30_03-55-43)

Mediana de cada componente en ms. Predicción = n·RTT con ±20 %. ✓ = dentro del rango.

| Perfil | Caso | Reps OK | DNS | TCP | TLS/QUIC | 1.er byte | **Total** | Predicho total | ¿Total ±20 %? | Componentes fuera de ±20 % |
|---|---|---|---|---|---|---|---|---|---|---|
| fibra (10 ms) | h1-frio | 30/30 | 10.9 | 10.6 | 11.7 | 10.7 | **44.0** | 40 (32–48) | ✓ | — |
| fibra (10 ms) | h2-frio | 30/30 | 10.9 | 10.6 | 11.8 | 10.6 | **44.2** | 40 (32–48) | ✓ | — |
| fibra (10 ms) | h3-frio | 30/30 | 10.7 | 0.0 | 12.4 | 10.9 | **34.3** | 30 (24–36) | ✓ | TLS/QUIC 12.4 (pred. 10) |
| fibra (10 ms) | h2-reutilizada | 30/30 | 0.0 | 0.0 | 0.0 | 10.7 | **10.8** | 10 (8–12) | ✓ | — |
| fibra (10 ms) | h3-reutilizada | 30/30 | 0.0 | 0.0 | 0.0 | 10.7 | **10.8** | 10 (8–12) | ✓ | — |
| 4g (60 ms) | h1-frio | 30/30 | 60.9 | 60.7 | 61.9 | 60.8 | **244.6** | 240 (192–288) | ✓ | — |
| 4g (60 ms) | h2-frio | 30/30 | 60.9 | 60.7 | 61.9 | 60.8 | **244.6** | 240 (192–288) | ✓ | — |
| 4g (60 ms) | h3-frio | 30/30 | 60.9 | 0.0 | 62.7 | 61.2 | **185.0** | 180 (144–216) | ✓ | — |
| 4g (60 ms) | h2-reutilizada | 30/30 | 0.0 | 0.0 | 0.0 | 61.0 | **61.1** | 60 (48–72) | ✓ | — |
| 4g (60 ms) | h3-reutilizada | 30/30 | 0.0 | 0.0 | 0.0 | 60.7 | **60.8** | 60 (48–72) | ✓ | — |
| mala (200 ms) | h1-frio | 30/30 | 200.9 | 200.7 | 201.8 | 200.7 | **804.5** | 800 (640–960) | ✓ | — |
| mala (200 ms) | h2-frio | 30/30 | 200.9 | 200.7 | 201.8 | 200.8 | **804.8** | 800 (640–960) | ✓ | — |
| mala (200 ms) | h3-frio | 30/30 | 201.0 | 0.0 | 202.5 | 218.6 | **622.4** | 600 (480–720) | ✓ | — |
| mala (200 ms) | h2-reutilizada | 30/30 | 0.0 | 0.0 | 0.0 | 200.9 | **201.0** | 200 (160–240) | ✓ | — |
| mala (200 ms) | h3-reutilizada | 30/30 | 0.0 | 0.0 | 0.0 | 200.8 | **200.9** | 200 (160–240) | ✓ | — |

## Total medido en RTT (total ÷ RTT del perfil)

| Caso | fibra | 4g | mala | Predicho |
|---|---|---|---|---|
| h1-frio | 4.40 | 4.08 | 4.02 | 4 |
| h2-frio | 4.42 | 4.08 | 4.02 | 4 |
| h3-frio | 3.43 | 3.08 | 3.11 | 3 |
| h2-reutilizada | 1.08 | 1.02 | 1.01 | 1 |
| h3-reutilizada | 1.08 | 1.01 | 1.00 | 1 |

## Anexo: red mala con 3 % de pérdida por sentido (conexiones nuevas)

| Caso | Reps OK | Mediana total | p90 total | Máximo | % de reps > 1 s | Errores | Predicho |
|---|---|---|---|---|---|---|---|
| h2-frio | 30/30 | 805 | 1206 | 2030 | 23 % | ninguno | mediana 800 (640–960); ~20 % > 1 s |
| h3-frio | 30/30 | 622 | 1033 | 6502 | 13 % | ninguno | mediana 600 (480–720); ~20 % > 1 s |
