# Imagen de los routers ISP y de los agentes provisionales (F03).
# Herramientas de red: tc/ip, iptables (NAT), conntrack, ethtool (offloads),
# tcpdump, iperf3, ping, traceroute y curl.
# Alpine 3.23: su iperf3 3.19.1 no tiene el segfault de 3.17.1 (Alpine 3.21) en la subida de mala.
FROM alpine:3.23
RUN apk add --no-cache iproute2 iproute2-tc iptables conntrack-tools ethtool \
        tcpdump iperf3 iputils-ping iputils-tracepath curl bind-tools
COPY router.sh perfil.sh agente.sh comun.sh /isp/
CMD ["sh", "/isp/router.sh"]
