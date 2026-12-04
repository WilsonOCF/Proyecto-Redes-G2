# e) Protocolo de pruebas por capas, con resultados

## Método (igual en los 10 experimentos)
1. **Predicción teórica**, con números, escrita y commiteada en Git **antes** de medir (`git log -- experimentos/` lo demuestra).
2. **Provocar** el problema en el laboratorio: `python lab.py eN`. Cada corrida guarda todo en `resultados/eN/<fecha-hora>/`.
3. **Medir** con CHASKI, que separa DNS, TCP/QUIC, TLS y HTTP y mide desde el instante planificado, más `ss`, `tc`, `conntrack`, `nstat` y `docker stats`. Se hacen repeticiones intercaladas y se reporta la mediana con IC 95 % por bootstrap; en E7, Mann-Whitney y delta de Cliff.
4. **Evidencia en paquetes:** pcap de cabeceras (y keylog para descifrar H2/H3). Los pcap y keylogs **no** se suben a Git.
5. **Explicar** con el RFC que corresponde.
6. **Mitigar y volver a medir.**
7. **Comparar con la predicción sin ajustarla.** Si falla, se reporta y se da una hipótesis, marcada como «no verificada» si no se comprobó.

Detalle completo de cada prueba: `experimentos/eN/ficha.md`. Cada número viene de un archivo, listado en `articulo/cifras.md` (artículo) o citado en la ficha.

## Resultados

| ID | Capa | Qué se provoca | Predicción | Resultado medido | ¿Se cumplió? | Mitigación medida | RFC |
|---|---|---|---|---|---|---|---|
| **E0** | Todas | Nada: verificación funcional | 21 comprobaciones en verde | **21/21** (`resultados/e0/checklist.md`) | Sí | — | 1035, 8446, 7301, 9113, 9114, 7838 |
| **E6** | Seguridad + DNS | Conexión nueva frente a reutilizada, RTT 200 ms | ≈ 4 RTT (H1/H2), ≈ 3 RTT (H3), 1 RTT reutilizada; ±20 % | **804,5 / 622,4 / 201,0 ms** = 4,02 / 3,11 / 1,0 RTT; los 15 totales dentro de ±20 % | Sí (1 componente fuera: QUIC en fibra 12,4 ms, predicho 8–12) | Reutilizar: 4 → 1 RTT | 8446, 9000, 9001, 1035 |
| **E5** | Transporte (congestión) | 3 % de pérdida, descarga de 5 MiB | CUBIC ≈ Mathis 0,41 Mbit/s (< 50 % del nominal); BBR cerca del nominal | CUBIC **0,38 Mbit/s** (19 %); BBR **1,79** (89 %) = **4,7×**; ≈ 110 retransmisiones en ambos | **Sí** (los 4 casos en rango) | BBR | 9438, 5681, 6298, 2018 |
| **E2** | Enlace (colas) | 4 descargas saturan el 4G | pfifo ≥ 5× (400–700 ms); fq_codel cerca de 60 ms | pfifo **255 ms (4,2×)**, cola de 306 paquetes, 0 descartes; fq_codel **60,5 ms**, 421–572 descartes; CPU del edge 0,5 % | **No** para pfifo (cola nunca llena); sí para fq_codel | fq_codel: 255 → 60,5 ms | 7567, 8289, 8290 |
| **E7** | Aplicación (HTTP) | Página de 31 objetos, H1/H2/H3, 4 redes, 10 cargas | Fibra H2 ≈ H3 < H1; mala 3 %: H1 < H2, H2 ≈ H3, H3 con menos HOL | Fibra 160 / 129 / 132 ms; mala 3 % **5,0 / 11,4 / 14,8 s** (H1 < H2 p = 0,003; H2 ≈ H3 p = 0,21) | Sí para fibra y mala 3 %. **No**: el HOL salió al revés (0,82 frente a 0,56) y H3 en mala 0 % tardó el doble (7,8 s) | — (H1 con 6 conexiones resiste mejor la pérdida) | 9112, 9113, 9114, 9000 |
| **E4** | Transporte (TCP) | (a) 1000 conexiones nuevas/s; (b) backlog 8 con el edge congelado | (a) tope ≈ 470/s, bloques de 60 s; (b) escalones de 1 y 3 s (o 1 y 2 s con Linux ≥ 6.5) | (a) **471/s**, 28 232 TIME_WAIT, 95 308 `sin_puertos`; (b) escalones **1/3 s** y **1/2 s**, 39 % afectadas | **Sí**. No: el edge acumuló 14 005 TIME_WAIT, no ≈ 60 000 | Reutilizar: 1000/s sin errores | 9293, 6298, 6191, 6335 |
| **E3** | Red (NAT) | 1100 conexiones por un NAT de 1000 puertos; 20/s conexiones cortas | 1000 caben, 100 sin respuesta; tope de tasa ≈ 8,3/s | **1000 ESTABLISHED**, 100 en SYN-SENT, `insert_failed` > 0; a 20/s **3000/3000 sin fallos** | Sí (principal). **No** (tasa): el kernel reutiliza el TIME_WAIT de conntrack | Reutilizar: 3 entradas de conntrack | 3022, 5382, 4787, 6888 |
| **E8** | Aplicación (servicio) | Pico ×3 de la capacidad durante 20 s; app lenta | C 250–300; con límite 65–70 % de 429 y p99 < 300 ms; least_conn mejor | **C = 350**; sin límite: 69,8 % de errores y p99 9,9 s; con límite: **69,8 % de 429** (11,8 ms), p99 **71 ms**, 0 % 5xx; least_conn p99 **61 ms** frente a 8,6 s | Sí, salvo C (aguantó más) | `limit_req` (429) y `least_conn` | 9110, 6585 |
| **E9** | Medición | Apps congeladas 1 s de cada 10 | CHASKI p99 ≈ 0,9 s; wrk p99 < 20 ms (≥ 10×) | CHASKI **0,92 s**; wrk **830 ms** (1,1×; incoherente con la ley de Little) | Sí para CHASKI. **No** para wrk | — | 9110 |
| **E1** | Red (Internet real) | Ping, tracert y 10 HTTPS a un VPS desde fibra y 4G | Diferencia 4G − fibra +30 a +60 ms | **pendiente** (lo mide el grupo con `experimentos/e1/medir_vps.py`) | pendiente | Calibrar perfiles si difieren > 15 % | 792, 791, 8446 |

**Balance de los 9 experimentos medidos** (E1 sigue pendiente):
- **Cumplieron todo:** E0 y E5.
- **Cumplieron casi todo:**
  - E6: un componente fuera de rango.
  - E4: falló el TIME_WAIT del edge.
  - E8: la capacidad C salió mayor que la predicha.
- **Fallaron en parte, y se reporta así:**
  - E2: la magnitud del aumento.
  - E7: el HOL y H3 sin pérdida.
  - E3: la variante de tasa.
  - E9: el p99 de wrk.

## Cómo repetir cualquier prueba
```
docker compose up -d --wait
python lab.py e0            # verificación
python lab.py e5            # o e2, e7, e4, e3, e8, e9
analisis\.venv\Scripts\python analisis/generar.py   # tablas y figuras
```
