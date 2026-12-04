"""Genera monitoreo/grafana/paneles/radiografia.json (panel "Radiografía por capas").
Se ejecuta a mano: python monitoreo/generar_panel.py   (el JSON generado sí va a Git)."""
import json
from pathlib import Path

R = "10s"
ds = {"type": "prometheus", "uid": "prom"}
paneles = []
_id = 0


def panel(titulo, consultas, x, y, w=8, h=8, unidad="short", apilado=False, barras=False):
    global _id
    _id += 1
    custom = {"lineWidth": 1, "fillOpacity": 70 if apilado else 10, "showPoints": "never"}
    if apilado:
        custom["stacking"] = {"mode": "normal"}
    if barras:
        custom["drawStyle"] = "bars"
    paneles.append({
        "id": _id, "type": "timeseries", "title": titulo, "datasource": ds,
        "gridPos": {"x": x, "y": y, "w": w, "h": h},
        "fieldConfig": {"defaults": {"unit": unidad, "custom": custom}, "overrides": []},
        "options": {"legend": {"displayMode": "list", "placement": "bottom"}, "tooltip": {"mode": "multi"}},
        "targets": [{"refId": chr(65 + i), "expr": e, "legendFormat": leyenda, "datasource": ds}
                    for i, (e, leyenda) in enumerate(consultas)],
    })


panel("Tasa por perfil (pet/s)",
      [(f"sum by (perfil) (rate(chaski_peticiones_total[{R}]))", "{{perfil}}")], 0, 0, unidad="reqps")
panel("Latencia p50 por perfil (desde el plan)",
      [(f"histogram_quantile(0.5, sum by (le, perfil) (rate(chaski_latencia_plan_segundos_bucket[{R}])))", "p50 {{perfil}}")],
      8, 0, unidad="s")
panel("Latencia p99 por perfil (desde el plan)",
      [(f"histogram_quantile(0.99, sum by (le, perfil) (rate(chaski_latencia_plan_segundos_bucket[{R}])))", "p99 {{perfil}}")],
      16, 0, unidad="s")
# Barras apiladas por capa: tiempo medio por petición en cada capa (dns, tcp, tls, ttfb, transf).
for i, perfil in enumerate(["fibra", "4g", "mala"]):
    q = (f'sum by (fase) (rate(chaski_fase_segundos_total{{perfil="{perfil}"}}[{R}]))'
         f' / ignoring(fase) group_left sum(rate(chaski_correctas_total{{perfil="{perfil}"}}[{R}]))')
    panel(f"Tiempo por capa, perfil {perfil} (media por petición)", [(q, "{{fase}}")],
          i * 8, 8, unidad="s", apilado=True, barras=True)
panel("Errores por clase",
      [(f"sum by (perfil, clase) (rate(chaski_errores_total[{R}]))", "{{perfil}} {{clase}}")], 0, 16, unidad="reqps")
panel("Respuestas 429 y 5xx",
      [(f'sum by (perfil, estado) (rate(chaski_peticiones_total{{estado=~"429|5.."}}[{R}]))', "{{perfil}} {{estado}}")],
      8, 16, unidad="reqps")
panel("Peticiones en vuelo (generadores)", [("chaski_en_vuelo", "{{perfil}}")], 16, 16)
panel("CPU por backend (núcleos)",
      [(f'rate(process_cpu_seconds_total{{job="apps"}}[{R}])', "{{backend}}")], 0, 24, unidad="none")
panel("Peticiones por backend (pet/s)",
      [(f"sum by (backend) (rate(tienda_peticion_segundos_count[{R}]))", "{{backend}}")], 8, 24, unidad="reqps")
panel("Conexiones activas del edge (nginx)", [("nginx_connections_active", "activas"),
                                              ("rate(nginx_http_requests_total[10s])", "pet/s")], 16, 24)

tablero = {"uid": "chaski-radiografia", "title": "Radiografía por capas", "schemaVersion": 39, "version": 1,
           "refresh": "2s", "time": {"from": "now-5m", "to": "now"}, "timezone": "browser",
           "tags": ["chaski"], "panels": paneles}
destino = Path(__file__).parent / "grafana" / "paneles" / "radiografia.json"
destino.write_text(json.dumps(tablero, indent=1, ensure_ascii=False), encoding="utf-8")
print("escrito", destino)
