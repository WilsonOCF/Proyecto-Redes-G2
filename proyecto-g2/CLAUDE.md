# CHASKI — contexto permanente para Claude

Proyecto universitario (UNMSM, Redes y Comunicaciones, grupo G2). Tema: *Generador de tráfico web para probar servidor*.
Pregunta central: **cuando llega mucho tráfico web a un servidor, ¿en qué capa TCP/IP aparece primero el problema y cómo se demuestra con paquetes?**

Hitos: **04/12/2026** avance del artículo + test + mínimo funcional (E0, E2, E5, E6, E7). **11/12/2026** presentación final.

## Cómo se trabaja aquí

1. Al empezar una sesión lee **solo** `ESTADO.md` y el archivo de fase que pida el usuario (`prompts/Fxx-*.md`). No leas los demás documentos salvo que la fase lo indique: hay que ahorrar tokens.
2. Haz **solo** esa fase. No adelantes la siguiente.
3. Prueba lo que construyas ejecutándolo. Una fase termina cuando su "Criterio de aceptación" se cumple **con salida real de comandos**. Si algo no se cumple, dilo y regístralo.
4. Al terminar: actualiza `ESTADO.md`, haz un commit local y escribe `docs/explicaciones/Fxx.md` (máximo 1 página, para que el grupo estudie: qué se hizo, por qué, qué comando lo demuestra y 3 preguntas probables del profesor con respuesta).
5. Si una fase contradice a `02-propuesta-recomendada.md`, **manda la fase** (corrige errores de diseño detectados después).
6. Salidas largas de comandos: fíltralas (`tail`, `grep`). Nunca vuelques logs o pcap completos.

## Reglas que no se negocian

- **No inventar datos.** Todo número del artículo, fichas o gráficas sale de un archivo en `resultados/`. Si no se midió, se escribe "pendiente". Si la predicción falla, se reporta y se explica; no se ajusta la predicción después de medir.
- **La predicción se escribe y se commitea antes de medir.**
- **Carga solo dentro del laboratorio Docker.** Contra el VPS: solo ping, tracert y pocas peticiones HTTPS.
- No subir secretos, claves privadas, keylogs ni pcaps a Git (`.gitignore`).
- Todo el código y la documentación en **español sencillo**, comentado lo justo para que un estudiante pueda explicarlo.

## Entorno (verificado el 29/11/2026)

Windows 11, i7-12700H (20 hilos), 16 GB RAM (**suele haber poca libre**), Docker Desktop 29.5 / Compose 5.1 sobre WSL2, Python 3.12, Git, Node.
**No están instalados:** Go, make, gh. Wireshark sí: TShark 4.6.10 (instalado el 29/11, exigió reiniciar Windows). Por eso:
- Go se compila **dentro de Docker** (multi-stage). No exigir Go en Windows.
- En vez de `make` se usa **`python lab.py <comando>`** (solo biblioteca estándar).
- Las capturas se hacen con tshark/tcpdump en contenedor y se abren con Wireshark de Windows.
- Scripts `.sh` con finales de línea **LF** (`.gitattributes`: `*.sh text eol=lf`), o los contenedores fallarán.

## Topología

| Red | Subred | Contenedores |
|---|---|---|
| net-fibra | 10.20.1.0/24 | agente-fibra .10, isp-fibra .254 |
| net-4g | 10.20.2.0/24 | agente-4g .10, isp-4g .254 |
| net-mala | 10.20.3.0/24 | agente-mala .10, isp-mala .254 |
| net-core | 10.30.0.0/24 | isp-fibra .11, isp-4g .12, isp-mala .13, coredns .53, bench .70, edge .80 |
| net-dc | 10.40.0.0/24 | edge .80, app-1 .11, app-2 .12, app-3 .13, postgres .20 |
| net-mgmt | 10.50.0.0/24 | chaski-ctl .5, agentes .21-.23, grafana .30, apps .41-.43, edge .80, prometheus .90 |

| Perfil | RTT (total) | Pérdida (por sentido) | Bajada / subida |
|---|---|---|---|
| fibra | 10 ms | 0 % | 100 / 50 Mbit/s |
| 4g | 60 ms | 0,5 % | 20 / 5 Mbit/s |
| mala | 200 ms | 3 % | 2 / 1 Mbit/s |

Nombre del servicio: `tienda.g2.lab` → 10.30.0.80. El RTT se reparte mitad y mitad entre los dos sentidos.

## Estructura de carpetas

```
compose.yml            todo el laboratorio
lab.py                 comandos: up, down, estado, perfil, e0..e9, capturar
edge/ dns/ isp/ app/ db/ monitoreo/ certs/
chaski/                generador en Go (cmd/chaski, cmd/chaski-ctl, internal/...)
experimentos/eN/       predicción + ficha + script
resultados/eN/         CSV, JSON, pcap, capturas de salida
analisis/              Python: gráficas e intervalos de confianza
articulo/ triptico/    entregables escritos
docs/explicaciones/    una página por fase, para estudiar
```

## Documentos de referencia (leer solo si la fase lo pide)

`02-propuesta-recomendada.md` (diseño completo y tablas de RFC) · `03-papers.md` · `05-plan-actividades.md` · `../Proyecto de Redes de Comunicaciones-Grupos_2026-II.pdf` (enunciado del docente)
