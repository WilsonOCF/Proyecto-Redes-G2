# F03 — Routers ISP: reenvío, NAT y emulación de red

**Objetivo:** tres routers que se comporten como fibra, 4G y red mala, con valores **medidos**, no solo configurados. Es la fase más delicada: si algo no cuadra, detente y explica.

## Diseño (usar este, no netem "todo en uno")
Para comparar colas (pfifo vs fq_codel, E2) el cuello de botella debe estar **separado** del retardo. Si netem hiciera también el límite de velocidad, la cola estaría dentro de netem y fq_codel no actuaría.

```
BAJADA:  CORE ingress → ifb0: netem (RTT/2, pérdida) → reenvío → USR egress: HTB (velocidad) → hoja: pfifo | fq_codel
SUBIDA:  USR ingress  → ifb1: netem (RTT/2, pérdida) → reenvío → CORE egress: HTB (velocidad) → hoja: pfifo | fq_codel
```
Esquema base (USR = interfaz con 10.20.x.254, CORE = interfaz con 10.30.0.x, detectadas por IP):
```sh
ip link add ifb0 type ifb && ip link set ifb0 up
tc qdisc add dev $CORE handle ffff: ingress
tc filter add dev $CORE parent ffff: protocol ip u32 match u32 0 0 action mirred egress redirect dev ifb0
tc qdisc add dev ifb0 root netem delay ${MEDIO_RTT}ms loss ${PERDIDA}% limit 20000
tc qdisc add dev $USR root handle 1: htb default 10
tc class add dev $USR parent 1: classid 1:10 htb rate ${BAJADA}mbit
tc qdisc add dev $USR parent 1:10 handle 10: pfifo limit 1000
# ...y simétrico para la subida con ifb1
```

## Tareas
1. `isp/`: imagen con iproute2, iptables, conntrack-tools, ethtool, tcpdump. `NET_ADMIN`, `net.ipv4.ip_forward=1`, MASQUERADE hacia CORE.
2. Script `perfil.sh` idempotente (borra y reaplica) con parámetros: rtt, pérdida, bajada, subida, cola (`pfifo|fq_codel`), rango de puertos NAT opcional.
3. **Desactivar offloads** (`tso gso gro off`) en las interfaces de agentes, routers y edge.
4. Agentes provisionales (imagen con curl, ping, iperf3): en el arranque `ip route replace default via 10.20.x.254`.
5. `python lab.py perfil <isp> [--rtt --perdida --bajada --subida --cola]` y `python lab.py perfil restaurar`.

## Trampas
- Sin apagar TSO/GSO, netem descarta "super-paquetes" de hasta 64 KB: la pérdida del 3 % deja de significar 3 % por paquete y E5/E7 quedan inválidos.
- La ruta por defecto que pone Docker apunta al `.1` del bridge (o a mgmt): si no se reemplaza, el tráfico **se salta el router** y todo parece rápido. Comprobar con `ip route get 10.30.0.80` y con TTL/traceroute.
- El filtro es `protocol ip` para no retrasar ARP.
- El enlace de 3 % de pérdida por sentido da ~6 % de pérdida de ida y vuelta en ping: es correcto.

## Criterio de aceptación (tabla esperado vs medido en `resultados/f03/`)
Para cada perfil: RTT con ping (±10 %), pérdida con ≥500 paquetes, velocidad de bajada y subida con iperf3 **con pérdida puesta en 0** (±10 %), `traceroute` mostrando el router y `conntrack -L` mostrando la traducción NAT.
