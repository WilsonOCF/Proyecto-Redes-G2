package main

import (
	"context"
	"encoding/csv"
	"flag"
	"fmt"
	"io"
	"net/url"
	"os"
	"sort"
	"strconv"
	"sync"
	"time"

	"g2.lab/chaski/internal/cliente"
)

const objetosPagina = 30

// pagina descarga index.html y después sus 30 objetos en paralelo, como lo hace un navegador.
// Cada repetición usa un cliente nuevo, o sea conexiones nuevas (handshake completo cada vez).
//   - h1: máximo 6 conexiones TCP al mismo host (como los navegadores).
//   - h2 y h3: una sola conexión con muchos flujos.
func pagina(args []string) error {
	fs := flag.NewFlagSet("pagina", flag.ExitOnError)
	proto := fs.String("proto", "h2", "h1 | h2 | h3")
	base := fs.String("url", "https://tienda.g2.lab/pagina/", "carpeta de la página")
	reps := fs.Int("reps", 1, "repeticiones (cada una con conexiones nuevas)")
	dns := fs.String("dns", entorno("CHASKI_DNS", "10.30.0.53:53"), "servidor DNS")
	ca := fs.String("ca", entorno("CHASKI_CA", "/certs/ca.crt"), "CA del laboratorio")
	keylog := fs.String("keylog", "", "archivo de claves TLS para Wireshark")
	salida := fs.String("salida", "", "prefijo del CSV por objeto (vacío = no se escribe)")
	perfil := fs.String("perfil", "", "etiqueta del perfil (solo para el CSV)")
	timeout := fs.Duration("timeout", 60*time.Second, "tiempo máximo por petición")
	fs.Parse(args)

	if _, err := url.Parse(*base); err != nil {
		return err
	}
	kl, err := abrirKeylog(*keylog)
	if err != nil {
		return err
	}
	var klw io.Writer
	if kl != nil {
		defer kl.Close()
		klw = kl
	}

	var w *csv.Writer
	if *salida != "" {
		f, err := os.Create(*salida + ".csv")
		if err != nil {
			return err
		}
		defer f.Close()
		w = csv.NewWriter(f)
		defer w.Flush()
		w.Write([]string{"rep", "perfil", "proto", "objeto", "estado", "error", "fin_ms", "bytes"})
	}

	fmt.Printf("CHASKI pagina  %s  proto=%s  reps=%d  (1 HTML + %d objetos)\n", *base, *proto, *reps, objetosPagina)
	fmt.Println("rep  total_ms  html_ms  objetos_ok  conexiones  bytes  primer_obj_ms  ultimo_obj_ms")
	var totales []float64
	var fallos int
	for rep := 1; rep <= *reps; rep++ {
		op := cliente.Opciones{Proto: *proto, Conexion: "reutilizar", DNS: *dns, CA: *ca,
			Keylog: klw, Timeout: *timeout, TimeoutConexion: *timeout}
		if *proto == "h1" {
			op.MaxConexiones = 6
		}
		cli, err := cliente.Nuevo(op)
		if err != nil {
			return err
		}
		ini := time.Now()
		html := cli.Hacer(context.Background(), *base+"index.html", 0)
		type obj struct {
			nombre string
			r      cliente.Resultado
		}
		res := make([]obj, objetosPagina)
		var wg sync.WaitGroup
		if html.Error == "" {
			for i := 0; i < objetosPagina; i++ {
				wg.Add(1)
				go func(i int) {
					defer wg.Done()
					n := fmt.Sprintf("obj-%02d.bin", i+1)
					res[i] = obj{n, cli.Hacer(context.Background(), *base+n, 0)}
				}(i)
			}
			wg.Wait()
		}
		fin := html.Fin
		var ok int
		bytes := html.Bytes
		var finObj []float64
		for _, o := range res {
			if o.r.Fin.After(fin) {
				fin = o.r.Fin
			}
			if o.r.Error == "" && o.r.Estado == 200 {
				ok++
				bytes += o.r.Bytes
				finObj = append(finObj, ms(o.r.Fin.Sub(ini)))
			}
		}
		if html.Error == "" && html.Estado == 200 {
			ok++ // el HTML también cuenta: 31 en total
		}
		conexiones := cli.Conexiones()
		cli.Cerrar()
		total := ms(fin.Sub(ini))
		sort.Float64s(finObj)
		primero, ultimo := 0.0, 0.0
		if len(finObj) > 0 {
			primero, ultimo = finObj[0], finObj[len(finObj)-1]
		}
		fmt.Printf("%3d  %8.1f  %7.1f  %7d/31  %10d  %5d  %13.1f  %13.1f\n",
			rep, total, ms(html.Fin.Sub(ini)), ok, conexiones, bytes, primero, ultimo)
		if ok < objetosPagina+1 {
			fallos++
			if html.Error != "" {
				fmt.Printf("     html: %s: %v\n", html.Error, html.Err)
			}
			for _, o := range res {
				if o.r.Error != "" {
					fmt.Printf("     %s: %s: %v\n", o.nombre, o.r.Error, o.r.Err)
					break
				}
			}
		} else {
			totales = append(totales, total)
		}
		if w != nil {
			fila := func(nombre string, r cliente.Resultado) {
				w.Write([]string{strconv.Itoa(rep), *perfil, *proto, nombre, strconv.Itoa(r.Estado), r.Error,
					strconv.FormatFloat(ms(r.Fin.Sub(ini)), 'f', 3, 64), strconv.FormatInt(r.Bytes, 10)})
			}
			fila("index.html", html)
			for _, o := range res {
				if o.nombre != "" {
					fila(o.nombre, o.r)
				}
			}
		}
	}
	if len(totales) > 0 {
		sort.Float64s(totales)
		fmt.Printf("página completa: %d de %d repeticiones; total_ms mín %.1f  mediana %.1f  máx %.1f\n",
			len(totales), *reps, totales[0], totales[len(totales)/2], totales[len(totales)-1])
	}
	if fallos > 0 {
		return fmt.Errorf("%d repeticiones sin los 31 objetos", fallos)
	}
	return nil
}
