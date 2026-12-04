#!/bin/sh
# Verificación de F03 desde cero. Uso (Git Bash, desde proyecto-g2/): sh resultados/f03/verificar.sh
export MSYS_NO_PATHCONV=1
echo "=== 0) arranque desde cero (down -v) $(date '+%d/%m/%Y %H:%M')"
docker compose down -v >/dev/null 2>&1
docker compose up -d >/dev/null 2>&1
for i in $(seq 1 40); do
  [ "$(docker compose ps --format '{{.Health}}' | grep -cx healthy)" -ge 13 ] && break
  sleep 5
done
docker compose ps -a --format '{{.Service}} {{.Status}}' | grep -vE "healthy|Exited \(0\)" || echo "todos healthy (certs y estaticos: Exited 0)"
echo "redes: $(docker network ls --filter name=chaski_ --format '{{.Name}}' | sort | tr '\n' ' ')"

echo; echo "=== 1) offloads (tso gso gro) en TODAS las interfaces de agentes, routers, edge y bench"
for c in agente-fibra agente-4g agente-mala isp-fibra isp-4g isp-mala edge bench; do
  docker compose exec -T $c sh -c 'for i in $(ls /sys/class/net | grep -v "^lo$"); do echo "$i $(ethtool -k $i | grep -E "^(tcp-segmentation|generic-segmentation|generic-receive)-offload" | awk "{print \$2}" | tr "\n" " ")"; done' | sed "s/^/$c /"
done | awk '{n++; if ($3!="off"||$4!="off"||$5!="off") {print "  ACTIVO: "$0; mal++}} END{print "  interfaces revisadas: " n ", con offload activo: " mal+0}'

echo; echo "=== 2) ruta por defecto de cada agente (no debe saltarse el router)"
for x in fibra 4g mala; do docker compose exec -T agente-$x sh -c 'ip route show default | head -1; ip route get 10.30.0.80 | head -1' | sed "s/^/agente-$x: /"; done

echo; echo "=== 3) esperado vs medido (python resultados/f03/medir.py)"
python resultados/f03/medir.py 2>&1 | sed -n '/^| Perfil/,$p'
