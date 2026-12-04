package cliente

import (
	"context"
	"crypto/x509"
	"net"
	"net/http"
	"net/http/httptest"
	"sync/atomic"
	"testing"
	"time"

	"g2.lab/chaski/internal/medida"
)

// servidor de prueba TLS que cuenta conexiones nuevas y peticiones con "Connection: close".
type servidor struct {
	*httptest.Server
	nuevas, conClose atomic.Int64
}

func nuevoServidor(t *testing.T, h2 bool, estado int) *servidor {
	s := &servidor{}
	s.Server = httptest.NewUnstartedServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Close {
			s.conClose.Add(1)
		}
		w.WriteHeader(estado)
		w.Write(make([]byte, 5000))
	}))
	s.Config.ConnState = func(_ net.Conn, st http.ConnState) {
		if st == http.StateNew {
			s.nuevas.Add(1)
		}
	}
	s.EnableHTTP2 = h2
	s.StartTLS()
	t.Cleanup(s.Close)
	return s
}

func (s *servidor) raices() *x509.CertPool {
	p := x509.NewCertPool()
	p.AddCert(s.Certificate())
	return p
}

func nuevoCliente(t *testing.T, s *servidor, op Opciones) *Cliente {
	op.RaicesCA = s.raices()
	op.Timeout, op.TimeoutConexion = 5*time.Second, 2*time.Second
	c, err := Nuevo(op)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(c.Cerrar)
	return c
}

func TestProtocoloYReutilizar(t *testing.T) {
	for _, caso := range []struct{ proto, quiero string }{{"h1", "HTTP/1.1"}, {"h2", "HTTP/2.0"}} {
		s := nuevoServidor(t, true, 200) // el servidor ofrece h2 y http/1.1: manda lo que pide el cliente
		c := nuevoCliente(t, s, Opciones{Proto: caso.proto, Conexion: "reutilizar"})
		for i := 0; i < 5; i++ {
			r := c.Hacer(context.Background(), s.URL+"/", 0)
			if r.Error != "" || r.Proto != caso.quiero || r.Bytes != 5000 {
				t.Fatalf("%s: %+v", caso.proto, r)
			}
			if (i == 0) == r.Reutilizada {
				t.Errorf("%s petición %d: reutilizada=%v", caso.proto, i, r.Reutilizada)
			}
			if i == 0 && (r.TCP <= 0 || r.TLS <= 0) {
				t.Errorf("%s: la primera debe medir TCP y TLS: %+v", caso.proto, r)
			}
			if i > 0 && (r.TCP != 0 || r.TLS != 0) {
				t.Errorf("%s: reutilizada no debe medir TCP/TLS: %+v", caso.proto, r)
			}
		}
		if n := s.nuevas.Load(); n != 1 {
			t.Errorf("%s reutilizar abrió %d conexiones, quería 1", caso.proto, n)
		}
	}
}

func TestNuevaCierreClienteYServidor(t *testing.T) {
	for _, caso := range []struct {
		cierre   string
		conClose int64
	}{{"cliente", 0}, {"servidor", 3}} {
		s := nuevoServidor(t, false, 200)
		c := nuevoCliente(t, s, Opciones{Proto: "h1", Conexion: "nueva", Cierre: caso.cierre})
		for i := 0; i < 3; i++ {
			if r := c.Hacer(context.Background(), s.URL+"/", 0); r.Error != "" || r.Reutilizada {
				t.Fatalf("cierre %s: %+v", caso.cierre, r)
			}
		}
		if n := s.nuevas.Load(); n != 3 {
			t.Errorf("cierre %s: %d conexiones, quería 3", caso.cierre, n)
		}
		// cierre cliente: la petición va con keep-alive (el servidor no cierra) y cierra CHASKI.
		// cierre servidor: va con "Connection: close" y cierra el servidor.
		if n := s.conClose.Load(); n != caso.conClose {
			t.Errorf("cierre %s: %d peticiones con Connection: close, quería %d", caso.cierre, n, caso.conClose)
		}
	}
}

func TestPorUsuario(t *testing.T) {
	s := nuevoServidor(t, false, 200)
	c := nuevoCliente(t, s, Opciones{Proto: "h1", Conexion: "por-usuario", Usuarios: 2})
	for i := 0; i < 6; i++ {
		if r := c.Hacer(context.Background(), s.URL+"/", i); r.Error != "" {
			t.Fatal(r.Err)
		}
	}
	if n := s.nuevas.Load(); n != 2 {
		t.Errorf("2 usuarios abrieron %d conexiones, quería 2", n)
	}
}

func TestErrores(t *testing.T) {
	s := nuevoServidor(t, false, 503)
	c := nuevoCliente(t, s, Opciones{Proto: "h1", Conexion: "reutilizar"})
	if r := c.Hacer(context.Background(), s.URL+"/", 0); r.Error != medida.ErrHTTP5xx {
		t.Errorf("503 clasificado como %q", r.Error)
	}

	// Puerto cerrado: el kernel responde RST al SYN.
	l, _ := net.Listen("tcp4", "127.0.0.1:0")
	dir := l.Addr().String()
	l.Close()
	if r := c.Hacer(context.Background(), "https://"+dir+"/", 0); r.Error != medida.ErrRechazada {
		t.Errorf("puerto cerrado clasificado como %q (%v)", r.Error, r.Err)
	}

	// Servidor sin h2 y cliente que solo acepta h2: no se acepta en silencio un HTTP/1.1.
	s1 := nuevoServidor(t, false, 200)
	c2 := nuevoCliente(t, s1, Opciones{Proto: "h2", Conexion: "reutilizar"})
	if r := c2.Hacer(context.Background(), s1.URL+"/", 0); r.Error == "" {
		t.Errorf("se pidió h2 y se aceptó %s", r.Proto)
	}
}

func TestFQDN(t *testing.T) {
	casos := map[string]string{"tienda.g2.lab": "tienda.g2.lab.", "tienda.g2.lab.": "tienda.g2.lab.", "10.30.0.80": "10.30.0.80"}
	for en, quiero := range casos {
		if got := fqdn(en); got != quiero {
			t.Errorf("fqdn(%q) = %q, quería %q", en, got, quiero)
		}
	}
}

// Una fase que empezó y no terminó (p. ej. SYN sin respuesta) cuenta hasta el fallo, no 0.
func TestFaseInterrumpida(t *testing.T) {
	t0 := time.Now()
	m := &marcas{dnsIni: t0, dnsFin: t0.Add(10 * time.Millisecond), tcpIni: t0.Add(10 * time.Millisecond)}
	var r Resultado
	m.copiar(&r, t0.Add(2*time.Second))
	if r.DNS != 10*time.Millisecond || r.TCP != 1990*time.Millisecond || r.TLS != 0 || r.PrimerByte != 0 {
		t.Errorf("DNS %v TCP %v TLS %v 1er byte %v; quería 10ms, 1.99s, 0, 0", r.DNS, r.TCP, r.TLS, r.PrimerByte)
	}
}
