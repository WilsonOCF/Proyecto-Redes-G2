#!/bin/sh
# F04: verificación del criterio de aceptación. Desde la carpeta del proyecto, en Git Bash:
#   sh resultados/f04/verificar.sh > resultados/f04/verificacion.txt 2>&1
# Requiere el laboratorio arriba (docker compose up -d).
export MSYS_NO_PATHCONV=1   # Git Bash: que no convierta /escenarios en C:/...
set -u

echo "== 1. go vet + go test -race (dentro de Docker)"
docker build --progress=plain --no-cache-filter pruebas --target pruebas -t chaski/pruebas:f04 chaski 2>&1 \
  | grep -E '(ok|FAIL|panic|---) ' | sed -E 's/^#[0-9]+ [0-9.]+ //'

echo "== 2. probe desde agente-mala con pérdida 0 (RTT 200 ms)"
python lab.py perfil mala --perdida 0
for p in h1 h2; do
  docker compose exec -T agente-mala chaski probe --proto "$p" --url https://tienda.g2.lab/healthz --repetir 5 </dev/null
  echo "salida de probe $p: $?"
done
python lab.py perfil restaurar | grep mala

echo "== 3. run a 100 pet/s constante durante 30 s (agente-fibra)"
docker compose exec -T agente-fibra chaski run --escenario /escenarios/constante-100.yaml </dev/null 2>&1
echo "filas del CSV sin cabecera: $(( $(wc -l < resultados/f04/run-constante-100.csv) - 1 ))"
