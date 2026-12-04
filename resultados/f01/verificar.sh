#!/bin/sh
# Verificación del criterio de aceptación de F01, desde cero.
# Uso (Git Bash, desde proyecto-g2/):  sh resultados/f01/verificar.sh
export MSYS_NO_PATHCONV=1          # Git Bash no debe traducir /certs/... a rutas de Windows
B="docker compose exec -T bench"
CA="--cacert /certs/ca.crt"
U=https://tienda.g2.lab

echo "=== 0) arranque desde cero (down -v + up -d) $(date '+%d/%m/%Y %H:%M')"
docker compose down -v >/dev/null 2>&1
docker compose up -d >/dev/null 2>&1
for i in $(seq 1 24); do
  n=$(docker compose ps --format '{{.Health}}' | grep -cx healthy)
  [ "$n" -ge 6 ] && break
  sleep 5
done
echo "redes del laboratorio creadas por Docker:"
docker network ls --filter name=chaski_ --format '  {{.Name}}' | sort

echo; echo "=== 1) dig @10.30.0.53 tienda.g2.lab (desde bench)"
$B dig @10.30.0.53 tienda.g2.lab | grep -E "status:|^tienda|SERVER"

echo; echo "=== 2a) curl -v --cacert (sin forzar versión)"
$B curl -sv $CA -o /dev/null $U/pagina/ 2>&1 | grep -E "SSL connection|ALPN|^< HTTP|^< alt-svc"
echo "--- openssl s_client (GnuTLS rotula mal el tipo de clave)"
$B sh -c "echo | openssl s_client -connect 10.30.0.80:443 -servername tienda.g2.lab -CAfile /certs/ca.crt -alpn h2 2>&1" \
  | grep -aE "^Protocol|Peer signature type|ALPN protocol|Verify return code"
$B sh -c "echo | openssl s_client -connect 10.30.0.80:443 -servername tienda.g2.lab -showcerts 2>/dev/null" \
  | grep -c "BEGIN CERT" | sed 's/^/certificados enviados: /'
$B sh -c 'echo | openssl s_client -connect 10.30.0.80:443 -servername tienda.g2.lab 2>/dev/null | openssl x509 -outform der | wc -c' \
  | sed 's/^/tamaño DER del certificado: /; s/$/ bytes/'

echo; echo "=== 2b) curl --http1.1"
$B curl -sv --http1.1 $CA $U/api/ 2>&1 | grep -E "SSL connection|ALPN|^< HTTP|^app provisional"

echo; echo "=== 2c) curl --http3-only"
$B curl -sv --http3-only $CA -o /dev/null $U/pagina/ 2>&1 | grep -E "SSL connection|using HTTP/3|^< HTTP"
echo "--- primeros datagramas QUIC (límite anti-amplificación = 3 x 1200 = 3600 B)"
$B sh -c "tcpdump -i any -nn -q -c 4 udp port 443 2>/dev/null >/tmp/q.txt & sleep 1; curl -s --http3-only $CA -o /dev/null $U/healthz; sleep 1; kill %1 2>/dev/null; cut -d' ' -f2- /tmp/q.txt"

echo; echo "=== 3) docker compose ps"
docker compose ps -a --format 'table {{.Service}}\t{{.Status}}'
echo "--- RAM (docker stats)"
docker stats --no-stream --format '{{.Name}} {{.MemUsage}}'
docker stats --no-stream --format '{{.MemUsage}}' | awk '{v=$1;u=v;gsub(/[0-9.]/,"",u);gsub(/[A-Za-z]/,"",v);if(u=="GiB")v*=1024;if(u=="KiB")v/=1024;s+=v} END{printf "TOTAL lab: %.1f MiB\n",s}'
powershell.exe -NoProfile -Command '$o=Get-CimInstance Win32_OperatingSystem; "Windows: {0:N2} GB disponibles de {1:N2} GB" -f ($o.FreePhysicalMemory/1MB),($o.TotalVisibleMemorySize/1MB)'

echo; echo "=== Extra: tareas de la fase"
$B curl -sI http://tienda.g2.lab/ | grep -E "^HTTP|^Location" | tr -d '\r'
$B curl -s $CA -o /dev/null -w "5MB.bin: %{http_code} %{size_download} B\n" $U/estatico/5MB.bin
$B curl -s $CA -o /dev/null -w "index.html: %{http_code} %{size_download} B\n" $U/pagina/
$B sh -c "n=0; for i in \$(seq -w 1 30); do c=\$(curl -s --http3-only $CA -o /dev/null -w '%{http_code}:%{size_download}' $U/pagina/obj-\$i.bin); [ \"\$c\" = 200:20480 ] && n=\$((n+1)); done; echo \"objetos 200 y 20480 B por H3: \$n/30\""
$B sh -c 'head -c 200000 /dev/zero >/dev/null; curl -s --cacert /certs/ca.crt https://tienda.g2.lab/estatico/5MB.bin | gzip -c | wc -c' | sed 's/^/5MB.bin comprimido con gzip: /; s/$/ B (no comprimible si ~5,24 MB)/'
$B curl -s -o /dev/null -w "8081 en claro (net-core): %{http_code}\n" http://10.30.0.80:8081/pagina/
$B curl -s -m 3 -o /dev/null -w "stub_status desde bench (net-core): %{http_code}\n" http://10.50.0.80:8080/estado
docker compose exec -T edge curl -s http://10.50.0.80:8080/estado | head -1 | sed 's/^/stub_status desde mgmt: /'
$B sh -c 'for i in 1 2 3 4 5 6; do curl -s --cacert /certs/ca.crt https://tienda.g2.lab/api/; done' | sort | uniq -c
docker compose exec -T edge sh -c 'ls /sys/class/net | grep -v lo | tr "\n" " "; echo' | sed 's/^/interfaces del edge: /'
for c in edge app-1 app-2 app-3 coredns bench; do
  docker inspect chaski-$c-1 --format "$c cpuset={{.HostConfig.CpusetCpus}} cpus={{.HostConfig.NanoCpus}} mem={{.HostConfig.Memory}}"
done
echo "puertos publicados: $(docker compose port edge 80) $(docker compose port edge 443)/tcp $(docker compose port --protocol udp edge 443)/udp"

# Desde Windows (127.0.0.1). Schannel no puede revisar revocación de una CA propia: --ssl-no-revoke.
T=$(mktemp -d); docker cp chaski-bench-1:/certs/ca.crt "$(cygpath -m "$T")/ca.crt" >/dev/null
curl.exe -s --ssl-no-revoke --resolve tienda.g2.lab:443:127.0.0.1 --cacert "$(cygpath -m "$T/ca.crt")" -o NUL   -w "Windows -> 127.0.0.1:443: %{http_code} %{size_download} B HTTP/%{http_version}
" $U/pagina/
rm -rf "$T"
