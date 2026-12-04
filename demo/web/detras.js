/* CHASKI — «Lo que pasa detrás, en vivo».
   Mientras el laboratorio mide, lab.py va contando lo que pasa (eventos de GET /api/eventos) y aquí se dibuja:
     1. el esquema casa → router → tienda, con lo que hace cada equipo y los paquetes moviéndose;
     2. las etapas de la prueba, con el resultado de cada una;
     3. un gráfico que crece en vivo (pings, tabla del NAT, ventana de TCP, paquetes reales o respuestas por segundo).
   Todo número que aparece aquí sale de un evento real. Las bolitas en movimiento solo ilustran el tráfico. */
(() => {
  const $ = (id) => document.getElementById(id);
  const NS = "http://www.w3.org/2000/svg";
  const sinMovimiento = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const C = {
    tinta: "#19213A", suave: "#5B6478", linea: "#C9D0D8", piedra: "#EEF1F3", verde: "#2F7A4A",
    rojo: "#B0103A", ambar: "#D99A0B", azul: "#2B57A6", morado: "#6E3A9E", gris: "#8C95A6",
  };
  const num = new Intl.NumberFormat("es-ES", { maximumFractionDigits: 1 });
  const esc = (t) => String(t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  /* ---------- qué se ve en cada parada ---------- */
  const EQUIPOS = {
    fibra: { casa: "agente-fibra · 10.20.1.10", router: "isp-fibra (NAT)", nombre: "Router de fibra" },
    "4g": { casa: "agente-4g · 10.20.2.10", router: "isp-4g · 20 Mbit/s", nombre: "Router 4G" },
    mala: { casa: "agente-mala · 10.20.3.10", router: "isp-mala · 2 Mbit/s", nombre: "Router de la red mala" },
  };
  const PERFIL = {
    enlace: {
      red: "4g",
      fases: [
        { id: "base", nombre: "Ping sin carga", explica: "Tu casa le hace ping a la tienda con la red tranquila. Así sabemos cuánto tarda normalmente." },
        { id: "pfifo", nombre: "Descargas, fila normal", explica: "Cuatro descargas grandes llenan la fila del router (mira el medidor del router). Cada ping tiene que esperar detrás: los puntos suben." },
        { id: "fq_codel", nombre: "Descargas, fila inteligente", explica: "Las mismas descargas, pero el router atiende por turnos y no deja crecer la fila: el ping vuelve a bajar." },
      ],
      grafico: { tipo: "puntos", serie: "ping", titulo: "Cada punto es un ping real de tu casa a la tienda", unidad: "ms", ref: { y: 60, texto: "normal: unos 60 ms" } },
      medidor: { nodo: "router", serie: "cola", max: 1000, texto: (v) => `${v} paquetes en la fila` },
    },
    red: {
      red: "fibra",
      fases: [
        { id: "nat", nombre: "130 conexiones, 100 puertos", explica: "Tu casa abre 130 conexiones a la vez. El router anota cada una en su tabla y le presta un puerto. La tabla se llena en 100 y ya no sube: las demás se quedan esperando." },
        { id: "h2", nombre: "130 peticiones, 1 conexión", explica: "Ahora las 130 peticiones viajan por una sola conexión HTTP/2: el router solo necesita un puerto." },
      ],
      grafico: { tipo: "linea", serie: "conntrack", titulo: "Conexiones anotadas en la tabla del router (conntrack)", unidad: "", ref: { y: 100, texto: "tope: 100 puertos" } },
      medidor: { nodo: "router", serie: "conntrack", max: 100, texto: (v) => `${Math.min(v, 100)} de 100 puertos` },
    },
    transporte: {
      red: "mala",
      fases: [
        { id: "cubic", nombre: "Descarga con CUBIC", explica: "Cada cruz roja es un paquete que se perdió y TCP tuvo que reenviar. CUBIC baja su ventana cada vez: la línea cae como un serrucho y la descarga avanza lento." },
        { id: "bbr", nombre: "Descarga con BBR", explica: "BBR mide la velocidad real del camino y no frena por cada pérdida: la ventana se mantiene y la descarga termina mucho antes." },
      ],
      grafico: { tipo: "linea", serie: "cwnd", titulo: "Ventana de congestión: paquetes que la tienda envía sin esperar respuesta", unidad: "paq.", marcas: "retrans" },
      medidor: { nodo: "casa", serie: "kb", max: 1024, texto: (v) => `${v} de 1024 KB recibidos` },
    },
    seguridad: {
      red: "mala",
      fases: [
        { id: "h2", nombre: "Primera visita, HTTP/2", explica: "Cada flecha es un paquete real capturado en el router. Antes de recibir la página hay que preguntar la dirección (DNS), saludar (TCP) y acordar el cifrado (TLS): 4 viajes." },
        { id: "h3", nombre: "Primera visita, HTTP/3", explica: "HTTP/3 usa QUIC, que saluda y acuerda el cifrado en el mismo viaje: un viaje menos." },
        { id: "reut", nombre: "Conexión ya abierta", explica: "Con la conexión ya abierta no hay que volver a saludar: cada visita es un solo viaje." },
      ],
      grafico: { tipo: "escalera" },
      medidor: { nodo: "casa", serie: "paquetes", texto: (v) => `${v} paquetes capturados` },
    },
    aplicacion: {
      red: "fibra",
      fases: [
        { id: "sin", nombre: "Pico sin portero", explica: "Llegan tres veces más visitas de las que la tienda aguanta. Barras verdes: atendidas. Rojas: se cansaron de esperar. La espera de los atendidos crece segundo a segundo." },
        { id: "con", nombre: "Pico con portero", explica: "El portero responde «vuelva en un rato» (429) al instante a las que sobran (barras amarillas). Las que entran se atienden rápido." },
      ],
      grafico: { tipo: "barras", serie: "respuestas", titulo: "Respuestas de la tienda en cada segundo", unidad: "/s" },
      medidor: { nodo: "tienda", serie: "respuestas", max: 450, texto: (v, e) => `${v} atendidas/s${e?.rt != null ? ` · espera ${e.rt} ms` : ""}` },
    },
  };

  /* ---------- estado de una medición (en vivo o repetida) ---------- */
  let S = null;            // estado actual
  let pintarPendiente = false, animando = false, repeticion = null, alCancelar = null;
  const puntos = [];       // bolitas en movimiento

  function nuevoEstado(capa, opciones) {
    return {
      capa, p: PERFIL[capa], previsto: Math.max(8, opciones.previsto || 30), color: opciones.color || C.azul,
      fases: [], resultados: {}, series: {}, ultimo: {}, paquetes: [], visitas: [], notas: [],
      tUltimo: 0, fin: null, ok: null, capacidad: null, contPaquetes: 0, alFase: opciones.alFase,
    };
  }

  /* ---------- armar el panel ---------- */
  function iniciar(capa, opciones = {}) {
    if (!PERFIL[capa]) return;
    cancelarRepeticion();
    S = nuevoEstado(capa, opciones);
    puntos.splice(0).forEach((b) => b.el.remove());
    const caja = $("detras");
    caja.hidden = false;
    caja.style.setProperty("--capa-detras", S.color);
    $("d-modo").textContent = opciones.etiqueta || "En vivo";
    $("d-modo").className = `detras-modo ${opciones.repeticion ? "repite" : "vivo"}`;
    $("d-velocidad").hidden = !opciones.repeticion;
    $("d-fases").innerHTML = S.p.fases.map((f, i) =>
      `<li class="d-fase" data-id="${f.id}" data-estado="pendiente"><span class="d-fase-num">${i + 1}</span><span class="d-fase-nombre">${esc(f.nombre)}</span><span class="d-fase-res"></span></li>`).join("");
    $("d-ahora").textContent = "Preparando el laboratorio…";
    $("d-bitacora").innerHTML = "";
    $("d-grafico-titulo").textContent = S.p.grafico.titulo || "Paquetes reales entre tu casa y la tienda";
    $("d-leyenda").innerHTML = leyenda();
    dibujarEsquema();
    pintar();
    relojTic();
  }

  function leyenda() {
    const item = (color, texto, forma = "punto") => `<span class="d-ley"><i class="d-ley-${forma}" style="--c:${color}"></i>${texto}</span>`;
    switch (S.p.grafico.tipo) {
      case "puntos": return item(C.tinta, "sin carga") + item(C.rojo, "con el problema") + item(C.verde, "con el arreglo");
      case "linea": return item(C.rojo, "con el problema", "raya") + item(C.verde, "con el arreglo", "raya") + (S.p.grafico.marcas ? item(C.rojo, "paquete reenviado", "cruz") : "");
      case "barras": return item(C.verde, "atendidas (200)", "cuadro") + item(C.ambar, "«vuelva en un rato» (429)", "cuadro") + item(C.rojo, "fallidas o abandonadas", "cuadro");
      default: return item(C.gris, "DNS") + item(C.azul, "saludo TCP") + item(C.morado, "TLS / HTTP") + item(C.verde, "QUIC");
    }
  }

  /* ---------- esquema casa → router → tienda ---------- */
  const X = { casa: 110, router: 450, tienda: 790 }, YN = 92;
  function dibujarEsquema() {
    const eq = EQUIPOS[S.p.red];
    const nodo = (k, icono, nombre, host) => `
      <g class="d-nodo" data-nodo="${k}" transform="translate(${X[k]} ${YN})" tabindex="0" role="img" aria-label="${esc(nombre)}: ${esc(host)}">
        <text class="d-estado-nodo" y="-56" text-anchor="middle" id="d-estado-${k}"></text>
        ${icono}
        <text class="d-nombre-nodo" y="54" text-anchor="middle">${esc(nombre)}</text>
        <text class="d-host-nodo" y="72" text-anchor="middle">${esc(host)}</text>
        <g id="d-medidor-${k}" class="d-medidor" hidden>
          <rect x="-80" y="84" width="160" height="9" rx="4.5" fill="${C.piedra}" stroke="${C.linea}"/>
          <rect x="-80" y="84" width="0" height="9" rx="4.5" class="d-medidor-barra"/>
          <text y="110" text-anchor="middle" class="d-medidor-texto"></text>
        </g>
      </g>`;
    const casa = `<circle r="32" fill="#fff" stroke="${C.tinta}" stroke-width="3"/><circle cy="-8" r="8.5" fill="${C.tinta}"/><path d="M-15 17c2-11 8-16 15-16s13 5 15 16" fill="${C.tinta}"/>`;
    const router = `<rect x="-38" y="-24" width="76" height="48" rx="8" fill="#fff" stroke="${C.tinta}" stroke-width="3"/>
      <path d="M-22 -24v-14M22 -24v-14" stroke="${C.tinta}" stroke-width="3" stroke-linecap="round"/>
      <circle cx="-20" cy="0" r="4" fill="${C.verde}"/><circle cx="-6" cy="0" r="4" fill="${C.verde}"/><circle cx="8" cy="0" r="4" fill="${C.ambar}"/>
      <rect x="18" y="-6" width="12" height="12" rx="2" fill="${C.linea}"/>`;
    const tienda = `<rect x="-34" y="-26" width="68" height="58" rx="4" fill="#fff" stroke="${C.tinta}" stroke-width="3"/>
      <path d="M-38 -26h76l-8-15h-60z" fill="${C.rojo}"/><rect x="-9" y="6" width="18" height="26" fill="${C.tinta}"/>`;
    $("d-esquema").innerHTML = `
      <line x1="${X.casa + 36}" y1="${YN}" x2="${X.router - 42}" y2="${YN}" stroke="${C.linea}" stroke-width="10" stroke-linecap="round"/>
      <line x1="${X.router + 42}" y1="${YN}" x2="${X.tienda - 38}" y2="${YN}" stroke="${C.linea}" stroke-width="10" stroke-linecap="round"/>
      ${nodo("casa", casa, "Tu casa", eq.casa)}
      ${nodo("router", router, eq.nombre, eq.router)}
      ${nodo("tienda", tienda, "La tienda", "edge · 10.30.0.80")}
      <g id="d-puntos"></g>`;
    const m = S.p.medidor;
    if (m) $(`d-medidor-${m.nodo}`).hidden = false;
    if (m && m.max == null) $(`d-medidor-${m.nodo}`).querySelectorAll("rect").forEach((r) => (r.style.display = "none"));
  }

  function ponerMedidor(v, e) {
    const m = S.p.medidor;
    if (!m) return;
    const g = $(`d-medidor-${m.nodo}`);
    if (m.max != null) {
      const max = m.serie === "respuestas" && S.capacidad ? S.capacidad * 1.25 : m.max;
      const k = Math.max(0, Math.min(1, v / max));
      const barra = g.querySelector(".d-medidor-barra");
      barra.setAttribute("width", String(160 * k));
      barra.setAttribute("fill", k > 0.85 ? C.rojo : k > 0.5 ? C.ambar : C.verde);
    }
    g.querySelector(".d-medidor-texto").textContent = m.texto(v, e);
  }

  /* ---------- bolitas: ilustran el tráfico en el esquema ---------- */
  function lanzar({ dir = "ida", color = C.tinta, r = 5, dur = 1100, fin = "llega", retraso = 0 }) {
    if (sinMovimiento || !S || puntos.length > 90) return;
    const el = document.createElementNS(NS, "circle");
    el.setAttribute("r", r); el.setAttribute("fill", color); el.setAttribute("cy", YN); el.setAttribute("cx", -50);
    $("d-puntos")?.appendChild(el);
    puntos.push({ el, dir, dur, fin, t0: performance.now() + retraso });
    if (!animando) { animando = true; requestAnimationFrame(mover); }
  }
  function mover(ahora) {
    for (let i = puntos.length - 1; i >= 0; i--) {
      const b = puntos[i];
      const k = (ahora - b.t0) / b.dur;
      if (k < 0) continue;
      let x, y = YN, opac = 1;
      const a = b.dir === "ida" ? X.casa + 36 : X.tienda - 38, z = b.dir === "ida" ? X.tienda - 38 : X.casa + 36;
      if (b.fin === "cae") {                     // se pierde en el router
        const kk = Math.min(1, k * 2);
        x = a + (X.router - a) * kk;
        if (k > 0.5) { y = YN + (k - 0.5) * 120; opac = 1 - (k - 0.5) * 2; }
      } else if (b.fin === "rebota") {           // llega a la tienda y vuelve («vuelva en un rato»)
        x = k < 0.5 ? a + (z - a) * k * 2 : z - (z - a) * (k - 0.5) * 2;
      } else x = a + (z - a) * Math.min(1, k);
      b.el.setAttribute("cx", x.toFixed(1)); b.el.setAttribute("cy", y.toFixed(1)); b.el.setAttribute("opacity", opac.toFixed(2));
      if (k >= 1) { b.el.remove(); puntos.splice(i, 1); }
    }
    if (puntos.length) requestAnimationFrame(mover); else animando = false;
  }

  /* ---------- llegan eventos ---------- */
  function evento(e) {
    if (!S) return;
    S.tUltimo = Math.max(S.tUltimo, e.t || 0);
    const faseActual = S.fases[S.fases.length - 1];
    switch (e.tipo) {
      case "fase": {
        S.fases.push({ id: e.id, t: e.t, problema: e.problema, texto: e.texto });
        if (e.capacidad) S.capacidad = e.capacidad;
        Object.entries(e.nodos || {}).forEach(([k, v]) => { const n = $(`d-estado-${k}`); if (n) n.textContent = v; });
        document.querySelectorAll("#d-fases .d-fase").forEach((li) => {
          const yaPaso = S.fases.some((f) => f.id === li.dataset.id);
          li.dataset.estado = li.dataset.id === e.id ? "curso" : yaPaso ? "hecho" : li.dataset.estado;
        });
        const f = S.p.fases.find((x) => x.id === e.id);
        $("d-ahora").textContent = f ? f.explica : e.texto;
        if (S.p.grafico.tipo === "escalera") S.visitaNueva = true;
        nota(e.t, `Etapa: ${e.texto}`, "fase");
        S.alFase?.(e);
        break;
      }
      case "resultado": {
        S.resultados[e.id] = e.texto;
        const li = document.querySelector(`#d-fases .d-fase[data-id="${e.id}"]`);
        if (li) { li.dataset.estado = "hecho"; li.querySelector(".d-fase-res").textContent = e.texto; }
        nota(e.t, `Resultado: ${e.texto}`, "resultado");
        break;
      }
      case "nota": nota(e.t, e.texto); break;
      case "dato": datoNuevo(e, faseActual); break;
      case "paquete": paqueteNuevo(e); break;
      case "fin": terminar(e.ok, e.t); return;
    }
    pedirPintar();
  }

  function datoNuevo(e, fase) {
    const lista = (S.series[e.serie] ||= []);
    const previo = lista[lista.length - 1];
    lista.push({ ...e, fase: fase?.id, problema: fase?.problema });
    const vivo = !!fase;
    switch (e.serie) {
      case "ping":
        lanzar({ dir: "ida", color: C.tinta, r: 4, dur: 700 });
        lanzar({ dir: "vuelta", color: C.tinta, r: 4, dur: 700, retraso: 650 });
        break;
      case "cola":
        ponerMedidor(e.y);
        if (vivo && fase.id !== "base") for (let i = 0; i < 4; i++) lanzar({ dir: "vuelta", color: C.ambar, r: 6, dur: 1200, retraso: i * 120 });
        break;
      case "conntrack": {
        ponerMedidor(e.y);
        const sube = previo ? e.y - previo.y : e.y;
        for (let i = 0; i < Math.min(6, Math.max(0, sube)); i++) lanzar({ dir: "ida", color: C.verde, dur: 900, retraso: i * 60 });
        if (fase?.id === "nat" && e.y >= 100) lanzar({ dir: "ida", color: C.rojo, fin: "cae", dur: 1300 });
        if (fase?.id === "h2") lanzar({ dir: "ida", color: C.verde, r: 7, fin: "rebota", dur: 1000 });
        break;
      }
      case "kb": {
        ponerMedidor(e.y);
        const sube = previo && e.y >= previo.y ? e.y - previo.y : e.y;
        for (let i = 0; i < Math.min(4, Math.ceil(sube / 12)); i++) lanzar({ dir: "vuelta", color: C.azul, dur: 1000, retraso: i * 70 });
        break;
      }
      case "retrans":
        if (previo && e.y > previo.y) for (let i = 0; i < Math.min(3, e.y - previo.y); i++) lanzar({ dir: "vuelta", color: C.rojo, fin: "cae", dur: 1300, retraso: i * 150 });
        break;
      case "respuestas": {
        ponerMedidor(e.ok, e);
        const n = (v) => Math.min(10, Math.round(v / 40));
        for (let i = 0; i < n(e.ok); i++) lanzar({ dir: "ida", color: C.verde, dur: 1000, retraso: i * 90 });
        for (let i = 0; i < n(e.r429); i++) lanzar({ dir: "ida", color: C.ambar, fin: "rebota", dur: 1100, retraso: i * 90 + 40 });
        for (let i = 0; i < n(e.otras); i++) lanzar({ dir: "ida", color: C.rojo, fin: "cae", dur: 1300, retraso: i * 90 + 20 });
        break;
      }
      case "visita":
        S.visitas.push({ y: e.y, fase: fase?.id });
        break;
    }
  }

  const COLOR_PAQ = { DNS: C.gris, SYN: C.azul, "SYN-ACK": C.azul, "TLS/HTTP": C.morado, QUIC: C.verde, cierre: C.gris };
  function paqueteNuevo(e) {
    S.contPaquetes += 1;
    ponerMedidor(S.contPaquetes);
    lanzar({ dir: e.dir, color: COLOR_PAQ[e.que] || C.tinta, r: 6, dur: 800 });
    // una «visita» empieza con la pregunta DNS (o con una etapa nueva)
    const ult = S.paquetes[S.paquetes.length - 1];
    if (S.visitaNueva || (e.que === "DNS" && e.dir === "ida" && !(ult && ult.que === "DNS" && ult.dir === "ida"))) {
      S.paquetes = []; S.visitaNueva = false; S.numVisita = (S.numVisita || 0) + 1;
    }
    S.paquetes.push(e);
  }

  function nota(t, texto, clase = "") {
    const li = document.createElement("li");
    li.className = clase;
    li.innerHTML = `<span class="d-t">+${num.format(t || 0)} s</span> ${esc(texto)}`;
    $("d-bitacora").appendChild(li);
  }

  function terminar(ok, t) {
    if (!S || S.fin != null) return;
    S.fin = t ?? S.tUltimo; S.ok = ok;
    document.querySelectorAll("#d-fases .d-fase").forEach((li) => { if (li.dataset.estado === "curso") li.dataset.estado = "hecho"; });
    $("d-ahora").textContent = ok === false ? "La medición no terminó bien. Abajo se muestra el último resultado grabado."
      : "Medición terminada. Abajo está el resultado y la comparación.";
    $("d-reloj").textContent = `${num.format(S.fin)} s`;
    pedirPintar();
  }

  /* ---------- reloj ---------- */
  function relojTic() {
    if (!S || S.fin != null) return;
    $("d-reloj").textContent = `${num.format(Math.max(S.tUltimo, 0))} s`;
    setTimeout(relojTic, 250);
  }

  /* ---------- gráfico ---------- */
  function pedirPintar() {
    if (pintarPendiente) return;
    pintarPendiente = true;
    requestAnimationFrame(() => { pintarPendiente = false; pintar(); });
  }

  const W = 900, H = 270, M = { i: 58, d: 24, a: 34, b: 34 };
  const redondo = (v) => {
    if (v <= 0) return 1;
    const p = Math.pow(10, Math.floor(Math.log10(v))), f = v / p;
    return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 2.5 ? 2.5 : f <= 5 ? 5 : 10) * p;
  };

  function pintar() {
    if (!S) return;
    $("d-grafico").innerHTML = S.p.grafico.tipo === "escalera" ? escalera() : serieEnTiempo();
  }

  function marcoTiempo(ymax, unidad) {
    const tmax = Math.max(S.previsto, (S.fin ?? S.tUltimo) + 1);
    const x = (t) => M.i + (t / tmax) * (W - M.i - M.d);
    const y = (v) => H - M.b - (v / ymax) * (H - M.a - M.b);
    let s = "";
    // etapas como franjas de fondo
    S.fases.forEach((f, i) => {
      const t1 = S.fases[i + 1]?.t ?? S.fin ?? S.tUltimo;
      const x0 = x(f.t), x1 = Math.max(x0 + 2, x(t1));
      const nombre = S.p.fases.find((p) => p.id === f.id)?.nombre || f.id;
      s += `<rect x="${x0}" y="${M.a}" width="${x1 - x0}" height="${H - M.a - M.b}" fill="${f.problema ? C.rojo : C.verde}" opacity=".07"/>
            <line x1="${x0}" y1="${M.a - 6}" x2="${x0}" y2="${H - M.b}" stroke="${C.suave}" stroke-dasharray="3 3" opacity=".6"/>
            <text x="${x0 + 6}" y="${M.a - 12}" class="g-fase" fill="${f.problema ? C.rojo : C.verde}">${x1 - x0 > nombre.length * 7.5 + 24 ? `${i + 1}. ${esc(nombre)}` : i + 1}</text>`;
    });
    // ejes
    const paso = ymax / 4;
    for (let v = 0; v <= ymax + 1e-9; v += paso) {
      s += `<line x1="${M.i}" y1="${y(v)}" x2="${W - M.d}" y2="${y(v)}" stroke="${C.linea}" stroke-width="${v === 0 ? 1.5 : 1}" opacity="${v === 0 ? 1 : .6}"/>
            <text x="${M.i - 8}" y="${y(v) + 4}" text-anchor="end" class="g-eje">${num.format(v)}</text>`;
    }
    const pasoT = redondo(tmax / 7);
    for (let t = 0; t <= tmax; t += pasoT) s += `<text x="${x(t)}" y="${H - M.b + 20}" text-anchor="middle" class="g-eje">${num.format(t)} s</text>`;
    if (unidad) s += `<text x="${M.i - 8}" y="${M.a - 12}" text-anchor="end" class="g-eje">${esc(unidad)}</text>`;
    // línea de «ahora»
    if (S.fin == null && S.fases.length) s += `<line x1="${x(S.tUltimo)}" y1="${M.a}" x2="${x(S.tUltimo)}" y2="${H - M.b}" stroke="${C.tinta}" stroke-width="1.5" opacity=".35"/>`;
    return { s, x, y };
  }

  function referencia(r, y, ymax) {
    if (!r || r.y > ymax) return "";
    return `<line x1="${M.i}" y1="${y(r.y)}" x2="${W - M.d}" y2="${y(r.y)}" stroke="${C.tinta}" stroke-width="1.5" stroke-dasharray="7 5"/>
            <text x="${M.i + 8}" y="${y(r.y) - 7}" class="g-ref">${esc(r.texto)}</text>`;
  }

  function colorFase(d) { return d.fase === "base" ? C.tinta : d.problema ? C.rojo : C.verde; }

  function serieEnTiempo() {
    const g = S.p.grafico;
    if (g.tipo === "barras") return barras();
    const datos = S.series[g.serie] || [];
    const maximo = Math.max(1, ...datos.map((d) => d.y), g.ref ? g.ref.y * 1.3 : 0);
    const ymax = redondo(maximo * 1.08);
    const { s: base, x, y } = marcoTiempo(ymax, g.unidad);
    let s = base + referencia(g.ref, y, ymax);
    if (g.tipo === "puntos") {
      s += datos.map((d) => `<circle cx="${x(d.t).toFixed(1)}" cy="${y(d.y).toFixed(1)}" r="3.6" fill="${colorFase(d)}" opacity=".85"/>`).join("");
      const ult = datos[datos.length - 1];
      if (ult) s += `<text x="${Math.min(W - M.d - 4, x(ult.t) + 8)}" y="${y(ult.y) - 8}" class="g-ultimo" text-anchor="${x(ult.t) > W - 140 ? "end" : "start"}">${num.format(Math.round(ult.y))} ms</text>`;
    } else {
      // una línea por etapa (no se unen etapas distintas)
      const tramos = [];
      datos.forEach((d) => { const ult = tramos[tramos.length - 1]; if (!ult || ult.fase !== d.fase) tramos.push({ fase: d.fase, d: [d] }); else ult.d.push(d); });
      s += tramos.map((tr) => `<path d="${tr.d.map((d, i) => `${i ? "L" : "M"}${x(d.t).toFixed(1)} ${y(d.y).toFixed(1)}`).join("")}" fill="none" stroke="${colorFase(tr.d[0])}" stroke-width="2.6" stroke-linejoin="round"/>`).join("");
      if (g.marcas) {
        const rt = S.series[g.marcas] || [];
        rt.forEach((d, i) => {
          if (i && d.y > rt[i - 1].y && d.fase === rt[i - 1].fase) {
            const cx = x(d.t), cy = H - M.b - 10;
            s += `<path d="M${cx - 5} ${cy - 5}l10 10M${cx + 5} ${cy - 5}l-10 10" stroke="${C.rojo}" stroke-width="2.4"/>`;
          }
        });
      }
      const ult = datos[datos.length - 1];
      if (ult) s += `<text x="${Math.min(W - M.d - 4, x(ult.t) + 8)}" y="${y(ult.y) - 8}" class="g-ultimo" text-anchor="${x(ult.t) > W - 140 ? "end" : "start"}">${num.format(ult.y)} ${esc(g.unidad || "")}</text>`;
    }
    return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(g.titulo)}">${s}</svg>`;
  }

  function barras() {
    const datos = S.series.respuestas || [];
    const total = (d) => d.ok + d.r429 + d.otras;
    const ymax = redondo(Math.max(100, ...datos.map(total), (S.capacidad || 0) * 1.3) * 1.05);
    const { s: base, x, y } = marcoTiempo(ymax, "por s");
    let s = base;
    const ancho = Math.max(3, x(1) - x(0) - 2);
    datos.forEach((d) => {
      let acum = 0;
      [[d.ok, C.verde], [d.r429, C.ambar], [d.otras, C.rojo]].forEach(([v, color]) => {
        if (!v) return;
        s += `<rect x="${(x(d.t) - ancho).toFixed(1)}" y="${y(acum + v).toFixed(1)}" width="${ancho.toFixed(1)}" height="${(y(acum) - y(acum + v)).toFixed(1)}" fill="${color}"/>`;
        acum += v;
      });
    });
    if (S.capacidad) s += referencia({ y: S.capacidad, texto: `la tienda aguanta unas ${S.capacidad} por segundo` }, y, ymax);
    return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Respuestas por segundo">${s}</svg>`;
  }

  /* ---------- escalera de paquetes (seguridad) ---------- */
  function escalera() {
    const WE = 900, HE = 360, xa = 170, xb = 730, y0 = 40;
    const lista = agrupar(S.paquetes);
    const t0 = S.paquetes[0]?.ts;
    const durMs = lista.length ? Math.max(...lista.map((p) => (p.ts - t0) * 1000)) + 100 : 0;
    const escala = Math.max(1000, Math.ceil((durMs + 120) / 200) * 200);
    const yy = (ms) => y0 + (ms / escala) * (HE - y0 - 24);
    let s = `<text x="${xa}" y="22" text-anchor="middle" class="g-carril">Tu casa</text><text x="${xb}" y="22" text-anchor="middle" class="g-carril">La tienda</text>`;
    for (let v = 0, i = 1; v < escala; v += 200, i++) {
      s += `<rect x="${xa}" y="${yy(v)}" width="${xb - xa}" height="${yy(v + 200) - yy(v)}" fill="${i % 2 ? C.piedra : "#fff"}"/>
            <text x="${xa - 14}" y="${yy(v) + 16}" text-anchor="end" class="g-eje">viaje ${i}</text>
            <text x="${xa - 14}" y="${yy(v) + 31}" text-anchor="end" class="g-eje-peq">${v}–${v + 200} ms</text>`;
    }
    s += `<line x1="${xa}" y1="${y0 - 6}" x2="${xa}" y2="${HE - 20}" stroke="${C.tinta}" stroke-width="3"/>
          <line x1="${xb}" y1="${y0 - 6}" x2="${xb}" y2="${HE - 20}" stroke="${C.tinta}" stroke-width="3"/>`;
    lista.forEach((p) => {
      const ms = (p.ts - t0) * 1000, color = COLOR_PAQ[p.que] || C.tinta;
      // capturado en el router del lado de tu casa: la ida sale de casa en `ms`, la vuelta llega a casa en `ms`
      const [x1, y1, x2, y2] = p.dir === "ida" ? [xa, yy(ms), xb, yy(ms + 100)] : [xb, yy(Math.max(0, ms - 100)), xa, yy(ms)];
      const etiqueta = `${p.que}${p.n > 1 ? ` ×${p.n}` : ""}`;
      const xm = (x1 + x2) / 2, ym = (y1 + y2) / 2;
      s += `<line x1="${x1}" y1="${y1.toFixed(1)}" x2="${x2}" y2="${y2.toFixed(1)}" stroke="${color}" stroke-width="2.4" marker-end="url(#flecha-${p.que.replace(/[^A-Za-z]/g, "")})"/>
            <text x="${xm}" y="${(ym - 5).toFixed(1)}" text-anchor="middle" class="g-paq" fill="${color}">${esc(etiqueta)}</text>`;
    });
    const marcas = Object.entries(COLOR_PAQ).map(([k, c]) => `<marker id="flecha-${k.replace(/[^A-Za-z]/g, "")}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="${c}"/></marker>`).join("");
    const fase = S.fases[S.fases.length - 1];
    const titulo = fase ? `${S.p.fases.find((f) => f.id === fase.id)?.nombre || ""}: visita ${S.numVisita || 1}` : "Esperando paquetes…";
    s += `<text x="${(xa + xb) / 2}" y="22" text-anchor="middle" class="g-fase" fill="${S.color}">${esc(titulo)}</text>`;
    // resultados por visita (de los CSV de chaski)
    const vis = S.visitas.map((v) => `<span class="d-visita" data-problema="${v.fase === "h2"}">${esc(S.p.fases.find((f) => f.id === v.fase)?.nombre || "")}: <b>${num.format(Math.round(v.y))} ms</b> ≈ ${num.format(Math.round(v.y / 20) / 10)} viajes</span>`).join("");
    return `<svg viewBox="0 0 ${WE} ${HE}" role="img" aria-label="Paquetes de la visita actual"><defs>${marcas}</defs>${s}</svg>
            <div class="d-visitas">${vis || "<span class='d-visita vacia'>Aquí aparece cuánto tardó cada visita.</span>"}</div>`;
  }

  function agrupar(paq) {
    // paquetes seguidos del mismo tipo y sentido en menos de 30 ms se dibujan como una sola flecha «×n»
    const out = [];
    paq.forEach((p) => {
      const u = out[out.length - 1];
      if (u && u.que === p.que && u.dir === p.dir && (p.ts - u.tsUlt) < 0.03) { u.n += 1; u.tsUlt = p.ts; }
      else out.push({ ...p, n: 1, tsUlt: p.ts });
    });
    return out;
  }

  /* ---------- repetir una medición grabada ---------- */
  function reproducir(capa, eventos, opciones = {}) {
    iniciar(capa, { ...opciones, repeticion: true });
    let velocidad = opciones.velocidad || 1, i = 0, tLogico = 0, tReal = performance.now();
    const boton = $("d-velocidad");
    boton.textContent = `Velocidad ${velocidad}×`;
    boton.onclick = () => { velocidad = velocidad >= 4 ? 1 : velocidad * 2; boton.textContent = `Velocidad ${velocidad}×`; };
    return new Promise((listo) => {
      alCancelar = () => listo(false);
      const tic = () => {
        if (!repeticion) return listo(false);
        const ahora = performance.now();
        tLogico += ((ahora - tReal) / 1000) * velocidad; tReal = ahora;
        while (i < eventos.length && eventos[i].t <= tLogico) evento(eventos[i++]);
        if (S && S.fin == null) S.tUltimo = Math.max(S.tUltimo, Math.min(tLogico, eventos[eventos.length - 1]?.t ?? 0));
        pedirPintar();
        if (i >= eventos.length) { repeticion = null; if (S.fin == null) terminar(true); return listo(true); }
        repeticion = setTimeout(tic, 100);
      };
      tLogico = Math.max(0, (eventos[0]?.t ?? 0) - 0.3);
      repeticion = setTimeout(tic, 100);
    });
  }
  function cancelarRepeticion() {
    if (repeticion) { clearTimeout(repeticion); repeticion = null; }
    if (alCancelar) { const f = alCancelar; alCancelar = null; f(); }
  }

  function ocultar() { cancelarRepeticion(); S = null; $("detras").hidden = true; puntos.splice(0).forEach((b) => b.el.remove()); }

  window.Detras = { iniciar, evento, terminar, reproducir, ocultar, cancelarRepeticion, tiene: (c) => !!PERFIL[c] };
})();
