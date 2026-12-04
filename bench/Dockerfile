# bench: cliente de pruebas en net-core (curl con HTTP/3, dig, wrk, tcpdump).
# Ningún curl empaquetado de Alpine trae HTTP/3, así que se compila curl
# con ngtcp2 (QUIC) + nghttp3 (HTTP/3) + GnuTLS, que es el backend
# con el que Alpine empaqueta ngtcp2.
ARG CURL_VERSION=8.23.0

FROM alpine:3.23 AS compilar
ARG CURL_VERSION
RUN apk add --no-cache build-base perl pkgconf gnutls-dev nghttp2-dev nghttp3-dev ngtcp2-dev zlib-dev curl
RUN curl -fsSL https://curl.se/download/curl-${CURL_VERSION}.tar.xz | tar -xJ -C /tmp
WORKDIR /tmp/curl-${CURL_VERSION}
RUN ./configure --prefix=/opt/curl --with-gnutls --with-ngtcp2 \
        --with-nghttp2 --with-nghttp3 --without-libpsl --disable-ldap \
        --disable-docs --disable-manual \
 && make -j"$(nproc)" && make install

FROM alpine:3.23
RUN apk add --no-cache openssl gnutls nghttp2-libs nghttp3 ngtcp2 ngtcp2-gnutls zlib ca-certificates \
        bind-tools wrk tcpdump iproute2 iperf3 ethtool
COPY --from=compilar /opt/curl /opt/curl
ENV PATH=/opt/curl/bin:$PATH
# Apaga offloads (bench también envía: es el servidor iperf3 de F03) y espera.
CMD ["sh", "-c", "for i in $(ls /sys/class/net); do [ $i = lo ] || ethtool -K $i tso off gso off gro off; done; exec sleep infinity"]
