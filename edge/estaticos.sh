#!/bin/sh
# Crea los archivos estáticos del edge con contenido ALEATORIO
# (no comprimible), para que el tamaño medido sea el tamaño real enviado.
# Se ejecuta una vez en el contenedor "estaticos"; si ya existen, no hace nada.
set -eu
W=/srv/www

if [ -f "$W/pagina/index.html" ] && [ -f "$W/estatico/5MB.bin" ]; then
  echo "estaticos: ya existen"
  exit 0
fi
mkdir -p "$W/estatico" "$W/pagina"

# Archivo grande: 5 MiB exactos
head -c 5242880 /dev/urandom > "$W/estatico/5MB.bin"

# 30 objetos de 20 KiB
i=1
while [ $i -le 30 ]; do
  n=$(printf "%02d" $i)
  head -c 20480 /dev/urandom > "$W/pagina/obj-$n.bin"
  i=$((i + 1))
done

# index.html de unos 15 KB que pide los 30 objetos. El relleno es base64
# de bytes aleatorios dentro de un comentario (casi no se comprime).
{
  echo '<!doctype html><html lang="es"><head><meta charset="utf-8"><title>Tienda G2</title></head><body>'
  echo '<h1>Tienda G2 - pagina de 31 objetos</h1>'
  i=1
  while [ $i -le 30 ]; do
    n=$(printf "%02d" $i)
    echo "<img src=\"obj-$n.bin\" alt=\"objeto $n\" width=\"1\" height=\"1\">"
    i=$((i + 1))
  done
  echo '<!--'
  head -c 10800 /dev/urandom | base64
  echo '-->'
  echo '</body></html>'
} > "$W/pagina/index.html"

chmod -R a+rX "$W"
echo "estaticos: listos"
ls -l "$W/estatico" | tail -n +2
echo "index.html = $(wc -c < "$W/pagina/index.html") bytes; objetos = $(ls "$W/pagina" | grep -c obj-)"
