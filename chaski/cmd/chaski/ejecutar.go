package main

import (
	"context"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"time"

	"g2.lab/chaski/internal/carga"
	"g2.lab/chaski/internal/cliente"
	"g2.lab/chaski/internal/escenario"
	"g2.lab/chaski/internal/medida"
)

// Salida de una ejecución completa.
type Salida struct {
	Resumen  Resumen
	Despacho carga.Estadisticas
	Plan     *medida.Histograma // histograma global (fusión de rutas), para fusionarlo entre agentes
}

// ejecutar corre un escenario entero y escribe <salida>.csv y <salida>.json.
// Lo usan `chaski run` (inicio = ahora) y `chaski agente` (inicio fijado por el controlador).
// m puede ser nil (sin métricas Prometheus).
func ejecutar(ctx context.Context, esc *escenario.Escenario, inicio time.Time, m *Metricas) (*Salida, error) {
	kl, err := abrirKeylog(esc.Keylog)
	if err != nil {
		return nil, err
	}
	var klw io.Writer
	if kl != nil {
		defer kl.Close()
		klw = kl
	}
	op := cliente.Opciones{Proto: esc.Proto, Conexion: esc.Conexion, Cierre: esc.Cierre, Usuarios: esc.Usuarios,
		DNS: esc.DNS, CA: esc.CA, Keylog: klw, Timeout: esc.Timeout.Duration, TimeoutConexion: esc.TimeoutConexion.Duration}

	// Comprobación previa con un cliente aparte: si el protocolo negociado no es el pedido, no se mide nada.
	opPrevia := op
	opPrevia.Conexion, opPrevia.Cierre = "nueva", "cliente"
	previo, err := cliente.Nuevo(opPrevia)
	if err != nil {
		return nil, err
	}
	if r := previo.Hacer(context.Background(), esc.URL+esc.Rutas[0].Ruta, 0); r.Error != "" {
		return nil, fmt.Errorf("comprobación previa falló (%s): %v (estado %d, %s)", r.Error, r.Err, r.Estado, r.Proto)
	}

	cli, err := cliente.Nuevo(op)
	if err != nil {
		return nil, err
	}
	defer cli.Cerrar()
	plan, err := esc.Plan()
	if err != nil {
		return nil, err
	}
	rutas := esc.ElegirRutas(len(plan))

	if err := os.MkdirAll(filepath.Dir(esc.Salida), 0o755); err != nil {
		return nil, err
	}
	fcsv, err := os.Create(esc.Salida + ".csv")
	if err != nil {
		return nil, err
	}
	defer fcsv.Close()

	fmt.Fprintf(os.Stderr, "chaski run %q: %d peticiones en %v (%s, %s, %s)\n",
		esc.Nombre, len(plan), esc.Carga.Duracion.Duration, esc.Carga.Tipo, esc.Proto, esc.Conexion)

	filas := make(chan fila, 4096)
	rec := nuevoRecolector(esc, fcsv)
	rec.metricas = m
	listo := make(chan error)
	if inicio.IsZero() {
		inicio = time.Now().Add(100 * time.Millisecond) // margen para que arranque todo
	}
	go func() { listo <- rec.consumir(filas, inicio) }()

	usuarios := max(esc.Usuarios, 1)
	est := carga.Ejecutar(ctx, inicio, plan, esc.MaxEnVuelo, func(i int, tPlan time.Time) {
		tEnvio := time.Now()
		m.enVuelo(esc, +1)
		r := cli.Hacer(context.Background(), esc.URL+rutas[i], i%usuarios)
		m.enVuelo(esc, -1)
		filas <- fila{tPlan: tPlan, tEnvio: tEnvio, ruta: rutas[i], r: r}
	})
	m.esperas(esc, est.EsperasPorMaximo)
	close(filas)
	if err := <-listo; err != nil {
		return nil, err
	}

	res := rec.resumen(est, time.Since(inicio))
	fjson, err := os.Create(esc.Salida + ".json")
	if err != nil {
		return nil, err
	}
	defer fjson.Close()
	enc := json.NewEncoder(fjson)
	enc.SetIndent("", "  ")
	if err := enc.Encode(res); err != nil {
		return nil, err
	}
	return &Salida{Resumen: res, Despacho: est, Plan: rec.global}, nil
}
