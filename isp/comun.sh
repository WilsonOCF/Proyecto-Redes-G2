#!/bin/sh
# Funciones compartidas por router.sh, perfil.sh y agente.sh.

# Nombre de la interfaz que tiene una IP que empieza por el prefijo dado.
# No se confía en eth0/eth1: Docker no garantiza el orden.
iface_de() {
  ip -o -4 addr show | awk -v p="$1" '$4 ~ "^"p {print $2; exit}'
}

# Apaga TSO, GSO y GRO en todas las interfaces (menos lo).
# Sin esto el kernel junta segmentos en "super-paquetes" de hasta 64 KB y
# netem descartaría 64 KB de golpe: la pérdida dejaría de ser por paquete.
apagar_offloads() {
  for i in $(ls /sys/class/net); do
    [ "$i" = lo ] && continue
    ethtool -K "$i" tso off gso off gro off 2>/dev/null || echo "aviso: ethtool falló en $i"
  done
}
