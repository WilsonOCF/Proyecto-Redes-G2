
import socket, select, sys, time, json
n, destino, espera = int(sys.argv[1]), (sys.argv[2], int(sys.argv[3])), float(sys.argv[4])
socks, t0 = [], time.time()
for i in range(n):
    s = socket.socket(); s.setblocking(False); s.connect_ex(destino); socks.append(s)
    time.sleep(0.002)                      # 500/s: no saturar la cola del router
pend, ok, fallo = {s.fileno(): s for s in socks}, [], []
sondeo = select.poll()                     # poll y no select: select no acepta descriptores > 1023
for fd in pend:
    sondeo.register(fd, select.POLLOUT)
limite = time.time() + (float(sys.argv[5]) if len(sys.argv) > 5 else 20)   # cubre los reintentos de SYN
while pend and time.time() < limite:
    for fd, _ in sondeo.poll(500):
        s = pend.pop(fd, None)
        if s is None:
            continue
        sondeo.unregister(fd)
        (ok if s.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR) == 0 else fallo).append(s)
print(json.dumps({"pedidas": n, "establecidas": len(ok), "fallidas": len(fallo), "sin_respuesta": len(pend),
                  "segundos": round(time.time() - t0, 1)}), flush=True)
time.sleep(espera)                         # se mantienen abiertas mientras lab.py mira conntrack
