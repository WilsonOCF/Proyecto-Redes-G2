package main

import (
	"strconv"
	"time"

	"github.com/prometheus/client_golang/prometheus"
	"github.com/prometheus/client_golang/prometheus/collectors"

	"g2.lab/chaski/internal/cliente"
	"g2.lab/chaski/internal/escenario"
)

// Metricas Prometheus del agente. Solo 2 etiquetas fijas (perfil, proto) + una por métrica
// (estado, clase o fase). La URL NO es etiqueta: haría crecer las series sin control.
//
// Todos los métodos aceptan un *Metricas nil (así `chaski run` no necesita Prometheus).
type Metricas struct {
	Reg        *prometheus.Registry
	peticiones *prometheus.CounterVec   // perfil, proto, estado (0 = sin respuesta)
	errores    *prometheus.CounterVec   // perfil, proto, clase
	latencia   *prometheus.HistogramVec // perfil, proto: desde el plan (la correcta)
	fase       *prometheus.CounterVec   // perfil, proto, fase: segundos acumulados
	correctas  *prometheus.CounterVec   // perfil, proto: divisor para el promedio por capa
	vuelo      *prometheus.GaugeVec     // perfil, proto
	esperaMax  *prometheus.CounterVec   // perfil, proto
	activo     prometheus.Gauge         // 1 mientras corre un escenario
}

// cubetas: 5 ms de ancho hasta 1 s (200 cubetas) y 100 ms hasta 10 s (90 cubetas).
// Con 5 ms hasta 10 s serían 2000 cubetas por agente: demasiadas series para lo que aporta.
func cubetas() []float64 {
	b := prometheus.LinearBuckets(0.005, 0.005, 200)
	return append(b, prometheus.LinearBuckets(1.1, 0.1, 90)...)
}

func NuevasMetricas() *Metricas {
	et := []string{"perfil", "proto"}
	m := &Metricas{Reg: prometheus.NewRegistry()}
	m.peticiones = prometheus.NewCounterVec(prometheus.CounterOpts{Name: "chaski_peticiones_total",
		Help: "Peticiones terminadas, por código HTTP (0 = sin respuesta)."}, append(et, "estado"))
	m.errores = prometheus.NewCounterVec(prometheus.CounterOpts{Name: "chaski_errores_total",
		Help: "Peticiones fallidas por clase de error."}, append(et, "clase"))
	m.latencia = prometheus.NewHistogramVec(prometheus.HistogramOpts{Name: "chaski_latencia_plan_segundos",
		Help: "Latencia desde el instante planificado, peticiones correctas.", Buckets: cubetas()}, et)
	m.fase = prometheus.NewCounterVec(prometheus.CounterOpts{Name: "chaski_fase_segundos_total",
		Help: "Tiempo acumulado por capa: dns, tcp, tls, ttfb, transf."}, append(et, "fase"))
	m.correctas = prometheus.NewCounterVec(prometheus.CounterOpts{Name: "chaski_correctas_total",
		Help: "Peticiones correctas (divisor del tiempo por capa)."}, et)
	m.vuelo = prometheus.NewGaugeVec(prometheus.GaugeOpts{Name: "chaski_en_vuelo",
		Help: "Peticiones en curso."}, et)
	m.esperaMax = prometheus.NewCounterVec(prometheus.CounterOpts{Name: "chaski_esperas_por_maximo_total",
		Help: "Veces que se alcanzó max_en_vuelo."}, et)
	m.activo = prometheus.NewGauge(prometheus.GaugeOpts{Name: "chaski_escenario_activo",
		Help: "1 si el agente está ejecutando un escenario."})
	m.Reg.MustRegister(m.peticiones, m.errores, m.latencia, m.fase, m.correctas, m.vuelo, m.esperaMax, m.activo,
		collectors.NewGoCollector(), collectors.NewProcessCollector(collectors.ProcessCollectorOpts{}))
	return m
}

func (m *Metricas) activar(v float64) {
	if m != nil {
		m.activo.Set(v)
	}
}

func (m *Metricas) enVuelo(e *escenario.Escenario, d float64) {
	if m != nil {
		m.vuelo.WithLabelValues(e.Perfil, e.Proto).Add(d)
	}
}

func (m *Metricas) esperas(e *escenario.Escenario, n int) {
	if m != nil && n > 0 {
		m.esperaMax.WithLabelValues(e.Perfil, e.Proto).Add(float64(n))
	}
}

// observar registra una petición terminada. Las fases de conexión (dns, tcp, tls) solo
// cuentan si la conexión fue nueva, igual que en el JSON de `chaski run`.
func (m *Metricas) observar(e *escenario.Escenario, r cliente.Resultado, totalPlan time.Duration) {
	if m == nil {
		return
	}
	p, pr := e.Perfil, e.Proto
	m.peticiones.WithLabelValues(p, pr, strconv.Itoa(r.Estado)).Inc()
	if r.Error != "" {
		m.errores.WithLabelValues(p, pr, r.Error).Inc()
		return
	}
	m.latencia.WithLabelValues(p, pr).Observe(totalPlan.Seconds())
	m.correctas.WithLabelValues(p, pr).Inc()
	f := func(nombre string, d time.Duration) {
		m.fase.WithLabelValues(p, pr, nombre).Add(d.Seconds())
	}
	if !r.Reutilizada {
		if r.DNS > 0 {
			f("dns", r.DNS)
		}
		if pr != "h3" {
			f("tcp", r.TCP)
		}
		f("tls", r.TLS)
	}
	f("ttfb", r.PrimerByte)
	f("transf", r.Transf)
}
