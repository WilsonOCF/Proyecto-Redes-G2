#!/bin/sh
# Arranque del agente provisional (F03; CHASKI lo reemplaza en F04).
# Docker pone la ruta por defecto hacia el .1 del bridge (o hacia mgmt): si no se
# cambia, el tráfico se salta el router y todo parece rápido.
set -eu
. /isp/comun.sh

ip route replace default via "$GW"
apagar_offloads
echo listo > /tmp/listo
exec sleep infinity
