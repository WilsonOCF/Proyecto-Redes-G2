#!/bin/sh
# Apaga TSO/GSO/GRO en todas las interfaces del edge (si no, netem en los routers
# vería "super-paquetes" de hasta 64 KB) y arranca nginx con el entrypoint oficial.
for i in $(ls /sys/class/net); do
  [ "$i" = lo ] && continue
  ethtool -K "$i" tso off gso off gro off 2>/dev/null || echo "aviso: ethtool falló en $i"
done
exec /docker-entrypoint.sh "$@"
