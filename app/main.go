// API "tienda" del grupo G2.
//
// Dos servidores HTTP en el mismo proceso:
//   - API_ADDR  (net-dc, :8000): lo que el edge balancea. Cabecera X-Backend.
//   - MGMT_ADDR (net-mgmt, :9100): /metrics y /admin/pausa. No pasa por el edge.
//
// Variables de entorno:
//   APP_NOMBRE   nombre que va en X-Backend (app-1, app-2, app-3)
//   API_ADDR     dirección de la API          (por defecto :8000)
//   MGMT_ADDR    dirección de gestión         (por defecto :9100)
//   DB_URL       cadena de conexión a PostgreSQL
//   BUSCAR_ITER  rondas de SHA-256 que gasta /api/buscar (CPU controlada)
package main

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"log"
	"net/http"
	"os"
	"strconv"
	"strings"
	"sync/atomic"
	"time"

	"github.com/jackc/pgx/v5/pgxpool"
	"github.com/prometheus/client_golang/prometheus"
	"github.com/prometheus/client_golang/prometheus/promauto"
	"github.com/prometheus/client_golang/prometheus/promhttp"
)

type Producto struct {
	ID        int     `json:"id"`
	Nombre    string  `json:"nombre"`
	Categoria string  `json:"categoria"`
	Precio    float64 `json:"precio"`
	Stock     int     `json:"stock"`
}

var (
	nombre     = entorno("APP_NOMBRE", "app")
	apiAddr    = entorno("API_ADDR", ":8000")
	mgmtAddr   = entorno("MGMT_ADDR", ":9100")
	buscarIter = entornoInt("BUSCAR_ITER", 44000)

	db        *pgxpool.Pool
	catalogo  []Producto   // copia en memoria para /api/buscar (no toca la BD)
	pausaHast atomic.Int64 // instante (UnixNano) en que termina el modo pausa

	duracion = promauto.NewHistogramVec(prometheus.HistogramOpts{
		Name:    "tienda_peticion_segundos",
		Help:    "Tiempo de respuesta de la API por ruta y código.",
		Buckets: []float64{.001, .0025, .005, .01, .025, .05, .1, .25, .5, 1, 2.5, 5},
	}, []string{"ruta", "codigo"})
	enCurso = promauto.NewGauge(prometheus.GaugeOpts{
		Name: "tienda_peticiones_en_curso",
		Help: "Peticiones que la app está atendiendo ahora.",
	})
	pausaActiva = promauto.NewGaugeFunc(prometheus.GaugeOpts{
		Name: "tienda_pausa_activa",
		Help: "1 si el modo pausa (E9) está activo.",
	}, func() float64 {
		if time.Now().UnixNano() < pausaHast.Load() {
			return 1
		}
		return 0
	})
)

func main() {
	salud := flag.Bool("salud", false, "comprueba /healthz y sale (para el healthcheck de Docker)")
	flag.Parse()
	if *salud {
		os.Exit(comprobarSalud())
	}

	conectarBD()

	api := http.NewServeMux()
	api.HandleFunc("GET /healthz", healthz)
	api.HandleFunc("GET /api/productos", productos)
	api.HandleFunc("GET /api/buscar", buscar)
	api.HandleFunc("POST /api/pedido", pedido)

	mgmt := http.NewServeMux()
	mgmt.Handle("GET /metrics", promhttp.Handler())
	mgmt.HandleFunc("POST /admin/pausa", adminPausa)
	mgmt.HandleFunc("GET /healthz", healthz)

	go servir("mgmt", mgmtAddr, mgmt)
	servir("api", apiAddr, envolver(api))
}

func servir(que, addr string, h http.Handler) {
	s := &http.Server{
		Addr:              addr,
		Handler:           h,
		ReadHeaderTimeout: 5 * time.Second,
		IdleTimeout:       120 * time.Second, // el edge mantiene conexiones keepalive
	}
	log.Printf("%s: %s escuchando en %s (BUSCAR_ITER=%d)", nombre, que, addr, buscarIter)
	log.Fatal(s.ListenAndServe())
}

// --- Base de datos ---

func conectarBD() {
	cfg, err := pgxpool.ParseConfig(entorno("DB_URL", "postgres://tienda:tienda@10.40.0.20:5432/tienda"))
	if err != nil {
		log.Fatal(err)
	}
	cfg.MaxConns = 5 // pool pequeño: 3 apps x 5 = 15 conexiones como máximo
	cfg.MinConns = 1
	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	defer cancel()
	db, err = pgxpool.NewWithConfig(ctx, cfg)
	if err != nil {
		log.Fatal(err)
	}
	// Carga el catálogo una vez (reintenta mientras PostgreSQL arranca).
	for {
		catalogo, err = leerProductos(ctx, 200)
		if err == nil {
			break
		}
		if ctx.Err() != nil {
			log.Fatalf("no se pudo leer el catálogo: %v", err)
		}
		time.Sleep(time.Second)
	}
	log.Printf("%s: catálogo con %d productos", nombre, len(catalogo))
}

func leerProductos(ctx context.Context, limite int) ([]Producto, error) {
	filas, err := db.Query(ctx,
		"SELECT id, nombre, categoria, precio::float8, stock FROM productos ORDER BY id LIMIT $1", limite)
	if err != nil {
		return nil, err
	}
	defer filas.Close()
	var lista []Producto
	for filas.Next() {
		var p Producto
		if err := filas.Scan(&p.ID, &p.Nombre, &p.Categoria, &p.Precio, &p.Stock); err != nil {
			return nil, err
		}
		lista = append(lista, p)
	}
	return lista, filas.Err()
}

// --- Rutas de la API ---

func healthz(w http.ResponseWriter, r *http.Request) {
	ctx, cancel := context.WithTimeout(r.Context(), time.Second)
	defer cancel()
	if err := db.Ping(ctx); err != nil {
		http.Error(w, "bd: "+err.Error(), http.StatusServiceUnavailable)
		return
	}
	fmt.Fprintln(w, "ok")
}

// GET /api/productos: 25 productos leídos de PostgreSQL (≈2 KB de JSON).
func productos(w http.ResponseWriter, r *http.Request) {
	ctx, cancel := context.WithTimeout(r.Context(), 2*time.Second)
	defer cancel()
	lista, err := leerProductos(ctx, 25)
	if err != nil {
		errorBD(w, err)
		return
	}
	responderJSON(w, http.StatusOK, lista)
}

// GET /api/buscar?q=: gasta CPU de forma controlada (BUSCAR_ITER rondas de
// SHA-256) y filtra el catálogo en memoria. No usa la BD: solo mide CPU.
func buscar(w http.ResponseWriter, r *http.Request) {
	q := strings.ToLower(r.URL.Query().Get("q"))
	h := sha256.Sum256([]byte(q))
	for i := 0; i < buscarIter; i++ {
		h = sha256.Sum256(h[:])
	}
	encontrados := []Producto{}
	for _, p := range catalogo {
		if q != "" && (strings.Contains(strings.ToLower(p.Nombre), q) || p.Categoria == q) {
			encontrados = append(encontrados, p)
			if len(encontrados) == 10 {
				break
			}
		}
	}
	responderJSON(w, http.StatusOK, map[string]any{
		"q": q, "rondas": buscarIter, "huella": hex.EncodeToString(h[:4]), "resultados": encontrados,
	})
}

// POST /api/pedido {"producto_id":1,"cantidad":2}: INSERT en PostgreSQL.
func pedido(w http.ResponseWriter, r *http.Request) {
	var p struct {
		ProductoID int `json:"producto_id"`
		Cantidad   int `json:"cantidad"`
	}
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 4096)).Decode(&p); err != nil || p.ProductoID <= 0 || p.Cantidad <= 0 {
		responderJSON(w, http.StatusBadRequest, map[string]string{"error": "se espera {\"producto_id\":N,\"cantidad\":N}"})
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), 2*time.Second) // tiempo máximo
	defer cancel()
	var id int64
	var creado time.Time
	err := db.QueryRow(ctx,
		"INSERT INTO pedidos (producto_id, cantidad, backend) VALUES ($1, $2, $3) RETURNING id, creado",
		p.ProductoID, p.Cantidad, nombre).Scan(&id, &creado)
	if err != nil {
		errorBD(w, err)
		return
	}
	responderJSON(w, http.StatusCreated, map[string]any{"id": id, "backend": nombre, "creado": creado})
}

// --- Gestión ---

// POST /admin/pausa?t=60: durante t segundos, la API congela sus respuestas
// 1 s de cada 10 s. La ventana es el segundo cuyo valor Unix es múltiplo de 10:
// como los contenedores comparten el reloj del host, las 3 apps se congelan a la vez.
// t=0 cancela.
func adminPausa(w http.ResponseWriter, r *http.Request) {
	t, err := strconv.Atoi(r.URL.Query().Get("t"))
	if err != nil || t < 0 || t > 3600 {
		http.Error(w, "uso: POST /admin/pausa?t=SEGUNDOS (0..3600)", http.StatusBadRequest)
		return
	}
	fin := time.Now().Add(time.Duration(t) * time.Second)
	pausaHast.Store(fin.UnixNano())
	log.Printf("%s: pausa activa durante %d s", nombre, t)
	responderJSON(w, http.StatusOK, map[string]any{"backend": nombre, "segundos": t, "hasta": fin.UTC().Format(time.RFC3339)})
}

// envolver añade X-Backend, la pausa de E9 y las métricas a cada petición de la API.
func envolver(h http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("X-Backend", nombre)
		if r.URL.Path != "/healthz" {
			esperarSiCongelado()
		}
		enCurso.Inc()
		inicio := time.Now()
		rw := &grabador{ResponseWriter: w, codigo: http.StatusOK}
		h.ServeHTTP(rw, r)
		enCurso.Dec()
		duracion.WithLabelValues(ruta(r.URL.Path), strconv.Itoa(rw.codigo)).Observe(time.Since(inicio).Seconds())
	})
}

// esperarSiCongelado: si estamos dentro de la ventana de pausa, espera a que acabe ese segundo.
func esperarSiCongelado() {
	ahora := time.Now()
	if ahora.UnixNano() >= pausaHast.Load() || ahora.Unix()%10 != 0 {
		return
	}
	time.Sleep(ahora.Truncate(time.Second).Add(time.Second).Sub(ahora))
}

// --- Utilidades ---

type grabador struct {
	http.ResponseWriter
	codigo int
}

func (g *grabador) WriteHeader(c int) { g.codigo = c; g.ResponseWriter.WriteHeader(c) }

func ruta(p string) string {
	switch p {
	case "/api/productos", "/api/buscar", "/api/pedido", "/healthz":
		return p
	}
	return "otra" // evita una serie de Prometheus por cada URL inventada
}

func errorBD(w http.ResponseWriter, err error) {
	codigo := http.StatusInternalServerError
	if errors.Is(err, context.DeadlineExceeded) {
		codigo = http.StatusServiceUnavailable // la BD o el pool no respondieron a tiempo
	}
	responderJSON(w, codigo, map[string]string{"error": err.Error()})
}

func responderJSON(w http.ResponseWriter, codigo int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(codigo)
	json.NewEncoder(w).Encode(v)
}

func comprobarSalud() int {
	host := apiAddr
	if strings.HasPrefix(host, ":") {
		host = "127.0.0.1" + host
	}
	c := http.Client{Timeout: 2 * time.Second}
	r, err := c.Get("http://" + host + "/healthz")
	if err != nil || r.StatusCode != http.StatusOK {
		return 1
	}
	return 0
}

func entorno(k, def string) string {
	if v := os.Getenv(k); v != "" {
		return v
	}
	return def
}

func entornoInt(k string, def int) int {
	if n, err := strconv.Atoi(os.Getenv(k)); err == nil && n >= 0 {
		return n
	}
	return def
}
