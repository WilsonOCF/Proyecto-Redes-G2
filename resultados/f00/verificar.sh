#!/bin/sh
# Verificación F00. Solo imprime resúmenes, no cada ping.
set -u
B="${1:?falta ip del otro contenedor}"

echo "===== UNAME ====="
uname -r

echo "===== HERRAMIENTAS ====="
for t in tc iptables conntrack ethtool iperf3 ping; do
  if command -v "$t" >/dev/null 2>&1; then echo "SI $t"; else echo "NO $t"; fi
done
iperf3 --version | head -n 1 || echo "NO iperf3 --version"

echo "===== BASELINE ====="
ping -c 10 -i 0.2 -W 1 "$B" | grep -E 'packets transmitted|rtt '

echo "===== NETEM DELAY ====="
tc qdisc del dev eth0 root 2>/dev/null || true
tc qdisc add dev eth0 root netem delay 100ms
echo "DELAY_EXIT:$?"
tc qdisc show dev eth0
ping -c 10 -i 0.2 -W 2 "$B" | grep -E 'packets transmitted|rtt '
tc qdisc del dev eth0 root

echo "===== NETEM LOSS ====="
tc qdisc add dev eth0 root netem loss 10%
echo "LOSS_EXIT:$?"
ping -c 500 -i 0.01 -W 0.2 "$B" | grep -E 'packets transmitted|rtt '
tc qdisc del dev eth0 root

echo "===== HTB PFIFO FQ_CODEL ====="
ip link del dummy0 2>/dev/null || true
ip link add dummy0 type dummy
ip link set dummy0 up
tc qdisc add dev dummy0 root handle 1: htb default 10 && echo HTB=si || echo HTB=no
tc class add dev dummy0 parent 1: classid 1:10 htb rate 10mbit ceil 10mbit && echo HTB_CLASS=si || echo HTB_CLASS=no
tc qdisc add dev dummy0 parent 1:10 handle 10: pfifo limit 100 && echo PFIFO=si || echo PFIFO=no
tc qdisc show dev dummy0
tc qdisc replace dev dummy0 parent 1:10 handle 20: fq_codel && echo FQ_CODEL=si || echo FQ_CODEL=no
tc qdisc show dev dummy0
tc qdisc del dev dummy0 root
ip link del dummy0

echo "===== IFB MIRRED ====="
ip link del ifb0 2>/dev/null || true
tc qdisc del dev eth0 ingress 2>/dev/null || true
ip link add ifb0 type ifb && echo IFB=si || echo IFB=no
ip link set ifb0 up
tc qdisc add dev eth0 handle ffff: ingress && echo INGRESS=si || echo INGRESS=no
tc filter add dev eth0 parent ffff: protocol ip u32 match u32 0 0 action mirred egress redirect dev ifb0 && echo MIRRED=si || echo MIRRED=no
tc filter show dev eth0 parent ffff:
tc qdisc del dev eth0 ingress
ip link del ifb0

echo "===== NAT CONNTRACK ====="
iptables -t nat -F
iptables -t nat -A POSTROUTING -o eth0 -j MASQUERADE && echo MASQUERADE=si || echo MASQUERADE=no
iptables -t nat -A POSTROUTING -p tcp -j MASQUERADE --to-ports 1024-65535 && echo MASQUERADE_TOPORTS=si || echo MASQUERADE_TOPORTS=no
iptables -t nat -S | grep MASQUERADE
ping -c 2 -W 1 "$B" >/dev/null
echo -n "conntrack -C: "
conntrack -C || echo CONNTRACK_C=no
echo "----- conntrack -L (3 lineas) -----"
conntrack -L 2>&1 | head -n 3 || echo CONNTRACK_L=no

echo "===== ETHTOOL ====="
ethtool -K eth0 tso off gso off gro off
echo ETHTOOL_EXIT:$?
ethtool -k eth0 | grep -E 'tcp-segmentation-offload:|generic-segmentation-offload:|generic-receive-offload:'

echo "===== SYSCTL ====="
for k in net.ipv4.ip_local_port_range net.ipv4.tcp_tw_reuse net.ipv4.tcp_syn_linear_timeouts net.core.somaxconn net.ipv4.tcp_available_congestion_control; do
  sysctl "$k" || echo "NO $k"
done
echo "===== CONNTRACK TIMEOUTS ====="
sysctl -a 2>/dev/null | grep 'nf_conntrack_tcp_timeout_' || echo NO_TIMEOUTS
echo FIN
