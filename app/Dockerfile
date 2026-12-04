# App tienda: se compila Go dentro de Docker (en Windows no hay Go instalado).
FROM golang:1.25-alpine AS compilar
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY *.go ./
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /tienda .

FROM alpine:3.21
COPY --from=compilar /tienda /usr/local/bin/tienda
EXPOSE 8000 9100
HEALTHCHECK --interval=10s --timeout=3s --retries=3 CMD ["tienda", "-salud"]
ENTRYPOINT ["tienda"]
