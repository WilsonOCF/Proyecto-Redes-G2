package carga

import (
	"context"
	"math"
	"sync/atomic"
	"testing"
	"time"
)

func TestConstante100PorSegundo30s(t *testing.T) {
	plan, err := Planificar(Config{Tipo: "constante", Tasa: 100, Duracion: 30 * time.Second})
	if err != nil {
		t.Fatal(err)
	}
	if len(plan) != 3000 {
		t.Fatalf("%d peticiones, quería 3000", len(plan))
	}
	if plan[0] != 0 || plan[2999] != 29990*time.Millisecond {
		t.Errorf("primera %v y última %v; quería 0 y 29.99s", plan[0], plan[2999])
	}
	for i := 1; i < len(plan); i++ {
		if d := plan[i] - plan[i-1]; d != 10*time.Millisecond {
			t.Fatalf("separación %v en i=%d, quería 10ms", d, i)
		}
	}
}

func TestPoissonSemilla(t *testing.T) {
	c := Config{Tipo: "poisson", Tasa: 100, Duracion: 30 * time.Second, Semilla: 42}
	a, _ := Planificar(c)
	b, _ := Planificar(c)
	if len(a) != len(b) {
		t.Fatalf("misma semilla, distinto largo: %d vs %d", len(a), len(b))
	}
	for i := range a {
		if a[i] != b[i] {
			t.Fatalf("misma semilla, distinto instante en i=%d", i)
		}
	}
	// Media 3000, desviación √3000 ≈ 55: aceptamos ±4σ.
	if n := float64(len(a)); math.Abs(n-3000) > 4*math.Sqrt(3000) {
		t.Errorf("poisson dio %v peticiones, se esperaban ≈3000", n)
	}
	c.Semilla = 43
	d, _ := Planificar(c)
	if len(d) == len(a) && d[0] == a[0] && d[len(d)-1] == a[len(a)-1] {
		t.Error("otra semilla dio el mismo plan")
	}
	// Coeficiente de variación de los intervalos ≈ 1 en un Poisson (en la constante es 0).
	var suma, suma2 float64
	for i := 1; i < len(a); i++ {
		x := (a[i] - a[i-1]).Seconds()
		suma += x
		suma2 += x * x
	}
	n := float64(len(a) - 1)
	media := suma / n
	cv := math.Sqrt(suma2/n-media*media) / media
	if cv < 0.9 || cv > 1.1 {
		t.Errorf("coeficiente de variación %.3f, esperaba ≈1", cv)
	}
}

func TestPico(t *testing.T) {
	c := Config{Tipo: "pico", Duracion: 10 * time.Second, Base: 10, Max: 100,
		Inicio: 5 * time.Second, DuracionPico: 2 * time.Second}
	plan, err := Planificar(c)
	if err != nil {
		t.Fatal(err)
	}
	// 10/s × 8 s fuera del pico + 100/s × 2 s dentro = 280.
	if len(plan) < 279 || len(plan) > 281 {
		t.Fatalf("%d peticiones, quería 280 ±1", len(plan))
	}
	dentro := 0
	for i, p := range plan {
		if i > 0 && p < plan[i-1] {
			t.Fatal("el plan no está ordenado")
		}
		if p >= 5*time.Second && p < 7*time.Second {
			dentro++
		}
	}
	if dentro < 199 || dentro > 201 {
		t.Errorf("%d peticiones dentro del pico, quería 200 ±1", dentro)
	}
}

func TestPlanInvalido(t *testing.T) {
	malos := []Config{
		{Tipo: "constante", Tasa: 0, Duracion: time.Second},
		{Tipo: "constante", Tasa: 10},
		{Tipo: "pico", Base: 10, Max: 5, Duracion: time.Second, DuracionPico: time.Second},
		{Tipo: "pico", Base: 1, Max: 5, Duracion: time.Second, Inicio: time.Second, DuracionPico: time.Second},
		{Tipo: "cerrado", Tasa: 1, Duracion: time.Second},
	}
	for _, c := range malos {
		if _, err := Planificar(c); err == nil {
			t.Errorf("%+v debería dar error", c)
		}
	}
}

// Con máximo 1 en vuelo y peticiones lentas, todas se envían y las esperas se cuentan.
func TestEjecutarRegistraMaximoSinDescartar(t *testing.T) {
	plan, _ := Planificar(Config{Tipo: "constante", Tasa: 1000, Duracion: 20 * time.Millisecond})
	var hechas, enVuelo, picoEnVuelo atomic.Int64
	est := Ejecutar(context.Background(), time.Now(), plan, 1, func(i int, tPlan time.Time) {
		n := enVuelo.Add(1)
		if n > picoEnVuelo.Load() {
			picoEnVuelo.Store(n)
		}
		time.Sleep(3 * time.Millisecond)
		enVuelo.Add(-1)
		hechas.Add(1)
	})
	if int(hechas.Load()) != len(plan) || est.Enviadas != len(plan) {
		t.Fatalf("hechas %d, enviadas %d, plan %d", hechas.Load(), est.Enviadas, len(plan))
	}
	if est.EsperasPorMaximo == 0 {
		t.Error("se alcanzó el máximo y no quedó registrado")
	}
	if picoEnVuelo.Load() > 1 {
		t.Errorf("hubo %d en vuelo con máximo 1", picoEnVuelo.Load())
	}
}

// El instante que recibe hacer() es el planificado, aunque se envíe tarde.
func TestEjecutarPasaInstantePlanificado(t *testing.T) {
	plan := []time.Duration{0, 5 * time.Millisecond, 10 * time.Millisecond}
	inicio := time.Now()
	var tPlanes [3]time.Time
	Ejecutar(context.Background(), inicio, plan, 1, func(i int, tPlan time.Time) {
		tPlanes[i] = tPlan
		time.Sleep(20 * time.Millisecond) // obliga a las siguientes a salir tarde
	})
	for i, p := range plan {
		if !tPlanes[i].Equal(inicio.Add(p)) {
			t.Errorf("i=%d recibió %v, quería el planificado %v", i, tPlanes[i].Sub(inicio), p)
		}
	}
}

func TestEjecutarCancelado(t *testing.T) {
	plan, _ := Planificar(Config{Tipo: "constante", Tasa: 10, Duracion: 10 * time.Second})
	ctx, cancelar := context.WithTimeout(context.Background(), 150*time.Millisecond)
	defer cancelar()
	est := Ejecutar(ctx, time.Now(), plan, 10, func(int, time.Time) {})
	if est.Enviadas+est.NoEnviadas != est.Planificadas || est.NoEnviadas == 0 {
		t.Errorf("cuentas no cuadran: %+v", est)
	}
}
