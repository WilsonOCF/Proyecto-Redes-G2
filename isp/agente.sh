#!/bin/sh
# Arranque del agente: prepara la red y deja `chaski agente` (F06) en primer plano.
# Docker pone la ruta por defecto hacia el .1 del bridge (o hacia mgmt): si no se
# cambia, el tráfico se salta el router y todo parece rápido.
# La ruta de net-mgmt (10.50.0.0/24) es directa: control y métricas no pasan por el router.
set -eu
. /isp/comun.sh

ip route replace default via "$GW"
apagar_offloads
echo listo > /tmp/listo
exec chaski agente
