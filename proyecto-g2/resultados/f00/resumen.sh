#!/bin/sh
# Resumen corto para resultados/f00. No vuelca cada ping.
set -u
B="${1:-172.30.80.3}"

echo "===== UNAME ====="
uname -r

echo "===== BASELINE ====="
ping -c 10 -i 0.2 -W 1 "$B" | grep -E 'packets transmitted|rtt '

echo "===== NETEM DELAY 100ms ====="
tc qdisc del dev eth0 root 2>/dev/null || true
tc qdisc add dev eth0 root netem delay 100ms
tc qdisc show dev eth0
ping -c 10 -i 0.2 -W 2 "$B" | grep -E 'packets transmitted|rtt '
tc qdisc del dev eth0 root

echo "===== NETEM LOSS 10% (500 pings) ====="
tc qdisc add dev eth0 root netem loss 10%
ping -c 500 -i 0.01 -W 0.2 "$B" | grep -E 'packets transmitted|rtt '
tc qdisc del dev eth0 root

echo "===== HTB PFIFO FQ_CODEL ====="
ip link add dummy0 type dummy
ip link set dummy0 up
tc qdisc add dev dummy0 root handle 1: htb default 10
tc class add dev dummy0 parent 1: classid 1:10 htb rate 10mbit ceil 10mbit
tc qdisc add dev dummy0 parent 1:10 handle 10: pfifo limit 100
tc qdisc show dev dummy0
tc qdisc replace dev dummy0 parent 1:10 handle 20: fq_codel
tc qdisc show dev dummy0
tc qdisc del dev dummy0 root
ip link del dummy0

echo "===== IFB ====="
ip link del ifb0 2>/dev/null || true
ip link add ifb0 type ifb
ip link set ifb0 up
tc qdisc add dev eth0 handle ffff: ingress
tc filter add dev eth0 parent ffff: protocol ip u32 match u32 0 0 action mirred egress redirect dev ifb0
tc filter show dev eth0 parent ffff:
ip link del ifb0
tc qdisc del dev eth0 ingress

echo "===== NAT Y CONNTRACK ====="
iptables -t nat -F
iptables -t nat -A POSTROUTING -o eth0 -j MASQUERADE
iptables -t nat -A POSTROUTING -p tcp -j MASQUERADE --to-ports 1024-65535
iptables -t nat -S | grep MASQUERADE
ping -c 2 -W 1 "$B" >/dev/null
echo -n "conntrack -C: "
conntrack -C
conntrack -L 2>&1 | head -n 3

echo "===== ETHTOOL ====="
ethtool -K eth0 tso off gso off gro off
echo ETHTOOL_EXIT:$?
ethtool -k eth0 | grep -E 'tcp-segmentation-offload:|generic-segmentation-offload:|generic-receive-offload:'

echo "===== SYSCTL ====="
sysctl net.ipv4.ip_local_port_range net.ipv4.tcp_tw_reuse net.ipv4.tcp_syn_linear_timeouts net.core.somaxconn net.ipv4.tcp_available_congestion_control
sysctl -a 2>/dev/null | grep 'nf_conntrack_tcp_timeout_'
echo FIN
