package cliente

import (
	"crypto/tls"
	"net/http/httptrace"
	"sync"
	"time"
)

// marcas guarda los instantes que avisa httptrace. Lleva mutex porque Go puede
// llamar a algunos avisos (DNS, TCP) desde la goroutine que marca la conexión.
type marcas struct {
	mu                   sync.Mutex
	dnsIni, dnsFin       time.Time
	tcpIni, tcpFin       time.Time
	tlsIni, tlsFin       time.Time
	conexion, primerByte time.Time
	reutilizada          bool
	alPrimerByte         func() // opcional: se llama al llegar el primer byte
}

func (m *marcas) marcar(t *time.Time, soloPrimera bool) {
	m.mu.Lock()
	defer m.mu.Unlock()
	if soloPrimera && !t.IsZero() {
		return
	}
	*t = time.Now()
}

func (m *marcas) traza() *httptrace.ClientTrace {
	return &httptrace.ClientTrace{
		DNSStart:          func(httptrace.DNSStartInfo) { m.marcar(&m.dnsIni, true) },
		DNSDone:           func(httptrace.DNSDoneInfo) { m.marcar(&m.dnsFin, false) },
		ConnectStart:      func(_, _ string) { m.marcar(&m.tcpIni, true) },
		ConnectDone:       func(_, _ string, _ error) { m.marcar(&m.tcpFin, false) },
		TLSHandshakeStart: func() { m.marcar(&m.tlsIni, true) },
		TLSHandshakeDone:  func(tls.ConnectionState, error) { m.marcar(&m.tlsFin, false) },
		GotConn: func(info httptrace.GotConnInfo) {
			m.marcar(&m.conexion, true)
			m.mu.Lock()
			m.reutilizada = info.Reused
			m.mu.Unlock()
		},
		GotFirstResponseByte: func() {
			m.marcar(&m.primerByte, true)
			if m.alPrimerByte != nil {
				m.alPrimerByte()
			}
		},
	}
}

// conectado: ya se tenía conexión (separa timeout de conexión de timeout de respuesta).
func (m *marcas) conectado() bool {
	m.mu.Lock()
	defer m.mu.Unlock()
	return !m.conexion.IsZero()
}

// copiar pasa las duraciones de cada fase al resultado.
func (m *marcas) copiar(r *Resultado, fin time.Time) {
	m.mu.Lock()
	defer m.mu.Unlock()
	r.DNS = entre(m.dnsIni, m.dnsFin)
	r.TCP = entre(m.tcpIni, m.tcpFin)
	r.TLS = entre(m.tlsIni, m.tlsFin)
	r.PrimerByte = entre(m.conexion, m.primerByte)
	r.Transf = entre(m.primerByte, fin)
	r.Reutilizada = m.reutilizada
}

func entre(a, b time.Time) time.Duration {
	if a.IsZero() || b.IsZero() || b.Before(a) {
		return 0
	}
	return b.Sub(a)
}
