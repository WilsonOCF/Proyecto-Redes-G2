package main

import (
	"context"
	"errors"
	"flag"
	"fmt"
	"io"
	"os"
	"text/tabwriter"
	"time"

	"g2.lab/chaski/internal/cliente"
)

// probe hace N peticiones, cada una por una conexión nueva, y muestra el tiempo de cada capa.
func probe(args []string) error {
	fs := flag.NewFlagSet("probe", flag.ExitOnError)
	proto := fs.String("proto", "h1", "h1 | h2 | h3")
	url := fs.String("url", "https://tienda.g2.lab/healthz", "URL a pedir")
	repetir := fs.Int("repetir", 1, "cuántas peticiones (cada una con conexión nueva)")
	dns := fs.String("dns", entorno("CHASKI_DNS", "10.30.0.53:53"), "servidor DNS")
	ca := fs.String("ca", entorno("CHASKI_CA", "/certs/ca.crt"), "CA del laboratorio")
	keylog := fs.String("keylog", "", "archivo de claves TLS para Wireshark")
	timeout := fs.Duration("timeout", 10*time.Second, "tiempo máximo por petición")
	fs.Parse(args)

	kl, err := abrirKeylog(*keylog)
	if err != nil {
		return err
	}
	var klw io.Writer
	if kl != nil {
		defer kl.Close()
		klw = kl
	}
	cli, err := cliente.Nuevo(cliente.Opciones{
		Proto: *proto, Conexion: "nueva", Cierre: "cliente", DNS: *dns, CA: *ca,
		Keylog: klw, Timeout: *timeout, TimeoutConexion: *timeout,
	})
	if err != nil {
		return err
	}

	fmt.Printf("CHASKI probe  %s  pedido=%s  dns=%s\n", *url, *proto, *dns)
	fmt.Println("capa TCP/IP:   aplicación(UDP)  transporte       (TLS)    aplicación(HTTP)")
	cabTCP, cabTLS := "TCP ms", "TLS ms"
	if *proto == "h3" {
		cabTCP, cabTLS = "TCP ms", "QUIC ms" // QUIC = transporte + TLS en un solo handshake
		fmt.Println("h3: no hay fase TCP (UDP 443); «QUIC ms» = handshake QUIC con TLS 1.3 incluido")
	}
	tw := tabwriter.NewWriter(os.Stdout, 0, 0, 2, ' ', tabwriter.AlignRight)
	fmt.Fprintln(tw, "#\tDNS ms\t"+cabTCP+"\t"+cabTLS+"\t1er byte ms\ttransf ms\ttotal ms\testado\tnegociado\tbytes\terror\t")
	var fallos error
	for i := 1; i <= *repetir; i++ {
		inicio := time.Now()
		r := cli.Hacer(context.Background(), *url, 0)
		total := r.Fin.Sub(inicio)
		fmt.Fprintf(tw, "%d\t%.1f\t%.1f\t%.1f\t%.1f\t%.1f\t%.1f\t%d\t%s\t%d\t%s\t\n", i,
			ms(r.DNS), ms(r.TCP), ms(r.TLS), ms(r.PrimerByte), ms(r.Transf), ms(total),
			r.Estado, r.Proto, r.Bytes, r.Error)
		if r.Error != "" {
			fallos = errors.Join(fallos, fmt.Errorf("petición %d: %s (estado %d): %v", i, r.Error, r.Estado, r.Err))
		}
	}
	tw.Flush()
	cli.Cerrar()
	return fallos // probe falla si el protocolo negociado no es el pedido o hubo error
}

func ms(d time.Duration) float64 { return float64(d.Microseconds()) / 1000 }
