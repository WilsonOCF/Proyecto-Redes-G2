#!/bin/sh
# Criterio de aceptación de F02. Uso (Git Bash, desde proyecto-g2/): sh resultados/f02/verificar.sh
export MSYS_NO_PATHCONV=1
B="docker compose exec -T bench"
if [ "$1" = "--desde-cero" ]; then
  echo "=== 0) arranque desde cero (down -v borra también la BD)"
  docker compose down -v >/dev/null 2>&1
  docker compose up -d >/dev/null 2>&1
  for i in $(seq 1 30); do
    [ "$(docker compose ps --format '{{.Health}}' | grep -cx healthy)" -ge 7 ] && break
    sleep 5
  done
  docker compose exec -T postgres psql -U tienda -d tienda -tAc     "SELECT 'productos=' || (SELECT count(*) FROM productos) || ' pedidos=' || (SELECT count(*) FROM pedidos);"
fi
echo "=== $(date '+%d/%m/%Y %H:%M')  upstream: $(docker compose exec -T edge grep -c least_conn /etc/nginx/upstream.conf | sed 's/^[1-9].*/least_conn/;s/^0$/round_robin/')"
docker compose ps -a --format 'table {{.Service}}\t{{.Status}}'

echo; echo "=== 1) 30 peticiones a /api/productos: reparto por X-Backend"
$B sh -c 'for i in $(seq 30); do curl -s -o /dev/null -D - --cacert /certs/ca.crt https://tienda.g2.lab/api/productos | grep -i "^x-backend"; done' | tr -d '\r' | sort | uniq -c

echo; echo "=== 2) un pedido insertado y visible en la BD"
$B curl -s --cacert /certs/ca.crt -X POST -H 'Content-Type: application/json' \
  -d '{"producto_id":42,"cantidad":1}' -w "  -> HTTP %{http_code}\n" https://tienda.g2.lab/api/pedido
docker compose exec -T postgres psql -U tienda -d tienda -c \
  "SELECT id, producto_id, cantidad, backend, creado FROM pedidos ORDER BY id DESC LIMIT 1;"

echo "=== 3) capacidad de UN backend (app-1, 0,5 CPU): wrk directo desde net-dc, CPU 6-11"
docker compose logs app-1 --tail 5 | grep -o "BUSCAR_ITER=[0-9]*" | tail -1
docker run --rm --network chaski_net-dc --cpuset-cpus 6-11 --cpus 2 chaski/bench:f01 \
  wrk -t2 -c16 -d20s --latency "http://10.40.0.11:8000/api/buscar?q=libros" | grep -E "Requests/sec|50%|99%|Non-2xx"

echo; echo "=== Extra A) keepalive edge -> apps: wrk 4 s y conexiones TCP del edge hacia :8000 (0x1F40)"
docker compose exec -T edge sh -c 'cat /proc/net/tcp | awk "NR>1 && \$3 ~ /:1F40\$/ {print \$4}" | sort | uniq -c' | sed 's/ 01$/ ESTABLISHED/; s/ 06$/ TIME_WAIT/' | sed 's/^/  antes: /'
$B wrk -t2 -c8 -d4s http://10.30.0.80:8081/api/productos | grep -E "requests in"
docker compose exec -T edge sh -c 'cat /proc/net/tcp | awk "NR>1 && \$3 ~ /:1F40\$/ {print \$4}" | sort | uniq -c' | sed 's/ 01$/ ESTABLISHED/; s/ 06$/ TIME_WAIT/' | sed 's/^/  después: /'

echo; echo "=== Extra B) tiempo máximo de /api/pedido con PostgreSQL detenido"
docker compose stop postgres >/dev/null 2>&1
$B curl -s --cacert /certs/ca.crt -X POST -d '{"producto_id":1,"cantidad":1}'   -w "  -> HTTP %{http_code} en %{time_total} s
" https://tienda.g2.lab/api/pedido | cut -c1-120
docker compose start postgres >/dev/null 2>&1
for i in $(seq 1 20); do
  [ "$(docker compose ps --format '{{.Health}}' | grep -cx healthy)" -ge 7 ] && break
  sleep 3
done
$B curl -s --cacert /certs/ca.crt -X POST -d '{"producto_id":1,"cantidad":1}'   -w "  -> HTTP %{http_code} tras arrancar postgres
" https://tienda.g2.lab/api/pedido
