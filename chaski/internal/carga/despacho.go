package carga

import (
	"context"
	"sync"
	"time"
)

// Estadisticas del despacho (van al JSON resumen).
type Estadisticas struct {
	Planificadas int `json:"planificadas"`
	Enviadas     int `json:"enviadas"`
	// Veces que se alcanzó el máximo en vuelo: esa petición esperó un hueco.
	// No se descarta: su espera queda dentro de la latencia "desde el plan".
	EsperasPorMaximo int `json:"esperas_por_maximo"`
	// Peticiones que no salieron porque se canceló la prueba (Ctrl+C).
	NoEnviadas int `json:"no_enviadas"`
}

// Ejecutar lanza hacer(i, instantePlanificado) para cada instante del plan,
// con como mucho maxEnVuelo peticiones a la vez. Devuelve cuando terminan todas.
func Ejecutar(ctx context.Context, inicio time.Time, plan []time.Duration, maxEnVuelo int,
	hacer func(i int, tPlan time.Time)) Estadisticas {

	est := Estadisticas{Planificadas: len(plan)}
	huecos := make(chan struct{}, maxEnVuelo) // semáforo: un elemento por petición en vuelo
	var wg sync.WaitGroup

	for i, desfase := range plan {
		tPlan := inicio.Add(desfase)
		if !esperarHasta(ctx, tPlan) {
			est.NoEnviadas = len(plan) - i
			break
		}
		select {
		case huecos <- struct{}{}:
		default:
			est.EsperasPorMaximo++ // se registra, no se descarta en silencio
			select {
			case huecos <- struct{}{}:
			case <-ctx.Done():
				est.NoEnviadas = len(plan) - i
				wg.Wait()
				return est
			}
		}
		est.Enviadas++
		wg.Add(1)
		go func(i int, tPlan time.Time) {
			defer wg.Done()
			defer func() { <-huecos }()
			hacer(i, tPlan)
		}(i, tPlan)
	}
	wg.Wait()
	return est
}

// esperarHasta duerme hasta t. Devuelve false si se canceló antes.
func esperarHasta(ctx context.Context, t time.Time) bool {
	d := time.Until(t)
	if d <= 0 {
		return ctx.Err() == nil
	}
	reloj := time.NewTimer(d)
	defer reloj.Stop()
	select {
	case <-reloj.C:
		return true
	case <-ctx.Done():
		return false
	}
}
