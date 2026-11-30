// Package control define los mensajes entre chaski-ctl y los agentes (JSON sobre HTTP en net-mgmt).
package control

import (
	"github.com/HdrHistogram/hdrhistogram-go"

	"g2.lab/chaski/internal/medida"
)

// Puerto de la API de control de cada agente (las métricas van en :9100).
const PuertoAPI = "7000"

// Estado de un agente: libre → corriendo → terminado | error (y de nuevo libre al iniciar otro).
type Estado struct {
	Estado    string  `json:"estado"`
	Perfil    string  `json:"perfil"`
	Escenario string  `json:"escenario,omitempty"`
	InicioMS  int64   `json:"inicio_unix_ms,omitempty"`
	Salida    string  `json:"salida,omitempty"`
	Error     string  `json:"error,omitempty"`
	EnVuelo   float64 `json:"en_vuelo"`
}

// ResumenMin son los campos del JSON de `chaski run` que el controlador necesita.
type ResumenMin struct {
	Escenario    string         `json:"escenario"`
	Perfil       string         `json:"perfil"`
	Proto        string         `json:"proto"`
	Filas        int            `json:"filas_csv"`
	Correctas    int            `json:"correctas"`
	Errores      map[string]int `json:"errores"`
	Estados      map[string]int `json:"estados_http"`
	DuracionS    float64        `json:"duracion_real_s"`
	TasaRealPS   float64        `json:"tasa_real_pet_s"`
	LatenciaPlan medida.Resumen `json:"latencia_desde_plan"`
}

// Resultado que devuelve GET /resultado.
type Resultado struct {
	Perfil     string                 `json:"perfil"`
	Salida     string                 `json:"salida"`
	Resumen    ResumenMin             `json:"resumen"`
	Histograma *hdrhistogram.Snapshot `json:"histograma_plan"`
}
