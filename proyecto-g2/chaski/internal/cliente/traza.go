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
	sinTCP               bool   // h3: http3 avisa ConnectStart/Done sin abrir TCP; no es una fase real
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

// siVacio pone la hora solo si todavía no tenía una.
func (m *marcas) siVacio(t *time.Time, hora time.Time) {
	m.mu.Lock()
	defer m.mu.Unlock()
	if t.IsZero() {
		*t = hora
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
	r.DNS = fase(m.dnsIni, m.dnsFin, fin)
	if !m.sinTCP {
		r.TCP = fase(m.tcpIni, m.tcpFin, fin)
	}
	r.TLS = fase(m.tlsIni, m.tlsFin, fin)
	r.PrimerByte = fase(m.conexion, m.primerByte, fin)
	r.Transf = entre(m.primerByte, fin)
	r.Reutilizada = m.reutilizada
	if m.sinTCP { // h3: http3 no avisa GotConn; si no hubo handshake QUIC, la conexión era vieja
		r.Reutilizada = m.tlsIni.IsZero()
	}
}

// fase: duración de una fase. Si empezó y nunca terminó (la petición falló en medio),
// cuenta hasta el fallo; así un SYN sin respuesta muestra ≈2 s en TCP y no 0.
func fase(ini, finFase, fallo time.Time) time.Duration {
	if !ini.IsZero() && finFase.IsZero() {
		return entre(ini, fallo)
	}
	return entre(ini, finFase)
}

func entre(a, b time.Time) time.Duration {
	if a.IsZero() || b.IsZero() || b.Before(a) {
		return 0
	}
	return b.Sub(a)
}
