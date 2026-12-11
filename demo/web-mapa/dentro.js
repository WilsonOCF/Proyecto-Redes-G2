/* CHASKI · «adentro» de cada capa.
   Al tocar un número, la cámara vuela al equipo y este «se abre»: a la izquierda la escena animada
   (la fila, la tabla NAT, el cable, los saludos, la tienda) y a la derecha el panel con la pregunta.
   Los números salen SIEMPRE de demo/menu.py: la medición en vivo (/api/ejecutar + /api/eventos)
   o la última medición grabada (/api/grabado, /api/eventos-grabados). Nada se inventa aquí. */
(() => {
  const CH = window.CH;
  const $ = (id) => document.getElementById(id);
  const num = new Intl.NumberFormat("es-ES", { maximumFractionDigits: 1 });
  const num2 = new Intl.NumberFormat("es-ES", { maximumFractionDigits: 2 });
  const lerp = (a, b, k) => a + (b - a) * k;
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const ROJO = "#C0434F", VERDE = "#3E8E63", AZUL = "#3D6FB6", AMBAR = "#D9971E", LILA = "#7A5BA6", TINTA = "#1F1D1A", GRIS = "#A39B8E";

  /* ---------- textos de cada capa (los números se completan con la medición) ---------- */
  const T = {
    enlace: {
      n: 1, k: "CAPA DE ENLACE", caja: "DENTRO DEL ROUTER 4G", lugar: "Casa con 4G", dentro: "Dentro del router",
      pregunta: "Si alguien en casa descarga mucho, ¿por qué se te pone lento todo lo demás?",
      serie: "ping", lbl: "TU PING, SEGUNDO A SEGUNDO", unidad: "ms",
      ves: "El router 4G tiene <b>una sola fila</b> de hasta 1000 paquetes. Cuatro descargas grandes la llenan y tu ping, que es pequeño, espera detrás de todas. A eso se le llama <i>bufferbloat</i>.",
      lab: "En <code>isp-4g</code>: perfil 4G (60 ms, 20 Mbit/s) y cola <code>pfifo</code>. Desde <code>agente-4g</code>: 4 descargas de 5 MB y un ping cada 0,2 s.",
      sol: "Cambiar la cola a <code>fq_codel</code>: cada conexión tiene su propia fila y se atienden por turnos. El arreglo está en el router, no en el servidor.",
      nota: { problema: (b) => `Sin carga era ${b.base ?? "60"} ms. Una sola fila: tu ping espera detrás de las descargas.`, solucion: () => "Fila inteligente (fq_codel): las descargas siguen, pero tu ping pasa por su propio turno." },
    },
    red: {
      n: 2, k: "CAPA DE RED", caja: "DENTRO DEL ROUTER DE FIBRA · NAT", lugar: "Casa con fibra", dentro: "La tabla NAT",
      pregunta: "¿Cuántas conexiones caben detrás del router de tu casa?",
      serie: "conntrack", lbl: "CONEXIONES EN LA TABLA NAT", unidad: "",
      ves: "El router le presta un <b>número de puerto</b> a cada conexión que sale a internet. En esta prueba solo tiene 100 números y abrimos 130 conexiones a la vez.",
      lab: "En <code>isp-fibra</code>: NAT con solo 100 puertos (20000–20099). Desde <code>agente-fibra</code>: 130 conexiones TCP al puerto 8081 del edge.",
      sol: "Reutilizar la conexión: con HTTP/2 muchas peticiones viajan por una sola conexión, que usa un solo puerto del NAT.",
      nota: { problema: () => "Las que sobran no reciben ningún error: el router descarta su saludo y se quedan esperando.", solucion: () => "Una sola conexión HTTP/2 lleva las 130 peticiones: usa 1 puerto." },
    },
    transporte: {
      n: 3, k: "CAPA DE TRANSPORTE", caja: "EL CABLE DE LA RED MALA", lugar: "Red mala", dentro: "El cable",
      pregunta: "Si la red pierde paquetes, ¿cuánto se frena una descarga?",
      serie: "cwnd", lbl: "VENTANA DE TCP (paquetes en camino)", unidad: "Mbit/s",
      ves: "En la red mala se pierde <b>1 de cada 33 paquetes</b> (3 %). TCP los vuelve a enviar, pero CUBIC además <b>frena</b>: cree que hay tráfico y achica su ventana.",
      lab: "En <code>isp-mala</code>: 200 ms, 2 Mbit/s y 3 % de pérdida por sentido. El edge envía 1 MiB; se cambia <code>tcp_congestion_control</code> de <code>cubic</code> a <code>bbr</code>.",
      sol: "Usar BBR en el servidor: no frena por cada pérdida, mide el cable y lo llena. Mathis predice ≈ 0,41 Mbit/s para CUBIC.",
      nota: { problema: () => "El cable no está lleno y el servidor no está ocupado: el freno lo pone el algoritmo de TCP.", solucion: () => "BBR no frena por pérdida: mantiene el cable lleno." },
    },
    seguridad: {
      n: 4, k: "SEGURIDAD · LOS SALUDOS", caja: "EN LA PUERTA: LOS SALUDOS", lugar: "La puerta", dentro: "Los saludos",
      pregunta: "¿Cuánto tarda la primera visita antes de ver algo?",
      serie: "visita", lbl: "TIEMPO DE CADA PRIMERA VISITA", unidad: "ms",
      ves: "Antes de pedir la página hay que buscar la dirección (DNS), abrir la conexión (TCP) y acordar el cifrado (TLS). <b>Cada paso es un viaje de ida y vuelta</b>, y en la red mala cada viaje tarda 200 ms.",
      lab: "Red mala sin pérdida (200 ms). Desde <code>agente-mala</code>: <code>chaski probe</code> con HTTP/2 y con HTTP/3, 3 veces cada uno; tcpdump en <code>isp-mala</code>.",
      sol: "HTTP/3 (QUIC) junta transporte y cifrado en un solo saludo: un viaje menos. Reutilizar la conexión deja solo 1 viaje.",
      nota: { problema: () => "HTTP/2 en frío: DNS → TCP → TLS → HTTP. Cuatro viajes de 200 ms.", solucion: (b) => `HTTP/3 junta TCP y TLS: 3 viajes.${b.reut ? ` Reutilizando la conexión: ${b.reut}.` : ""}` },
    },
    aplicacion: {
      n: 5, k: "CAPA DE APLICACIÓN", caja: "DENTRO DE LA TIENDA", lugar: "La tienda", dentro: "El mostrador",
      pregunta: "¿Qué pasa si llegan tres veces más visitas de las que la tienda aguanta?",
      serie: "rt", lbl: "ESPERA DE LOS QUE SÍ ENTRAN", unidad: "ms",
      ves: "La tienda atiende unos <b>350 pedidos por segundo</b>. Llegan 1050 por segundo: primero sin control y luego con un <b>portero</b> que responde «vuelva luego» (429).",
      lab: "En el edge: <code>limit_req</code> a 315 r/s (0,9 × capacidad) y <code>nginx -s reload</code>. Desde <code>agente-fibra</code>: <code>chaski run</code> con un pico de 175 → 1050 visitas/s.",
      sol: "Rechazar rápido lo que no se puede atender (límite de tasa en el borde). Lo que más ayuda no es un servidor más grande.",
      nota: { problema: () => "Sin control: la cola crece y todos esperan muchísimo.", solucion: () => "Con portero, el exceso recibe 429 al instante y los que entran esperan poco." },
    },
  };

  /* ---------- datos ---------- */
  let info = null;
  const grab = {}, grabEv = {};
  async function cargar(c) {
    if (!info) { try { info = await (await fetch("/api/info")).json(); } catch { info = {}; } }
    if (!(c in grab)) { try { grab[c] = await (await fetch(`/api/grabado?capa=${c}`)).json(); } catch { grab[c] = null; } }
    if (!(c in grabEv)) { try { grabEv[c] = await (await fetch(`/api/eventos-grabados?capa=${c}`)).json(); } catch { grabEv[c] = []; } }
  }
  const valorSerie = (e) => (e.serie === "respuestas" ? e.rt : e.y);
  const mediana = (a) => { if (!a.length) return null; const b = [...a].sort((x, y) => x - y); return b[Math.floor(b.length / 2)]; };
  function resumir(evs) {          // fases en orden y medianas de cada serie por fase
    const fases = [], med = {};
    let f = null;
    const vals = {};
    for (const e of evs || []) {
      if (e.tipo === "fase") { f = { ...e, t0: e.t }; fases.push(f); vals[e.id] = {}; }
      else if (e.tipo === "dato" && f) {
        const add = (k, v) => { if (v == null) return; (vals[f.id][k] ||= []).push(v); };
        if (e.serie === "respuestas") { add("rt", e.rt); add("ok", e.ok); add("r429", e.r429); add("otras", e.otras); }
        else add(e.serie, e.y);
      }
    }
    for (const id in vals) { med[id] = {}; for (const k in vals[id]) med[id][k] = mediana(vals[id][k]); }
    return { fases, med };
  }

  /* ---------- formato de valores ---------- */
  function fmt(c, v, r) {
    if (v == null || Number.isNaN(v)) return ["—", ""];
    if (c === "red") return [String(Math.round(v)), "de 130"];
    const u = r?.unidad ?? T[c].unidad;
    if (u === "ms" && v >= 1000) return [num.format(Math.round(v / 100) / 10), "s"];
    if (u === "ms") return [String(Math.round(v)), "ms"];
    return [num2.format(Math.round(v * 100) / 100), u];
  }

  /* ---------- estado de la capa abierta ---------- */
  const S = { capa: null, modo: "problema", fase: null, v: {}, serie: [], serieTodo: [], fasesVivas: [], res: {}, notas: [], estado: "quieto", t0: 0, ultimo: null };
  let R = null;                      // resumen de la grabación
  let escena = null, extra = null, reproductor = null;

  /* ---------- entrar y salir ---------- */
  const dentro = $("dentro"), caja = $("caja");
  CH.entrar = async (c) => {
    if (!T[c] || S.estado === "vivo") { if (S.estado === "vivo" && c !== S.capa) aviso("Espera a que termine la medición en curso."); if (S.estado === "vivo") return; }
    if (CH.modo === "adentro" && S.capa === c) return;
    if (CH.modo === "adentro") await CH.salir(false);
    if (CH.modo === "paquete" || CH.modo === "ficha") { CH.modo = "mapa"; $("ficha").hidden = true; $("tarjeta-paquete").hidden = true; document.querySelectorAll(".ruta,.anillo").forEach((x) => x.remove()); $("b-paquete").setAttribute("aria-pressed", "false"); }
    S.capa = c;
    const t = T[c];
    document.documentElement.style.setProperty("--capa", CH.COLOR[c]);
    CH.migas([{ t: "Toda la red", fn: CH.volver }, { t: t.lugar }]);
    const carga = cargar(c);
    const lugar = CH.lugarCapa(c);
    await CH.volar({ x: lugar.x, y: lugar.y, z: 3.4 }, 1150);
    await carga;
    R = resumir(grabEv[c]);
    CH.modo = "adentro";
    document.body.classList.add("adentro");
    CH.actualizarAbajo();
    CH.migas([{ t: "Toda la red", fn: CH.volver }, { t: t.lugar, fn: () => CH.volver() }, { t: t.dentro }]);
    prepararPanel(c);
    escena = ESCENAS[c]();
    caja.style.setProperty("--prop", (escena.alto || 540) / 1000);   // el recuadro toma el alto justo de su escena
    cerrarExtra();
    abrirCaja(lugar);
    ponerModo("problema");
    history.replaceState(null, "", `#${c}`);
  };
  function abrirCaja(lugar) {
    dentro.hidden = false;
    dentro.classList.add("cerrado");
    caja.classList.add("cerrada");
    // la caja nace del equipo: empieza chica, en su lugar de la pantalla, y crece
    const [sx, sy] = CH.aPantalla(lugar.x, lugar.y);
    const r = caja.getBoundingClientRect();
    const k = Math.max(.08, (60 * CH.escala()) / r.width);
    caja.style.transition = "none";
    caja.style.transform = `translate(${sx - (r.left + r.width / 2)}px, ${sy - (r.top + r.height / 2)}px) scale(${k})`;
    void caja.offsetWidth;
    caja.style.transition = "";
    requestAnimationFrame(() => {
      caja.classList.remove("cerrada"); caja.style.transform = "";
      dentro.classList.remove("cerrado");
    });
  }
  CH.salir = async (volar = true) => {
    if (CH.modo !== "adentro") return;
    if (S.estado === "repeticion") pararReproductor();
    dentro.classList.add("cerrado");
    caja.classList.add("cerrada");
    const lugar = CH.lugarCapa(S.capa);
    const [sx, sy] = CH.aPantalla(lugar.x, lugar.y);
    const r = caja.getBoundingClientRect();
    caja.style.transform = `translate(${sx - (r.left + r.width / 2)}px, ${sy - (r.top + r.height / 2)}px) scale(.08)`;
    document.body.classList.remove("adentro");
    await new Promise((ok) => setTimeout(ok, 480));
    dentro.hidden = true;
    caja.style.transform = "";
    caja.classList.remove("grande");
    CH.modo = "mapa";
    CH.actualizarAbajo();
    history.replaceState(null, "", location.pathname);
    if (volar) await CH.volar({ z: 1.8 }, 600);
  };
  CH.siguienteCapa = (d) => {
    const i = CH.CAPAS.indexOf(S.capa);
    if (CH.modo !== "adentro") return CH.entrar(CH.CAPAS[d > 0 ? 0 : 4]);
    const j = i + d;
    if (j >= 0 && j < 5) CH.entrar(CH.CAPAS[j]);
  };

  /* ---------- panel derecho ---------- */
  function prepararPanel(c) {
    const t = T[c];
    $("p-num").textContent = t.n; $("p-capa").textContent = t.k;
    $("p-pregunta").textContent = t.pregunta;
    $("p-serie").textContent = t.lbl;
    $("caja-k").textContent = t.caja;
    $("repetir").disabled = !grabEv[c]?.length;
    S.serie = []; S.res = {}; S.notas = [];
    if (S.estado !== "vivo") S.estado = "quieto";
    pintarNumero();
  }
  document.querySelectorAll(".tog button").forEach((b) => b.onclick = () => {
    if (S.estado !== "quieto") return aviso(S.estado === "vivo" ? "La medición en curso decide qué se ve." : "Detén la repetición para cambiar.");
    ponerModo(b.dataset.modo);
  });
  function ponerModo(m) {
    S.modo = m;
    document.querySelectorAll(".tog button").forEach((b) => b.classList.toggle("on", b.dataset.modo === m));
    if (S.estado === "quieto") {
      // sin medición corriendo: se muestra la etapa grabada correspondiente
      const fp = R.fases.find((f) => f.problema);
      const fs = R.fases.find((f, i) => !f.problema && i > R.fases.indexOf(fp));
      S.fase = (m === "problema" ? fp : fs) || null;
      S.v = S.fase ? { ...(R.med[S.fase.id] || {}) } : {};
      S.serie = [];
    }
    escena?.modo?.(m);
    pintarNumero();
  }
  function base() {                  // valores de apoyo para las notas
    const r = grab[S.capa], b = {};
    const d = r?.detalle || [];
    const m = (d[0] || "").match(/sin carga:\s*([\d.]+)/); if (m) b.base = num.format(+m[1]);
    const re = d.find((x) => /reutilizada/.test(x)); if (re) b.reut = re.replace(/.*reutilizada:\s*/, "").replace(/\s*\(.*/, "");
    return b;
  }
  function pintarNumero() {
    const c = S.capa, r = grab[c], t = T[c];
    const A = $("v-antes"), D = $("v-despues"), F = $("v-flecha"), U = $("v-unidad");
    A.classList.remove("bien"); D.classList.remove("bien");
    if (S.estado !== "quieto" && S.ultimo != null) {          // durante la medición: el valor de ahora
      const [v, u] = fmt(c, S.ultimo, r);
      A.textContent = v; U.textContent = u; F.style.display = "none"; D.textContent = "";
      if (S.fase && !S.fase.problema) A.classList.add("bien");
    } else if (r?.valor_antes != null) {
      const [a, u] = fmt(c, r.valor_antes, r), [d] = fmt(c, r.valor_despues, r);
      A.textContent = a; U.textContent = u; F.style.display = "";
      D.textContent = S.modo === "solucion" ? d : "?";
      if (S.modo === "solucion") D.classList.add("bien");
    } else { A.textContent = "—"; U.textContent = ""; F.style.display = "none"; D.textContent = ""; }
    $("p-nota").textContent = S.estado === "quieto" ? t.nota[S.modo](base()) : (S.fase?.texto || "");
    const o = $("p-origen");
    if (S.estado === "vivo") o.textContent = "Medición en vivo en el laboratorio.";
    else if (S.estado === "repeticion") o.textContent = r?.fecha ? `Repetición de la medición del ${r.fecha}.` : "Repetición de la última medición.";
    else o.textContent = r?.fecha ? `Resultado grabado el ${r.fecha}. «Medir en vivo» lo repite en el laboratorio.` : "Todavía no hay una medición grabada de esta capa.";
  }
  function aviso(t) { $("p-origen").textContent = t; }

  /* ---------- los tres iconos: el recuadro crece y aparece la información abajo ---------- */
  document.querySelectorAll(".ib").forEach((b) => b.onclick = () => (extra === b.dataset.extra ? cerrarExtra() : abrirExtra(b.dataset.extra)));
  function cerrarExtra() {
    extra = null; $("extra").hidden = true; caja.classList.remove("grande");
    document.querySelectorAll(".ib").forEach((b) => b.classList.remove("on"));
  }
  function abrirExtra(cual) {
    extra = cual;
    document.querySelectorAll(".ib").forEach((b) => b.classList.toggle("on", b.dataset.extra === cual));
    caja.classList.add("grande");
    const x = $("extra"), c = S.capa, t = T[c], i = info?.[c] || {}, r = grab[c];
    x.hidden = false; x.style.animation = "none"; void x.offsetWidth; x.style.animation = "";
    const col = (color, titulo, html) => `<div class="col" style="--c:${color}"><i></i><div><b class="t">${titulo}</b>${html}</div></div>`;
    if (cual === "info") {
      x.innerHTML = `<h3>¿Qué pasa aquí? <small>${t.k.toLowerCase()}</small></h3><div class="cols">${col(AMBAR, "LO QUE VES", t.ves)}${col(AZUL, "EN EL LABORATORIO", t.lab)}${col(VERDE, "LA SOLUCIÓN", `${t.sol}<br><span style="color:#A39A8C;font-size:14px">${i.rfc || ""}</span>`)}</div>`;
    } else if (cual === "profe") {
      x.innerHTML = `<h3>Para el profesor <small>python lab.py demo ${c}</small></h3><div class="cols">
        ${col(LILA, "LA PREDICCIÓN (antes de medir)", i.prediccion || "—")}
        ${col(AZUL, "QUÉ MIRAR EN WIRESHARK", `<ul>${(i.evidencia || []).map((e) => `<li><code>${esc(e)}</code></li>`).join("")}</ul>`)}
        ${col(VERDE, "LA MEDICIÓN", `<ul>${(r?.detalle || []).map((d) => `<li>${esc(d)}</li>`).join("")}</ul><span style="color:#A39A8C;font-size:13.5px">${r?.fecha ? "grabada el " + r.fecha : ""}</span>`)}</div>`;
    } else {
      const vivo = S.serieTodo.length && S.estado !== "quieto";
      x.innerHTML = `<h3>Cada punto es una medición real <small>${vivo ? "medición en curso" : r?.fecha ? "medición grabada el " + r.fecha : ""}</small></h3><canvas id="grafica-grande"></canvas>`;
      requestAnimationFrame(dibujarGraficaGrande);
    }
  }
  const esc = (s) => String(s).replace(/[&<>]/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[ch]));

  /* ---------- medir en vivo (igual que la demo de siempre) ---------- */
  $("medir").onclick = medir;
  $("repetir").onclick = () => (S.estado === "repeticion" ? pararReproductor() : repetir());
  async function medir() {
    const c = S.capa;
    if (!c || S.estado === "vivo") return;
    pararReproductor();
    empezar("vivo");
    $("medir").disabled = true; $("medir-txt").textContent = "Midiendo…";
    const t0 = Date.now();
    const reloj = setInterval(() => estadoLab(`Midiendo · ${mmss((Date.now() - t0) / 1000)}`, "vivo"), 500);
    let idPrevio = -1, idVivo = null, leidos = 0, pidiendo = false;
    try { idPrevio = (await (await fetch("/api/eventos?desde=999999")).json()).id; } catch { /* sigue sin eventos */ }
    const traer = async () => {
      if (pidiendo) return;
      pidiendo = true;
      try {
        const d = await (await fetch(`/api/eventos?desde=${leidos}`)).json();
        if (d.id > idPrevio && d.capa === c) {
          if (idVivo !== d.id) { idVivo = d.id; if (leidos !== 0) { leidos = 0; return; } }
          d.eventos.forEach(procesar); leidos += d.eventos.length;
        }
      } catch { /* se reintenta */ } finally { pidiendo = false; }
    };
    const sondeo = setInterval(traer, 400);
    let error = null;
    try {
      const resp = await fetch(`/api/ejecutar?capa=${c}`, { method: "POST" });
      const r = await resp.json();
      if (resp.status === 409) throw new Error("Ya hay otra medición en marcha.");
      clearInterval(sondeo);
      while (pidiendo) await new Promise((ok) => setTimeout(ok, 50));
      await traer(); await traer();
      if (!r.ok || r.valor_antes == null) throw new Error((r.detalle || []).join(" ") || "El laboratorio no devolvió datos.");
      grab[c] = r; delete grabEv[c];
      try { grabEv[c] = await (await fetch(`/api/eventos-grabados?capa=${c}`)).json(); R = resumir(grabEv[c]); } catch { /* queda la anterior */ }
    } catch (e) { error = e.message; } finally { clearInterval(sondeo); clearInterval(reloj); }
    terminar();
    $("medir").disabled = false; $("medir-txt").textContent = "▶ Medir en vivo";
    if (error) {
      estadoLab("Laboratorio sin respuesta", "");
      aviso(/otra medición/.test(error) ? "Ya hay otra medición en marcha: espera unos segundos y vuelve a intentar."
        : `No se pudo medir en vivo (${error.slice(0, 120)}). ¿Está prendido Docker? Puedes ver la última medición grabada: «Repetir».`);
    } else { estadoLab("Medición terminada", "listo"); ponerModo("solucion"); aviso(`Medido ahora mismo en el laboratorio (${num.format((Date.now() - t0) / 1000)} s).`); }
  }
  function estadoLab(txt, clase) { $("estado-texto").textContent = txt; $("estado-lab").className = `pill ${clase}`; }
  const mmss = (s) => `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
  function empezar(estado) {
    S.estado = estado; S.serie = []; S.serieTodo = []; S.fasesVivas = []; S.res = {}; S.ultimo = null; S.t0 = performance.now();
    S.v = {}; S.fase = null;
    escena?.reiniciar?.();
    if (extra === "grafica") abrirExtra("grafica");
    pintarNumero();
  }
  function terminar() {
    const c = S.capa;
    S.estado = "quieto"; S.ultimo = null;
    CH.actividad = null; CH.alCambiarActividad?.();
    $("repetir").textContent = "↻ Repetir la última medición grabada"; $("repetir").disabled = !grabEv[c]?.length;
    if (extra === "grafica") abrirExtra("grafica");
    pintarNumero();
  }
  function procesar(e) {
    if (e.tipo === "fase") {
      S.fase = e; S.fasesVivas.push({ ...e, t0: e.t });
      if (e.id !== "base") { S.modo = e.problema ? "problema" : "solucion"; document.querySelectorAll(".tog button").forEach((b) => b.classList.toggle("on", b.dataset.modo === S.modo)); escena?.modo?.(S.modo); }
      CH.actividad = { capa: S.capa, fase: e, texto: `${T[S.capa].k.toLowerCase()} — ${e.texto.toLowerCase()}` };
      CH.alCambiarActividad?.();
      escena?.fase?.(e);
    } else if (e.tipo === "dato") {
      if (e.serie === "respuestas") { S.v.rt = e.rt; S.v.ok = e.ok; S.v.r429 = e.r429; S.v.otras = e.otras; }
      else S.v[e.serie] = e.y;
      const v = valorSerie(e);
      if (e.serie === T[S.capa].serie || (e.serie === "respuestas" && T[S.capa].serie === "rt")) {
        const p = { t: e.t, y: v, f: S.fase?.id, prob: !!S.fase?.problema, base: S.fase?.id === "base" };
        S.serie.push(p); S.serieTodo.push(p); S.ultimo = v;
      }
      escena?.dato?.(e);
    } else if (e.tipo === "paquete") escena?.paquete?.(e);
    else if (e.tipo === "resultado") { S.res[e.id] = e.texto; $("p-nota").textContent = `${S.fase?.texto || ""}: ${e.texto}`; }
    else if (e.tipo === "nota") S.notas.push(e.texto);
    if (S.estado !== "quieto" && e.tipo !== "resultado") pintarNumero();
  }

  /* ---------- repetir la última medición grabada (sin laboratorio) ---------- */
  function repetir() {
    const evs = grabEv[S.capa];
    if (!evs?.length) return;
    empezar("repeticion");
    const fin = evs[evs.length - 1].t, vel = fin > 30 ? 2 : 1;
    reproductor = { evs, i: 0, t0: performance.now(), vel, fin };
    $("repetir").textContent = "■ Detener la repetición";
  }
  function pararReproductor() {
    if (!reproductor) return;
    reproductor = null; terminar(); estadoLab("Laboratorio", ""); ponerModo(S.modo);
  }
  function avanzarReproductor(ahora) {
    const p = reproductor;
    if (!p) return;
    const t = ((ahora - p.t0) / 1000) * p.vel;
    while (p.i < p.evs.length && p.evs[p.i].t <= t) procesar(p.evs[p.i++]);
    estadoLab(`Repetición ×${p.vel} · ${mmss(t)}`, "vivo");
    if (p.i >= p.evs.length) { reproductor = null; terminar(); estadoLab("Repetición terminada", "listo"); ponerModo("solucion"); }
  }

  /* ---------- gráficas ---------- */
  const cg = $("grafica"), gg = cg.getContext("2d");
  function lienzo(cv) {                       // ajusta el canvas a su tamaño en pantalla (nítido)
    const r = { width: cv.clientWidth, height: cv.clientHeight }, d = devicePixelRatio || 1;   // sin la escala de la animación
    const w = Math.max(10, Math.round(r.width * d)), h = Math.max(10, Math.round(r.height * d));
    if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; }
    const ctx = cv.getContext("2d"); ctx.setTransform(d, 0, 0, d, 0, 0);
    return [ctx, r.width, r.height];
  }
  function puntosQuieto() {                   // sin medición: la serie grabada de la etapa elegida
    if (!S.fase || !grabEv[S.capa]) return [];
    const evs = grabEv[S.capa], s = T[S.capa].serie, f0 = S.fase.t;
    const i = R.fases.indexOf(R.fases.find((f) => f.id === S.fase.id)), f1 = R.fases[i + 1]?.t ?? Infinity;
    const pre = R.fases[i - 1];
    const out = [];
    for (const e of evs) {
      if (e.tipo !== "dato" || !(e.serie === s || (s === "rt" && e.serie === "respuestas"))) continue;
      if (S.capa === "enlace" && pre?.id === "base" && e.t >= pre.t && e.t < f0) out.push({ t: e.t, y: valorSerie(e), base: true });
      else if (e.t >= f0 && e.t < f1) out.push({ t: e.t, y: valorSerie(e), prob: S.fase.problema });
    }
    return out;
  }
  function dibujarGrafica(ahora) {
    const [ctx, w, h] = lienzo(cg);
    ctx.clearRect(0, 0, w, h);
    const pts = S.estado === "quieto" ? puntosQuieto() : S.serie;
    const ymax = Math.max(1, ...pts.map((p) => p.y)) * 1.15;
    ctx.strokeStyle = "#F0EAE0"; ctx.lineWidth = 1;
    for (const k of [0, .5, 1]) { ctx.beginPath(); ctx.moveTo(30, 8 + k * (h - 24)); ctx.lineTo(w, 8 + k * (h - 24)); ctx.stroke(); }
    ctx.fillStyle = GRIS; ctx.font = "12px Bahnschrift, sans-serif"; ctx.textAlign = "right";
    ctx.fillText(fmtEje(ymax), 26, 12); ctx.fillText("0", 26, h - 13); ctx.textAlign = "left";
    if (pts.length < 2) return;
    const t0 = pts[0].t, t1 = Math.max(pts[pts.length - 1].t, t0 + 5);
    // en quieto se «dibuja sola» y vuelve a empezar
    const corte = S.estado === "quieto" ? Math.floor(((ahora / 1000) % 9) / 7 * pts.length) + 2 : pts.length;
    const X = (t) => 32 + ((t - t0) / (t1 - t0)) * (w - 44), Y = (v) => 8 + (1 - v / ymax) * (h - 24);
    ctx.lineWidth = 3.2; ctx.lineJoin = ctx.lineCap = "round";
    const n = Math.min(pts.length, corte);
    for (let i = 1; i < n; i++) {
      ctx.strokeStyle = pts[i].base ? GRIS : pts[i].prob ? ROJO : VERDE;
      ctx.beginPath(); ctx.moveTo(X(pts[i - 1].t), Y(pts[i - 1].y)); ctx.lineTo(X(pts[i].t), Y(pts[i].y)); ctx.stroke();
    }
    const u = pts[n - 1];
    ctx.fillStyle = u.base ? GRIS : u.prob ? ROJO : VERDE;
    ctx.beginPath(); ctx.arc(X(u.t), Y(u.y), 6, 0, 7); ctx.fill();
    ctx.globalAlpha = .3 + .3 * Math.sin(ahora / 200); ctx.beginPath(); ctx.arc(X(u.t), Y(u.y), 12, 0, 7); ctx.strokeStyle = ctx.fillStyle; ctx.lineWidth = 2; ctx.stroke(); ctx.globalAlpha = 1;
  }
  const fmtEje = (v) => (v >= 1000 ? num.format(Math.round(v / 100) / 10) + " k" : String(Math.round(v)));
  function dibujarGraficaGrande() {
    const cv = $("grafica-grande");
    if (!cv) return;
    const [ctx, w, h] = lienzo(cv);
    const c = S.capa, s = T[c].serie;
    let pts, fases;
    if (S.serieTodo.length && S.estado !== "quieto") { pts = S.serieTodo; fases = S.fasesVivas; }
    else {
      fases = R.fases; pts = [];
      let f = null;
      for (const e of grabEv[c] || []) {
        if (e.tipo === "fase") f = e;
        if (e.tipo === "dato" && (e.serie === s || (s === "rt" && e.serie === "respuestas"))) pts.push({ t: e.t, y: valorSerie(e), prob: !!f?.problema, base: f?.id === "base" });
      }
    }
    ctx.clearRect(0, 0, w, h);
    if (!pts.length) { ctx.fillStyle = GRIS; ctx.font = "16px Segoe UI"; ctx.fillText("Todavía no hay mediciones.", 20, 40); return; }
    const t1 = Math.max(...pts.map((p) => p.t)) + 2, ymax = Math.max(...pts.map((p) => p.y)) * 1.1 || 1;
    const L = 60, Rr = w - 20, Tp = 30, B = h - 30;
    const X = (t) => L + (t / t1) * (Rr - L), Y = (v) => B - (v / ymax) * (B - Tp);
    fases.forEach((f, i) => {
      const a = X(f.t0 ?? f.t), b = X(fases[i + 1]?.t ?? t1);
      ctx.fillStyle = f.id === "base" ? "#F3F1EC" : f.problema ? "#F9ECEE" : "#EEF4EF"; ctx.fillRect(a, Tp, b - a, B - Tp);
      ctx.fillStyle = f.id === "base" ? GRIS : f.problema ? ROJO : VERDE; ctx.font = "13px Bahnschrift"; ctx.fillText(`${i + 1}. ${f.texto}`.slice(0, Math.max(8, Math.floor((b - a) / 7))), a + 6, Tp - 8);
    });
    ctx.strokeStyle = "#EEE8DD"; ctx.fillStyle = GRIS; ctx.font = "12px Bahnschrift"; ctx.textAlign = "right";
    for (const k of [0, .25, .5, .75, 1]) { const y = Y(ymax * k); ctx.beginPath(); ctx.moveTo(L, y); ctx.lineTo(Rr, y); ctx.stroke(); ctx.fillText(fmtEje(ymax * k), L - 8, y + 4); }
    ctx.textAlign = "center";
    for (let t = 0; t <= t1; t += 10) ctx.fillText(`${t} s`, X(t), B + 18);
    ctx.textAlign = "left";
    for (const p of pts) { ctx.fillStyle = p.base ? TINTA : p.prob ? ROJO : VERDE; ctx.beginPath(); ctx.arc(X(p.t), Y(p.y), 3.6, 0, 7); ctx.fill(); }
    ctx.fillStyle = GRIS; ctx.fillText(T[c].lbl.toLowerCase(), L, B + 18 + 0 * 0);
  }

  /* ---------- herramientas de dibujo ---------- */
  function rr(ctx, x, y, w, h, r, fill, stroke, lw = 2) {
    ctx.beginPath(); ctx.roundRect(x, y, w, h, Math.min(r, h / 2, w / 2));
    if (fill) { ctx.fillStyle = fill; ctx.fill(); }
    if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = lw; ctx.stroke(); }
  }
  function txt(ctx, s, x, y, { size = 16, color = "#5E584F", align = "left", font = "Bahnschrift, Segoe UI, sans-serif", peso = "" } = {}) {
    ctx.font = `${peso} ${size}px ${font}`; ctx.fillStyle = color; ctx.textAlign = align; ctx.fillText(s, x, y); ctx.textAlign = "left";
  }
  function burbuja(ctx, s, x, y, color) {
    ctx.font = "600 16px Bahnschrift, sans-serif";
    const w = ctx.measureText(s).width + 28;
    rr(ctx, x - w / 2, y - 19, w, 36, 18, color);
    txt(ctx, s, x, y + 5, { size: 16, color: "#fff", align: "center", peso: "600" });
  }
  function medidor(ctx, x, y, w, etiqueta, valor, total, color, derecha) {
    txt(ctx, etiqueta, x, y, { size: 18, color: "#5E584F" });
    txt(ctx, derecha, x + w, y, { size: 19, color: TINTA, align: "right" });
    rr(ctx, x, y + 12, w, 16, 8, "#F2EDE4");
    if (valor > 0) rr(ctx, x, y + 12, Math.max(16, w * clamp(valor / total, 0, 1)), 16, 8, color);
  }

  /* =========================================================================
     ESCENAS: cada una dibuja «adentro» de su equipo con los valores de S.v
     ========================================================================= */
  const ESCENAS = {
    /* ---- 1 · ENLACE: la fila del router ---- */
    enlace() {
      let corrida = 0, ping = null, ultimoPing = 0, cola = 0;
      return {
        alto: 400,                                          // alto del lienzo lógico (el ancho siempre es 1000)
        reiniciar() { ping = null; },
        dibujar(ctx, w, h, dt, ahora) {
          const carga = S.fase ? S.fase.id !== "base" : true;
          const fq = S.fase?.id === "fq_codel" || (S.estado === "quieto" && S.modo === "solucion");
          const objetivo = carga ? (S.v.cola ?? 0) : 0;
          cola += (objetivo - cola) * Math.min(1, dt * 3);
          const cy = h * .36, x0 = w * .14, x1 = w * .80, th = clamp(h * .19, 70, 116);
          // cables de entrada y salida
          ctx.lineCap = "round";
          ctx.strokeStyle = AMBAR; ctx.lineWidth = 12; ctx.beginPath(); ctx.moveTo(-10, cy); ctx.lineTo(x0, cy); ctx.stroke();
          ctx.lineWidth = 5; ctx.beginPath(); ctx.moveTo(x1, cy); ctx.lineTo(x1 + 60, cy); ctx.stroke();
          ctx.strokeStyle = "#CFC6B6"; ctx.beginPath(); ctx.moveTo(x1 + 60, cy); ctx.lineTo(w + 10, cy); ctx.stroke();
          txt(ctx, "de tu casa →", x0 * .5, cy + th * .78, { size: 17, color: "#8A8377", align: "center" });
          txt(ctx, "sale a 20 Mbit/s →", x1 + 14, cy + th * .78, { size: 17, color: "#8A8377" });
          // el tubo (la fila)
          rr(ctx, x0, cy - th / 2, x1 - x0, th, th / 2, "#F6EBD6", "#E3D1AE", 2.5);
          const sq = th * .44, gap = sq * .32, paso = sq + gap, xr = x1 - th * .32 - sq;
          const cap = Math.floor((xr - x0 - th * .2) / paso) + 1;
          const POR = 25;                                       // cada cuadrito ≈ 25 paquetes
          const n = Math.min(cap, Math.round(cola / POR));
          if (carga) corrida = (corrida + dt * 70) % paso;
          for (let j = 0; j < n; j++) {
            const x = xr - j * paso + corrida;
            if (x > xr + sq * .2) continue;
            rr(ctx, x, cy - sq / 2, sq, sq, sq * .2, AMBAR);
          }
          if (carga) {                                          // entran por la izquierda, salen con estela
            for (let k = 0; k < 3; k++) { const p = ((ahora / 9 + k * 24) % 72) / 72; rr(ctx, -20 + p * (x0 + 10), cy - 11, 22, 22, 5, AMBAR); }
            for (let k = 0; k < 3; k++) { ctx.globalAlpha = .65 - k * .2; const s = 18 - k * 4; rr(ctx, x1 + 8 + k * 26 + ((ahora / 7) % 26), cy - s / 2, s, s, 4, AMBAR); }
            ctx.globalAlpha = 1;
          }
          // el ping: sale uno cada 1,2 s y cruza en cámara lenta (×4)
          const ms = S.v.ping ?? (S.modo === "solucion" ? grab.enlace?.valor_despues : grab.enlace?.valor_antes) ?? 60;
          if (!ping || ahora - ultimoPing > Math.max(1400, ms * 4 + 500)) {
            ultimoPing = ahora;
            ping = { t0: ahora, ms, desde: fq ? x0 : Math.max(x0 + th * .3, xr - n * paso + paso * .5) };
          }
          const f = clamp((ahora - ping.t0) / (ping.ms * 4), 0, 1);
          const py = fq ? cy - th * .95 : cy;
          if (fq) {
            ctx.setLineDash([7, 7]); ctx.strokeStyle = AZUL; ctx.lineWidth = 2; ctx.beginPath(); ctx.moveTo(x0, py); ctx.lineTo(x1, py); ctx.stroke(); ctx.setLineDash([]);
            txt(ctx, "carril propio de tu ping", x0 + 10, py - 14, { size: 15.5, color: AZUL });
          }
          const px = lerp(ping.desde, x1 + 10, f);
          if (f < 1) {
            ctx.beginPath(); ctx.arc(px, py, 26, 0, 7); ctx.strokeStyle = "rgba(61,111,182,.3)"; ctx.lineWidth = 2; ctx.stroke();
            ctx.beginPath(); ctx.arc(px, py, sq * .42, 0, 7); ctx.fillStyle = AZUL; ctx.fill(); ctx.lineWidth = 5; ctx.strokeStyle = "#fff"; ctx.stroke();
            burbuja(ctx, `⏱ ${Math.round(ping.ms * f)} ms`, px, py - th * .5 - 30 - (fq ? 10 : 0), AZUL);
          }
          // medidor de la fila
          const my = cy + th * .5 + 70;
          medidor(ctx, x0, my, x1 - x0, "Paquetes en la fila", cola, 1000, AMBAR, `${Math.round(cola)} de 1000`);
          const pie = !carga ? "Sin descargas: la fila está vacía y el ping tarda lo normal."
            : fq ? "Fila inteligente (fq_codel): las descargas esperan en su fila y tu ping pasa por su propio turno."
              : "Una sola fila (pfifo): tu ping, que es pequeño, espera detrás de las descargas grandes.";
          txt(ctx, pie, x0, my + 64, { size: 17, color: "#5E584F", font: "Segoe UI, sans-serif" });
          txt(ctx, "cada cuadrito ≈ 25 paquetes · el punto azul es tu ping, en cámara lenta ×4", x0, my + 92, { size: 15.5, color: "#A39A8C", font: "Segoe UI, sans-serif" });
        },
      };
    },

    /* ---- 2 · RED: la tabla NAT con 100 puertos ---- */
    red() {
      let peticiones = 0, usados = 0;
      const chispas = [];
      return {
        reiniciar() { peticiones = 0; usados = 0; },
        fase(e) { if (e.id === "h2") peticiones = 0; },
        dibujar(ctx, w, h, dt, ahora) {
          const h2 = S.fase?.id === "h2";
          const obj = h2 ? 1 : (S.v.conntrack ?? 0);
          usados += (obj - usados) * Math.min(1, dt * 4);
          const u = Math.round(usados);
          const cx0 = w * .26, cx1 = w * .78, cols = 20, filas = 5;
          const celda = Math.min((cx1 - cx0) / cols, h * .075), gx = celda * .14;
          const gy0 = h * .16;
          const casaX = w * .09, casaY = gy0 + filas * celda / 2, tiendaX = w * .95;
          txt(ctx, "TABLA NAT · puertos 20000 – 20099", cx0, gy0 - 18, { size: 16, color: "#2F7A52" });
          // la casa y la tienda
          ctx.lineWidth = 3; ctx.strokeStyle = TINTA; ctx.fillStyle = "#FFFDF9";
          ctx.beginPath(); ctx.moveTo(casaX - 34, casaY + 6); ctx.lineTo(casaX, casaY - 26); ctx.lineTo(casaX + 34, casaY + 6); ctx.lineTo(casaX + 34, casaY + 38); ctx.lineTo(casaX - 34, casaY + 38); ctx.closePath(); ctx.fill(); ctx.stroke();
          txt(ctx, "tu casa", casaX, casaY + 62, { size: 16.5, color: "#8A8377", align: "center" });
          txt(ctx, "→ la tienda", tiendaX, casaY + 6, { size: 16.5, color: "#8A8377", align: "right" });
          // celdas
          for (let i = 0; i < cols * filas; i++) {
            const x = cx0 + (i % cols) * celda, y = gy0 + Math.floor(i / cols) * celda;
            const ocupado = i < u;
            rr(ctx, x + gx / 2, y + gx / 2, celda - gx, celda - gx, 5, ocupado ? (h2 ? AZUL : VERDE) : "#F4EFE6", ocupado ? null : "#E6DFD2", 1);
          }
          // flujo: de la casa a la tabla y de la tabla a la tienda
          const yMid = casaY;
          ctx.strokeStyle = "#E6DFD2"; ctx.lineWidth = 2;
          ctx.beginPath(); ctx.moveTo(casaX + 40, yMid); ctx.lineTo(cx0 - 8, yMid); ctx.moveTo(cx0 + cols * celda + 8, yMid); ctx.lineTo(tiendaX - 90, yMid); ctx.stroke();
          const k = (ahora / 1000);
          if (h2) {
            for (let j = 0; j < 6; j++) { const p = ((k * .6 + j / 6) % 1); ctx.fillStyle = AZUL; ctx.beginPath(); ctx.arc(lerp(casaX + 40, tiendaX - 90, p), yMid, 5, 0, 7); ctx.fill(); }
            if (S.estado === "quieto") peticiones = Math.min(130, peticiones + dt * 40); else peticiones = Math.min(130, peticiones + dt * 30);
            if (S.estado === "quieto" && peticiones >= 130 && (ahora % 6000) < 30) peticiones = 0;
          } else {
            for (let j = 0; j < 7; j++) { const p = ((k * .5 + j / 7) % 1); ctx.fillStyle = VERDE; ctx.beginPath(); ctx.arc(lerp(casaX + 40, cx0 - 8, p), yMid, 5, 0, 7); ctx.fill(); }
          }
          // las que no entran: SYN sin respuesta (rebotan)
          if (!h2 && u >= 99) {
            const ry = gy0 + filas * celda + 48;
            txt(ctx, "30 conexiones esperando: el router descarta su saludo (SYN) sin avisar", cx0, ry - 14, { size: 16.5, color: ROJO });
            for (let j = 0; j < 30; j++) {
              const x = cx0 + j * ((cx1 - cx0) / 30) + Math.sin(k * 3 + j) * 4, y = ry + 12 + Math.abs(Math.sin(k * 2.2 + j * .7)) * -10;
              ctx.fillStyle = ROJO; ctx.globalAlpha = .55 + .4 * Math.sin(k * 2 + j); ctx.beginPath(); ctx.arc(x, y, 5, 0, 7); ctx.fill();
            }
            ctx.globalAlpha = 1;
          }
          const my = h * .66;
          medidor(ctx, cx0, my, cx1 - cx0, "Puertos usados del NAT", h2 ? 1 : u, 100, h2 ? AZUL : VERDE, `${h2 ? 1 : u} de 100`);
          if (h2) medidor(ctx, cx0, my + 66, cx1 - cx0, "Peticiones atendidas por 1 sola conexión HTTP/2", peticiones, 130, AZUL, `${Math.round(peticiones)} de 130`);
          else medidor(ctx, cx0, my + 66, cx1 - cx0, "Conexiones que lograron entrar", u, 130, VERDE, `${u} de 130`);
        },
      };
    },

    /* ---- 3 · TRANSPORTE: el cable que pierde paquetes ---- */
    transporte() {
      let pqs = [], caidos = [], ventana = 10, kb = 0, aparecer = 0, freno = 0;
      return {
        reiniciar() { pqs = []; caidos = []; kb = 0; },
        fase() { kb = 0; pqs = []; },
        dibujar(ctx, w, h, dt, ahora) {
          const bbr = S.fase?.id === "bbr";
          const xL = w * .1, xR = w * .9, cy = h * .36;
          // la ventana: dato real si hay; en quieto, CUBIC sube y se parte a la mitad al perder (diente de sierra)
          const obj = S.v.cwnd ?? (bbr ? 40 : 10);
          if (S.estado === "quieto" && !bbr) { ventana = Math.min(obj * 1.6, ventana + dt * 2.2); }
          else ventana += (obj - ventana) * Math.min(1, dt * 2);
          const T_VIAJE = 2.4;                             // segundos de pantalla para cruzar (cámara lenta)
          aparecer += dt * Math.min(60, ventana) / T_VIAJE;
          while (aparecer >= 1) { aparecer -= 1; pqs.push({ x: 0, cae: Math.random() < .03, re: false }); }
          // cable, casa y tienda
          ctx.lineCap = "round"; ctx.strokeStyle = "#CFC6B6"; ctx.lineWidth = 14; ctx.beginPath(); ctx.moveTo(xL, cy); ctx.lineTo(xR, cy); ctx.stroke();
          txt(ctx, "tu casa (red mala)", xL, cy + 46, { size: 16, color: "#8A8377", align: "center" });
          txt(ctx, "la tienda (edge)", xR, cy + 46, { size: 16, color: "#8A8377", align: "center" });
          txt(ctx, "← los datos viajan hacia tu casa · se pierde 3 % por sentido", (xL + xR) / 2, cy - 40, { size: 16.5, color: "#A39A8C", align: "center" });
          for (const x of [xL, xR]) { ctx.beginPath(); ctx.arc(x, cy, 22, 0, 7); ctx.fillStyle = "#FFFDF9"; ctx.fill(); ctx.strokeStyle = TINTA; ctx.lineWidth = 3; ctx.stroke(); }
          // paquetes
          const vivos = [];
          for (const p of pqs) {
            p.x += dt / T_VIAJE;
            const x = lerp(xR - 30, xL + 30, p.x);
            if (p.cae && p.x > .45) {
              caidos.push({ x, y: cy, t: 0 });
              pqs.push({ x: 0, cae: false, re: true });   // TCP lo vuelve a enviar
              if (!bbr && S.estado === "quieto") { ventana = Math.max(2, ventana / 2); freno = 1.6; }
              continue;
            }
            if (p.x < 1) { vivos.push(p); rr(ctx, x - 9, cy - 9, 18, 18, 4, p.re ? "#FFFDF9" : bbr ? VERDE : AZUL, p.re ? AZUL : null, 2.5); }
            else kb += 1.46;                                // ~1460 bytes por paquete
          }
          pqs = vivos;
          caidos = caidos.filter((c) => (c.t += dt) < 1.4);
          for (const c of caidos) {
            ctx.globalAlpha = 1 - c.t / 1.4;
            txt(ctx, "✕", c.x, c.y + 40 + c.t * 60, { size: 26, color: ROJO, align: "center" });
            ctx.globalAlpha = 1;
          }
          if (freno > 0) { freno -= dt; txt(ctx, "¡pérdida! CUBIC frena: ventana a la mitad", (xL + xR) / 2, cy + 90, { size: 17, color: ROJO, align: "center" }); }
          // ventana de envío
          const vy = h * .58;
          const vn = Math.round(S.estado === "quieto" ? ventana : (S.v.cwnd ?? ventana));
          txt(ctx, `Ventana de envío (cwnd): ${vn} paquetes en camino a la vez`, xL, vy, { size: 18, color: "#5E584F" });
          const max = Math.min(60, vn), lado = Math.min(16, (xR - xL) / 64);
          for (let i = 0; i < max; i++) rr(ctx, xL + i * (lado + 4), vy + 14, lado, lado, 3, bbr ? VERDE : AZUL);
          const descargado = S.estado === "quieto" ? kb % 1024 : (S.v.kb ?? 0);
          medidor(ctx, xL, vy + 80, xR - xL, "Descargado de 1 MiB", descargado, 1024, bbr ? VERDE : AZUL, `${Math.round(descargado)} de 1024 KB`);
          const r = grab.transporte;
          const vel = r ? (bbr ? r.valor_despues : r.valor_antes) : null;
          txt(ctx, `${bbr ? "BBR" : "CUBIC"}${vel ? ` · medido: ${num2.format(vel)} Mbit/s de 2 posibles` : ""}${S.estado !== "quieto" && S.v.retrans != null ? ` · reenvíos: ${S.v.retrans}` : ""}`, xL, vy + 150, { size: 17, color: bbr ? "#2F7A52" : "#2B57A6" });
        },
      };
    },

    /* ---- 4 · SEGURIDAD: los saludos de ida y vuelta ---- */
    seguridad() {
      let t = 0, puntos = [];
      const PASOS = {
        h2: [["DNS", "¿quién es tienda.g2.lab?", true], ["TCP", "SYN · SYN-ACK"], ["TLS 1.3", "ClientHello · ServerHello"], ["HTTP/2", "GET / → 200"]],
        h3: [["DNS", "¿quién es tienda.g2.lab?", true], ["QUIC + TLS", "Initial · Handshake"], ["HTTP/3", "GET / → 200"]],
        reut: [["HTTP/2", "GET / → 200 (ya conectado)"]],
      };
      const VIAJE = 1.8;                    // segundos de pantalla por cada viaje de 200 ms (×9)
      return {
        reiniciar() { t = 0; puntos = []; },
        fase() { t = 0; },
        paquete(e) { puntos.push({ ida: e.dir === "ida", que: e.que, p: 0 }); if (puntos.length > 40) puntos.shift(); },
        dibujar(ctx, w, h, dt) {
          const id = S.fase?.id || (S.modo === "solucion" ? "h3" : "h2");
          const pasos = PASOS[id] || PASOS.h2;
          t += dt;
          const ciclo = pasos.length * VIAJE + 2.2;
          if (S.estado === "quieto" && t > ciclo) t = 0;
          const xL = w * .12, xR = w * .88, yA = h * .22, yB = h * .46;
          // casa, puerta y DNS
          const ym = (yA + yB) / 2;
          ctx.lineWidth = 3; ctx.strokeStyle = TINTA; ctx.fillStyle = "#FFFDF9";
          ctx.beginPath(); ctx.moveTo(xL - 32, ym + 4); ctx.lineTo(xL, ym - 26); ctx.lineTo(xL + 32, ym + 4); ctx.lineTo(xL + 32, ym + 34); ctx.lineTo(xL - 32, ym + 34); ctx.closePath(); ctx.fill(); ctx.stroke();
          rr(ctx, xL - 7, ym + 14, 14, 20, 1, TINTA);
          rr(ctx, xR - 30, ym - 36, 60, 72, 10, "#FFFDF9", TINTA, 3);
          ctx.beginPath(); ctx.moveTo(xR, ym - 18); ctx.lineTo(xR + 14, ym - 12); ctx.lineTo(xR + 14, ym - 3); ctx.quadraticCurveTo(xR + 14, ym + 12, xR, ym + 18); ctx.quadraticCurveTo(xR - 14, ym + 12, xR - 14, ym - 3); ctx.lineTo(xR - 14, ym - 12); ctx.closePath(); ctx.fillStyle = TINTA; ctx.fill();
          txt(ctx, "tu casa (red mala)", xL, yB + 46, { size: 16, color: "#8A8377", align: "center" });
          txt(ctx, "la puerta (Nginx)", xR, yB + 46, { size: 16, color: "#8A8377", align: "center" });
          txt(ctx, "ida →", (xL + xR) / 2, yA - 12, { size: 15.5, color: "#A39A8C", align: "center" });
          txt(ctx, "← vuelta", (xL + xR) / 2, yB + 24, { size: 15.5, color: "#A39A8C", align: "center" });
          ctx.strokeStyle = "#E6DFD2"; ctx.lineWidth = 2;
          ctx.beginPath(); ctx.moveTo(xL + 40, yA); ctx.lineTo(xR - 40, yA); ctx.moveTo(xR - 40, yB); ctx.lineTo(xL + 40, yB); ctx.stroke();
          // viaje actual (animación propia) o paquetes reales (en vivo / repetición)
          const k = Math.floor(t / VIAJE), f = (t % VIAJE) / VIAJE;
          if (S.estado === "quieto" && k < pasos.length) {
            const [nom, det] = pasos[k];
            const ida = f < .5, q = ida ? f * 2 : (f - .5) * 2;
            const x = ida ? lerp(xL + 40, xR - 40, q) : lerp(xR - 40, xL + 40, q), y = ida ? yA : yB;
            rr(ctx, x - 13, y - 13, 26, 26, 6, LILA, "#fff", 3);
            burbuja(ctx, `${nom}: ${det}`, x, y - 36, LILA);
          }
          for (const p of puntos) {
            p.p += dt / 1.3;
            if (p.p > 1) continue;
            const x = p.ida ? lerp(xL + 40, xR - 40, p.p) : lerp(xR - 40, xL + 40, p.p), y = p.ida ? yA : yB;
            rr(ctx, x - 8, y - 8, 16, 16, 4, p.que === "QUIC" ? VERDE : LILA);
          }
          puntos = puntos.filter((p) => p.p <= 1);
          // los pasos y el total
          const cy = h * .66, ancho = (xR - xL) / Math.max(4, pasos.length);
          pasos.forEach(([nom, det], i) => {
            const hecho = S.estado !== "quieto" ? true : i < k || (i === k && f > .98);
            const actual = S.estado === "quieto" && i === k;
            rr(ctx, xL + i * ancho, cy, ancho - 14, 74, 14, hecho ? "#F1ECF7" : actual ? "#FBF7FF" : "#F6F2EA", actual ? LILA : null, 2);
            txt(ctx, `${hecho ? "✓" : `${i + 1}.`} ${nom}`, xL + i * ancho + 16, cy + 30, { size: 18, color: hecho || actual ? "#5B3F86" : "#A39A8C" });
            txt(ctx, "1 viaje · 200 ms", xL + i * ancho + 16, cy + 56, { size: 15.5, color: "#8A8377", font: "Segoe UI" });
          });
          const r = grab.seguridad;
          const real = id === "reut" ? null : r ? (id === "h3" ? r.valor_despues : r.valor_antes) : null;
          const medido = S.v.visita ?? real;
          txt(ctx, `${pasos.length} ${pasos.length === 1 ? "viaje" : "viajes"} × 200 ms ≈ ${pasos.length * 200} ms${medido ? `   ·   medido: ${Math.round(medido)} ms` : ""}`, xL, cy + 122, { size: 19, color: TINTA });
          txt(ctx, "Ninguno depende de lo potente que sea el servidor: depende de cuántos viajes hacen falta.", xL, cy + 152, { size: 16.5, color: "#8A8377", font: "Segoe UI" });
        },
      };
    },

    /* ---- 5 · APLICACIÓN: la tienda, la cola y el portero ---- */
    aplicacion() {
      let gente = [], aparecer = 0, cola = 0, rechazados = [];
      return {
        alto: 470,
        reiniciar() { gente = []; cola = 0; rechazados = []; },
        fase() { cola = 0; gente = []; },
        dibujar(ctx, w, h, dt, ahora) {
          const portero = S.fase?.id === "con" || (S.estado === "quieto" && S.modo === "solucion");
          const xA = w * .06, xP = w * .42, xT = w * .86, cy = h * .34;
          const llegan = 1050, atiende = 350, deja = 315;            // de la etapa: pico 175 → 1050/s, capacidad ≈ 350/s
          const PUNTO = 30;                                          // 1 puntito = 30 visitas
          aparecer += dt * llegan / PUNTO;
          while (aparecer >= 1) { aparecer -= 1; gente.push({ x: 0, y: (Math.random() - .5) * 70 }); }
          // dibujo fijo: llegada, portero, cola, mostrador con 3 servidores
          txt(ctx, `llegan ${llegan} visitas/s`, xA, cy - 66, { size: 16, color: "#8A8377" });
          txt(ctx, "la tienda atiende ≈ 350/s", xT, cy - 92, { size: 16, color: "#8A8377", align: "center" });
          for (let i = 0; i < 3; i++) rr(ctx, xT - 60 + i * 44, cy - 66, 34, 50, 6, "#FFFDF9", TINTA, 3);
          rr(ctx, xT - 72, cy - 6, 144, 18, 6, TINTA);
          if (portero) {
            rr(ctx, xP - 10, cy - 70, 20, 140, 8, ROJO);
            txt(ctx, "portero: 315/s", xP, cy + 96, { size: 16, color: ROJO, align: "center" });
          }
          // movimiento
          const vivos = [];
          for (const p of gente) {
            p.x += dt * .35;
            const x = lerp(xA, xT - 90, p.x);
            if (portero && !p.decidido && x >= xP - 14) { p.decidido = true; if (Math.random() > deja / llegan) { rechazados.push({ x, y: cy + p.y, t: 0 }); continue; } }
            if (x >= xT - 90 - cola * 2.2) { cola += 1; continue; }
            vivos.push(p);
            ctx.fillStyle = AZUL; ctx.globalAlpha = .75; ctx.beginPath(); ctx.arc(x, cy + p.y, 5, 0, 7); ctx.fill(); ctx.globalAlpha = 1;
          }
          gente = vivos.slice(-260);
          cola = Math.max(0, cola - dt * atiende / PUNTO);
          const enCola = Math.min(Math.round(cola), 140);
          for (let i = 0; i < enCola; i++) {
            const fila = Math.floor(i / 28), col = i % 28;
            ctx.fillStyle = cola > 40 ? ROJO : AZUL; ctx.beginPath(); ctx.arc(xT - 96 - col * 11, cy + 30 + fila * 12 - 40, 4.5, 0, 7); ctx.fill();
          }
          rechazados = rechazados.filter((r) => (r.t += dt) < 1.2);
          for (const r of rechazados) { ctx.globalAlpha = 1 - r.t / 1.2; txt(ctx, "429", r.x - r.t * 140, r.y - r.t * 30, { size: 13, color: ROJO, align: "center" }); ctx.globalAlpha = 1; }
          // números
          const my = h * .62, x0 = xA, ancho = (xT + 72 - xA);
          const rg = grab.aplicacion;
          const enVivo = S.estado !== "quieto" && S.v.rt != null;
          const rt = enVivo ? S.v.rt : rg ? (portero ? rg.valor_despues : rg.valor_antes) : null;
          const [v, u] = fmt("aplicacion", rt, rg);
          txt(ctx, `${portero ? "Con portero" : "Sin control"}: los que entran esperan ${rt != null ? `${v} ${u}` : "—"}${enVivo ? " (este segundo)" : " (p99 medido)"}`, x0, my, { size: 22, color: portero ? "#2F7A52" : "#B23A47" });
          if (enVivo && S.v.ok != null) {
            const tot = (S.v.ok || 0) + (S.v.r429 || 0) + (S.v.otras || 0) || 1;
            const seg = [[S.v.ok, VERDE, "atendidas"], [S.v.r429, ROJO, "429 (portero)"], [S.v.otras, "#A39A8C", "otras / sin respuesta"]];
            let x = x0;
            seg.forEach(([n, c]) => { const ww = ancho * (n || 0) / tot; if (ww > 0) rr(ctx, x, my + 24, ww, 18, 4, c); x += ww; });
            txt(ctx, seg.map(([n, , l]) => `${l}: ${n ?? 0}`).join("   ·   ") + "   (en el último segundo)", x0, my + 66, { size: 16.5, color: "#8A8377", font: "Segoe UI" });
          } else {
            const d = (rg?.detalle || []).find((x) => (portero ? /con límite/ : /sin límite/).test(x));
            txt(ctx, d ? d.replace(/^(sin|con) límite:\s*/, "medido: ") : "", x0, my + 36, { size: 16, color: "#8A8377", font: "Segoe UI" });
          }
          txt(ctx, "1 puntito ≈ 30 visitas · la cola roja es gente esperando", x0, my + 96, { size: 15.5, color: "#A39A8C", font: "Segoe UI" });
        },
      };
    },
  };

  /* ---------- bucle de dibujo ---------- */
  const ce = $("escena");
  let antes = performance.now();
  function cuadro(ahora) {
    const dt = Math.min(.05, (ahora - antes) / 1000); antes = ahora;
    avanzarReproductor(ahora);
    if (CH.modo === "adentro" && escena) {
      // la escena se dibuja en un lienzo «lógico» de 1000×540 y se escala para llenar el recuadro:
      // así en pantallas grandes todo crece en proporción (letras incluidas) y no queda espacio vacío
      const [ctx, w, h] = lienzo(ce);
      ctx.clearRect(0, 0, w, h);
      const LW = 1000, LH = escena.alto || 540, k = Math.min(w / LW, h / LH);
      ctx.save();
      ctx.translate((w - LW * k) / 2, (h - LH * k) / 2); ctx.scale(k, k);
      escena.dibujar(ctx, LW, LH, dt, ahora);
      ctx.restore();
      dibujarGrafica(ahora);
      if (extra === "grafica" && S.estado !== "quieto" && Math.floor(ahora / 1000) !== Math.floor((ahora - dt * 1000) / 1000)) dibujarGraficaGrande();
    }
    requestAnimationFrame(cuadro);
  }
  requestAnimationFrame(cuadro);

  /* entrar directo con #enlace, #red, … */
  const h = location.hash.slice(1);
  if (T[h]) setTimeout(() => CH.entrar(h), 1300);
})();
