#!/bin/sh
# Aplica un perfil de red al router ISP. Es idempotente: borra todo y lo vuelve a poner.
#
#   sh /isp/perfil.sh --rtt 60 --perdida 0.5 --bajada 20 --subida 5 --cola pfifo [--puertos 1024-65535]
#
# Diseño (el cuello de botella va separado del retardo, para que la cola sea la de HTB):
#   BAJADA: CORE ingress -> ifb0: netem (RTT/2, pérdida) -> reenvío -> USR egress: HTB -> pfifo|fq_codel
#   SUBIDA: USR  ingress -> ifb1: netem (RTT/2, pérdida) -> reenvío -> CORE egress: HTB -> pfifo|fq_codel
set -eu
. /isp/comun.sh

RTT=""; PERDIDA=""; BAJADA=""; SUBIDA=""; COLA=""; PUERTOS=""
while [ $# -gt 0 ]; do
  case "$1" in
    --rtt) RTT=$2 ;;
    --perdida) PERDIDA=$2 ;;
    --bajada) BAJADA=$2 ;;
    --subida) SUBIDA=$2 ;;
    --cola) COLA=$2 ;;
    --puertos) PUERTOS=$2 ;;
    *) echo "opción desconocida: $1" >&2; exit 2 ;;
  esac
  shift 2
done
# Lo que no se pase viene del entorno del contenedor (valores del perfil en compose.yml).
RTT=${RTT:-$PERFIL_RTT}; PERDIDA=${PERDIDA:-$PERFIL_PERDIDA}
BAJADA=${BAJADA:-$PERFIL_BAJADA}; SUBIDA=${SUBIDA:-$PERFIL_SUBIDA}
COLA=${COLA:-${PERFIL_COLA:-pfifo}}; PUERTOS=${PUERTOS:-${PERFIL_PUERTOS:-}}

case "$COLA" in pfifo|fq_codel) ;; *) echo "cola debe ser pfifo o fq_codel" >&2; exit 2 ;; esac

USR=$(iface_de "$USR_PREFIJO")     # interfaz hacia los usuarios (10.20.x.254)
CORE=$(iface_de "10.30.0.")        # interfaz hacia el "Internet" del laboratorio
[ -n "$USR" ] && [ -n "$CORE" ] || { echo "no encuentro USR/CORE" >&2; exit 1; }

# El RTT se reparte mitad y mitad entre los dos sentidos.
MEDIO=$(awk -v r="$RTT" 'BEGIN{printf "%g", r/2}')

# --- 1) Limpiar (idempotente) ---
for d in "$USR" "$CORE"; do
  tc qdisc del dev "$d" root 2>/dev/null || true
  tc qdisc del dev "$d" ingress 2>/dev/null || true
done
for i in ifb0 ifb1; do ip link del "$i" 2>/dev/null || true; done

# --- 2) Retardo y pérdida: netem en dos IFB (una por sentido) ---
ip link add ifb0 type ifb; ip link set ifb0 up   # bajada (llega por CORE)
ip link add ifb1 type ifb; ip link set ifb1 up   # subida (llega por USR)
for i in ifb0 ifb1; do ethtool -K "$i" tso off gso off gro off 2>/dev/null || true; done
tc qdisc add dev "$CORE" handle ffff: ingress
tc qdisc add dev "$USR"  handle ffff: ingress
# "protocol ip": solo IPv4; ARP no se retrasa ni se pierde.
tc filter add dev "$CORE" parent ffff: protocol ip u32 match u32 0 0 action mirred egress redirect dev ifb0
tc filter add dev "$USR"  parent ffff: protocol ip u32 match u32 0 0 action mirred egress redirect dev ifb1
for i in ifb0 ifb1; do
  tc qdisc add dev "$i" root netem delay "${MEDIO}ms" loss "${PERDIDA}%" limit 20000
done

# --- 3) Velocidad: HTB en la salida + cola hoja (aquí se forma la cola de verdad) ---
poner_htb() {  # $1 interfaz, $2 Mbit/s
  tc qdisc add dev "$1" root handle 1: htb default 10
  tc class add dev "$1" parent 1: classid 1:10 htb rate "${2}mbit" ceil "${2}mbit" quantum 1514
  if [ "$COLA" = pfifo ]; then
    tc qdisc add dev "$1" parent 1:10 handle 10: pfifo limit 1000
  else
    tc qdisc add dev "$1" parent 1:10 handle 10: fq_codel
  fi
}
poner_htb "$USR"  "$BAJADA"   # lo que baja al usuario sale por USR
poner_htb "$CORE" "$SUBIDA"   # lo que sube al core sale por CORE

# --- 4) NAT: todos los usuarios salen con la IP del router en net-core ---
iptables -t nat -F POSTROUTING
if [ -n "$PUERTOS" ]; then
  iptables -t nat -A POSTROUTING -o "$CORE" -p tcp -j MASQUERADE --to-ports "$PUERTOS"
  iptables -t nat -A POSTROUTING -o "$CORE" -p udp -j MASQUERADE --to-ports "$PUERTOS"
fi
iptables -t nat -A POSTROUTING -o "$CORE" -j MASQUERADE
conntrack -F >/dev/null 2>&1 || true   # que las conexiones viejas no conserven otra traducción

echo "perfil $(hostname): rtt=${RTT}ms (${MEDIO}+${MEDIO}) perdida=${PERDIDA}%/sentido bajada=${BAJADA}Mbit subida=${SUBIDA}Mbit cola=${COLA} puertos=${PUERTOS:-todos} USR=${USR} CORE=${CORE}"
