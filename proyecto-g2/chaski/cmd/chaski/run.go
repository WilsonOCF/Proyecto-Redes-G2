package main

import (
	"bufio"
	"context"
	"encoding/csv"
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"os"
	"os/signal"
	"path/filepath"
	"sort"
	"strconv"
	"time"

	"g2.lab/chaski/internal/carga"
	"g2.lab/chaski/internal/cliente"
	"g2.lab/chaski/internal/escenario"
	"g2.lab/chaski/internal/medida"
)

// Columnas del CSV (una fila por petición planificada que se envió).
var columnas = []string{"t_plan", "t_envio", "perfil", "proto", "conexion", "ruta", "estado", "error",
	"dns_ms", "tcp_ms", "tls_ms", "ttfb_ms", "transf_ms", "total_envio_ms", "total_plan_ms", "bytes", "reutilizada"}

// fila que una petición le pasa al recolector.
type fila struct {
	tPlan, tEnvio time.Time
	ruta          string
	r             cliente.Resultado
}

func run(args []string) error {
	fs := flag.NewFlagSet("run", flag.ExitOnError)
	archivo := fs.String("escenario", "", "archivo YAML del escenario")
	salida := fs.String("salida", "", "prefijo de salida (sobrescribe el del escenario)")
	keylog := fs.String("keylog", "", "archivo de claves TLS (sobrescribe el del escenario)")
	fs.Parse(args)
	if *archivo == "" {
		return fmt.Errorf("falta --escenario")
	}
	esc, err := escenario.Cargar(*archivo)
	if err != nil {
		return err
	}
	if *salida != "" {
		esc.Salida = *salida
	}
	if *keylog != "" {
		esc.Keylog = *keylog
	}
	if esc.DNS == "" {
		esc.DNS = entorno("CHASKI_DNS", "10.30.0.53:53")
	}
	if esc.CA == "" {
		esc.CA = entorno("CHASKI_CA", "/certs/ca.crt")
	}

	kl, err := abrirKeylog(esc.Keylog)
	if err != nil {
		return err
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
		return err
	}
	if r := previo.Hacer(context.Background(), esc.URL+esc.Rutas[0].Ruta, 0); r.Error != "" {
		return fmt.Errorf("comprobación previa falló (%s): %v (estado %d, %s)", r.Error, r.Err, r.Estado, r.Proto)
	}

	cli, err := cliente.Nuevo(op)
	if err != nil {
		return err
	}
	defer cli.Cerrar()
	plan, err := esc.Plan()
	if err != nil {
		return err
	}
	rutas := esc.ElegirRutas(len(plan))

	if err := os.MkdirAll(filepath.Dir(esc.Salida), 0o755); err != nil {
		return err
	}
	fcsv, err := os.Create(esc.Salida + ".csv")
	if err != nil {
		return err
	}
	defer fcsv.Close()

	ctx, parar := signal.NotifyContext(context.Background(), os.Interrupt)
	defer parar()

	fmt.Fprintf(os.Stderr, "chaski run %q: %d peticiones en %v (%s, %s, %s)\n",
		esc.Nombre, len(plan), esc.Carga.Duracion.Duration, esc.Carga.Tipo, esc.Proto, esc.Conexion)

	filas := make(chan fila, 4096)
	rec := nuevoRecolector(esc, fcsv)
	listo := make(chan error)
	inicio := time.Now().Add(100 * time.Millisecond) // margen para que arranque todo
	go func() { listo <- rec.consumir(filas, inicio) }()

	usuarios := max(esc.Usuarios, 1)
	est := carga.Ejecutar(ctx, inicio, plan, esc.MaxEnVuelo, func(i int, tPlan time.Time) {
		tEnvio := time.Now()
		r := cli.Hacer(context.Background(), esc.URL+rutas[i], i%usuarios)
		filas <- fila{tPlan: tPlan, tEnvio: tEnvio, ruta: rutas[i], r: r}
	})
	close(filas)
	if err := <-listo; err != nil {
		return err
	}
	duracion := time.Since(inicio)

	res := rec.resumen(est, duracion)
	fjson, err := os.Create(esc.Salida + ".json")
	if err != nil {
		return err
	}
	defer fjson.Close()
	enc := json.NewEncoder(fjson)
	enc.SetIndent("", "  ")
	if err := enc.Encode(res); err != nil {
		return err
	}
	g := res.LatenciaPlan
	fmt.Printf("filas=%d planificadas=%d enviadas=%d ok=%d errores=%v esperas_por_maximo=%d\n",
		rec.n, est.Planificadas, est.Enviadas, res.Correctas, res.Errores, est.EsperasPorMaximo)
	fmt.Printf("latencia desde el plan: p50=%.2f p90=%.2f p99=%.2f p99.9=%.2f max=%.2f ms\n", g.P50, g.P90, g.P99, g.P999, g.Max)
	fmt.Printf("retraso del despachador (envío − plan): p99=%.3f max=%.3f ms\n", res.RetrasoDespacho.P99, res.RetrasoDespacho.Max)
	fmt.Printf("salida: %s.csv y %s.json\n", esc.Salida, esc.Salida)
	return nil
}

// recolector: una sola goroutine escribe el CSV y llena los histogramas (no hace falta mutex).
type recolector struct {
	esc                       *escenario.Escenario
	w                         *csv.Writer
	buf                       *bufio.Writer
	n                         int
	planPorRuta, envioPorRuta map[string]*medida.Histograma
	fases                     map[string]*medida.Histograma
	retraso                   *medida.Histograma
	errores                   map[string]int
	estados                   map[string]int
	reutilizadas, correctas   int
	bytes                     int64
}

func nuevoRecolector(esc *escenario.Escenario, f *os.File) *recolector {
	buf := bufio.NewWriterSize(f, 1<<20)
	fases := map[string]*medida.Histograma{}
	for _, k := range []string{"dns", "tcp", "tls", "ttfb", "transf"} {
		fases[k] = medida.NuevoHistograma()
	}
	return &recolector{esc: esc, buf: buf, w: csv.NewWriter(buf),
		planPorRuta: map[string]*medida.Histograma{}, envioPorRuta: map[string]*medida.Histograma{},
		fases: fases, retraso: medida.NuevoHistograma(), errores: map[string]int{}, estados: map[string]int{}}
}

func (rc *recolector) consumir(filas <-chan fila, inicio time.Time) error {
	if err := rc.w.Write(columnas); err != nil {
		return err
	}
	seg := func(t time.Time) string { return strconv.FormatFloat(t.Sub(inicio).Seconds(), 'f', 6, 64) }
	msf := func(d time.Duration) string { return strconv.FormatFloat(float64(d.Microseconds())/1000, 'f', 3, 64) }
	for f := range filas {
		r := f.r
		totalEnvio, totalPlan := r.Fin.Sub(f.tEnvio), r.Fin.Sub(f.tPlan)
		tcp := msf(r.TCP)
		if rc.esc.Proto == "h3" {
			tcp = "" // QUIC no tiene fase TCP; tls_ms trae el handshake QUIC completo
		}
		err := rc.w.Write([]string{seg(f.tPlan), seg(f.tEnvio), rc.esc.Perfil, rc.esc.Proto, rc.esc.Conexion,
			f.ruta, strconv.Itoa(r.Estado), r.Error, msf(r.DNS), tcp, msf(r.TLS), msf(r.PrimerByte),
			msf(r.Transf), msf(totalEnvio), msf(totalPlan), strconv.FormatInt(r.Bytes, 10), strconv.FormatBool(r.Reutilizada)})
		if err != nil {
			return err
		}
		rc.n++
		rc.retraso.Registrar(f.tEnvio.Sub(f.tPlan))
		if r.Estado != 0 {
			rc.estados[strconv.Itoa(r.Estado)]++
		}
		if r.Error != "" {
			rc.errores[r.Error]++
			continue // las latencias solo se calculan con las peticiones correctas
		}
		rc.correctas++
		rc.bytes += r.Bytes
		hist(rc.planPorRuta, f.ruta).Registrar(totalPlan)
		hist(rc.envioPorRuta, f.ruta).Registrar(totalEnvio)
		if r.Reutilizada {
			rc.reutilizadas++
		} else { // las fases de conexión solo existen si la conexión es nueva
			rc.fases["tcp"].Registrar(r.TCP)
			rc.fases["tls"].Registrar(r.TLS)
			if r.DNS > 0 {
				rc.fases["dns"].Registrar(r.DNS)
			}
		}
		rc.fases["ttfb"].Registrar(r.PrimerByte)
		rc.fases["transf"].Registrar(r.Transf)
	}
	rc.w.Flush()
	if err := rc.w.Error(); err != nil {
		return err
	}
	return rc.buf.Flush()
}

func hist(m map[string]*medida.Histograma, k string) *medida.Histograma {
	if m[k] == nil {
		m[k] = medida.NuevoHistograma()
	}
	return m[k]
}

// Resumen es el JSON de salida.
type Resumen struct {
	Escenario       string                    `json:"escenario"`
	Perfil          string                    `json:"perfil"`
	Proto           string                    `json:"proto"`
	Conexion        string                    `json:"conexion"`
	Cierre          string                    `json:"cierre,omitempty"`
	Carga           carga.Config              `json:"carga"`
	Despacho        carga.Estadisticas        `json:"despacho"`
	MaxEnVuelo      int                       `json:"max_en_vuelo"`
	Filas           int                       `json:"filas_csv"`
	Correctas       int                       `json:"correctas"`
	Reutilizadas    int                       `json:"reutilizadas"`
	Errores         map[string]int            `json:"errores"`
	Estados         map[string]int            `json:"estados_http"`
	DuracionS       float64                   `json:"duracion_real_s"`
	TasaRealPS      float64                   `json:"tasa_real_pet_s"`
	BytesCuerpo     int64                     `json:"bytes_cuerpo"`
	LatenciaPlan    medida.Resumen            `json:"latencia_desde_plan"`  // la correcta (sin omisión coordinada)
	LatenciaEnvio   medida.Resumen            `json:"latencia_desde_envio"` // la que daría un generador ingenuo
	RetrasoDespacho medida.Resumen            `json:"retraso_despacho"`
	Fases           map[string]medida.Resumen `json:"fases"`
	PorRuta         map[string]medida.Resumen `json:"por_ruta_desde_plan"`
}

func (rc *recolector) resumen(est carga.Estadisticas, dur time.Duration) Resumen {
	// Global = FUSIÓN de los histogramas de cada ruta (nunca el promedio de sus percentiles).
	plan, envio := medida.NuevoHistograma(), medida.NuevoHistograma()
	porRuta := map[string]medida.Resumen{}
	claves := make([]string, 0, len(rc.planPorRuta))
	for k := range rc.planPorRuta {
		claves = append(claves, k)
	}
	sort.Strings(claves)
	for _, k := range claves {
		plan.Fusionar(rc.planPorRuta[k])
		envio.Fusionar(rc.envioPorRuta[k])
		porRuta[k] = rc.planPorRuta[k].Resumir()
	}
	fases := map[string]medida.Resumen{}
	for k, h := range rc.fases {
		fases[k] = h.Resumir()
	}
	return Resumen{
		Escenario: rc.esc.Nombre, Perfil: rc.esc.Perfil, Proto: rc.esc.Proto, Conexion: rc.esc.Conexion,
		Cierre: rc.esc.Cierre, Carga: rc.esc.ConfigCarga(), Despacho: est, MaxEnVuelo: rc.esc.MaxEnVuelo,
		Filas: rc.n, Correctas: rc.correctas, Reutilizadas: rc.reutilizadas, Errores: rc.errores, Estados: rc.estados,
		DuracionS: dur.Seconds(), TasaRealPS: float64(rc.n) / dur.Seconds(), BytesCuerpo: rc.bytes,
		LatenciaPlan: plan.Resumir(), LatenciaEnvio: envio.Resumir(), RetrasoDespacho: rc.retraso.Resumir(),
		Fases: fases, PorRuta: porRuta,
	}
}
