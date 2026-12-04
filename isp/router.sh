#!/bin/sh
# Arranque del router ISP: comprueba el reenvío, apaga offloads y aplica el perfil por defecto.
set -eu
. /isp/comun.sh

[ "$(cat /proc/sys/net/ipv4/ip_forward)" = 1 ] || { echo "ip_forward está en 0" >&2; exit 1; }
apagar_offloads
sh /isp/perfil.sh
echo listo > /tmp/listo          # lo mira el healthcheck
exec sleep infinity
