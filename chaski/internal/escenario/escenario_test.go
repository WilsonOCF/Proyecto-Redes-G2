package escenario

import (
	"strings"
	"testing"
	"time"
)

const ejemplo = `
nombre: prueba
url: https://tienda.g2.lab
proto: h2
conexion: por-usuario
usuarios: 5
carga: { tipo: constante, tasa: 100, duracion: 30s }
rutas:
  - { ruta: /, peso: 3 }
  - { ruta: /api/productos, peso: 1 }
`

func TestLeerEjemplo(t *testing.T) {
	e, err := Leer([]byte(ejemplo))
	if err != nil {
		t.Fatal(err)
	}
	if e.Carga.Duracion.Duration != 30*time.Second || e.Usuarios != 5 || e.MaxEnVuelo != 1000 {
		t.Errorf("valores leídos mal: %+v", e)
	}
	plan, _ := e.Plan()
	if len(plan) != 3000 {
		t.Errorf("plan de %d, quería 3000", len(plan))
	}
	// Pesos 3:1 ⇒ ≈75 % de "/". Misma semilla ⇒ mismas rutas.
	rutas := e.ElegirRutas(4000)
	raiz := 0
	for _, r := range rutas {
		if r == "/" {
			raiz++
		}
	}
	if raiz < 2850 || raiz > 3150 {
		t.Errorf("%d de 4000 fueron a /, esperaba ≈3000", raiz)
	}
	otra := e.ElegirRutas(4000)
	for i := range rutas {
		if rutas[i] != otra[i] {
			t.Fatal("las rutas no se repiten con la misma semilla")
		}
	}
}

func TestEscenariosInvalidos(t *testing.T) {
	base := "url: https://tienda.g2.lab\ncarga: { tipo: constante, tasa: 1, duracion: 1s }\n"
	malos := map[string]string{
		"cierre servidor con h3":   "proto: h3\nconexion: nueva\ncierre: servidor\n",
		"protocolo raro":           "proto: spdy\n",
		"cierre servidor con h2":   "proto: h2\nconexion: nueva\ncierre: servidor\n",
		"cierre sin nueva":         "conexion: reutilizar\ncierre: cliente\n",
		"por-usuario sin usuarios": "conexion: por-usuario\n",
		"clave mal escrita":        "conexiones: nueva\n",
		"duración mala":            "timeout: diez\n",
	}
	for nombre, extra := range malos {
		if _, err := Leer([]byte(base + extra)); err == nil {
			t.Errorf("%s: debería fallar", nombre)
		}
	}
	if _, err := Leer([]byte(strings.Replace(base, "https", "http", 1) + "proto: h2\n")); err == nil {
		t.Error("http sin TLS con h2 debería fallar")
	}
	if _, err := Leer([]byte(strings.Replace(base, "https", "http", 1) + "proto: h1\n")); err != nil {
		t.Errorf("http en claro con h1 debería aceptarse (E4/E9): %v", err)
	}
	if e, err := Leer([]byte(base + "conexion: nueva\n")); err != nil || e.Cierre != "cliente" {
		t.Errorf("nueva sin cierre debe quedar en cierre: cliente (err=%v)", err)
	}
}
