#!/bin/sh
# Genera una CA propia y un certificado ECDSA P-256 para tienda.g2.lab.
# Se ejecuta UNA vez en el contenedor "certs"; si ya existen, no hace nada.
# Las claves quedan en el volumen "certs" (nunca en Git).
set -eu
cd /certs

if [ -f tienda.crt ] && [ -f tienda.key ] && [ -f ca.crt ]; then
  echo "certs: ya existen, no se regeneran"
else
  # 1) CA: clave EC P-256 y certificado autofirmado (10 años)
  openssl ecparam -name prime256v1 -genkey -noout -out ca.key
  openssl req -x509 -new -key ca.key -sha256 -days 3650 \
    -subj "/CN=CA G2 Lab" -out ca.crt

  # 2) Servidor: clave EC P-256 + solicitud de firma
  openssl ecparam -name prime256v1 -genkey -noout -out tienda.key
  openssl req -new -key tienda.key -subj "/CN=tienda.g2.lab" -out tienda.csr

  # 3) La CA firma el certificado. El SAN es obligatorio: los clientes
  #    modernos ignoran el CN y solo miran subjectAltName.
  cat > ext.cnf <<'EOF'
basicConstraints = critical, CA:FALSE
keyUsage = critical, digitalSignature
extendedKeyUsage = serverAuth
subjectAltName = DNS:tienda.g2.lab, IP:10.30.0.80
EOF
  openssl x509 -req -in tienda.csr -CA ca.crt -CAkey ca.key -CAcreateserial \
    -days 825 -sha256 -extfile ext.cnf -out tienda.crt
  rm -f tienda.csr ext.cnf ca.srl
  chmod 644 *.crt
  chmod 640 *.key
fi

# Tamaño del certificado que viaja en el handshake (DER). El servidor envía
# solo la hoja, no la CA: cadena corta para no chocar con el límite 3x de QUIC.
echo "certs: tamaño DER del certificado de tienda.g2.lab = $(openssl x509 -in tienda.crt -outform der | wc -c) bytes"
