// chaski-ctl: controlador. Reparte un escenario a los agentes con inicio sincronizado,
// espera a que terminen, recoge los resultados y fusiona los histogramas.
//
//	chaski-ctl lanzar --escenario /escenarios/f06.yaml [--agentes fibra,4g,mala] [--en 3s] [--salida prefijo]
//	chaski-ctl estado [--agentes ...]
//	chaski-ctl detener [--agentes ...]
package main

import (
	"bytes"
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"net/http"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"sync"
	"time"

	"g2.lab/chaski/internal/control"
	"g2.lab/chaski/internal/escenario"
	"g2.lab/chaski/internal/medida"
)

// Direcciones de los agentes en net-mgmt (CLAUDE.md). CHASKI_AGENTES="perfil=ip:puerto,..." las cambia.
var porDefecto = map[string]string{
	"fibra": "10.50.0.21:" + control.PuertoAPI,
	"4g":    "10.50.0.22:" + control.PuertoAPI,
	"mala":  "10.50.0.23:" + control.PuertoAPI,
}

var cliente = &http.Client{Timeout: 15 * time.Second}

func main() {
	if len(os.Args) < 2 {
		fmt.Fprintln(os.Stderr, "uso: chaski-ctl lanzar|estado|detener [opciones]")
		os.Exit(2)
	}
	var err error
	switch os.Args[1] {
	case "lanzar":
		err = lanzar(os.Args[2:])
	case "estado":
		err = paraTodos(os.Args[2:], "GET", "/estado")
	case "detener":
		err = paraTodos(os.Args[2:], "POST", "/detener")
	default:
		err = fmt.Errorf("comando %q desconocido", os.Args[1])
	}
	if err != nil {
		fmt.Fprintln(os.Stderr, "chaski-ctl:", err)
		os.Exit(1)
	}
}

func direcciones(lista string) (map[string]string, []string, error) {
	dir := map[string]string{}
	for k, v := range porDefecto {
		dir[k] = v
	}
	if e := os.Getenv("CHASKI_AGENTES"); e != "" {
		for _, par := range strings.Split(e, ",") {
			kv := strings.SplitN(par, "=", 2)
			if len(kv) != 2 {
				return nil, nil, fmt.Errorf("CHASKI_AGENTES: %q no es perfil=ip:puerto", par)
			}
			dir[kv[0]] = kv[1]
		}
	}
	var nombres []string
	for _, n := range strings.Split(lista, ",") {
		n = strings.TrimSpace(n)
		if _, ok := dir[n]; !ok {
			return nil, nil, fmt.Errorf("agente %q desconocido", n)
		}
		nombres = append(nombres, n)
	}
	return dir, nombres, nil
}

func llamar(metodo, url string, cuerpo []byte) ([]byte, int, error) {
	req, _ := http.NewRequest(metodo, url, bytes.NewReader(cuerpo))
	resp, err := cliente.Do(req)
	if err != nil {
		return nil, 0, err
	}
	defer resp.Body.Close()
	b, _ := io.ReadAll(resp.Body)
	return b, resp.StatusCode, nil
}

func paraTodos(args []string, metodo, ruta string) error {
	fs := flag.NewFlagSet("ctl", flag.ExitOnError)
	lista := fs.String("agentes", "fibra,4g,mala", "agentes separados por coma")
	fs.Parse(args)
	dir, nombres, err := direcciones(*lista)
	if err != nil {
		return err
	}
	for _, n := range nombres {
		b, cod, err := llamar(metodo, "http://"+dir[n]+ruta, nil)
		if err != nil {
			return fmt.Errorf("%s: %w", n, err)
		}
		fmt.Printf("%-6s %d %s\n", n, cod, strings.TrimSpace(string(b)))
	}
	return nil
}

func lanzar(args []string) error {
	fs := flag.NewFlagSet("lanzar", flag.ExitOnError)
	archivo := fs.String("escenario", "", "archivo YAML del escenario")
	lista := fs.String("agentes", "fibra,4g,mala", "agentes separados por coma")
	en := fs.Duration("en", 3*time.Second, "cuánto falta para el inicio sincronizado")
	salida := fs.String("salida", "", "prefijo de salida (por defecto, el del escenario)")
	fs.Parse(args)
	if *archivo == "" {
		return fmt.Errorf("falta --escenario")
	}
	dir, nombres, err := direcciones(*lista)
	if err != nil {
		return err
	}
	datos, err := os.ReadFile(*archivo)
	if err != nil {
		return err
	}
	esc, err := escenario.Leer(datos) // se valida aquí antes de molestar a los agentes
	if err != nil {
		return err
	}
	prefijo := *salida
	if prefijo == "" {
		prefijo = esc.Salida
	}
	inicio := time.Now().Add(*en)
	fmt.Printf("escenario %q → %s; inicio común en %v\n", esc.Nombre, strings.Join(nombres, ", "), *en)

	// 1) iniciar en todos a la vez
	var wg sync.WaitGroup
	errs := make([]error, len(nombres))
	for i, n := range nombres {
		wg.Add(1)
		go func() {
			defer wg.Done()
			u := fmt.Sprintf("http://%s/iniciar?inicio=%d&salida=%s-%s", dir[n], inicio.UnixMilli(), prefijo, n)
			b, cod, err := llamar("POST", u, datos)
			if err == nil && cod != http.StatusAccepted {
				err = fmt.Errorf("HTTP %d: %s", cod, strings.TrimSpace(string(b)))
			}
			errs[i] = err
		}()
	}
	wg.Wait()
	for i, e := range errs {
		if e != nil {
			paraTodos([]string{"--agentes", *lista}, "POST", "/detener") // no dejar a medias
			return fmt.Errorf("%s no pudo iniciar: %w", nombres[i], e)
		}
	}

	// 2) esperar a que terminen todos
	limite := time.Now().Add(*en + esc.Carga.Duracion.Duration + 2*time.Minute)
	for {
		pendientes := 0
		for _, n := range nombres {
			var st control.Estado
			b, _, err := llamar("GET", "http://"+dir[n]+"/estado", nil)
			if err != nil || json.Unmarshal(b, &st) != nil {
				return fmt.Errorf("%s: no responde el estado", n)
			}
			switch st.Estado {
			case "corriendo":
				pendientes++
			case "error":
				return fmt.Errorf("%s falló: %s", n, st.Error)
			}
		}
		if pendientes == 0 {
			break
		}
		if time.Now().After(limite) {
			return fmt.Errorf("tiempo agotado esperando a los agentes")
		}
		time.Sleep(time.Second)
	}

	// 3) recoger y fusionar
	global := medida.NuevoHistograma()
	resultados := map[string]control.Resultado{}
	for _, n := range nombres {
		b, cod, err := llamar("GET", "http://"+dir[n]+"/resultado", nil)
		if err != nil || cod != 200 {
			return fmt.Errorf("%s: sin resultado (%v, HTTP %d)", n, err, cod)
		}
		var r control.Resultado
		if err := json.Unmarshal(b, &r); err != nil {
			return err
		}
		resultados[n] = r
		global.Fusionar(medida.HistogramaDesde(r.Histograma))
	}
	porAgente := map[string]control.ResumenMin{}
	for n, r := range resultados {
		porAgente[n] = r.Resumen
	}
	fusion := map[string]any{"escenario": esc.Nombre, "agentes": nombres, "global_desde_plan": global.Resumir(),
		"por_agente": porAgente,
		"nota":       "global = fusión de los histogramas de los agentes (no el promedio de percentiles)"}
	ruta := prefijo + "-fusion.json"
	if err := os.MkdirAll(filepath.Dir(ruta), 0o755); err != nil {
		return err
	}
	f, err := os.Create(ruta)
	if err != nil {
		return err
	}
	defer f.Close()
	enc := json.NewEncoder(f)
	enc.SetIndent("", "  ")
	enc.Encode(fusion)

	sort.Strings(nombres)
	fmt.Printf("%-6s %6s %6s %8s %8s %8s  %s\n", "perfil", "filas", "ok", "p50 ms", "p99 ms", "tasa/s", "errores")
	for _, n := range nombres {
		r := resultados[n].Resumen
		fmt.Printf("%-6s %6d %6d %8.1f %8.1f %8.1f  %v\n", n, r.Filas, r.Correctas, r.LatenciaPlan.P50, r.LatenciaPlan.P99, r.TasaRealPS, r.Errores)
	}
	g := global.Resumir()
	fmt.Printf("fusión n=%d p50=%.1f p99=%.1f ms → %s\n", g.N, g.P50, g.P99, ruta)
	return nil
}
