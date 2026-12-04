// Package cliente hace peticiones HTTPS y mide cuánto tarda cada capa.
//
//	DNS (aplicación, UDP/53) → TCP (transporte) → TLS → primer byte (HTTP) → transferencia
package cliente

import (
	"context"
	"crypto/tls"
	"crypto/x509"
	"errors"
	"fmt"
	"io"
	"net"
	"net/http"
	"net/http/httptrace"
	"os"
	"strings"
	"sync"
	"sync/atomic"
	"time"

	"github.com/quic-go/quic-go/http3"

	"g2.lab/chaski/internal/medida"
)

// Version se muestra en el User-Agent.
const Version = "f05"

// Opciones del cliente (vienen del escenario o de los flags de probe).
type Opciones struct {
	Proto           string         // "h1", "h2" o "h3"
	Conexion        string         // "nueva", "reutilizar" o "por-usuario"
	Cierre          string         // con "nueva": "cliente" (CHASKI cierra primero) o "servidor"
	Usuarios        int            // con "por-usuario": cuántos usuarios, cada uno con sus conexiones
	DNS             string         // servidor DNS propio, p. ej. 10.30.0.53:53 ("" = el del sistema)
	CA              string         // archivo PEM con la CA del laboratorio
	RaicesCA        *x509.CertPool // alternativa a CA (la usan las pruebas)
	Keylog          io.Writer      // si no es nil, se escriben las claves TLS (Wireshark)
	Timeout         time.Duration  // tiempo máximo de toda la petición
	TimeoutConexion time.Duration  // tiempo máximo para TCP y para TLS
	MaxConexiones   int            // solo h1/h2: tope de conexiones TCP por host (0 = sin tope); la página h1 usa 6
}

// Resultado de una petición. Las fases que no ocurrieron (conexión reutilizada) valen 0.
type Resultado struct {
	Estado      int    // código HTTP (0 si no hubo respuesta)
	Proto       string // protocolo negociado: "HTTP/1.1" o "HTTP/2.0"
	Error       string // clase de error (medida.Err*), "" si salió bien
	Err         error  // error original (para mostrarlo en probe)
	DNS, TCP    time.Duration
	TLS         time.Duration
	PrimerByte  time.Duration // desde que hay conexión hasta el primer byte de la respuesta
	Transf      time.Duration // desde el primer byte hasta el último
	Fin         time.Time     // cuando se leyó el último byte (o cuando falló)
	Bytes       int64         // bytes del cuerpo
	Reutilizada bool
}

// Cliente HTTP con transportes según el modo de conexión.
type Cliente struct {
	op       Opciones
	tlsConf  *tls.Config
	resolver *net.Resolver
	comun    *http.Transport   // modo reutilizar
	usuarios []*http.Transport // modo por-usuario

	comunH3    *http3.Transport   // h3, modo reutilizar
	usuariosH3 []*http3.Transport // h3, modo por-usuario

	nConexiones atomic.Int64 // conexiones nuevas abiertas (TCP o QUIC)
}

// Conexiones dice cuántas conexiones nuevas abrió este cliente (TCP en h1/h2, QUIC en h3).
func (c *Cliente) Conexiones() int64 { return c.nConexiones.Load() }

// Nuevo prepara el cliente.
func Nuevo(op Opciones) (*Cliente, error) {
	if op.Proto != "h1" && op.Proto != "h2" && op.Proto != "h3" {
		return nil, fmt.Errorf("proto %q: usa h1, h2 o h3", op.Proto)
	}
	raices := op.RaicesCA
	if raices == nil && op.CA != "" {
		pem, err := os.ReadFile(op.CA)
		if err != nil {
			return nil, fmt.Errorf("leer CA: %w", err)
		}
		raices = x509.NewCertPool()
		if !raices.AppendCertsFromPEM(pem) {
			return nil, fmt.Errorf("la CA %s no tiene certificados PEM", op.CA)
		}
	}
	c := &Cliente{op: op, tlsConf: &tls.Config{
		RootCAs:      raices,
		MinVersion:   tls.VersionTLS13,
		KeyLogWriter: op.Keylog,
		// Sin ClientSessionCache: cada conexión nueva hace el handshake completo (1 RTT).
	}}
	if op.DNS != "" {
		// Resolver propio: la consulta sale por el router emulado hacia CoreDNS,
		// en vez de ir al DNS interno de Docker (127.0.0.11), que no pasa por el router.
		c.resolver = &net.Resolver{
			PreferGo: true,
			Dial: func(ctx context.Context, red, _ string) (net.Conn, error) {
				var d net.Dialer
				return d.DialContext(ctx, red, op.DNS)
			},
		}
	}
	switch op.Conexion {
	case "reutilizar":
		if op.Proto == "h3" {
			c.comunH3 = c.transporteH3()
		} else {
			c.comun = c.transporte(nil)
		}
	case "por-usuario":
		if op.Usuarios < 1 {
			return nil, errors.New("por-usuario necesita usuarios >= 1")
		}
		for i := 0; i < op.Usuarios; i++ {
			if op.Proto == "h3" {
				c.usuariosH3 = append(c.usuariosH3, c.transporteH3())
			} else {
				c.usuarios = append(c.usuarios, c.transporte(nil))
			}
		}
	case "nueva":
		if op.Cierre != "cliente" && op.Cierre != "servidor" {
			return nil, fmt.Errorf("cierre %q: usa cliente o servidor", op.Cierre)
		}
	default:
		return nil, fmt.Errorf("conexion %q: usa nueva, reutilizar o por-usuario", op.Conexion)
	}
	return c, nil
}

// transporte crea un http.Transport que solo habla el protocolo pedido.
// Si guarda no es nil, allí queda el socket para poder cerrarlo desde el cliente.
func (c *Cliente) transporte(guarda *socketGuardado) *http.Transport {
	var p http.Protocols // Go ≥ 1.24: se elige exactamente qué protocolos ofrecer en ALPN
	if c.op.Proto == "h1" {
		p.SetHTTP1(true)
	} else {
		p.SetHTTP2(true)
	}
	marcador := &net.Dialer{Timeout: c.op.TimeoutConexion, Resolver: c.resolver}
	return &http.Transport{
		Protocols:         &p,
		ForceAttemptHTTP2: c.op.Proto == "h2",
		TLSClientConfig:   c.tlsConf.Clone(),
		DialContext: func(ctx context.Context, _, dir string) (net.Conn, error) {
			c.nConexiones.Add(1)
			host, puerto, err := net.SplitHostPort(dir)
			if err != nil {
				return nil, err
			}
			// "tcp4": solo se pide el registro A (una consulta DNS, no dos).
			conn, err := marcador.DialContext(ctx, "tcp4", net.JoinHostPort(fqdn(host), puerto))
			if err != nil {
				return nil, err
			}
			if guarda != nil && c.op.Cierre == "servidor" {
				conn = &esperaFIN{Conn: conn, g: guarda, espera: c.op.TimeoutConexion}
			}
			if guarda != nil {
				guarda.poner(conn)
			}
			return conn, nil
		},
		TLSHandshakeTimeout: c.op.TimeoutConexion,
		MaxIdleConnsPerHost: 10000,
		IdleConnTimeout:     90 * time.Second,
		MaxConnsPerHost:     c.op.MaxConexiones,
		DisableCompression:  true, // se mide el tamaño real de lo que viaja
		// Cierre por el servidor: Go envía "Connection: close" y nginx cierra primero
		// (el TIME_WAIT queda en el servidor; ver esperaFIN).
		DisableKeepAlives: c.op.Conexion == "nueva" && c.op.Cierre == "servidor",
	}
}

// fqdn agrega el punto final a un nombre ("tienda.g2.lab" → "tienda.g2.lab."):
// así el resolver no prueba los dominios de búsqueda de /etc/resolv.conf.
func fqdn(host string) string {
	if net.ParseIP(host) != nil || strings.HasSuffix(host, ".") {
		return host
	}
	return host + "."
}

// Hacer envía un GET y lee el cuerpo completo. usuario solo importa en "por-usuario".
func (c *Cliente) Hacer(ctx context.Context, url string, usuario int) Resultado {
	var r Resultado
	var rt http.RoundTripper
	var cerrar func()
	var g *socketGuardado
	if c.op.Proto == "h3" {
		rt, cerrar = c.elegirH3(usuario)
	} else {
		var tr *http.Transport
		tr, g = c.elegir(usuario)
		rt = tr
		if g != nil {
			cerrar = func() { g.cerrar(); tr.CloseIdleConnections() }
		}
	}
	if cerrar != nil {
		defer cerrar()
	}
	m := &marcas{sinTCP: c.op.Proto == "h3"}
	if g != nil && c.op.Cierre == "servidor" {
		m.alPrimerByte = g.silenciar // desde aquí el cliente ya no escribe nada
	}
	ctx = context.WithValue(httptrace.WithClientTrace(ctx, m.traza()), claveMarcas{}, m)
	if c.op.Timeout > 0 {
		var cancelar context.CancelFunc
		ctx, cancelar = context.WithTimeout(ctx, c.op.Timeout)
		defer cancelar()
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, url, nil)
	if err != nil {
		r.Err, r.Error, r.Fin = err, medida.ErrOtro, time.Now()
		return r
	}
	req.Header.Set("User-Agent", "chaski/"+Version)

	ini := time.Now()
	resp, err := rt.RoundTrip(req)
	if c.op.Proto == "h3" {
		m.siVacio(&m.conexion, ini) // conexión ya abierta (reutilizada): el primer byte cuenta desde el envío
	}
	if err != nil {
		r.Fin = time.Now()
		m.copiar(&r, r.Fin)
		r.Err, r.Error = err, medida.Clasificar(err, m.conectado(), 0)
		return r
	}
	r.Estado, r.Proto = resp.StatusCode, resp.Proto
	// Leer SIEMPRE todo el cuerpo: si se cierra con datos sin leer, el kernel envía RST
	// y además el tiempo de transferencia sería falso.
	r.Bytes, err = io.Copy(io.Discard, resp.Body)
	resp.Body.Close()
	r.Fin = time.Now()
	if cerrar != nil {
		cerrar() // cierre activo desde CHASKI: el FIN sale primero del cliente
	}
	m.copiar(&r, r.Fin)

	switch {
	case err != nil:
		r.Err, r.Error = err, medida.Clasificar(err, true, 0)
	case !protoCorrecto(c.op.Proto, resp):
		r.Err = fmt.Errorf("se pidió %s y se negoció %s", c.op.Proto, resp.Proto)
		r.Error = medida.ErrOtro
	default:
		r.Error = medida.Clasificar(nil, true, r.Estado)
	}
	return r
}

func protoCorrecto(pedido string, resp *http.Response) bool {
	return (pedido == "h1" && resp.ProtoMajor == 1) || (pedido == "h2" && resp.ProtoMajor == 2) ||
		(pedido == "h3" && resp.ProtoMajor == 3)
}

// elegir devuelve el transporte según el modo y, en "nueva", dónde queda guardado su socket.
func (c *Cliente) elegir(usuario int) (*http.Transport, *socketGuardado) {
	switch c.op.Conexion {
	case "nueva":
		g := &socketGuardado{}
		return c.transporte(g), g
	case "por-usuario":
		return c.usuarios[usuario%len(c.usuarios)], nil
	default:
		return c.comun, nil
	}
}

// Cerrar libera las conexiones abiertas.
func (c *Cliente) Cerrar() {
	if c.comun != nil {
		c.comun.CloseIdleConnections()
	}
	if c.comunH3 != nil {
		c.comunH3.Close()
	}
	for _, t := range c.usuariosH3 {
		t.Close()
	}
	for _, t := range c.usuarios {
		t.CloseIdleConnections()
	}
}

// socketGuardado guarda el socket TCP de una petición del modo "nueva".
type socketGuardado struct {
	mu       sync.Mutex
	conn     net.Conn
	silencio bool // cierre servidor: ya llegó la respuesta, no se escribe nada más
}

func (g *socketGuardado) silenciar() { g.mu.Lock(); g.silencio = true; g.mu.Unlock() }
func (g *socketGuardado) silenciado() bool {
	g.mu.Lock()
	defer g.mu.Unlock()
	return g.silencio
}

// esperaFIN se usa con "cierre: servidor". Problema medido en F04: nginx envía la respuesta
// y su FIN y cierra el socket; si después el cliente le envía el close_notify de TLS, el kernel
// del servidor responde RST (llegan datos a un socket cerrado) y su TIME_WAIT desaparece.
// Solución: tras la respuesta no se escribe nada y, al cerrar, primero se lee hasta el FIN.
type esperaFIN struct {
	net.Conn
	g      *socketGuardado
	espera time.Duration
}

func (c *esperaFIN) Write(p []byte) (int, error) {
	if c.g.silenciado() {
		return len(p), nil // se descarta (es el close_notify)
	}
	return c.Conn.Write(p)
}

func (c *esperaFIN) Close() error {
	c.Conn.SetReadDeadline(time.Now().Add(c.espera))
	io.Copy(io.Discard, c.Conn) // close_notify del servidor y su FIN (EOF)
	return c.Conn.Close()
}

func (g *socketGuardado) poner(c net.Conn) { g.mu.Lock(); g.conn = c; g.mu.Unlock() }
func (g *socketGuardado) cerrar() {
	g.mu.Lock()
	c := g.conn
	g.conn = nil
	g.mu.Unlock() // se suelta antes: Close puede esperar el FIN del servidor
	if c != nil {
		c.Close()
	}
}
