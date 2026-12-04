#!/bin/sh
# Verifica el criterio de aceptación de F05, punto por punto. Uso: sh resultados/f05/verificar.sh
export MSYS_NO_PATHCONV=1
X="docker compose exec -T"
echo "## 0. go vet + go test -race"; docker build --target pruebas -q chaski >/dev/null 2>&1 && echo "OK" || echo "FALLA"
echo "## 1. probe --proto h3 desde los tres agentes (5 repeticiones)"
for p in fibra 4g mala; do echo "-- $p"; $X agente-$p chaski probe --proto h3 --repetir 5 2>&1 | tail -5; echo "exit=$?"; done
echo "## 2. UDP 443 visto con tcpdump (agente-fibra) y conntrack (isp-fibra)"
$X agente-fibra sh -c 'I=$(ip -o -4 addr show | grep 10.20.1.10 | cut -d" " -f2); (timeout 5 tcpdump -nn -i $I -c 4 "udp port 443" 2>&1 | grep UDP) & sleep 1; chaski probe --proto h3 >/dev/null 2>&1; wait'
$X isp-fibra sh -c 'conntrack -L -p udp 2>/dev/null | grep "dport=443" | head -2'
echo "## 3. pagina 31/31 con h1, h2 y h3 en fibra y en mala (3 reps)"
for p in fibra mala; do for pr in h1 h2 h3; do echo "-- $p $pr"; $X agente-$p chaski pagina --proto $pr --reps 3 --perfil $p 2>&1 | tail -5 | grep "31\|completa\|rep"; done; done
echo "## 4. conexiones TCP vistas con ss durante una página en mala (muestras cada 0,5 s; se toma el máximo)"
for pr in h1 h2 h3; do echo "-- $pr"; $X agente-mala sh -c "chaski pagina --proto $pr --reps 1 >/dev/null 2>&1 & m=0; for i in \$(seq 1 16); do sleep 0.5; n=\$(ss -tn state established '( dport = :443 )' | tail -n +2 | wc -l); [ \$n -gt \$m ] && m=\$n; done; echo maximo_TCP_establecidas=\$m; wait"; done
