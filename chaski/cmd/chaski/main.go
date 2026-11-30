// chaski: generador de tráfico web del grupo G2.
//
//	chaski probe --proto h1|h2|h3 --url https://tienda.g2.lab/healthz [--repetir N] [--keylog archivo]
//	chaski run --escenario /escenarios/constante-100.yaml [--salida prefijo] [--keylog archivo]
package main

import (
	"fmt"
	"io"
	"os"
)

func main() {
	if len(os.Args) < 2 {
		ayuda(os.Stderr)
		os.Exit(2)
	}
	var err error
	switch os.Args[1] {
	case "probe":
		err = probe(os.Args[2:])
	case "pagina":
		err = pagina(os.Args[2:])
	case "run":
		err = run(os.Args[2:])
	case "agente":
		err = cmdAgente(os.Args[2:])
	case "-h", "--help", "ayuda":
		ayuda(os.Stdout)
		return
	default:
		ayuda(os.Stderr)
		os.Exit(2)
	}
	if err != nil {
		fmt.Fprintln(os.Stderr, "chaski:", err)
		os.Exit(1)
	}
}

func ayuda(w io.Writer) {
	fmt.Fprintln(w, `uso:
  chaski probe --proto h1|h2|h3 --url URL [--repetir N] [--conexion nueva|reutilizar] [--csv archivo] [--dns IP:53] [--ca archivo] [--keylog archivo]
  chaski run --escenario archivo.yaml [--salida prefijo] [--keylog archivo]
  chaski agente [--escucha IP]   (control + métricas, solo en net-mgmt)
  chaski pagina --proto h1|h2|h3 [--reps N] [--salida prefijo] [--perfil nombre]`)
}

// abrirKeylog abre (o crea) el archivo de claves TLS. "" = sin keylog.
func abrirKeylog(ruta string) (io.WriteCloser, error) {
	if ruta == "" {
		return nil, nil
	}
	return os.OpenFile(ruta, os.O_CREATE|os.O_WRONLY|os.O_APPEND, 0o600)
}

// entorno devuelve la variable de entorno o el valor por defecto.
func entorno(nombre, defecto string) string {
	if v := os.Getenv(nombre); v != "" {
		return v
	}
	return defecto
}
