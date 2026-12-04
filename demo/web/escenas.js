/* Escenas animadas (SVG) de cada parada. Cada función recibe el modo ("problema" o "solucion")
   y los valores medidos (v.antes, v.despues, ya con formato) y devuelve { svg, pie }.
   Las animaciones son solo ilustrativas; los números que muestran vienen de la medición. */
const ESCENAS = (() => {
  const W = 640, H = 360;
  const marco = (contenido) =>
    `<svg viewBox="0 0 ${W} ${H}" role="img" xmlns="http://www.w3.org/2000/svg">${contenido}</svg>`;
  const paquete = (x, y, color, t, d, dx, r = 9) =>
    `<rect class="mueve" x="${x - r}" y="${y - r}" width="${r * 2}" height="${r * 2}" rx="3" fill="${color}"
       style="--t:${t}s;--d:${d}s;--dx:${dx}px"/>`;
  const AMARILLO = "#D99A0B", AZUL = "#2B57A6", VERDE = "#2F7A4A", ROJO = "#B0103A", TINTA = "#19213A", GRIS = "#8A93A8";

  /* ---------- Enlace: la fila del router ---------- */
  function enlace(modo, v) {
    let s = "";
    // router (caseta de peaje)
    s += `<rect x="420" y="95" width="80" height="170" rx="6" fill="${TINTA}"/>
          <text x="460" y="290" text-anchor="middle" class="esc-texto">Router</text>
          <path d="M500 180 H 620" stroke="${TINTA}" stroke-width="8"/>
          <text x="560" y="165" text-anchor="middle" class="esc-texto-peq">internet</text>`;
    if (modo === "problema") {
      s += `<rect x="30" y="160" width="390" height="40" rx="4" fill="#fff" stroke="${GRIS}" stroke-dasharray="6 6"/>`;
      for (let i = 0; i < 16; i++) s += paquete(44, 180, i === 9 ? AZUL : AMARILLO, 12, -i * 0.75, 362, i === 9 ? 11 : 9);
      s += `<text x="30" y="140" class="esc-texto">Una sola fila para todos</text>
            <circle cx="40" cy="250" r="9" fill="${AZUL}"/><text x="56" y="256" class="esc-texto-peq">tu ping (pequeño)</text>
            <rect x="210" y="241" width="18" height="18" rx="3" fill="${AMARILLO}"/><text x="236" y="256" class="esc-texto-peq">descargas grandes</text>
            <text x="30" y="330" class="esc-grande" fill="${ROJO}">ping: ${v.antes}</text>`;
    } else {
      s += `<rect x="30" y="120" width="390" height="40" rx="4" fill="#fff" stroke="${GRIS}" stroke-dasharray="6 6"/>
            <rect x="30" y="200" width="390" height="40" rx="4" fill="#fff" stroke="${GRIS}" stroke-dasharray="6 6"/>`;
      for (let i = 0; i < 14; i++) s += paquete(44, 140, AMARILLO, 12, -i * 0.85, 362);
      for (let i = 0; i < 3; i++) s += paquete(44, 220, AZUL, 1.4, -i * 0.47, 362, 11);
      s += `<text x="30" y="100" class="esc-texto">Una fila para cada usuario (fq_codel)</text>
            <text x="30" y="270" class="esc-texto-peq">tu ping ya no espera detrás de las descargas</text>
            <text x="30" y="330" class="esc-grande" fill="${VERDE}">ping: ${v.despues}</text>`;
    }
    return {
      svg: marco(s),
      pie: modo === "problema"
        ? "Las descargas llenan la fila del router. Tu ping, que es pequeño, tiene que esperar detrás de todas."
        : "Con fq_codel cada usuario tiene su propia fila: el ping pasa sin esperar y las descargas siguen igual de rápidas.",
    };
  }

  /* ---------- Red: los puertos del NAT ---------- */
  function red(modo, v) {
    let s = `<text x="330" y="40" class="esc-texto">Puertos del router (100)</text>`;
    const usados = modo === "problema" ? 100 : 1;
    for (let i = 0; i < 100; i++) {
      const x = 330 + (i % 10) * 27, y = 54 + Math.floor(i / 10) * 22;
      s += `<rect x="${x}" y="${y}" width="21" height="17" rx="3" fill="${i < usados ? VERDE : "#fff"}" stroke="${GRIS}"
              class="${modo === "problema" ? "aparece" : ""}" style="--d:${(i * 0.012).toFixed(2)}s"/>`;
    }
    if (modo === "problema") {
      for (let i = 0; i < 30; i++) {
        const x = 40 + (i % 6) * 40, y = 70 + Math.floor(i / 6) * 40;
        s += `<circle cx="${x}" cy="${y}" r="13" fill="${ROJO}" class="late" style="animation-delay:${(i % 6) * 0.15}s"/>`;
      }
      s += `<text x="40" y="300" class="esc-texto">30 conexiones esperando</text>
            <text x="40" y="326" class="esc-texto-peq">no reciben error: solo silencio</text>
            <text x="330" y="330" class="esc-grande" fill="${ROJO}">${v.antes}</text>`;
    } else {
      s += `<g class="rebota" style="--dx:180px;--t:3s">
              <rect x="40" y="130" width="180" height="70" rx="12" fill="${VERDE}"/>
              <text x="130" y="163" text-anchor="middle" class="esc-texto" fill="#fff">1 conexión</text>
              <text x="130" y="188" text-anchor="middle" class="esc-texto-peq" fill="#fff">130 peticiones</text>
            </g>
            <text x="40" y="300" class="esc-texto">Una sola conexión (HTTP/2)</text>
            <text x="40" y="326" class="esc-texto-peq">usa 1 puerto para todas las peticiones</text>
            <text x="330" y="330" class="esc-grande" fill="${VERDE}">${v.despues}</text>`;
    }
    return {
      svg: marco(s),
      pie: modo === "problema"
        ? "El router presta un número de puerto a cada conexión. Con 100 números y 130 conexiones, 30 se quedan esperando para siempre."
        : "Si muchas peticiones viajan por una sola conexión, basta un número de puerto: entran las 130.",
    };
  }

  /* ---------- Transporte: pérdida de paquetes ---------- */
  function transporte(modo, v) {
    const denso = modo === "solucion";
    let s = `<rect x="30" y="140" width="580" height="50" rx="6" fill="#fff" stroke="${GRIS}"/>
             <text x="30" y="120" class="esc-texto">${denso ? "BBR: mide la pista y no frena por cada pérdida" : "CUBIC: frena cada vez que se pierde un paquete"}</text>`;
    const n = denso ? 16 : 5;
    for (let i = 0; i < n; i++) s += paquete(46, 165, AZUL, 5, -i * (5 / n), 548);
    // paquetes que se caen (3 %)
    for (let i = 0; i < 2; i++) {
      const x = 200 + i * 220;
      s += `<g class="cae" style="--d:${i * 0.8}s"><rect x="${x}" y="156" width="18" height="18" rx="3" fill="${ROJO}"/>
            <path d="M${x + 3} ${159}l12 12M${x + 15} ${159}l-12 12" stroke="#fff" stroke-width="3"/></g>`;
    }
    const total = 2, valor = denso ? v.despuesNum : v.antesNum;
    const ancho = Math.max(8, Math.min(1, valor / total) * 580);
    s += `<text x="30" y="250" class="esc-texto-peq">velocidad lograda (el enlace da 2 Mbit/s)</text>
          <rect x="30" y="262" width="580" height="22" rx="4" fill="#fff" stroke="${GRIS}"/>
          <rect x="30" y="262" width="${ancho}" height="22" rx="4" fill="${denso ? VERDE : ROJO}"/>
          <text x="30" y="335" class="esc-grande" fill="${denso ? VERDE : ROJO}">${denso ? v.despues : v.antes}</text>`;
    return {
      svg: marco(s),
      pie: denso
        ? "BBR mide cuánto aguanta la pista y sigue a esa velocidad aunque se pierdan algunos paquetes."
        : "En la red mala se pierde 1 de cada 33 paquetes. CUBIC cree que hay tráfico, frena y usa una parte pequeña de la pista.",
    };
  }

  /* ---------- Seguridad: los saludos antes de pedir la página ---------- */
  function seguridad(modo, v) {
    const viajes = modo === "problema"
      ? ["DNS: ¿dónde está la tienda?", "TCP: abrir la conexión", "TLS: acordar el cifrado", "HTTP: pedir la página"]
      : ["DNS: ¿dónde está la tienda?", "QUIC + TLS: conexión y cifrado juntos", "HTTP: pedir la página"];
    let s = `<line x1="90" y1="40" x2="90" y2="300" stroke="${TINTA}" stroke-width="4"/>
             <line x1="550" y1="40" x2="550" y2="300" stroke="${TINTA}" stroke-width="4"/>
             <text x="90" y="30" text-anchor="middle" class="esc-texto">Tu casa</text>
             <text x="550" y="30" text-anchor="middle" class="esc-texto">Tienda</text>`;
    const paso = 240 / viajes.length;
    viajes.forEach((t, i) => {
      const y = 62 + i * paso, yv = y + paso * 0.45, color = modo === "problema" ? AZUL : VERDE;
      const ida = `M90 ${y} L550 ${y + paso * 0.22}`, vuelta = `M550 ${y + paso * 0.22} L90 ${yv}`;
      s += `<path d="${ida}" stroke="${color}" stroke-width="3" fill="none" class="traza" style="--largo:470px;--d:${i * 0.9}s"/>
            <path d="${vuelta}" stroke="${color}" stroke-width="3" fill="none" stroke-dasharray="6 5" class="aparece" style="--d:${i * 0.9 + 0.45}s"/>
            <text x="320" y="${y - 6}" text-anchor="middle" class="esc-texto-peq aparece" style="--d:${i * 0.9}s;paint-order:stroke;stroke:#EEF1F3;stroke-width:5px">${i + 1}. ${t}</text>`;
    });
    s += `<text x="30" y="345" class="esc-grande" fill="${modo === "problema" ? AZUL : VERDE}">${viajes.length} viajes: ${modo === "problema" ? v.antes : v.despues}</text>`;
    return {
      svg: marco(s),
      pie: modo === "problema"
        ? "Antes de ver la página hay 4 viajes de ida y vuelta. En la red mala cada viaje tarda 200 ms."
        : "HTTP/3 (QUIC) abre la conexión y el cifrado en el mismo viaje: se ahorra uno.",
    };
  }

  /* ---------- Aplicación: el pico de visitas ---------- */
  function aplicacion(modo, v) {
    let s = `<rect x="420" y="100" width="190" height="170" rx="6" fill="#fff" stroke="${TINTA}" stroke-width="4"/>
             <path d="M410 100h210l-14-26H424z" fill="${ROJO}"/>
             <text x="515" y="296" text-anchor="middle" class="esc-texto">La tienda</text>
             <text x="515" y="318" text-anchor="middle" class="esc-texto-peq">atiende 350 por segundo</text>`;
    if (modo === "problema") {
      for (let i = 0; i < 18; i++) s += `<circle cx="30" cy="${90 + (i % 9) * 20}" r="8" fill="${TINTA}" class="mueve" style="--t:2.4s;--d:${-i * 0.13}s;--dx:380px"/>`;
      for (let i = 0; i < 36; i++) s += `<circle cx="${440 + (i % 9) * 18}" cy="${250 - Math.floor(i / 9) * 18}" r="7" fill="${ROJO}" class="aparece" style="--d:${i * 0.05}s"/>`;
      s += `<text x="30" y="40" class="esc-texto">Entran todos: 3 veces más de lo que aguanta</text>
            <text x="30" y="345" class="esc-grande" fill="${ROJO}">esperan ${v.antes}</text>`;
    } else {
      s += `<rect x="396" y="150" width="20" height="60" rx="4" fill="${VERDE}"/>
            <circle cx="406" cy="138" r="11" fill="${VERDE}"/>
            <text x="300" y="235" class="esc-texto-peq" fill="${ROJO}">429: vuelva</text>
            <text x="300" y="255" class="esc-texto-peq" fill="${ROJO}">en un rato</text>`;
      for (let i = 0; i < 6; i++) s += `<circle cx="30" cy="${130 + i * 24}" r="8" fill="${TINTA}" class="mueve" style="--t:2.4s;--d:${-i * 0.4}s;--dx:420px"/>`;
      for (let i = 0; i < 10; i++) s += `<circle cx="60" cy="${95 + (i % 10) * 18}" r="8" fill="${GRIS}" class="rebota" style="--t:1.6s;--d:${-i * 0.16}s;--dx:310px"/>`;
      for (let i = 0; i < 6; i++) s += `<circle cx="${450 + i * 24}" cy="240" r="7" fill="${VERDE}"/>`;
      s += `<text x="30" y="40" class="esc-texto">Un portero deja pasar solo lo que se puede atender</text>
            <text x="30" y="345" class="esc-grande" fill="${VERDE}">esperan ${v.despues}</text>`;
    }
    return {
      svg: marco(s),
      pie: modo === "problema"
        ? "Llegan tres veces más visitas de las que la tienda puede atender. Se forma una fila enorme y casi nadie es atendido a tiempo."
        : "El límite de tasa responde al instante «vuelva en un rato» (error 429) a los que sobran; los de adentro son atendidos rápido.",
    };
  }

  return { enlace, red, transporte, seguridad, aplicacion };
})();
