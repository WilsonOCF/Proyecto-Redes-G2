# La imagen oficial de CoreDNS no trae shell: se copia el binario a Alpine
# para poder tener healthcheck (wget) y depurar con nslookup.
FROM coredns/coredns:1.12.4 AS origen

FROM alpine:3.21
COPY --from=origen /coredns /usr/local/bin/coredns
COPY Corefile db.g2.lab /etc/coredns/
EXPOSE 53/udp 53/tcp
ENTRYPOINT ["coredns", "-conf", "/etc/coredns/Corefile"]
