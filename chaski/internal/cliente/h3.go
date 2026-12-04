package cliente

import (
	"context"
	"crypto/tls"
	"fmt"
	"net"
	"net/http"
	"sync"
	"time"

	"github.com/quic-go/quic-go"
	"github.com/quic-go/quic-go/http3"
)

// HTTP/3 va sobre QUIC (UDP 443). QUIC junta transporte y TLS en un solo handshake (1 RTT),
// por eso no existe una fase TCP separada:
//   - Resultado.TCP queda en 0 (en el CSV, tcp_ms va vacío).
//   - Resultado.TLS guarda el handshake QUIC completo (transporte + TLS 1.3 juntos).
//
// httptrace no cubre QUIC, así que DNS y handshake se miden aquí, dentro del Dial.

type claveMarcas struct{}

// transporteH3 crea un http3.Transport que va DIRECTO a UDP 443: no espera Alt-Svc ni
// prueba TCP primero. Sin 0-RTT (no hay caché de sesiones) y con el mismo resolver y keylog.
func (c *Cliente) transporteH3() *http3.Transport {
	return &http3.Transport{
		TLSClientConfig:    c.tlsConf.Clone(),
		DisableCompression: true,
		QUICConfig: &quic.Config{
			HandshakeIdleTimeout: c.op.TimeoutConexion,
			MaxIdleTimeout:       30 * time.Second,
			// Allow0RTT queda en false: cada conexión nueva paga el handshake completo.
		},
		Dial: c.dialQUIC,
	}
}

// dialQUIC resuelve el nombre (DNS por UDP/53) y hace el handshake QUIC, midiendo cada parte.
func (c *Cliente) dialQUIC(ctx context.Context, dir string, tlsCfg *tls.Config, cfg *quic.Config) (*quic.Conn, error) {
	m, _ := ctx.Value(claveMarcas{}).(*marcas)
	host, puerto, err := net.SplitHostPort(dir)
	if err != nil {
		return nil, err
	}
	c.nConexiones.Add(1)

	res := c.resolver
	if res == nil {
		res = net.DefaultResolver
	}
	if m != nil {
		m.marcar(&m.dnsIni, true)
	}
	ips, err := res.LookupIP(ctx, "ip4", fqdn(host)) // solo registro A, igual que en H1/H2
	if m != nil {
		m.marcar(&m.dnsFin, false)
	}
	if err != nil {
		return nil, err
	}
	if len(ips) == 0 {
		return nil, fmt.Errorf("sin direcciones para %s", host)
	}

	t := tlsCfg.Clone()
	if t.ServerName == "" {
		t.ServerName = host
	}
	t.NextProtos = []string{http3.NextProtoH3}

	if m != nil {
		m.marcar(&m.tlsIni, true) // "tls" = handshake QUIC completo
	}
	conn, err := quic.DialAddr(ctx, net.JoinHostPort(ips[0].String(), puerto), t, cfg)
	if m != nil {
		m.marcar(&m.tlsFin, false)
		if err == nil {
			m.marcar(&m.conexion, true) // desde aquí cuenta el "primer byte"
		}
	}
	return conn, err
}

// cerrarUnaVez evita cerrar dos veces el mismo transporte.
func cerrarUnaVez(f func() error) func() {
	var o sync.Once
	return func() { o.Do(func() { f() }) }
}

// elegirH3 devuelve el transporte H3 según el modo y cómo cerrarlo (nil si no se cierra por petición).
func (c *Cliente) elegirH3(usuario int) (http.RoundTripper, func()) {
	switch c.op.Conexion {
	case "nueva":
		tr := c.transporteH3()
		return tr, cerrarUnaVez(tr.Close) // cierre activo: CONNECTION_CLOSE sale del cliente
	case "por-usuario":
		return c.usuariosH3[usuario%len(c.usuariosH3)], nil
	default:
		return c.comunH3, nil
	}
}
