package medida

import (
	"context"
	"crypto/tls"
	"crypto/x509"
	"errors"
	"fmt"
	"math"
	"net"
	"net/url"
	"os"
	"syscall"
	"testing"
	"time"
)

// Error como lo devuelve net/http: url.Error → net.OpError → os.SyscallError → errno.
func errSys(op string, errno error) error {
	return &url.Error{Op: "Get", URL: "https://tienda.g2.lab/", Err: &net.OpError{
		Op: op, Net: "tcp", Err: os.NewSyscallError(op, errno)}}
}

// timeoutDeRed imita el i/o timeout de un socket.
type timeoutDeRed struct{}

func (timeoutDeRed) Error() string   { return "i/o timeout" }
func (timeoutDeRed) Timeout() bool   { return true }
func (timeoutDeRed) Temporary() bool { return true }

func TestClasificar(t *testing.T) {
	casos := []struct {
		nombre    string
		err       error
		conectado bool
		estado    int
		quiero    string
	}{
		{"ok 200", nil, true, 200, ""},
		{"redirección", nil, true, 301, ""},
		{"429", nil, true, 429, ErrHTTP429},
		{"503", nil, true, 503, ErrHTTP5xx},
		{"404", nil, true, 404, ErrOtro},
		{"dns", &url.Error{Err: &net.OpError{Op: "dial", Err: &net.DNSError{Err: "no such host", Name: "x."}}}, false, 0, ErrDNS},
		{"dns con timeout", &net.DNSError{Err: "timeout", IsTimeout: true}, false, 0, ErrDNS},
		{"sin puertos", errSys("dial", syscall.EADDRNOTAVAIL), false, 0, ErrSinPuertos},
		{"rechazada", errSys("dial", syscall.ECONNREFUSED), false, 0, ErrRechazada},
		{"reset", errSys("read", syscall.ECONNRESET), true, 0, ErrReset},
		{"tubería rota", errSys("write", syscall.EPIPE), true, 0, ErrReset},
		{"timeout al conectar", &net.OpError{Op: "dial", Err: timeoutDeRed{}}, false, 0, ErrTimeoutConexion},
		{"timeout de respuesta", fmt.Errorf("Get: %w", context.DeadlineExceeded), true, 0, ErrTimeoutRespuesta},
		{"deadline sin conectar", fmt.Errorf("Get: %w", context.DeadlineExceeded), false, 0, ErrTimeoutConexion},
		{"alerta tls", fmt.Errorf("remote error: %w", tls.AlertError(40)), false, 0, ErrTLS},
		{"ca desconocida", &tls.CertificateVerificationError{Err: x509.UnknownAuthorityError{}}, false, 0, ErrTLS},
		{"handshake timeout", errors.New("net/http: TLS handshake timeout"), false, 0, ErrTLS},
		{"otro", errors.New("algo raro"), true, 0, ErrOtro},
	}
	for _, c := range casos {
		if got := Clasificar(c.err, c.conectado, c.estado); got != c.quiero {
			t.Errorf("%s: obtuve %q, quería %q", c.nombre, got, c.quiero)
		}
	}
}

func TestFusionarNoPromedia(t *testing.T) {
	// Agente A: 990 peticiones de 10 ms y 10 de 1000 ms. Agente B: 1000 de 20 ms.
	a, b, todo := NuevoHistograma(), NuevoHistograma(), NuevoHistograma()
	for i := 0; i < 990; i++ {
		a.Registrar(10 * time.Millisecond)
		todo.Registrar(10 * time.Millisecond)
	}
	for i := 0; i < 10; i++ {
		a.Registrar(time.Second)
		todo.Registrar(time.Second)
	}
	for i := 0; i < 1000; i++ {
		b.Registrar(20 * time.Millisecond)
		todo.Registrar(20 * time.Millisecond)
	}
	promedioP99 := (a.Percentil(99) + b.Percentil(99)) / 2

	f := NuevoHistograma()
	f.Fusionar(a)
	f.Fusionar(b)
	if f.Total() != 2000 {
		t.Fatalf("total fusionado = %d, quería 2000", f.Total())
	}
	for _, p := range []float64{50, 90, 99, 99.9, 100} {
		if f.Percentil(p) != todo.Percentil(p) {
			t.Errorf("p%v fusionado %.3f ≠ p%v de todos los datos %.3f", p, f.Percentil(p), p, todo.Percentil(p))
		}
	}
	// p99 real ≈ 20 ms; promediar p99 da ≈ 15 ms: un número que nadie midió.
	if math.Abs(f.Percentil(99)-20) > 0.1 || math.Abs(promedioP99-15) > 0.1 {
		t.Errorf("p99 fusionado %.3f (esperaba ≈20), promedio de p99 %.3f (esperaba ≈15)", f.Percentil(99), promedioP99)
	}
}

func TestRegistrarRecortaSinPerder(t *testing.T) {
	h := NuevoHistograma()
	h.Registrar(0)
	h.Registrar(10 * time.Minute) // más que el máximo de 120 s
	if h.Total() != 2 {
		t.Fatalf("total = %d, quería 2", h.Total())
	}
	if r := h.Resumir(); r.Max < 119_000 || r.Max > 121_000 {
		t.Errorf("máximo recortado = %.0f ms, quería ≈120000", r.Max)
	}
}
