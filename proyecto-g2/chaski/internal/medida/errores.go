package medida

import (
	"context"
	"crypto/tls"
	"crypto/x509"
	"errors"
	"net"
	"os"
	"strings"
	"syscall"
)

// Clases de error. Cada una apunta a una capa distinta:
//
//	dns                → aplicación (UDP/53) antes de conectar
//	timeout_conexion   → transporte: el SYN no tuvo respuesta a tiempo
//	rechazada          → transporte: llegó un RST al SYN (nadie escucha / backlog lleno)
//	sin_puertos        → transporte del cliente: no quedan puertos locales (EADDRNOTAVAIL)
//	reset              → transporte: RST con la conexión ya abierta
//	timeout_respuesta  → conectado, pero la respuesta no llegó a tiempo
//	tls                → error del handshake o del certificado
//	http_429 / http_5xx → aplicación: el servidor respondió, pero con error
//	otro               → todo lo demás (se revisa a mano)
const (
	ErrDNS              = "dns"
	ErrTimeoutConexion  = "timeout_conexion"
	ErrRechazada        = "rechazada"
	ErrSinPuertos       = "sin_puertos"
	ErrReset            = "reset"
	ErrTimeoutRespuesta = "timeout_respuesta"
	ErrTLS              = "tls"
	ErrHTTP429          = "http_429"
	ErrHTTP5xx          = "http_5xx"
	ErrOtro             = "otro"
)

// Clasificar devuelve la clase de error ("" si todo salió bien).
//   - err: error de Go (nil si hubo respuesta HTTP completa).
//   - conectado: true si ya se tenía la conexión (sirve para separar los dos timeouts).
//   - estado: código HTTP (0 si no hubo respuesta).
//
// El orden importa: un error de DNS también puede ser un timeout, y debe contar como DNS.
func Clasificar(err error, conectado bool, estado int) string {
	if err == nil {
		switch {
		case estado == 429:
			return ErrHTTP429
		case estado >= 500:
			return ErrHTTP5xx
		case estado >= 400 || estado == 0:
			return ErrOtro
		default:
			return ""
		}
	}
	var errDNS *net.DNSError
	switch {
	case errors.As(err, &errDNS):
		return ErrDNS
	case errors.Is(err, syscall.EADDRNOTAVAIL):
		return ErrSinPuertos
	case errors.Is(err, syscall.ECONNREFUSED):
		return ErrRechazada
	case errors.Is(err, syscall.ECONNRESET), errors.Is(err, syscall.EPIPE):
		return ErrReset
	case esTLS(err):
		return ErrTLS
	case esTimeout(err):
		if conectado {
			return ErrTimeoutRespuesta
		}
		return ErrTimeoutConexion
	}
	return ErrOtro
}

func esTLS(err error) bool {
	var (
		cabecera  tls.RecordHeaderError
		alerta    tls.AlertError
		verif     *tls.CertificateVerificationError
		autoridad x509.UnknownAuthorityError
		nombre    x509.HostnameError
		invalido  x509.CertificateInvalidError
	)
	if errors.As(err, &cabecera) || errors.As(err, &alerta) || errors.As(err, &verif) ||
		errors.As(err, &autoridad) || errors.As(err, &nombre) || errors.As(err, &invalido) {
		return true
	}
	// net/http no exporta estos tipos; se reconocen por el texto.
	m := err.Error()
	return strings.Contains(m, "TLS handshake timeout") || strings.Contains(m, "tls: ") ||
		strings.Contains(m, "CRYPTO_ERROR") // QUIC: fallo del TLS dentro del handshake
}

func esTimeout(err error) bool {
	if errors.Is(err, context.DeadlineExceeded) || errors.Is(err, os.ErrDeadlineExceeded) {
		return true
	}
	var ne net.Error
	return errors.As(err, &ne) && ne.Timeout()
}
