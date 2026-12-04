# F00 — Entorno y pruebas críticas

**Objetivo:** saber en 30 minutos si el diseño funciona en esta laptop o si hay que activar un plan B. **No construyas el proyecto todavía.**

## Tareas
1. Comprueba que Docker Desktop está encendido (si no, pide al usuario que lo abra). Revisa la RAM libre; si hay menos de 5 GB, pide cerrar programas y propón un `%USERPROFILE%\.wslconfig` con `memory=6GB` (muéstralo, pide permiso antes de escribirlo: afecta a todo WSL y exige `wsl --shutdown`).
2. `git init`, `.gitignore` (claves, `resultados/**/*.pcap*`, keylogs, `*.tar.gz`), `.gitattributes` (LF para .sh, Dockerfile, .conf, .yml), primer commit. **Sin remoto**: lo decide el usuario.
3. Con un contenedor desechable (debian o alpine + iproute2, iptables, conntrack-tools, ethtool, iperf3; `--cap-add NET_ADMIN`) prueba y anota **sí/no** con la salida:
   - `uname -r`
   - `tc qdisc add ... netem delay 100ms` → el **ping medido** entre dos contenedores sube ~100 ms (hay un bug reportado de netem en kernels 6.18: no basta con que el comando no falle).
   - netem con `loss 10%` → pérdida medida cercana a 10 % con 500 pings a intervalo corto.
   - `htb`, `pfifo`, `fq_codel`
   - crear una interfaz `ifb` y redirigir ingress con `tc filter ... mirred`
   - `iptables -t nat ... MASQUERADE` y `MASQUERADE --to-ports`; `conntrack -L`/`-C`
   - `ethtool -K eth0 tso off gso off gro off`
   - `sysctl net.ipv4.ip_local_port_range net.ipv4.tcp_tw_reuse net.ipv4.tcp_syn_linear_timeouts net.core.somaxconn net.ipv4.tcp_available_congestion_control`
   - tiempos `net.netfilter.nf_conntrack_tcp_timeout_*`
4. Imagen `nginx:mainline`: `nginx -V 2>&1 | grep -o 'http_v3'`.
5. Anota en `ESTADO.md` ("Hechos medidos") una tabla con todo. Guarda la salida en `resultados/f00/`.

## Planes B
| Falla | Acción |
|---|---|
| netem no carga o el retardo medido no coincide | Probar `docker run --privileged -v /lib/modules:/lib/modules` + `modprobe`. Si no: VM Ubuntu con Docker Engine (**parar y consultar al usuario**) |
| IFB no existe | Retardo con netem en el egress (todo el RTT en la subida) y pérdida de bajada con `iptables -m statistic --mode random --probability P -j DROP` en FORWARD |
| nginx sin http_v3 | Caddy como edge |
| Sin `bbr` | Omitir BBR en E5 |

## Criterio de aceptación
Tabla completa en `ESTADO.md` y una conclusión de una línea: "el diseño es viable tal cual" o "se activa el plan B: …".

## Lo que debe hacer el humano
Abrir Docker Desktop, instalar **Wireshark** en Windows y pasar por las demás laptops del grupo la misma prueba (para la laptop de respaldo).
