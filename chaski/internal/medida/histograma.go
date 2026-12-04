// Package medida guarda latencias en histogramas HDR y clasifica los errores.
package medida

import (
	"time"

	"github.com/HdrHistogram/hdrhistogram-go"
)

// Rango del histograma en microsegundos: de 1 µs a 120 s, con 3 cifras significativas
// (el error de cada percentil es < 0,1 %).
const (
	minUS  = 1
	maxUS  = 120_000_000
	cifras = 3
)

// Histograma de latencias. No es seguro para varias goroutines: lo usa una sola
// (el recolector de resultados).
type Histograma struct {
	h *hdrhistogram.Histogram
}

// NuevoHistograma crea un histograma vacío.
func NuevoHistograma() *Histograma {
	return &Histograma{h: hdrhistogram.New(minUS, maxUS, cifras)}
}

// Registrar añade una latencia. Lo que se sale del rango se recorta a los bordes
// (así nunca se pierde una muestra: la cuenta total siempre cuadra).
func (x *Histograma) Registrar(d time.Duration) {
	us := d.Microseconds()
	if us < minUS {
		us = minUS
	}
	if us > maxUS {
		us = maxUS
	}
	_ = x.h.RecordValue(us) // no falla: el valor ya está dentro del rango
}

// Fusionar suma las cuentas de otro histograma a este.
// Es la forma correcta de juntar mediciones (de rutas, de agentes…):
// el p99 de la unión NO es el promedio de los p99.
func (x *Histograma) Fusionar(otro *Histograma) {
	x.h.Merge(otro.h)
}

// Total de muestras.
func (x *Histograma) Total() int64 { return x.h.TotalCount() }

// Percentil (0–100) en milisegundos.
func (x *Histograma) Percentil(p float64) float64 {
	return float64(x.h.ValueAtQuantile(p)) / 1000
}

// Resumen son los números que se escriben en el JSON (todos en ms).
type Resumen struct {
	N     int64   `json:"n"`
	Media float64 `json:"media_ms"`
	P50   float64 `json:"p50_ms"`
	P90   float64 `json:"p90_ms"`
	P99   float64 `json:"p99_ms"`
	P999  float64 `json:"p99_9_ms"`
	Max   float64 `json:"max_ms"`
}

// Resumir calcula el resumen del histograma.
func (x *Histograma) Resumir() Resumen {
	if x.h.TotalCount() == 0 {
		return Resumen{}
	}
	return Resumen{
		N:     x.h.TotalCount(),
		Media: x.h.Mean() / 1000,
		P50:   x.Percentil(50),
		P90:   x.Percentil(90),
		P99:   x.Percentil(99),
		P999:  x.Percentil(99.9),
		Max:   float64(x.h.Max()) / 1000,
	}
}

// Exportar devuelve una copia serializable (JSON) del histograma: así un agente
// manda su histograma al controlador, que lo fusiona con los demás.
func (x *Histograma) Exportar() *hdrhistogram.Snapshot { return x.h.Export() }

// HistogramaDesde reconstruye un histograma a partir de Exportar().
func HistogramaDesde(s *hdrhistogram.Snapshot) *Histograma {
	return &Histograma{h: hdrhistogram.Import(s)}
}
