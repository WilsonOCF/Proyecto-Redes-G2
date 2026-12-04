// Package carga planifica y despacha peticiones en "modelo abierto":
// las peticiones llegan según un reloj, no cuando termina la anterior.
// Si el servidor se pone lento, la carga NO baja (como en Internet real).
package carga

import (
	"errors"
	"fmt"
	"math"
	"math/rand/v2"
	"time"
)

// Config describe la llegada de peticiones.
type Config struct {
	Tipo     string        `json:"tipo"`        // "constante", "poisson" o "pico"
	Tasa     float64       `json:"tasa"`        // pet/s (constante y poisson)
	Duracion time.Duration `json:"duracion_ns"` // duración total
	Semilla  uint64        `json:"semilla"`     // poisson: misma semilla ⇒ mismos instantes

	// Solo para "pico": tasa Base todo el tiempo, salvo entre Inicio y Inicio+DuracionPico, que es Max.
	Base         float64       `json:"base"`
	Max          float64       `json:"max"`
	Inicio       time.Duration `json:"inicio_ns"`
	DuracionPico time.Duration `json:"duracion_pico_ns"`
}

// Planificar devuelve el instante planificado de cada petición, medido desde el arranque.
// Se calcula todo antes de empezar: así el plan no depende de lo rápido que responda el servidor.
func Planificar(c Config) ([]time.Duration, error) {
	if c.Duracion <= 0 {
		return nil, errors.New("la duración debe ser > 0")
	}
	dur := c.Duracion.Seconds()
	var seg []float64 // instantes en segundos

	switch c.Tipo {
	case "constante":
		if c.Tasa <= 0 {
			return nil, errors.New("constante: la tasa debe ser > 0")
		}
		// t_i = i / tasa. Se multiplica (no se suma) para no acumular error de redondeo.
		for i := 0; ; i++ {
			t := float64(i) / c.Tasa
			if t >= dur {
				break
			}
			seg = append(seg, t)
		}

	case "poisson":
		if c.Tasa <= 0 {
			return nil, errors.New("poisson: la tasa debe ser > 0")
		}
		// Proceso de Poisson: los tiempos entre llegadas son exponenciales de media 1/tasa.
		r := rand.New(rand.NewPCG(c.Semilla, c.Semilla^0x9e3779b97f4a7c15))
		for t := r.ExpFloat64() / c.Tasa; t < dur; t += r.ExpFloat64() / c.Tasa {
			seg = append(seg, t)
		}

	case "pico":
		if c.Base <= 0 || c.Max < c.Base {
			return nil, errors.New("pico: hace falta 0 < base <= max")
		}
		ini, dp := c.Inicio.Seconds(), c.DuracionPico.Seconds()
		if ini < 0 || dp <= 0 || ini+dp > dur {
			return nil, errors.New("pico: el pico debe caber dentro de la duración")
		}
		// Λ(t) = peticiones acumuladas hasta t. La petición k va en el t con Λ(t) = k.
		// Como la tasa es constante a trozos, Λ se invierte trozo por trozo.
		a := c.Base * ini // acumuladas al empezar el pico
		b := a + c.Max*dp // acumuladas al terminar el pico
		for k := 0; ; k++ {
			x := float64(k)
			var t float64
			switch {
			case x < a:
				t = x / c.Base
			case x < b:
				t = ini + (x-a)/c.Max
			default:
				t = ini + dp + (x-b)/c.Base
			}
			if t >= dur {
				break
			}
			seg = append(seg, t)
		}

	default:
		return nil, fmt.Errorf("tipo de carga desconocido %q (constante, poisson o pico)", c.Tipo)
	}

	plan := make([]time.Duration, len(seg))
	for i, s := range seg {
		plan[i] = time.Duration(math.Round(s * 1e9))
	}
	return plan, nil
}
