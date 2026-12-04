#!/bin/sh
# Prueba desechable de F00. No forma parte del laboratorio.
set -u
B="${1:-172.30.80.3}"

echo "===== UNAME ====="
uname -r

echo "===== BASELINE PING ====="
ping -c 20 -i 0.2 -W 1 "$B" || true

echo "===== NETEM DELAY ====="
tc qdisc del dev eth0 root 2>/dev/null || true
if tc qdisc add dev eth0 root netem delay 100ms; then
  echo "CMD_NETEM_DELAY=ok"
else
  echo "CMD_NETEM_DELAY=fail"
fi
tc qdisc show dev eth0 || true
ping -c 20 -i 0.2 -W 2 "$B" || true

echo "===== NETEM LOSS ====="
tc qdisc del dev eth0 root 2>/dev/null || true
if tc qdisc add dev eth0 root netem loss 10%; then
  echo "CMD_NETEM_LOSS=ok"
else
  echo "CMD_NETEM_LOSS=fail"
fi
tc qdisc show dev eth0 || true
ping -c 500 -i 0.01 -W 0.2 "$B" || true
tc qdisc del dev eth0 root 2>/dev/null || true

echo "===== HTB PFIFO FQ_CODEL ====="
DEV=eth0
if ip link add dummy0 type dummy 2>/dev/null; then
  ip link set dummy0 up || true
  DEV=dummy0
  echo "QDISC_DEV=dummy0"
else
  echo "QDISC_DEV=eth0"
fi
tc qdisc del dev "$DEV" root 2>/dev/null || true
if tc qdisc add dev "$DEV" root handle 1: htb default 10; then echo HTB=ok; else echo HTB=fail; fi
if tc class add dev "$DEV" parent 1: classid 1:10 htb rate 10mbit ceil 10mbit; then echo HTB_CLASS=ok; else echo HTB_CLASS=fail; fi
if tc qdisc add dev "$DEV" parent 1:10 handle 10: pfifo limit 100; then echo PFIFO=ok; else echo PFIFO=fail; fi
echo "-- tras pfifo --"
tc qdisc show dev "$DEV" || true
if tc qdisc replace dev "$DEV" parent 1:10 handle 20: fq_codel; then echo FQ_CODEL=ok; else echo FQ_CODEL=fail; fi
echo "-- tras fq_codel --"
tc qdisc show dev "$DEV" || true
tc qdisc del dev "$DEV" root 2>/dev/null || true
if [ "$DEV" = dummy0 ]; then ip link del dummy0 2>/dev/null || true; fi

echo "===== IFB MIRRED ====="
ip link del ifb0 2>/dev/null || true
if ip link add ifb0 type ifb; then
  echo IFB_ADD=ok
  ip link set ifb0 up || true
  tc qdisc del dev eth0 ingress 2>/dev/null || true
  if tc qdisc add dev eth0 handle ffff: ingress; then echo INGRESS=ok; else echo INGRESS=fail; fi
  if tc filter add dev eth0 parent ffff: protocol ip u32 match u32 0 0 action mirred egress redirect dev ifb0; then
    echo MIRRED=ok
  else
    echo MIRRED=fail
  fi
  echo "-- filtro ingress --"
  tc filter show dev eth0 parent ffff: || true
  echo "-- qdisc ifb0 --"
  tc qdisc show dev ifb0 || true
else
  echo IFB_ADD=fail
fi

echo "===== IPTABLES NAT ====="
iptables -t nat -F 2>/dev/null || true
if iptables -t nat -A POSTROUTING -o eth0 -j MASQUERADE; then echo MASQUERADE=ok; else echo MASQUERADE=fail; fi
if iptables -t nat -A POSTROUTING -p tcp -j MASQUERADE --to-ports 1024-65535; then echo MASQUERADE_TOPORTS=ok; else echo MASQUERADE_TOPORTS=fail; fi
iptables -t nat -S || true
ping -c 3 -W 1 "$B" >/dev/null 2>&1 || true
echo "-- conntrack -C --"
conntrack -C || echo CONNTRACK_C=fail
echo "-- conntrack -L (15 lineas) --"
conntrack -L 2>&1 | head -n 15 || echo CONNTRACK_L=fail

echo "===== ETHTOOL ====="
ethtool -K eth0 tso off gso off gro off
echo ETHTOOL_EXIT=$?
ethtool -k eth0 | head -n 30 || true

echo "===== SYSCTL ====="
for k in net.ipv4.ip_local_port_range net.ipv4.tcp_tw_reuse net.ipv4.tcp_syn_linear_timeouts net.core.somaxconn net.ipv4.tcp_available_congestion_control; do
  sysctl "$k" || echo "MISSING $k"
done
echo "-- nf_conntrack_tcp_timeout --"
sysctl -a 2>/dev/null | grep 'nf_conntrack_tcp_timeout_' || echo "NO_CONNTRACK_TIMEOUTS"

echo "===== FIN ====="
