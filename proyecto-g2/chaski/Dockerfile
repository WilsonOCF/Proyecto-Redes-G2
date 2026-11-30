# CHASKI: se compila y se prueba dentro de Docker (en Windows no hay Go).
#
#   docker build --target pruebas chaski      → go vet + go test -race (falla si algo falla)
#   docker compose build agente-fibra         → imagen de los agentes (herramientas de red + chaski)
#
# Las pruebas usan golang Debian: el detector de carreras (-race) necesita cgo y glibc.
FROM golang:1.25 AS base
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .

FROM base AS pruebas
RUN go vet ./... && go test -race -count=1 ./... && touch /pruebas-ok

FROM base AS compilar
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /chaski ./cmd/chaski

# Agente: las mismas herramientas de red que en F03 (tc, tcpdump, ping, curl…) + chaski.
# Los scripts de arranque vienen de isp/ (contexto adicional "isp" en compose.yml).
FROM alpine:3.23 AS agente
RUN apk add --no-cache iproute2 iproute2-tc iptables conntrack-tools ethtool \
        tcpdump iperf3 iputils-ping iputils-tracepath curl bind-tools
COPY --from=isp agente.sh comun.sh /isp/
COPY --from=compilar /chaski /usr/local/bin/chaski
CMD ["sh", "/isp/agente.sh"]

# Controlador (F06): solo el binario chaski-ctl.
FROM base AS compilar-ctl
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /chaski-ctl ./cmd/chaski-ctl

FROM alpine:3.23 AS ctl
RUN apk add --no-cache curl
COPY --from=compilar-ctl /chaski-ctl /usr/local/bin/chaski-ctl
CMD ["sleep", "infinity"]
