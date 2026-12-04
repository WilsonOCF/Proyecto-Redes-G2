# Guía para construir CHASKI con la otra cuenta de Claude

Este archivo es para **ustedes**. Claude lee `CLAUDE.md` (automático), `ESTADO.md` y la fase que le pidan.

## 1. Preparación (una sola vez)

1. Instalar **Wireshark** y abrir **Docker Desktop**. Cerrar programas pesados: el laboratorio necesita 3–4 GB y hoy quedaba ~1 GB libre.
2. Abrir Claude Code con la otra cuenta **sin cerrar la sesión de esta**. En PowerShell:
   ```powershell
   $env:CLAUDE_CONFIG_DIR = "$HOME\.claude-redes"
   cd "C:\Users\ASUS\Desktop\Proyecto redes\proyecto-g2"
   claude
   ```
   La primera vez pide iniciar sesión: entra con la otra cuenta. Esa variable vale solo en esa ventana; las demás siguen con la cuenta actual. Repite las tres líneas cada vez.

Si la otra cuenta solo tiene claude.ai (web), funciona peor: no puede ejecutar Docker. Tendrías que subir `CLAUDE.md`, `ESTADO.md` y el archivo de fase en cada chat, y copiar y pegar comandos y errores.

## 2. El ciclo: una fase = una sesión

**Prompt para empezar (cambia solo el número):**
```
Lee ESTADO.md y prompts/F00-entorno.md. Ejecuta esa fase completa siguiendo CLAUDE.md.
Antes de escribir código dime en máximo 8 líneas qué vas a hacer y qué podría fallar.
Al terminar muéstrame el criterio de aceptación con la salida real de los comandos.
```

**Prompt para cerrar:**
```
Verifica el criterio de aceptación punto por punto con salidas reales y dime con honestidad qué no se cumple.
Actualiza ESTADO.md, escribe docs/explicaciones y haz el commit. No empieces la siguiente fase.
```
Después escribe **`/clear`** y pasa a la siguiente fase. Es lo que más tokens ahorra: cada mensaje reenvía toda la conversación.

**Si algo falla:**
```
Falló esto: <pega solo las últimas 20–30 líneas>. No cambies nada todavía: dame la causa más probable,
cómo comprobarla con un comando y el arreglo mínimo.
```
**Si se acaban los tokens a mitad de fase:** antes de que se corte, o al volver:
```
Guarda en ESTADO.md exactamente dónde quedamos, qué funciona, qué falta y el siguiente comando a ejecutar.
```
**Para estudiar:**
```
Lee docs/explicaciones/F03.md y hazme 5 preguntas como si fueras el profesor. Corrige mis respuestas.
```

## 3. Línea de tiempo (ajustada: al 29/11 no hay nada construido)

| Día | Fases | Debe quedar |
|---|---|---|
| **Dom 29/11** | F00 (y F01 si alcanza) | Saber si netem funciona; repositorio creado |
| **Lun 30/11** | F01, F02, F03 | Red completa; perfiles medidos |
| **Mar 01/12** | F04, F05 | CHASKI con H1, H2 y H3 |
| **Mié 02/12** | F06, F07 | Grafana en vivo; E0 y E6 |
| **Jue 03/12** | F08, F09, F10 | E2, E5, E7; avance del artículo |
| **Vie 04/12** | **HITO**: avance + test | Anotar observaciones del docente en `ESTADO.md` |
| Sáb 05 – Dom 06 | F11 | E4, E3 |
| Lun 07/12 | F12 | E8, E1, E9 |
| Mar 08/12 | F13, F14-A | Menú; artículo |
| Mié 09/12 | F14-B, F14-C | Congelar el código; tríptico; ensayo 1 |
| Jue 10/12 | — | Ensayo 2 y videos de respaldo |
| **Vie 11/12** | **PRESENTACIÓN FINAL** | |

**Si se retrasan antes del 04/12**, recorten en este orden: E7 → E2 → Grafana. Lo que **no** se corta: F00–F04, E0, E6, E5 y el artículo con esos datos.

## 4. Repartir entre los integrantes

Pueden avanzar en paralelo, cada uno con su sesión y su rama de Git: tras F01, **F02+F03** (persona C) y **F04+F05** (persona A); después **F06** (D) mientras B prepara Wireshark con los pcaps y E redacta la introducción del artículo.

## 5. Ahorro de tokens

- `/clear` entre fases. `/compact` solo si una fase se alarga mucho.
- Usa el modelo intermedio para casi todo y el más potente solo en F03, F04 y F09 (se cambia con `/model`).
- Pega errores recortados, nunca logs completos. No le pidas "revisa todo el proyecto".
- Los experimentos largos los lanzas tú en otra terminal (`python lab.py e5`) y luego dices: "ya terminó, lee resultados/e5/…/resumen.json".
- No abras dos sesiones editando los mismos archivos.

## 6. Qué hacen ustedes y no la IA

Instalar Wireshark y mirar los paquetes, medir con la fibra y el 4G reales, entender y explicar cada capa, reescribir el artículo con sus palabras, ensayar. El docente va a preguntar.
