/* CHASKI · mapa con zoom (la parte de «afuera»).
   Un solo SVG con todos los equipos del laboratorio. Una «cámara» (x, y, zoom) lo mueve:
   arrastrar, rueda del mouse, o volar a un número / equipo. Dos vistas que se transforman
   una en la otra: «Sencilla» (casas, routers, internet, puerta, tienda) y «Técnica» (17 contenedores).
   Lo de «adentro» de cada capa está en dentro.js. Ambos comparten el objeto global CH. */
(() => {
  const NS = "http://www.w3.org/2000/svg";
  const $ = (id) => document.getElementById(id);
  const svg = $("mapa"), mundo = $("mundo");
  const TINTA = "#1F1D1A", CARTA = "#FFFDF9";
  const COLOR = { enlace: "#D9971E", red: "#3E8E63", transporte: "#3D6FB6", seguridad: "#7A5BA6", aplicacion: "#C0434F" };
  const ANCHO = 1920, ALTO = 1080;                  // tamaño del «mundo»
  const lerp = (a, b, k) => a + (b - a) * k;
  const suave = (k) => (k < .5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2);   // acelera y frena
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const el = (tag, attrs = {}, padre) => {
    const e = document.createElementNS(NS, tag);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    if (padre) padre.appendChild(e);
    return e;
  };

  /* ---------- iconos (centrados en 0,0) ---------- */
  const ICONO = {
    casa: '<path d="M-30 4l30-26 30 26v28h-60z"/><rect class="rel" x="-7" y="12" width="14" height="20"/>',
    router: '<circle r="28"/><path class="lin" d="M-12 -5h22l-6-6M12 5h-22l6 6"/>',
    nube: '<path d="M-90 35c-40 0-50-60-5-70 5-50 80-60 100-20 30-30 100-10 95 40 40 5 40 60-5 60z"/><text class="txt" y="17" text-anchor="middle" font-size="16">DNS</text>',
    puerta: '<rect x="-30" y="-36" width="60" height="72" rx="10"/><path class="rel" d="M0 -18l14 6v9c0 9-6 15-14 18-8-3-14-9-14-18v-9z"/>',
    server: '<rect x="-22" y="-30" width="44" height="60" rx="6"/><path class="lin" d="M-11 -15h22M-11 -5h22M-11 5h22"/>',
    db: '<path d="M-25 -16v34c0 9 50 9 50 0v-34"/><ellipse cy="-16" rx="25" ry="8"/>',
    pc: '<rect x="-24" y="-20" width="48" height="32" rx="4"/><path class="lin" d="M-9 20h18M0 12v8"/>',
    sw: '<rect x="-32" y="-17" width="64" height="34" rx="7"/><path class="lin" d="M-19 -5h36l-6-6M19 5h-36l6 6"/>',
    dns: '<rect x="-26" y="-19" width="52" height="38" rx="6"/><text class="txt" y="5" text-anchor="middle" font-size="13">DNS</text>',
    mon: '<rect x="-26" y="-19" width="52" height="38" rx="6"/><path class="lin" d="M-16 8l8-10 7 5 10-13"/>',
  };

  /* ---------- los equipos: posición en la vista sencilla (s) y en la técnica (t) ----------
     Datos de compose.yml (IPs) e isp/perfil.sh (configuración de los routers). */
  const N = {
    af: { nombre: "Casa con fibra", corto: "fibra", cont: "agente-fibra", ip: "10.20.1.10", ico: ["casa", "pc"], s: [260, 420], t: [250, 240], tipo: "agente", perfil: "fibra" },
    a4: { nombre: "Casa con 4G", corto: "4G", cont: "agente-4g", ip: "10.20.2.10", ico: ["casa", "pc"], s: [260, 580], t: [250, 435], tipo: "agente", perfil: "4g" },
    am: { nombre: "Casa con red mala", corto: "red mala", cont: "agente-mala", ip: "10.20.3.10", ico: ["casa", "pc"], s: [260, 740], t: [250, 630], tipo: "agente", perfil: "mala" },
    rf: { nombre: "Router de fibra", cont: "isp-fibra", ip: ".254 │ 10.30.0.11", ico: ["router", "router"], s: [500, 420], t: [560, 240], tipo: "router", perfil: "fibra" },
    r4: { nombre: "Router 4G", cont: "isp-4g", ip: ".254 │ 10.30.0.12", ico: ["router", "router"], s: [500, 580], t: [560, 435], tipo: "router", perfil: "4g" },
    rm: { nombre: "Router de la red mala", cont: "isp-mala", ip: ".254 │ 10.30.0.13", ico: ["router", "router"], s: [500, 740], t: [560, 630], tipo: "router", perfil: "mala" },
    nube: { nombre: "Internet", cont: "net-core", ip: "10.30.0.0/24", ico: ["nube", null], s: [960, 565], t: [860, 435], tipo: "nube", soloS: true },
    cs: { nombre: "Switch net-core", cont: "switch net-core", ip: "", ico: [null, "sw"], s: [960, 565], t: [860, 435], tipo: "switch", soloT: true },
    dns: { nombre: "CoreDNS", cont: "CoreDNS", ip: "10.30.0.53", ico: [null, "dns"], s: [960, 540], t: [860, 250], tipo: "dns", soloT: true },
    bench: { nombre: "bench", cont: "bench", ip: "10.30.0.70", ico: [null, "pc"], s: [960, 590], t: [860, 620], tipo: "bench", soloT: true },
    ed: { nombre: "La puerta (Nginx)", corto: "la puerta", cont: "edge · Nginx", ip: "10.30.0.80 │ 10.40.0.80", ico: ["puerta", "puerta"], s: [1410, 565], t: [1130, 435], tipo: "edge" },
    ds: { nombre: "Switch net-dc", cont: "switch net-dc", ip: "", ico: [null, "sw"], s: [1410, 565], t: [1330, 435], tipo: "switch", soloT: true },
    a1: { nombre: "Servidor app-1", cont: "app-1", ip: "10.40.0.11", ico: ["server", "server"], s: [1622, 450], t: [1540, 250], tipo: "app" },
    a2: { nombre: "Servidor app-2", cont: "app-2", ip: "10.40.0.12", ico: ["server", "server"], s: [1622, 565], t: [1540, 435], tipo: "app" },
    a3: { nombre: "Servidor app-3", cont: "app-3", ip: "10.40.0.13", ico: ["server", "server"], s: [1622, 680], t: [1540, 620], tipo: "app" },
    pg: { nombre: "Base de datos", cont: "PostgreSQL", ip: "10.40.0.20", ico: ["db", "db"], s: [1718, 565], t: [1720, 435], tipo: "db" },
    ct: { nombre: "chaski-ctl", cont: "chaski-ctl", ip: "10.50.0.5", ico: [null, "pc"], s: [330, 1000], t: [330, 875], tipo: "mgmt", soloT: true },
    gr: { nombre: "Grafana", cont: "Grafana", ip: "10.50.0.30", ico: [null, "mon"], s: [760, 1000], t: [760, 875], tipo: "mgmt", soloT: true },
    pr: { nombre: "Prometheus", cont: "Prometheus", ip: "10.50.0.90", ico: [null, "mon"], s: [1060, 1000], t: [1060, 875], tipo: "mgmt", soloT: true },
    ne: { nombre: "nginx-exporter", cont: "nginx-exporter", ip: "10.50.0.91", ico: [null, "mon"], s: [1380, 1000], t: [1380, 875], tipo: "mgmt", soloT: true },
  };
  const ACCESO = { fibra: "100 / 50 Mbit/s · 10 ms", "4g": "20 / 5 Mbit/s · 60 ms", mala: "2 / 1 Mbit/s · 200 ms" };

  /* cables de cada vista: [desde, hasta, etiqueta en técnica] */
  const CABLES_S = [["af", "rf"], ["a4", "r4"], ["am", "rm"], ["rf", "nube"], ["r4", "nube"], ["rm", "nube"], ["nube", "ed"], ["ed", "a1"], ["ed", "a2"], ["ed", "a3"]];
  const CABLES_T = [["af", "rf", "isp0 · usr0"], ["a4", "r4", "isp0 · usr0"], ["am", "rm", "isp0 · usr0"], ["rf", "cs", "core0"], ["r4", "cs", "core0"], ["rm", "cs", "core0"],
    ["dns", "cs"], ["bench", "cs"], ["cs", "ed", "core0"], ["ed", "ds", "dc0"], ["ds", "a1"], ["ds", "a2"], ["ds", "a3"], ["a1", "pg"], ["a2", "pg"], ["a3", "pg"]];
  const GESTION = ["af", "a4", "am", "ed", "a1", "a2", "a3"];          // bajan a net-mgmt

  /* ---------- estado ---------- */
  const CH = window.CH = {
    COLOR, N, cam: { x: 960, y: 560, z: 1 }, mezcla: 0, vista: "sencilla",
    modo: "mapa",                     // mapa | ficha | paquete | adentro
    trafico: false, actividad: null,  // actividad la pone dentro.js mientras corre una medición
  };
  let W = innerWidth, H = innerHeight, s0 = 1;
  const pos = {};                      // posición actual de cada equipo
  const alfa = {};

  function medir() {
    W = innerWidth; H = innerHeight;
    s0 = Math.min(W / ANCHO, (H - 60) / ALTO) * .97;
    // tamaño de la barra de arriba y los controles: 1 en 1600 px de ancho, crece hasta 1,5 en pantallas grandes
    document.documentElement.style.setProperty("--ui", Math.min(1.5, Math.max(1, Math.min(W / 1600, H / 900))).toFixed(3));
  }
  medir();
  addEventListener("resize", () => { medir(); if (CH.modo === "mapa" && CH.limitar) Object.assign(CH.cam, CH.limitar(CH.cam)); aplicarCamara(); });

  /* ---------- dibujar zonas ---------- */
  const gZ = $("zonas");
  const zonasS = el("g", {}, gZ), zonasT = el("g", {}, gZ);
  zonasS.innerHTML = `
    <path d="M170 300c60-60 330-70 420-10s70 520-20 600-340 60-410-20-60-500 10-570z" fill="#F7EFE0" stroke="#E7D6B6" stroke-width="2"/>
    <ellipse cx="960" cy="560" rx="230" ry="210" fill="#E6EEF3" stroke="#CFDDE6" stroke-width="2"/>
    <path d="M1330 330c90-70 380-60 450 20s60 420-30 500-360 70-430-20-80-430 10-500z" fill="#EEE8F3" stroke="#DCD0E7" stroke-width="2"/>
    <g font-size="17" fill="#A39A8C" letter-spacing="3" text-anchor="middle"><text x="380" y="300">LAS CASAS</text><text x="960" y="395">INTERNET</text><text x="1545" y="330">EL CENTRO DE DATOS</text>
    <text x="1660" y="770" font-size="16" letter-spacing="0" fill="#5E584F">la tienda</text></g>`;
  const ZT = [[120, 150, 470, 170, "net-fibra", "10.20.1.0/24", "#F7EFE0", "#E5D2AE"], [120, 345, 470, 170, "net-4g", "10.20.2.0/24", "#F7EFE0", "#E5D2AE"],
    [120, 540, 470, 170, "net-mala", "10.20.3.0/24", "#F7EFE0", "#E5D2AE"], [650, 150, 420, 560, "net-core", "10.30.0.0/24", "#E9F0F4", "#C9D9E3"],
    [1130, 150, 670, 560, "net-dc", "10.40.0.0/24", "#F0EAF4", "#D8CBE4"], [120, 780, 1680, 150, "net-mgmt", "10.50.0.0/24", "#F2EFEA", "#D9D2C4"]];
  zonasT.innerHTML = ZT.map(([x, y, w, h, n, sub, f, b]) =>
    `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="22" fill="${f}" stroke="${b}" stroke-width="2" stroke-dasharray="7 6"/>
     <text x="${x + 18}" y="${y + 28}" font-size="16" fill="#8A8377">${n}<tspan class="ip" font-size="14" fill="#A39A8C" dx="10">${sub}</tspan></text>`).join("")
    + `<path d="M160 830H1760" stroke="#9B8FB8" stroke-width="3" opacity=".6"/>`
    + GESTION.map((id) => `<path d="M${N[id].t[0]} ${N[id].t[1] + 44}V830" stroke="#9B8FB8" stroke-width="1.6" stroke-dasharray="5 5" opacity=".7"/>`).join("")
    + ["ct", "gr", "pr", "ne"].map((id) => `<path d="M${N[id].t[0]} 830V${N[id].t[1] - 22}" stroke="#9B8FB8" stroke-width="2"/>`).join("");

  /* ---------- cables ---------- */
  const gC = $("cables");
  const cables = [];                   // {a,b,vista,path,flujo,etq,clave}
  function crearCables(lista, vista) {
    for (const [a, b, etq] of lista) {
      const g = el("g", { class: "cable", "data-cable": `${a}-${b}` }, gC);
      const hit = el("path", { fill: "none", stroke: "transparent", "stroke-width": 24 }, g);
      const path = el("path", { fill: "none", "stroke-linecap": "round" }, g);
      const flujo = el("path", { fill: "none", stroke: "#fff", "stroke-linecap": "round", "stroke-dasharray": "2 22", opacity: 0 }, g);
      let t = null;
      if (etq) t = el("text", { class: "ip", "font-size": 12.5, fill: "#8A8377", "text-anchor": "middle" }, g), t.textContent = etq;
      cables.push({ a, b, vista, g, hit, path, flujo, etq: t, clave: `${a}-${b}` });
    }
  }
  crearCables(CABLES_S, "sencilla");
  crearCables(CABLES_T, "tecnica");

  /* ---------- equipos ---------- */
  const gN = $("nodos");
  const nodos = {};
  for (const id in N) {
    const n = N[id];
    const g = el("g", { class: "nodo", "data-nodo": id }, gN);
    const fondo = el("circle", { r: 34, fill: CARTA, class: "fondo-nodo", opacity: 0 }, g);
    const icos = n.ico.map((ic) => {
      if (!ic) return null;
      const gi = el("g", { fill: CARTA, stroke: TINTA, "stroke-width": 3, "stroke-linejoin": "round", "stroke-linecap": "round" }, g);
      gi.innerHTML = ICONO[ic];
      gi.querySelectorAll(".lin").forEach((p) => p.setAttribute("fill", "none"));
      gi.querySelectorAll(".rel").forEach((p) => { p.setAttribute("fill", TINTA); p.setAttribute("stroke", "none"); });
      gi.querySelectorAll(".txt").forEach((p) => { p.setAttribute("fill", "#5E584F"); p.setAttribute("stroke", "none"); });
      return gi;
    });
    if (n.ico[0] && n.ico[0] === n.ico[1]) icos[1] = null;      // mismo icono en las dos vistas
    const corto = el("text", { "text-anchor": "middle", "font-size": 16, fill: "#5E584F" }, g);
    corto.textContent = n.corto || "";
    const nombre = el("text", { "text-anchor": "middle", "font-size": 15, fill: TINTA, "paint-order": "stroke", stroke: "#F4F1EA", "stroke-width": 4 }, g);
    nombre.textContent = n.cont;
    const ip = el("text", { class: "ip", "text-anchor": "middle", "font-size": 12.5, fill: "#7A7368", "paint-order": "stroke", stroke: "#F4F1EA", "stroke-width": 4 }, g);
    ip.textContent = n.ip;
    nodos[id] = { g, icos, corto, nombre, ip, fondo };
  }
  // la ruta del paquete y los pines van encima
  const gRuta = $("ruta");

  /* ---------- pines de las 5 capas ---------- */
  const CAPAS = ["enlace", "red", "transporte", "seguridad", "aplicacion"];
  const NOMBRE_CAPA = { enlace: "Enlace — la fila del router", red: "Red — los puertos del NAT", transporte: "Transporte — los paquetes perdidos", seguridad: "Seguridad — los saludos iniciales", aplicacion: "Aplicación — la tienda llena" };
  const gP = $("pines");
  const pines = CAPAS.map((c, i) => {
    const g = el("g", { class: "pin", "data-pin": c }, gP);
    g.innerHTML = `<circle class="onda" cy="-14" r="22" fill="none" stroke="${COLOR[c]}" stroke-width="2.5"/>
      <circle cy="-14" r="30" fill="${COLOR[c]}" opacity=".16"/>
      <path class="gota" d="M0 22c-14-16-22-26-22-36a22 22 0 0 1 44 0c0 10-8 20-22 36z" fill="${COLOR[c]}"/>
      <text y="-7" text-anchor="middle" fill="#fff" font-size="20" font-weight="700">${i + 1}</text>`;
    return g;
  });
  function posPin(c) {
    const m = suave(CH.mezcla);
    if (c === "enlace") return [pos.r4[0], pos.r4[1] - 52];
    if (c === "red") return [pos.rf[0], pos.rf[1] - 52];
    if (c === "transporte") {                 // sobre el cable de la red mala
      const dest = [lerp(pos.nube[0], pos.cs[0], m), lerp(pos.nube[1], pos.cs[1], m)];
      return [lerp(pos.rm[0], dest[0], .42), lerp(pos.rm[1], dest[1], .42) - 22];
    }
    if (c === "seguridad") return [pos.ed[0], pos.ed[1] - 62];
    return [lerp(pos.a1[0], pos.a2[0], m), lerp(pos.a1[1], pos.a2[1], m) - 58];
  }
  CH.lugarCapa = (c) => {                    // dónde vuela la cámara para entrar a una capa
    const p = posPin(c);
    return { x: p[0], y: p[1] + 52, nodo: { enlace: "r4", red: "rf", transporte: null, seguridad: "ed", aplicacion: CH.mezcla > .5 ? "a2" : "a1" }[c] };
  };

  /* ---------- cámara ---------- */
  function aplicarCamara() {
    const { x, y, z } = CH.cam, s = s0 * z;
    mundo.setAttribute("transform", `translate(${W / 2} ${H / 2 + 30}) scale(${s}) translate(${-x} ${-y})`);
  }
  CH.aPantalla = (wx, wy) => {
    const s = s0 * CH.cam.z;
    return [(wx - CH.cam.x) * s + W / 2, (wy - CH.cam.y) * s + H / 2 + 30];
  };
  CH.escala = () => s0 * CH.cam.z;
  /* el mapa no se puede «perder»: no se aleja más que la vista completa
     y lo que se ve siempre queda dentro del mapa (centrado si cabe entero) */
  const Z_MIN = 1, Z_MAX = 4.5, MARGEN = 40;
  function limitar(c) {
    const z = clamp(c.z, Z_MIN, Z_MAX), s = s0 * z;
    const ejes = (v, antes, despues, total, centro) => {
      const lo = antes / s - MARGEN, hi = total + MARGEN - despues / s;
      return lo > hi ? centro : clamp(v, lo, hi);
    };
    return { x: ejes(c.x, W / 2, W / 2, ANCHO, 960), y: ejes(c.y, H / 2 + 30, H / 2 - 30, ALTO, 560), z };
  }
  CH.limitar = limitar;
  CH.aMundo = (sx, sy) => {
    const s = s0 * CH.cam.z;
    return [(sx - W / 2) / s + CH.cam.x, (sy - H / 2 - 30) / s + CH.cam.y];
  };
  CH.pos = (id) => pos[id];
  const INICIO = { x: 960, y: 560, z: 1 };
  let vuelo = null;
  CH.volar = (dest, ms = 1100) => new Promise((ok) => {
    cancelAnimationFrame(vuelo);
    const a = { ...CH.cam }, b = { x: dest.x ?? a.x, y: dest.y ?? a.y, z: dest.z ?? a.z };
    const dist = Math.hypot(b.x - a.x, b.y - a.y);
    const hundir = Math.min(.38, dist / 2600);            // se aleja un poco a mitad del vuelo (como Google Earth)
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) ms = 1;
    const t0 = performance.now();
    const paso = (ahora) => {
      const k = Math.min(1, (ahora - t0) / ms), e = suave(k);
      CH.cam.x = lerp(a.x, b.x, e); CH.cam.y = lerp(a.y, b.y, e);
      CH.cam.z = Math.exp(lerp(Math.log(a.z), Math.log(b.z), e)) * (1 - hundir * Math.sin(Math.PI * k));
      aplicarCamara();
      if (k < 1) vuelo = requestAnimationFrame(paso); else ok();
    };
    vuelo = requestAnimationFrame(paso);
  });
  CH.inicio = () => CH.volar(INICIO, 1000);

  /* ---------- arrastrar, rueda, clic ---------- */
  let abajo = null;
  svg.addEventListener("pointerdown", (e) => {
    if (CH.modo === "adentro") return;
    abajo = { x: e.clientX, y: e.clientY, cx: CH.cam.x, cy: CH.cam.y, movio: false, objetivo: e.target };
    svg.setPointerCapture(e.pointerId);
  });
  svg.addEventListener("pointermove", (e) => {
    if (abajo) {
      const dx = e.clientX - abajo.x, dy = e.clientY - abajo.y;
      if (Math.hypot(dx, dy) > 4) { abajo.movio = true; svg.classList.add("arrastrando"); ocultarTip(); }
      if (abajo.movio) {
        cancelAnimationFrame(vuelo);
        const s = CH.escala();
        Object.assign(CH.cam, limitar({ x: abajo.cx - dx / s, y: abajo.cy - dy / s, z: CH.cam.z })); aplicarCamara();
      }
      return;
    }
    revisarTip(e);
  });
  svg.addEventListener("pointerup", (e) => {
    svg.classList.remove("arrastrando");
    if (!abajo) return;
    const a = abajo; abajo = null;
    if (a.movio) return;
    const pin = a.objetivo.closest?.("[data-pin]");
    const nodo = a.objetivo.closest?.("[data-nodo]");
    if (pin) CH.entrar?.(pin.dataset.pin);
    else if (nodo && CH.modo !== "paquete") abrirFicha(nodo.dataset.nodo);
  });
  svg.addEventListener("pointerleave", ocultarTip);
  svg.addEventListener("wheel", (e) => {
    if (CH.modo === "adentro") return;
    e.preventDefault();
    cancelAnimationFrame(vuelo);
    const antes = CH.aMundo(e.clientX, e.clientY);
    CH.cam.z = clamp(CH.cam.z * Math.exp(-e.deltaY * .0013), Z_MIN, Z_MAX);
    const despues = CH.aMundo(e.clientX, e.clientY);
    CH.cam.x += antes[0] - despues[0]; CH.cam.y += antes[1] - despues[1];
    Object.assign(CH.cam, limitar(CH.cam));
    aplicarCamara();
  }, { passive: false });
  $("z-mas").onclick = () => CH.volar(limitar({ ...CH.cam, z: CH.cam.z * 1.6 }), 450);
  $("z-menos").onclick = () => CH.volar(limitar({ ...CH.cam, z: CH.cam.z / 1.6 }), 450);
  $("z-todo").onclick = () => CH.volver();
  $("inicio").onclick = () => CH.volver();
  $("mini").onclick = (e) => {
    const r = e.currentTarget.getBoundingClientRect();
    CH.volar(limitar({ x: ((e.clientX - r.left - 8) / (r.width - 16)) * ANCHO, y: ((e.clientY - r.top - 8) / (r.height - 16)) * ALTO, z: CH.cam.z }), 600);
  };

  /* ---------- tooltip de pines, equipos y cables ---------- */
  const tip = $("tip");
  function ocultarTip() { tip.hidden = true; }
  function mostrarTip(html, x, y) {
    tip.innerHTML = html; tip.hidden = false;
    const r = tip.getBoundingClientRect();
    tip.style.left = `${clamp(x - r.width / 2, 10, W - r.width - 10)}px`;
    tip.style.top = `${y - r.height - 18 < 70 ? y + 24 : y - r.height - 18}px`;
  }
  function revisarTip(e) {
    if (CH.modo === "adentro") return ocultarTip();
    const t = e.target;
    const pin = t.closest?.("[data-pin]");
    if (pin) {
      const c = pin.dataset.pin;
      return mostrarTip(`<b>${CAPAS.indexOf(c) + 1} · ${NOMBRE_CAPA[c]}</b><br><small>Toca para entrar</small>`, e.clientX, e.clientY);
    }
    const nodo = t.closest?.("[data-nodo]");
    if (nodo) {
      const n = N[nodo.dataset.nodo];
      return mostrarTip(`<b>${n.nombre}</b><br><span class="mono">${n.cont}${n.ip ? " · " + n.ip.replace("│", "·") : ""}</span><br><small>Toca para ver su configuración</small>`, e.clientX, e.clientY);
    }
    const cab = t.closest?.("[data-cable]");
    if (cab && CH.trafico) {
      const c = cables.find((x) => x.g === cab);
      const nivel = nivelCable(c.a, c.b);
      const cap = capacidad(c.a, c.b);
      const estado = CH.actividad
        ? (nivel > .8 ? "lleno" : nivel > .35 ? "con tráfico" : "casi vacío") + ` — ${CH.actividad.texto}`
        : "sin medición en curso (solo tráfico de fondo)";
      return mostrarTip(`<b>${N[c.a].nombre} → ${N[c.b].nombre}</b><br>capacidad: ${cap}<br>estado: ${estado}<span class="barra"><i style="width:${Math.round(nivel * 100)}%"></i></span>`
        + (nivel > .8 ? "<br><small>este cable está lleno: aquí está el cuello de botella</small>" : ""), e.clientX, e.clientY);
    }
    ocultarTip();
  }
  function capacidad(a, b) {
    const n = N[a].perfil && N[a].tipo === "agente" ? N[a] : null;
    if (n) return ACCESO[n.perfil] + ` (perfil ${n.perfil})`;
    if (N[a].tipo === "router") return "red del proveedor (el límite está en el acceso)";
    return "red interna del laboratorio (sin límite artificial)";
  }

  /* ---------- tráfico: cuánto se llena cada cable según la medición en curso ----------
     No inventa Mbit/s: solo marca qué cables usa la medición que está corriendo y si los satura. */
  function nivelCable(a, b) {
    const act = CH.actividad;
    if (!act) return .06;
    const k = `${a}-${b}`, f = act.fase || {};
    const camino = (ids) => ids.some((x) => k === x);
    const t = (lista, v) => (camino(lista) ? v : 0);
    const carga = f.id && f.id !== "base";
    switch (act.capa) {
      case "enlace": return Math.max(t(["a4-r4", "r4-nube", "r4-cs"], carga ? 1 : .12), t(["nube-ed", "cs-ed"], carga ? .55 : .08), t(["ed-a1", "ed-a2", "ed-a3", "ed-ds", "ds-a1", "ds-a2", "ds-a3"], carga ? .35 : .05), .04);
      case "red": return Math.max(t(["af-rf"], .55), t(["rf-nube", "rf-cs"], f.problema ? .45 : .3), t(["nube-ed", "cs-ed"], .3), .04);
      case "transporte": return Math.max(t(["am-rm", "rm-nube", "rm-cs"], f.problema ? .22 : .88), t(["nube-ed", "cs-ed"], f.problema ? .1 : .3), .04);
      case "seguridad": return Math.max(t(["am-rm", "rm-nube", "rm-cs", "nube-ed", "cs-ed"], .12), .04);
      case "aplicacion": return Math.max(t(["af-rf", "rf-nube", "rf-cs"], .55), t(["nube-ed", "cs-ed"], .6), t(["ed-a1", "ed-a2", "ed-a3", "ed-ds", "ds-a1", "ds-a2", "ds-a3"], f.problema ? 1 : .7), t(["a1-pg", "a2-pg", "a3-pg"], f.problema ? .9 : .5), .04);
    }
    return .06;
  }
  $("b-trafico").onclick = () => {
    CH.trafico = !CH.trafico;
    $("b-trafico").setAttribute("aria-pressed", CH.trafico);
    actualizarAbajo();
  };

  /* ---------- vistas: sencilla ⇄ técnica ---------- */
  let objetivoMezcla = 0;
  document.querySelectorAll("#vista button").forEach((b) => b.onclick = () => cambiarVista(b.dataset.vista));
  function cambiarVista(v) {
    CH.vista = v; objetivoMezcla = v === "tecnica" ? 1 : 0;
    document.querySelectorAll("#vista button").forEach((b) => { const on = b.dataset.vista === v; b.classList.toggle("on", on); b.setAttribute("aria-checked", on); });
    if (CH.modo === "paquete") dibujarRuta();
    history.replaceState(null, "", v === "tecnica" ? "#tecnica" : location.pathname);
  }
  CH.cambiarVista = cambiarVista;

  /* ---------- cada cuadro ---------- */
  let ultimo = performance.now(), fase = 0;
  function cuadro(ahora) {
    const dt = Math.min(.05, (ahora - ultimo) / 1000); ultimo = ahora; fase += dt;
    // mezcla entre vistas (0,7 s)
    if (CH.mezcla !== objetivoMezcla) {
      CH.mezcla = objetivoMezcla > CH.mezcla ? Math.min(1, CH.mezcla + dt / .7) : Math.max(0, CH.mezcla - dt / .7);
    }
    const m = suave(CH.mezcla), z = CH.cam.z;
    zonasS.setAttribute("opacity", 1 - m); zonasT.setAttribute("opacity", m);
    zonasS.style.display = m > .99 ? "none" : ""; zonasT.style.display = m < .01 ? "none" : "";

    // equipos
    const verIp = clamp((z - 1.5) / .4, 0, 1);              // zoom semántico: al acercarse aparecen nombre e IP
    for (const id in N) {
      const n = N[id], o = nodos[id];
      pos[id] = [lerp(n.s[0], n.t[0], m), lerp(n.s[1], n.t[1], m)];
      alfa[id] = n.soloS ? 1 - m : n.soloT ? m : 1;
      o.g.setAttribute("transform", `translate(${pos[id][0]} ${pos[id][1]})`);
      o.g.setAttribute("opacity", alfa[id]);
      o.g.style.display = alfa[id] < .01 ? "none" : "";
      if (o.icos[1]) { o.icos[0] && o.icos[0].setAttribute("opacity", 1 - m); o.icos[1].setAttribute("opacity", m); }
      const abajoY = n.ico[0] === "nube" ? 0 : n.tipo === "db" ? 44 : n.tipo === "agente" ? (m > .5 ? 40 : 58) : 50;
      o.corto.setAttribute("y", abajoY); o.corto.setAttribute("opacity", (1 - m) * (1 - verIp));
      o.nombre.setAttribute("y", abajoY + (m > .5 ? 0 : 0)); o.nombre.setAttribute("opacity", Math.max(m, verIp));
      o.ip.setAttribute("y", abajoY + 17); o.ip.setAttribute("opacity", Math.max(m, verIp) * (n.ip ? 1 : 0));
      o.nombre.setAttribute("font-size", 15 + (1 - m) * 1);
      if (n.ico[0] === "nube") { o.nombre.setAttribute("opacity", m); o.ip.setAttribute("opacity", m); }
    }

    // cables (curvas en la sencilla, rectas en la técnica)
    for (const c of cables) {
      const A = pos[c.a], B = pos[c.b];
      const a = c.vista === "sencilla" ? 1 - m : m;
      c.g.setAttribute("opacity", a); c.g.style.display = a < .01 ? "none" : "";
      if (a < .01) continue;
      let d;
      if (c.vista === "sencilla") { const mx = (A[0] + B[0]) / 2; d = `M${A[0]} ${A[1]}C${mx} ${A[1]} ${mx} ${B[1]} ${B[0]} ${B[1]}`; }
      else d = `M${A[0]} ${A[1]}L${B[0]} ${B[1]}`;
      c.path.setAttribute("d", d); c.hit.setAttribute("d", d); c.flujo.setAttribute("d", d);
      if (c.etq) { c.etq.setAttribute("x", lerp(A[0], B[0], .5)); c.etq.setAttribute("y", lerp(A[1], B[1], .5) - 10); }
      if (CH.trafico) {
        const nv = nivelCable(c.a, c.b);
        c.path.setAttribute("stroke", nv > .8 ? "#C0434F" : nv > .35 ? "#A8743A" : "#CDBFA6");
        c.path.setAttribute("stroke-width", 3 + nv * 12);
        c.flujo.setAttribute("opacity", nv > .3 ? .85 : 0);
        c.flujo.setAttribute("stroke-width", Math.max(2, (3 + nv * 12) / 4));
        c.flujo.setAttribute("stroke-dashoffset", -fase * (30 + nv * 120));
      } else {
        c.path.setAttribute("stroke", c.vista === "sencilla" ? "#CFC6B6" : "#BFB5A3");
        c.path.setAttribute("stroke-width", c.vista === "sencilla" ? 5 : 3);
        c.flujo.setAttribute("opacity", 0);
      }
    }
    moverPaquetes(dt);

    // pines: siempre del mismo tamaño en pantalla (más o menos)
    const k = clamp(1 / Math.sqrt(z), .55, 1.15);
    pines.forEach((g, i) => {
      const p = posPin(CAPAS[i]);
      g.setAttribute("transform", `translate(${p[0]} ${p[1]}) scale(${k})`);
      g.style.display = CH.modo === "paquete" ? "none" : "";
    });
    if (CH.modo === "paquete") moverPaqueteRuta(ahora);

    // título, nivel y minimapa
    $("titulo").classList.toggle("oculto", z > 1.25 || CH.modo !== "mapa" || CH.mezcla > .3);
    const nivel = CH.modo === "adentro" ? 3 : z > 1.5 ? 2 : 1;
    $("nivel-txt").textContent = ["", "Toda la red", "Acercando", "Dentro del equipo"][nivel];
    document.querySelectorAll("#nivel i").forEach((i, j) => i.classList.toggle("on", j < nivel));
    dibujarMini();
    requestAnimationFrame(cuadro);
  }

  /* paquetes de fondo: un puntito por cable que va y viene, siempre vivo */
  const gPq = $("paquetes");
  const puntos = cables.map((c, i) => ({ c, t: (i * .37) % 1, el: el("circle", { r: 6, fill: "#B5AB9A" }, gPq) }));
  function moverPaquetes(dt) {
    for (const p of puntos) {
      const a = p.c.vista === "sencilla" ? 1 - suave(CH.mezcla) : suave(CH.mezcla);
      if (a < .05 || p.c.g.style.display === "none") { p.el.setAttribute("opacity", 0); continue; }
      const nv = CH.trafico ? nivelCable(p.c.a, p.c.b) : .2;
      p.t = (p.t + dt * (.18 + nv * .5)) % 1;
      const largo = p.c.path.getTotalLength();
      if (!largo) continue;
      const q = p.c.path.getPointAtLength(largo * p.t);
      p.el.setAttribute("cx", q.x); p.el.setAttribute("cy", q.y);
      p.el.setAttribute("opacity", a * (CH.modo === "paquete" ? .2 : 1));
      p.el.setAttribute("fill", CH.trafico && nv > .8 ? "#C0434F" : "#B5AB9A");
      p.el.setAttribute("r", p.c.vista === "sencilla" ? 6 : 4.5);
    }
  }

  /* minimapa */
  const mini = $("mini-svg");
  mini.innerHTML = `<ellipse cx="380" cy="600" rx="260" ry="330" fill="#F7EFE0"/><ellipse cx="960" cy="560" rx="230" ry="210" fill="#E6EEF3"/><ellipse cx="1560" cy="610" rx="270" ry="300" fill="#EEE8F3"/>
    <rect id="mini-vista" fill="none" stroke="#1F1D1A" stroke-width="22" rx="30"/>`;
  function dibujarMini() {
    const r = $("mini-vista");
    const [x0, y0] = CH.aMundo(0, 0), [x1, y1] = CH.aMundo(W, H);
    const cx0 = clamp(x0, 0, ANCHO), cy0 = clamp(y0, 0, ALTO), cx1 = clamp(x1, 0, ANCHO), cy1 = clamp(y1, 0, ALTO);
    r.setAttribute("x", cx0); r.setAttribute("y", cy0);
    r.setAttribute("width", Math.max(40, cx1 - cx0)); r.setAttribute("height", Math.max(40, cy1 - cy0));
  }

  /* ---------- migas (dónde estás) ---------- */
  CH.migas = (lista) => {
    const nav = $("migas");
    nav.innerHTML = "";
    lista.forEach((m, i) => {
      if (i) { const s = document.createElement("i"); s.textContent = "›"; nav.appendChild(s); }
      if (i === lista.length - 1) { const b = document.createElement("b"); b.textContent = m.t; nav.appendChild(b); }
      else { const b = document.createElement("button"); b.textContent = m.t; b.onclick = m.fn; nav.appendChild(b); }
    });
  };

  /* volver a toda la red, salga de donde salga */
  CH.volver = async () => {
    if (CH.modo === "adentro") await CH.salir?.(false);
    cerrarFicha(); terminarPaquete();
    CH.modo = "mapa";
    CH.migas([{ t: "Toda la red" }]);
    actualizarAbajo();
    await CH.inicio();
  };

  /* ---------- ficha de un equipo ---------- */
  const ficha = $("ficha");
  const TABS = ["Resumen", "Configuración", "Interfaces"];
  function cerrarFicha() { ficha.hidden = true; document.querySelectorAll(".anillo").forEach((x) => x.remove()); }
  async function abrirFicha(id) {
    const n = N[id];
    if (!n || alfa[id] < .5) return;
    terminarPaquete();
    CH.modo = "ficha";
    CH.migas([{ t: "Toda la red", fn: CH.volver }, { t: n.nombre }]);
    actualizarAbajo();
    cerrarFicha();
    const z = Math.max(CH.cam.z, CH.vista === "tecnica" ? 2.1 : 2.3);
    const ui = +getComputedStyle(document.documentElement).getPropertyValue("--ui") || 1;
    const anchoFicha = Math.min(740 * ui, W * .46) + 60;
    await CH.volar({ x: pos[id][0] + (anchoFicha / 2) / (s0 * z), y: pos[id][1], z }, 900);
    const anillo = el("circle", { class: "anillo", r: 58, fill: "none", stroke: TINTA, "stroke-width": 2, "stroke-dasharray": "4 8", transform: `translate(${pos[id][0]} ${pos[id][1]})` }, gRuta);
    anillo.appendChild(el("animateTransform", { attributeName: "transform", type: "rotate", additive: "sum", from: "0", to: "360", dur: "18s", repeatCount: "indefinite" }));
    ficha.innerHTML = htmlFicha(id, 1);
    ficha.hidden = false;
    ficha.style.animation = "none"; void ficha.offsetWidth; ficha.style.animation = "";
    ligarFicha(id);
  }
  CH.abrirFicha = abrirFicha;
  function ligarFicha(id) {
    ficha.querySelector(".x").onclick = () => CH.volver();
    ficha.querySelectorAll(".tabs button").forEach((b, i) => b.onclick = () => { ficha.innerHTML = htmlFicha(id, i); ligarFicha(id); });
  }
  const PERF = { fibra: { medio: 5, perd: "0", baja: 100, sube: 50 }, "4g": { medio: 30, perd: "0,5", baja: 20, sube: 5 }, mala: { medio: 100, perd: "3", baja: 2, sube: 1 } };
  function htmlFicha(id, tab) {
    const n = N[id];
    const icono = n.ico[1] || n.ico[0];
    const cab = `<div class="hd"><div class="ico"><svg viewBox="-40 -40 80 80"><g fill="#FFFDF9" stroke="#D9971E" stroke-width="3.5" stroke-linejoin="round" stroke-linecap="round">${ICONO[icono]}</g></svg></div>
      <div><div class="nm">${n.nombre}</div><div class="sub"><span class="mono">${n.cont}</span> · ${rol(n)}</div></div><button class="x" title="Cerrar">✕</button></div>
      <div class="tabs">${TABS.map((t, i) => `<button class="${i === tab ? "on" : ""}">${t}</button>`).join("")}</div>`;
    return cab + [resumen, configuracion, interfaces][tab](id, n);
  }
  function rol(n) {
    return { agente: "la computadora de una casa", router: "router del proveedor de internet", nube: "la red del proveedor", switch: "conecta los equipos de una red",
      dns: "traduce nombres a direcciones", bench: "equipo de pruebas", edge: "la puerta de entrada de la tienda", app: "servidor de la tienda", db: "guarda los productos y pedidos", mgmt: "monitoreo y control" }[n.tipo];
  }
  function resumen(id, n) {
    const t = {
      agente: `Aquí corre el generador de tráfico <code>chaski</code>: simula a las personas que visitan la tienda. Su conexión es de tipo <b>${n.perfil}</b> (${ACCESO[n.perfil]}).`,
      router: `Es el router del proveedor de internet de la casa. Aquí se simula la conexión <b>${n.perfil}</b> (retardo, pérdida y velocidad) y se hace el <b>NAT</b>: todo lo que sale a internet lleva la dirección del router.${id === "r4" ? " Aquí vive la capa 1 (la fila)." : id === "rf" ? " Aquí vive la capa 2 (los puertos del NAT)." : " Por su cable pasa la capa 3 (paquetes perdidos)."}`,
      nube: "Es la red del proveedor (net-core). La cruzan todos los paquetes de las casas hacia la tienda. Aquí también está el DNS.",
      switch: "Une los equipos de una misma red. No mira los paquetes más allá de la capa de enlace.",
      dns: "Cuando una casa pregunta por <code>tienda.g2.lab</code>, CoreDNS responde <code>10.30.0.80</code>. Solo conoce la zona g2.lab; todo lo demás responde «no existe».",
      bench: "Equipo de pruebas dentro de la red del proveedor; se usa para medir sin pasar por los routers de las casas.",
      edge: "Nginx: termina el cifrado (TLS 1.3, HTTP/2 y HTTP/3), aplica el límite de tasa y reparte las visitas entre los 3 servidores. Aquí vive la capa 4 (los saludos) y el «portero» de la capa 5.",
      app: "Servidor de la tienda (programa en Go). Responde <code>/api/productos</code>, <code>/api/buscar</code> y <code>/api/pedido</code> en el puerto 8000.",
      db: "PostgreSQL 16 con los productos de la tienda. Solo los servidores de la tienda hablan con ella.",
      mgmt: "Red de gestión: sirve para medir y controlar el laboratorio sin mezclarse con el tráfico de las pruebas.",
    }[n.tipo];
    return `<div class="f-lbl">QUÉ HACE</div><div class="f-txt">${t}</div>`;
  }
  function configuracion(id, n) {
    if (n.tipo === "router") {
      const p = PERF[n.perfil];
      return `<div class="f-lbl">CÓMO TRATA LO QUE BAJA A LA CASA</div>
        <div class="pipe"><div class="st"><small>entra por</small><b>core0</b></div><i>→</i>
        <div class="st" style="--c:#3D6FB6"><small>retardo y pérdida</small><b>netem</b><em>${p.medio} ms · ${p.perd} %</em></div><i>→</i>
        <div class="st" style="--c:#D9971E"><small>límite de velocidad</small><b>HTB</b><em>${p.baja} Mbit/s</em></div><i>→</i>
        <div class="st" style="--c:#C0434F"><small>la fila</small><b>pfifo</b><em>1000 paq.</em></div><i>→</i>
        <div class="st"><small>sale por</small><b>usr0</b></div></div>
        <div class="f-nota">${p.medio} ms de ida + ${p.medio} de vuelta = ${p.medio * 2} ms de ida y vuelta. La subida es igual, a ${p.sube} Mbit/s. La demo de Enlace cambia la fila a <code>fq_codel</code>.</div>
        <div class="f-lbl">NAT</div>
        <div class="f-verde">Todo lo que sale por <code>core0</code> lleva la IP del router <code>${n.ip.split("│")[1].trim()}</code> <span style="color:#8A8377">(MASQUERADE)</span>${id === "rf" ? ". En la demo de Red solo se le dejan 100 puertos (20000–20099)." : ""}</div>
        <details class="raw"><summary>▸ Los comandos que lo configuran <span>isp/perfil.sh</span></summary><pre><span class="p">#</span> el retardo y la pérdida se aplican al entrar (ifb0 = bajada)
tc qdisc add dev ifb0 root netem delay ${p.medio}ms loss ${p.perd.replace(",", ".")}% limit 20000
<span class="p">#</span> la velocidad y la fila, al salir hacia la casa
tc qdisc add dev usr0 root handle 1: htb default 10
tc class add dev usr0 parent 1: classid 1:10 htb rate ${p.baja}mbit
tc qdisc add dev usr0 parent 1:10 handle 10: pfifo limit 1000
<span class="p">#</span> NAT
iptables -t nat -A POSTROUTING -o core0 -j MASQUERADE</pre></details>`;
    }
    if (n.tipo === "edge") return `<div class="f-lbl">LO QUE HACE CON CADA VISITA</div>
        <div class="pipe"><div class="st" style="--c:#7A5BA6"><small>escucha</small><b>443</b><em>TCP y QUIC</em></div><i>→</i>
        <div class="st" style="--c:#7A5BA6"><small>cifrado</small><b>TLS 1.3</b><em>H2 y H3</em></div><i>→</i>
        <div class="st" style="--c:#C0434F"><small>portero (demo)</small><b>limit_req</b><em>315 r/s → 429</em></div><i>→</i>
        <div class="st" style="--c:#3E8E63"><small>reparte</small><b>least_conn</b><em>3 servidores</em></div></div>
        <details class="raw" open><summary>▸ Partes de la configuración <span>edge/nginx.conf · edge/upstream</span></summary><pre>listen 443 ssl;  listen 443 quic reuseport;
server_name tienda.g2.lab;
ssl_protocols TLSv1.3;
limit_req_zone $server_name zone=demo:1m rate=315r/s;
limit_req zone=demo burst=50 nodelay;  limit_req_status 429;
upstream tienda { least_conn;
  server 10.40.0.11:8000; server 10.40.0.12:8000; server 10.40.0.13:8000; }</pre></details>`;
    if (n.tipo === "dns") return `<details class="raw" open><summary>▸ Registros de la zona <span>dns/db.g2.lab</span></summary><pre>ns      IN A    10.30.0.53
tienda  IN A    10.30.0.80</pre></details><div class="f-nota">Cualquier otro nombre responde NXDOMAIN (el laboratorio no sale a internet).</div>`;
    if (n.tipo === "agente") return `<div class="f-lbl">SU CONEXIÓN</div><div class="f-txt">Perfil <b>${n.perfil}</b>: ${ACCESO[n.perfil]} de ida y vuelta${n.perfil === "4g" ? ", 0,5 % de pérdida" : n.perfil === "mala" ? ", 3 % de pérdida" : ""}. Su puerta de enlace es el router <code>${n.ip.replace(/\d+$/, "254")}</code>.</div>
        <div class="f-lbl">LO QUE PUEDE LANZAR</div><div class="f-txt"><code>chaski run</code> (visitas por segundo), <code>chaski probe</code> (una visita medida paso a paso), <code>curl</code>, <code>ping</code>.</div>`;
    if (n.tipo === "app") return `<div class="f-txt">Escucha en <code>:8000</code> (lo que reparte Nginx) y en la red de gestión <code>${{ a1: "10.50.0.41", a2: "10.50.0.42", a3: "10.50.0.43" }[id]}:9100</code> (métricas). Se conecta a <code>10.40.0.20:5432</code>.</div>`;
    if (n.tipo === "db") return `<div class="f-txt">PostgreSQL 16 · <code>max_connections=30</code> · <code>shared_buffers=32MB</code>. Escucha en <code>10.40.0.20:5432</code>.</div>`;
    return `<div class="f-txt">Sin configuración especial para las demos.</div>`;
  }
  function interfaces(id, n) {
    const L = {
      af: [["isp0", "10.20.1.10", "net-fibra"], ["mgmt0", "10.50.0.21", "net-mgmt"]], a4: [["isp0", "10.20.2.10", "net-4g"], ["mgmt0", "10.50.0.22", "net-mgmt"]],
      am: [["isp0", "10.20.3.10", "net-mala"], ["mgmt0", "10.50.0.23", "net-mgmt"]],
      rf: [["usr0", "10.20.1.254", "net-fibra (la casa)"], ["core0", "10.30.0.11", "net-core (internet)"]], r4: [["usr0", "10.20.2.254", "net-4g (la casa)"], ["core0", "10.30.0.12", "net-core (internet)"]],
      rm: [["usr0", "10.20.3.254", "net-mala (la casa)"], ["core0", "10.30.0.13", "net-core (internet)"]],
      ed: [["core0", "10.30.0.80", "net-core (las visitas)"], ["dc0", "10.40.0.80", "net-dc (los servidores)"], ["mgmt0", "10.50.0.80", "net-mgmt"]],
      a1: [["—", "10.40.0.11", "net-dc"], ["—", "10.50.0.41", "net-mgmt"]], a2: [["—", "10.40.0.12", "net-dc"], ["—", "10.50.0.42", "net-mgmt"]], a3: [["—", "10.40.0.13", "net-dc"], ["—", "10.50.0.43", "net-mgmt"]],
      pg: [["—", "10.40.0.20", "net-dc"]], dns: [["—", "10.30.0.53", "net-core"]], bench: [["—", "10.30.0.70", "net-core"]], ct: [["—", "10.50.0.5", "net-mgmt"]],
      gr: [["—", "10.50.0.30", "net-mgmt"]], pr: [["—", "10.50.0.90", "net-mgmt"]], ne: [["—", "10.50.0.91", "net-mgmt"]],
    }[id];
    if (!L) return `<div class="f-txt">Es una red, no un contenedor: ${n.ip}.</div>`;
    return `<table class="tabla">${L.map((f) => `<tr><td>${f[0]}</td><td>${f[1]}</td><td>${f[2]}</td></tr>`).join("")}</table><div class="f-nota">Fuente: compose.yml.</div>`;
  }

  /* ---------- seguir un paquete (encapsulación salto a salto) ---------- */
  const PASOS = [
    { nodo: "a4", corto: "Casa 4G", k: "LA CASA 4G", t: "Tu computadora arma el paquete",
      capas: [["HTTP", "GET /api/productos", "n"], ["TLS 1.3", "cifra todo lo de arriba", "n"], ["TCP", "puerto 51234 → 443  (el de origen es al azar)", "n"], ["IP", "10.20.2.10 → 10.30.0.80", "n"], ["Ethernet", "hacia el router 10.20.2.254", "n"]],
      nota: "Antes preguntó al DNS (10.30.0.53): <code>tienda.g2.lab</code> es <code>10.30.0.80</code>. Cada capa envuelve a la de arriba, como sobres." },
    { nodo: "r4", corto: "Router 4G", k: "EL ROUTER 4G", t: "El router cambia tu dirección (NAT)",
      capas: [["HTTP", "GET /api/productos", ""], ["TLS 1.3", "cifrado: el router no puede leer lo de arriba", ""], ["TCP", "puerto 51234 → 443", ""], ["IP", "origen <s>10.20.2.10</s> → <u>10.30.0.12</u> · destino 10.30.0.80", "on"], ["Ethernet", "nueva: de core0 hacia el siguiente equipo", "on"]],
      nota: "Solo cambia la capa de <b style='color:#3E8E63'>red</b> (y el enlace, que cambia en cada salto). Aquí también está la <b>fila</b> de la capa 1." },
    { nodo: ["nube", "cs"], corto: "Internet / DNS", k: "INTERNET (net-core)", t: "Cruza la red del proveedor",
      capas: [["HTTP", "GET /api/productos", ""], ["TLS 1.3", "cifrado", ""], ["TCP", "puerto 51234 → 443", ""], ["IP", "10.30.0.12 → 10.30.0.80", ""], ["Ethernet", "nueva otra vez", "on"]],
      nota: "Nada cambia salvo la capa de enlace. En esta misma red está CoreDNS, que respondió el nombre al principio." },
    { nodo: "ed", corto: "La puerta", k: "LA PUERTA (NGINX)", t: "Nginx abre el sobre y lo reparte",
      capas: [["HTTP", "lee: GET /api/productos", "on"], ["TLS 1.3", "aquí termina el cifrado", "fuera"], ["TCP", "conexión nueva → puerto 8000", "on"], ["IP", "10.40.0.80 → 10.40.0.12 (app-2)", "on"], ["Ethernet", "por dc0 hacia net-dc", "on"]],
      nota: "Nginx descifra, mira la petición y la manda al servidor con menos conexiones (<code>least_conn</code>). Adentro del centro de datos va sin cifrar. Aquí actúan la capa 4 (saludos) y el portero de la capa 5." },
    { nodo: "a2", corto: "La tienda", k: "LA TIENDA (app-2)", t: "El servidor responde",
      capas: [["HTTP", "200 OK · lista de productos", "on"], ["TLS 1.3", "(no hay: va dentro del centro de datos)", "fuera"], ["TCP", "8000 → puerto de Nginx", "on"], ["IP", "10.40.0.12 → 10.40.0.80", "on"], ["Ethernet", "de vuelta a la puerta", "on"]],
      nota: "app-2 consulta PostgreSQL (10.40.0.20:5432) y responde. La respuesta hace el mismo camino al revés: Nginx la vuelve a cifrar y el router 4G deshace el NAT." },
  ];
  const COL_CAPA = { HTTP: "#C0434F", "TLS 1.3": "#7A5BA6", TCP: "#3D6FB6", IP: "#3E8E63", Ethernet: "#D9971E" };
  let paso = 0, autoplay = true, relojPaso = null, pq = null;
  const tarjeta = $("tarjeta-paquete");
  const idPaso = (p) => (Array.isArray(p.nodo) ? p.nodo[CH.mezcla > .5 ? 1 : 0] : p.nodo);
  $("b-paquete").onclick = () => (CH.modo === "paquete" ? CH.volver() : empezarPaquete());
  async function empezarPaquete() {
    if (CH.modo === "adentro") await CH.salir?.();
    cerrarFicha();
    CH.modo = "paquete"; paso = 0; autoplay = true;
    $("b-paquete").setAttribute("aria-pressed", "true");
    CH.migas([{ t: "Toda la red", fn: CH.volver }, { t: "Seguir un paquete" }]);
    $("subtitulo").textContent = "";
    actualizarAbajo();
    dibujarRuta();
    irPaso(0);
  }
  function terminarPaquete() {
    if (CH.modo !== "paquete" && tarjeta.hidden) return;
    clearTimeout(relojPaso); tarjeta.hidden = true; document.querySelectorAll(".ruta").forEach((x) => x.remove());
    $("b-paquete").setAttribute("aria-pressed", "false");
    if (CH.modo === "paquete") CH.modo = "mapa";
    pq = null;
  }
  function dibujarRuta() {
    document.querySelectorAll(".ruta").forEach((x) => x.remove());
    const ids = PASOS.map(idPaso);
    const bajo = el("g", { class: "ruta" }, $("ruta-bajo"));
    for (let i = 0; i < ids.length - 1; i++) {
      el("path", { "data-tramo": i, fill: "none", stroke: "#3D6FB6", "stroke-width": 6, "stroke-linecap": "round", opacity: .9 }, bajo);
    }
    const g = el("g", { class: "ruta" }, gRuta);
    el("rect", { id: "pq", x: -16, y: -16, width: 32, height: 32, rx: 7, fill: "#3D6FB6", stroke: "#fff", "stroke-width": 4 }, g);
  }
  function tramo(i) {               // forma del cable entre el paso i y el i+1 (curva en la sencilla)
    const A = pos[idPaso(PASOS[i])], B = pos[idPaso(PASOS[i + 1])];
    if (CH.mezcla < .5) { const mx = (A[0] + B[0]) / 2; return `M${A[0]} ${A[1]}C${mx} ${A[1]} ${mx} ${B[1]} ${B[0]} ${B[1]}`; }
    return `M${A[0]} ${A[1]}L${B[0]} ${B[1]}`;
  }
  function moverPaqueteRuta(ahora) {
    const g = gRuta.querySelector(".ruta"), bajo = $("ruta-bajo").querySelector(".ruta");
    if (!g || !bajo) return;
    bajo.querySelectorAll("[data-tramo]").forEach((p) => p.setAttribute("d", tramo(+p.dataset.tramo)));
    const r = $("pq");
    let x, y;
    if (pq && ahora < pq.t0 + pq.ms) {
      const k = suave((ahora - pq.t0) / pq.ms), p = bajo.querySelector(`[data-tramo="${pq.i}"]`);
      const q = p.getPointAtLength(p.getTotalLength() * k); x = q.x; y = q.y;
    } else { [x, y] = pos[idPaso(PASOS[paso])]; y -= 58; }
    if (pq && ahora < pq.t0 + pq.ms) y -= 0;
    r.setAttribute("transform", `translate(${x} ${y})`);
  }
  async function irPaso(i) {
    clearTimeout(relojPaso);
    const antes = paso; paso = clamp(i, 0, PASOS.length - 1);
    const p = PASOS[paso], id = idPaso(p);
    if (paso === antes + 1) pq = { i: antes, t0: performance.now(), ms: 1000 };
    tarjeta.hidden = true;
    const z = 1.9;
    const ui = +getComputedStyle(document.documentElement).getPropertyValue("--ui") || 1;
    const anchoT = (Math.min(600 * ui, W * .4) + 40) / (s0 * z);       // la tarjeta va fija a la derecha: el equipo queda a la izquierda
    await CH.volar({ x: pos[id][0] + anchoT / 2, y: pos[id][1] + 20, z }, paso === antes + 1 ? 1000 : 800);
    if (CH.modo !== "paquete") return;
    tarjeta.innerHTML = `<div class="tp-k">PASO ${paso + 1} DE ${PASOS.length} · ${p.k}</div><div class="tp-t">${p.t}</div>`
      + p.capas.map(([n, txt, e]) => `<div class="capa-fila ${e === "on" ? "on" : e === "fuera" ? "apagada" : ""}" style="--c:${COL_CAPA[n]}"><b>${n}</b><span>${txt}</span></div>`).join("")
      + `<div class="tp-n">${p.nota}</div>`;
    tarjeta.hidden = false;
    tarjeta.style.animation = "none"; void tarjeta.offsetWidth; tarjeta.style.animation = "";
    pintarPasos();
    if (autoplay && paso < PASOS.length - 1) relojPaso = setTimeout(() => irPaso(paso + 1), 7000);
  }
  function pintarPasos() {
    const c = $("pasos");
    c.innerHTML = PASOS.map((p, i) => `${i ? '<span class="sep">—</span>' : ""}<button class="paso ${i < paso ? "hecho" : i === paso ? "on" : ""}" data-i="${i}">${i < paso ? "✓" : i === paso ? "●" : "○"} ${p.corto}</button>`).join("")
      + `<span class="ctl"><button data-a="-1" title="Paso anterior">◀</button><button class="pp" data-a="p" title="Pausa">${autoplay ? "❚❚" : "▶"}</button><button data-a="1" title="Paso siguiente">▶</button></span>`;
    c.querySelectorAll(".paso").forEach((b) => b.onclick = () => { autoplay = false; irPaso(+b.dataset.i); });
    c.querySelectorAll(".ctl button").forEach((b) => b.onclick = () => {
      if (b.dataset.a === "p") { autoplay = !autoplay; if (autoplay && paso === PASOS.length - 1) irPaso(0); else if (autoplay) irPaso(paso + 1); else { clearTimeout(relojPaso); pintarPasos(); } }
      else { autoplay = false; irPaso(paso + +b.dataset.a); }
    });
  }
  CH.pasoPaquete = (d) => { autoplay = false; irPaso(paso + d); };

  /* ---------- lo de abajo: ayuda, leyenda del tráfico o pasos ---------- */
  function actualizarAbajo() {
    const adentro = CH.modo === "adentro";
    $("pasos").hidden = CH.modo !== "paquete";
    $("leyenda-trafico").hidden = !CH.trafico || CH.modo === "paquete" || adentro;
    $("ayuda").hidden = CH.trafico || CH.modo === "paquete" || adentro;
    if (CH.modo === "mapa") $("subtitulo").textContent = "Hay 5 lugares donde se pierde el tiempo. Acércate a un número para descubrir cuál.";
    textoTrafico();
  }
  CH.actualizarAbajo = actualizarAbajo;
  function textoTrafico() {
    $("trafico-txt").textContent = CH.actividad
      ? `Según la medición en curso: ${CH.actividad.texto}. El grosor marca qué cables usa y cuáles se llenan.`
      : "No hay ninguna medición corriendo: solo tráfico de fondo. Lanza una capa y vuelve aquí para verla.";
  }
  CH.alCambiarActividad = textoTrafico;

  /* ---------- teclado ---------- */
  addEventListener("keydown", (e) => {
    if (e.target.closest?.("input,textarea")) return;
    if (e.key >= "1" && e.key <= "5") CH.entrar?.(CAPAS[+e.key - 1]);
    else if (e.key === "Escape") CH.volver();
    else if (e.key === "ArrowRight" || e.key === " ") {
      e.preventDefault();
      if (CH.modo === "paquete") CH.pasoPaquete(1);
      else CH.siguienteCapa?.(1);
    } else if (e.key === "ArrowLeft") {
      if (CH.modo === "paquete") CH.pasoPaquete(-1);
      else CH.siguienteCapa?.(-1);
    } else if (e.key === "t" || e.key === "T") cambiarVista(CH.vista === "tecnica" ? "sencilla" : "tecnica");
  });

  /* ---------- arranque ---------- */
  CH.CAPAS = CAPAS;
  CH.migas([{ t: "Toda la red" }]);
  if (location.hash === "#tecnica") cambiarVista("tecnica");
  aplicarCamara();
  // pequeña entrada: la cámara llega desde un poco más cerca
  CH.cam = { x: 960, y: 560, z: 1.25 }; aplicarCamara();
  requestAnimationFrame(cuadro);
  CH.volar(INICIO, 1200);
})();
