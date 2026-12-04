// Package escenario lee el archivo YAML que describe una prueba de carga.
package escenario

import (
	"bytes"
	"errors"
	"fmt"
	"math/rand/v2"
	"net/url"
	"os"
	"time"

	"gopkg.in/yaml.v3"

	"g2.lab/chaski/internal/carga"
)

// Duracion acepta textos como "30s" o "500ms" en el YAML.
type Duracion struct{ time.Duration }

func (d *Duracion) UnmarshalYAML(n *yaml.Node) error {
	v, err := time.ParseDuration(n.Value)
	if err != nil {
		return fmt.Errorf("línea %d: duración %q inválida (usa 30s, 500ms…)", n.Line, n.Value)
	}
	d.Duration = v
	return nil
}

// Ruta con su peso: una ruta de peso 3 sale el triple de veces que una de peso 1.
type Ruta struct {
	Ruta string  `yaml:"ruta"`
	Peso float64 `yaml:"peso"`
}

// Escenario completo. Ver chaski/escenarios/*.yaml para ejemplos comentados.
type Escenario struct {
	Nombre   string `yaml:"nombre"`
	URL      string `yaml:"url"`      // base: https://tienda.g2.lab
	Proto    string `yaml:"proto"`    // h1 | h2 | h3
	Conexion string `yaml:"conexion"` // nueva | reutilizar | por-usuario
	Cierre   string `yaml:"cierre"`   // con "nueva": cliente | servidor
	Usuarios int    `yaml:"usuarios"` // con "por-usuario"
	Perfil   string `yaml:"perfil"`   // etiqueta para el CSV (fibra, 4g, mala)

	Carga struct {
		Tipo         string   `yaml:"tipo"`
		Tasa         float64  `yaml:"tasa"`
		Duracion     Duracion `yaml:"duracion"`
		Semilla      uint64   `yaml:"semilla"`
		Base         float64  `yaml:"base"`
		Max          float64  `yaml:"max"`
		Inicio       Duracion `yaml:"inicio"`
		DuracionPico Duracion `yaml:"duracion_pico"`
	} `yaml:"carga"`

	MaxEnVuelo      int      `yaml:"max_en_vuelo"`
	Timeout         Duracion `yaml:"timeout"`
	TimeoutConexion Duracion `yaml:"timeout_conexion"`
	Rutas           []Ruta   `yaml:"rutas"`

	DNS    string `yaml:"dns"`    // servidor DNS (10.30.0.53:53)
	CA     string `yaml:"ca"`     // CA del laboratorio
	Salida string `yaml:"salida"` // prefijo: se escriben <salida>.csv y <salida>.json
	Keylog string `yaml:"keylog"` // opcional: archivo SSLKEYLOGFILE para Wireshark
}

// Cargar lee el YAML, pone valores por defecto y lo valida.
func Cargar(archivo string) (*Escenario, error) {
	datos, err := os.ReadFile(archivo)
	if err != nil {
		return nil, err
	}
	return Leer(datos)
}

// Leer hace lo mismo que Cargar, pero desde bytes (sirve para las pruebas).
func Leer(datos []byte) (*Escenario, error) {
	var e Escenario
	dec := yaml.NewDecoder(bytes.NewReader(datos))
	dec.KnownFields(true) // una clave mal escrita es un error, no se ignora
	if err := dec.Decode(&e); err != nil {
		return nil, fmt.Errorf("escenario: %w", err)
	}
	e.porDefecto()
	if err := e.Validar(); err != nil {
		return nil, fmt.Errorf("escenario %q: %w", e.Nombre, err)
	}
	return &e, nil
}

func (e *Escenario) porDefecto() {
	if e.Nombre == "" {
		e.Nombre = "sin-nombre"
	}
	if e.Proto == "" {
		e.Proto = "h1"
	}
	if e.Conexion == "" {
		e.Conexion = "reutilizar"
	}
	if e.Conexion == "nueva" && e.Cierre == "" {
		e.Cierre = "cliente"
	}
	if e.Perfil == "" {
		e.Perfil = os.Getenv("CHASKI_PERFIL")
	}
	if e.MaxEnVuelo == 0 {
		e.MaxEnVuelo = 1000
	}
	if e.Timeout.Duration == 0 {
		e.Timeout.Duration = 10 * time.Second
	}
	if e.TimeoutConexion.Duration == 0 {
		e.TimeoutConexion.Duration = 5 * time.Second
	}
	if len(e.Rutas) == 0 {
		e.Rutas = []Ruta{{Ruta: "/", Peso: 1}}
	}
	for i := range e.Rutas {
		if e.Rutas[i].Peso == 0 {
			e.Rutas[i].Peso = 1
		}
	}
	if e.Salida == "" {
		e.Salida = "/resultados/chaski/" + e.Nombre
	}
}

// Validar revisa combinaciones imposibles antes de generar carga.
func (e *Escenario) Validar() error {
	u, err := url.Parse(e.URL)
	if err != nil || u.Host == "" || (u.Scheme != "https" && u.Scheme != "http") {
		return fmt.Errorf("url %q: debe ser https://host (o http://host solo con h1)", e.URL)
	}
	// http:// en claro solo tiene sentido con HTTP/1.1 (E4 y E9: puertos 8081/8082 del edge,
	// sin TLS, para medir TCP puro). H2 y H3 en este laboratorio siempre van con TLS.
	if u.Scheme == "http" && e.Proto != "h1" {
		return fmt.Errorf("url %q: http:// en claro solo con proto h1", e.URL)
	}
	switch e.Proto {
	case "h1", "h2", "h3":
	default:
		return fmt.Errorf("proto %q: usa h1, h2 o h3", e.Proto)
	}
	switch e.Conexion {
	case "reutilizar":
	case "por-usuario":
		if e.Usuarios < 1 {
			return errors.New("por-usuario necesita usuarios >= 1")
		}
	case "nueva":
		if e.Cierre != "cliente" && e.Cierre != "servidor" {
			return fmt.Errorf("cierre %q: usa cliente o servidor", e.Cierre)
		}
		// Con HTTP/2 no existe "Connection: close": el cierre por el servidor solo tiene sentido en h1.
		if e.Cierre == "servidor" && e.Proto != "h1" {
			return errors.New("cierre: servidor solo con proto h1")
		}
	default:
		return fmt.Errorf("conexion %q: usa nueva, reutilizar o por-usuario", e.Conexion)
	}
	if e.Cierre != "" && e.Conexion != "nueva" {
		return errors.New("cierre solo se usa con conexion: nueva")
	}
	if e.MaxEnVuelo < 1 {
		return errors.New("max_en_vuelo debe ser >= 1")
	}
	for _, r := range e.Rutas {
		if r.Peso < 0 || len(r.Ruta) == 0 || r.Ruta[0] != '/' {
			return fmt.Errorf("ruta %q: debe empezar por / y tener peso >= 0", r.Ruta)
		}
	}
	_, err = e.Plan()
	return err
}

// ConfigCarga traduce el YAML a la configuración del planificador.
func (e *Escenario) ConfigCarga() carga.Config {
	c := e.Carga
	return carga.Config{Tipo: c.Tipo, Tasa: c.Tasa, Duracion: c.Duracion.Duration, Semilla: c.Semilla,
		Base: c.Base, Max: c.Max, Inicio: c.Inicio.Duration, DuracionPico: c.DuracionPico.Duration}
}

// Plan devuelve los instantes planificados.
func (e *Escenario) Plan() ([]time.Duration, error) { return carga.Planificar(e.ConfigCarga()) }

// ElegirRutas asigna una ruta a cada una de las n peticiones según los pesos.
// Usa la semilla del escenario: dos corridas iguales piden las mismas rutas en el mismo orden.
func (e *Escenario) ElegirRutas(n int) []string {
	total := 0.0
	for _, r := range e.Rutas {
		total += r.Peso
	}
	azar := rand.New(rand.NewPCG(e.Carga.Semilla+1, 0x5eed))
	rutas := make([]string, n)
	for i := range rutas {
		x := azar.Float64() * total
		for _, r := range e.Rutas {
			x -= r.Peso
			if x < 0 {
				rutas[i] = r.Ruta
				break
			}
		}
		if rutas[i] == "" { // por redondeo, la última
			rutas[i] = e.Rutas[len(e.Rutas)-1].Ruta
		}
	}
	return rutas
}
