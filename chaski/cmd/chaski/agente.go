package main

import (
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"net"
	"net/http"
	"os"
	"strconv"
	"sync"
	"time"

	"github.com/prometheus/client_golang/prometheus/promhttp"

	"g2.lab/chaski/internal/control"
	"g2.lab/chaski/internal/escenario"
)

// agente: servicio que recibe escenarios del controlador y los ejecuta.
//
//	POST /iniciar?inicio=<unix_ms>&salida=<prefijo>   cuerpo = YAML del escenario
//	POST /detener
//	GET  /estado
//	GET  /resultado
//
// Todo escucha SOLO en la IP de net-mgmt (API :7000, métricas :9100): nada pasa por los routers.
type agente struct {
	perfil string
	m      *Metricas

	mu        sync.Mutex
	st        control.Estado
	cancelar  context.CancelFunc
	resultado *control.Resultado
}

func cmdAgente(args []string) error {
	fs := flag.NewFlagSet("agente", flag.ExitOnError)
	ip := fs.String("escucha", "", "IP donde escuchar (por defecto, la de la interfaz mgmt0)")
	fs.Parse(args)

	dir := *ip
	if dir == "" {
		var err error
		if dir, err = ipDeInterfaz("mgmt0"); err != nil {
			return err
		}
	}
	a := &agente{perfil: entorno("CHASKI_PERFIL", "sin-perfil"), m: NuevasMetricas()}
	a.st = control.Estado{Estado: "libre", Perfil: a.perfil}

	api := http.NewServeMux()
	api.HandleFunc("POST /iniciar", a.iniciar)
	api.HandleFunc("POST /detener", a.detener)
	api.HandleFunc("GET /estado", a.estado)
	api.HandleFunc("GET /resultado", a.devolverResultado)
	met := http.NewServeMux()
	met.Handle("GET /metrics", promhttp.HandlerFor(a.m.Reg, promhttp.HandlerOpts{}))

	errs := make(chan error, 2)
	go func() { errs <- http.ListenAndServe(net.JoinHostPort(dir, control.PuertoAPI), api) }()
	go func() { errs <- http.ListenAndServe(net.JoinHostPort(dir, "9100"), met) }()
	fmt.Fprintf(os.Stderr, "chaski agente %s: API en %s:%s, métricas en %s:9100\n", a.perfil, dir, control.PuertoAPI, dir)
	return <-errs
}

func ipDeInterfaz(nombre string) (string, error) {
	ifc, err := net.InterfaceByName(nombre)
	if err != nil {
		return "", fmt.Errorf("no hay interfaz %s (usa --escucha IP): %w", nombre, err)
	}
	dirs, _ := ifc.Addrs()
	for _, d := range dirs {
		if ipn, ok := d.(*net.IPNet); ok && ipn.IP.To4() != nil {
			return ipn.IP.String(), nil
		}
	}
	return "", fmt.Errorf("la interfaz %s no tiene IPv4", nombre)
}

func (a *agente) iniciar(w http.ResponseWriter, r *http.Request) {
	cuerpo, err := io.ReadAll(http.MaxBytesReader(w, r.Body, 1<<20))
	if err != nil {
		http.Error(w, err.Error(), http.StatusBadRequest)
		return
	}
	esc, err := escenario.Leer(cuerpo)
	if err != nil {
		http.Error(w, err.Error(), http.StatusBadRequest)
		return
	}
	esc.Perfil = a.perfil // cada agente etiqueta con SU perfil, aunque el YAML diga otro
	if s := r.URL.Query().Get("salida"); s != "" {
		esc.Salida = s
	}
	if esc.DNS == "" {
		esc.DNS = entorno("CHASKI_DNS", "10.30.0.53:53")
	}
	if esc.CA == "" {
		esc.CA = entorno("CHASKI_CA", "/certs/ca.crt")
	}
	var inicio time.Time
	if v := r.URL.Query().Get("inicio"); v != "" {
		ms, err := strconv.ParseInt(v, 10, 64)
		if err != nil {
			http.Error(w, "inicio: debe ser unix en milisegundos", http.StatusBadRequest)
			return
		}
		inicio = time.UnixMilli(ms)
		if time.Until(inicio) < 500*time.Millisecond {
			http.Error(w, "inicio: ya pasó o falta menos de 0,5 s (la comprobación previa necesita tiempo)", http.StatusBadRequest)
			return
		}
	}

	a.mu.Lock()
	if a.st.Estado == "corriendo" {
		a.mu.Unlock()
		http.Error(w, "ya hay un escenario corriendo", http.StatusConflict)
		return
	}
	ctx, cancelar := context.WithCancel(context.Background())
	a.cancelar, a.resultado = cancelar, nil
	a.st = control.Estado{Estado: "corriendo", Perfil: a.perfil, Escenario: esc.Nombre,
		InicioMS: inicio.UnixMilli(), Salida: esc.Salida}
	a.mu.Unlock()

	go a.correr(ctx, esc, inicio)
	w.WriteHeader(http.StatusAccepted)
	json.NewEncoder(w).Encode(a.copiaEstado())
}

func (a *agente) correr(ctx context.Context, esc *escenario.Escenario, inicio time.Time) {
	a.m.activar(1)
	sal, err := ejecutar(ctx, esc, inicio, a.m)
	a.m.activar(0)

	a.mu.Lock()
	defer a.mu.Unlock()
	if err != nil {
		a.st.Estado, a.st.Error = "error", err.Error()
		return
	}
	crudo, _ := json.Marshal(sal.Resumen)
	var min control.ResumenMin
	_ = json.Unmarshal(crudo, &min)
	a.resultado = &control.Resultado{Perfil: a.perfil, Salida: esc.Salida, Resumen: min, Histograma: sal.Plan.Exportar()}
	a.st.Estado = "terminado"
	if ctx.Err() != nil {
		a.st.Error = "detenido antes de tiempo"
	}
}

func (a *agente) detener(w http.ResponseWriter, r *http.Request) {
	a.mu.Lock()
	c := a.cancelar
	corriendo := a.st.Estado == "corriendo"
	a.mu.Unlock()
	if !corriendo || c == nil {
		http.Error(w, "no hay nada corriendo", http.StatusConflict)
		return
	}
	c()
	w.WriteHeader(http.StatusAccepted)
}

func (a *agente) copiaEstado() control.Estado {
	a.mu.Lock()
	defer a.mu.Unlock()
	return a.st
}

func (a *agente) estado(w http.ResponseWriter, r *http.Request) { escribirJSON(w, a.copiaEstado()) }

func (a *agente) devolverResultado(w http.ResponseWriter, r *http.Request) {
	a.mu.Lock()
	res := a.resultado
	a.mu.Unlock()
	if res == nil {
		http.Error(w, "todavía no hay resultado", http.StatusNotFound)
		return
	}
	escribirJSON(w, res)
}

func escribirJSON(w http.ResponseWriter, v any) {
	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(v)
}
