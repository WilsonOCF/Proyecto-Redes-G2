/* CHASKI — lógica del menú de la demo.
   Habla con demo/menu.py: GET /api/info, GET /api/grabado?capa=, POST /api/ejecutar?capa=
   Los textos «para todos» están aquí; los números salen siempre de la medición (o del último resultado grabado). */
(() => {
  const CAPAS = [
    {
      id: "enlace", nombre: "Enlace", lugar: "la fila del router", color: "#D99A0B", t: 0.13,
      titulo: "Si alguien en casa descarga mucho, ¿por qué se te pone lento todo lo demás?",
      analogia: "El router es como una caseta de peaje con una sola fila. Cuatro descargas grandes llenan la fila y tu ping, que es un auto pequeño, espera detrás de todas. A esto se le llama bufferbloat.",
      notar: "El servidor está casi sin trabajar. Todo el retraso es la fila del router, y se arregla en el router, no en el servidor.",
      mejor: "menor",
      frase: (a, d, x) => `El ping baja de ${a} a ${d}: ${x} menos espera.`,
    },
    {
      id: "red", nombre: "Red", lugar: "los puertos del NAT", color: "#2F7A4A", t: 0.31,
      titulo: "¿Cuántas conexiones caben detrás del router de tu casa?",
      analogia: "El router (NAT) le presta un número de puerto a cada conexión que sale a internet. En esta prueba solo tiene 100 números, y nosotros abrimos 130 conexiones a la vez.",
      notar: "Las conexiones que sobran no reciben ningún error: el router descarta su saludo y se quedan esperando. Para el usuario, «internet está lento».",
      mejor: "mayor",
      frase: (a, d) => `Con conexiones separadas entran ${a}. Con una sola conexión pasan ${d}.`,
    },
    {
      id: "transporte", nombre: "Transporte", lugar: "los paquetes perdidos", color: "#2B57A6", t: 0.5,
      titulo: "Si la red pierde paquetes, ¿cuánto se frena una descarga?",
      analogia: "En la red mala se pierde 1 de cada 33 paquetes (3 %). TCP los vuelve a enviar, pero el algoritmo clásico (CUBIC) además frena, porque cree que hay tráfico.",
      notar: "El enlace no está lleno y el servidor no está ocupado: el freno lo pone el algoritmo de TCP.",
      mejor: "mayor",
      frase: (a, d, x) => `BBR descarga ${x} más rápido que CUBIC: ${d} frente a ${a}.`,
    },
    {
      id: "seguridad", nombre: "Seguridad", lugar: "los saludos iniciales", color: "#6E3A9E", t: 0.69,
      titulo: "¿Cuánto tarda la primera visita antes de ver algo?",
      analogia: "Antes de pedir la página hay que buscar la dirección de la tienda (DNS), abrir la conexión (TCP) y acordar el cifrado (TLS). Cada paso es un viaje de ida y vuelta, y en la red mala cada viaje tarda 200 ms.",
      notar: "Ese tiempo no depende de lo potente que sea el servidor, sino de cuántos viajes hacen falta.",
      mejor: "menor",
      frase: (a, d) => `HTTP/3 se ahorra un viaje: ${d} en vez de ${a}.`,
    },
    {
      id: "aplicacion", nombre: "Aplicación", lugar: "la tienda", color: "#B0103A", t: 0.87,
      titulo: "¿Qué pasa si llegan tres veces más visitas de las que la tienda aguanta?",
      analogia: "La tienda atiende 350 pedidos por segundo. Le mandamos 1050 por segundo durante 10 segundos: primero sin control, y luego con un «portero» (límite de tasa) que responde «vuelva en un rato».",
      notar: "Aquí el servidor sí es el límite. Pero lo que más ayuda no es un servidor más grande, sino rechazar rápido lo que no se puede atender.",
      mejor: "menor",
      frase: (a, d) => `Con portero, los que entran esperan ${d} en vez de ${a}.`,
    },
  ];

  // Resultados de los experimentos completos (fuente: experimentos/eN/ficha.md y resultados/eN/<fecha>/resumen.md)
  const RESUMEN = [
    ["enlace", "Enlace (E2)", "4 descargas llenan el 4G", "El ping sube de <span class=cifra>60,5</span> a <span class=cifra>255 ms</span>, con el servidor al 0,5 % de CPU", "Fila inteligente (fq_codel): vuelve a 60,5 ms"],
    ["red", "Red (E3)", "1100 conexiones por un router con 1000 puertos", "Entran <span class=cifra>1000</span>; las otras 100 se quedan sin respuesta", "Reutilizar la conexión"],
    ["transporte", "Transporte (E5)", "Red mala con 3 % de paquetes perdidos", "CUBIC: <span class=cifra>0,38 Mbit/s</span>, el 19 % del enlace", "BBR: 1,79 Mbit/s, 4,7 veces más"],
    ["transporte", "Transporte (E4)", "1000 conexiones nuevas por segundo desde un cliente", "Solo <span class=cifra>471</span> por segundo: cada puerto queda 60 s en espera (TIME_WAIT)", "Reutilizar: 1000 por segundo sin errores"],
    ["seguridad", "Seguridad (E6)", "Primera visita en la red mala (200 ms por viaje)", "<span class=cifra>805 ms</span> con HTTP/2 (4 viajes); 622 ms con HTTP/3 (3 viajes)", "Reutilizar la conexión: 201 ms (1 viaje)"],
    ["aplicacion", "Aplicación (E7)", "Página de 31 archivos en la red mala", "HTTP/1.1 <span class=cifra>5,0 s</span>; HTTP/2 11,4 s; HTTP/3 14,8 s", "Varias conexiones resisten mejor la pérdida"],
    ["aplicacion", "Servidor (E8)", "Pico de 3 veces la capacidad (350 por segundo)", "Sin control: esperan <span class=cifra>9,9 s</span> y fallan 7 de cada 10", "Portero (error 429): esperan 0,07 s"],
  ];

  const $ = (id) => document.getElementById(id);
  const num = new Intl.NumberFormat("es-ES", { maximumFractionDigits: 2 });
  let info = {}, actual = null, modo = "problema", resultados = {}, ocupado = false;

  /* ---------- formato de valores ---------- */
  function valor(capa, v, r) {
    if (v == null || Number.isNaN(v)) return { texto: "—", corto: "—" };
    if (capa === "red") return { texto: `${v} <small>de 130</small>`, corto: `${v} de 130` };
    const u = r?.unidad || "";
    if (u === "ms" && v >= 1000) { const s = num.format(Math.round(v / 100) / 10); return { texto: `${s} <small>s</small>`, corto: `${s} s` }; }
    if (u === "ms") { const s = num.format(Math.round(v)); return { texto: `${s} <small>ms</small>`, corto: `${s} ms` }; }
    const s = num.format(Math.round(v * 100) / 100);
    return { texto: `${s} <small>${u}</small>`, corto: `${s} ${u}`.trim() };
  }
  const veces = (c, a, d) => {
    const x = c.mejor === "menor" ? a / d : d / a;
    return `${num.format(Math.round(x * 10) / 10)} veces`;
  };

  /* ---------- la ruta y sus paradas ---------- */
  const camino = $("ruta-camino"), chaski = $("chaski");
  const largo = camino.getTotalLength();
  function punto(t) { return camino.getPointAtLength(largo * t); }
  function ponerChaski(t) { const p = punto(t); chaski.setAttribute("transform", `translate(${p.x} ${p.y})`); }

  CAPAS.forEach((c, i) => {
    const p = punto(c.t);
    const b = document.createElement("button");
    b.type = "button"; b.className = "parada"; b.setAttribute("role", "tab"); b.id = `parada-${c.id}`;
    b.style.left = `${(p.x / 1200) * 100}%`; b.style.top = `${(p.y / 210) * 100}%`;
    b.style.setProperty("--color", c.color);
    b.setAttribute("aria-selected", "false");
    b.innerHTML = `<span class="parada-marca">${i + 1}</span><span class="parada-nombre">${c.nombre}</span><span class="parada-lugar">${c.lugar}</span>`;
    b.addEventListener("click", () => elegir(c.id));
    $("paradas").appendChild(b);
  });

  // un solo movimiento orquestado: el chaski recorre el camino al abrir la página
  let animando = null;
  function correr(desde, hasta, ms, alTerminar) {
    cancelAnimationFrame(animando);
    const t0 = performance.now();
    const paso = (ahora) => {
      const k = Math.min(1, (ahora - t0) / ms), e = k < .5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2;
      ponerChaski(desde + (hasta - desde) * e);
      if (k < 1) animando = requestAnimationFrame(paso); else if (alTerminar) alTerminar();
    };
    animando = requestAnimationFrame(paso);
  }
  const sinMovimiento = matchMedia("(prefers-reduced-motion: reduce)").matches;
  ponerChaski(0);
  if (!sinMovimiento) correr(0, 1, 2600, () => correr(1, 0, 900));

  // mientras se mide, el chaski va y viene entre la casa y la parada elegida
  let vaiven = false;
  function vaivenChaski(t) {
    vaiven = true;
    const ida = () => vaiven && correr(0, t, 1100, () => vaiven && correr(t, 0, 1100, ida));
    ida();
  }

  /* ---------- elegir una parada ---------- */
  async function elegir(id) {
    if (ocupado) return;
    actual = CAPAS.find((c) => c.id === id);
    document.querySelectorAll(".parada").forEach((b) => b.setAttribute("aria-selected", String(b.id === `parada-${id}`)));
    document.documentElement.style.setProperty("--capa", actual.color);
    if (!sinMovimiento) correr(0, actual.t, 700); else ponerChaski(actual.t);

    const i = info[id] || {};
    $("leccion-vacia").hidden = true; $("leccion-llena").hidden = false;
    $("l-capa").textContent = `Parada ${CAPAS.indexOf(actual) + 1}: ${actual.nombre}`;
    $("l-titulo").textContent = actual.titulo;
    $("l-analogia").textContent = actual.analogia;
    $("l-prediccion").textContent = i.prediccion || "—";
    $("p-mitigacion").textContent = i.mitigacion || "—";
    $("p-rfc").textContent = i.rfc || "—";
    $("p-evidencia").innerHTML = (i.evidencia || []).map((e) => `<li><code>${escapar(e)}</code></li>`).join("");
    $("p-comando").textContent = `python lab.py demo ${id}`;
    $("estado").textContent = ""; $("progreso").hidden = true;
    Detras.ocultar();
    $("repetir").hidden = true;
    revisarGrabacion(id);

    if (!resultados[id]) {
      try { resultados[id] = await (await fetch(`/api/grabado?capa=${id}`)).json(); } catch { resultados[id] = null; }
    }
    const r = resultados[id];
    $("medir-tiempo").textContent = r?.duracion_s ? `unos ${Math.round(r.duracion_s)} s` : "";
    cambiarModo("problema");
    mostrarResultado(r, false);
  }

  /* ---------- lo que pasa detrás: eventos grabados de la última medición ---------- */
  const grabaciones = {};
  async function revisarGrabacion(id) {
    if (!(id in grabaciones)) {
      try { grabaciones[id] = await (await fetch(`/api/eventos-grabados?capa=${id}`)).json(); } catch { grabaciones[id] = []; }
    }
    if (actual?.id === id && !ocupado) $("repetir").hidden = !grabaciones[id]?.length;
  }
  // la animación de arriba sigue a la etapa real: etapa con problema → «El problema»; arreglo → «La solución»
  const seguirEtapa = (c) => (e) => { if (actual === c && e.id !== "base") cambiarModo(e.problema ? "problema" : "solucion"); };

  async function repetir() {
    const c = actual, ev = grabaciones[c?.id];
    if (!c || !ev?.length || ocupado) return;
    const r = resultados[c.id], fin = ev[ev.length - 1].t;
    $("detras").scrollIntoView({ behavior: sinMovimiento ? "auto" : "smooth", block: "start" });
    await Detras.reproducir(c.id, ev, {
      previsto: fin, color: c.color, velocidad: fin > 30 ? 2 : 1, alFase: seguirEtapa(c),
      etiqueta: r?.fecha ? `Repetición: medición del ${r.fecha}` : "Repetición de la última medición",
    });
  }
  $("repetir").addEventListener("click", repetir);

  function escapar(t) { const d = document.createElement("div"); d.textContent = t; return d.innerHTML; }

  /* ---------- escena: problema o solución ---------- */
  function cambiarModo(m) {
    modo = m;
    document.querySelectorAll(".modo").forEach((b) => {
      const activo = b.dataset.modo === m;
      b.classList.toggle("activo", activo); b.setAttribute("aria-checked", String(activo));
    });
    if (!actual) return;
    const r = resultados[actual.id];
    const a = valor(actual.id, r?.valor_antes, r), d = valor(actual.id, r?.valor_despues, r);
    const esc = ESCENAS[actual.id](m, { antes: a.corto, despues: d.corto, antesNum: r?.valor_antes ?? 0, despuesNum: r?.valor_despues ?? 0 });
    $("escena").innerHTML = esc.svg;
    $("escena-pie").textContent = esc.pie;
  }
  document.querySelectorAll(".modo").forEach((b) => b.addEventListener("click", () => cambiarModo(b.dataset.modo)));

  /* ---------- resultado: antes y después ---------- */
  function mostrarResultado(r, enVivo) {
    const c = actual;
    if (!r || r.valor_antes == null) {
      $("resultado").hidden = false;
      $("r-frase").textContent = "Todavía no hay una medición de esta parada.";
      ["antes", "despues"].forEach((k) => { $(`r-${k}-barra`).style.width = "0"; $(`r-${k}-valor`).textContent = ""; $(`r-${k}-nombre`).textContent = ""; });
      $("r-notar").textContent = "Pulsa «Medir en el laboratorio» para obtenerla.";
      $("r-origen").textContent = ""; $("r-origen").className = "resultado-origen";
      $("p-detalle").innerHTML = (r?.detalle || []).map((x) => `<li>${escapar(String(x))}</li>`).join("");
      return;
    }
    const i = info[c.id] || {};
    const A = r.valor_antes, D = r.valor_despues;
    const a = valor(c.id, A, r), d = valor(c.id, D, r);
    $("resultado").hidden = false;
    $("r-frase").textContent = c.frase(a.corto, d.corto, veces(c, A, D));
    $("r-antes-nombre").textContent = `Sin arreglo: ${r.antes || i.antes || ""}`;
    $("r-despues-nombre").textContent = `Con arreglo: ${r.despues || i.despues || ""}`;
    $("r-antes-valor").innerHTML = a.texto; $("r-despues-valor").innerHTML = d.texto;
    const tope = c.id === "red" ? 130 : Math.max(A, D);
    const pct = (v) => `${Math.max(1.5, (v / tope) * 100)}%`;
    $("r-antes-barra").style.width = "0"; $("r-despues-barra").style.width = "0";
    requestAnimationFrame(() => requestAnimationFrame(() => {
      $("r-antes-barra").style.width = pct(A); $("r-despues-barra").style.width = pct(D);
    }));
    $("r-notar").textContent = c.notar;
    const o = $("r-origen");
    if (enVivo) { o.textContent = `Medido ahora mismo en el laboratorio (${num.format(r.duracion_s ?? 0)} s).`; o.className = "resultado-origen vivo"; }
    else { o.textContent = r.fecha ? `Resultado grabado el ${r.fecha}. Pulsa «Medir en el laboratorio» para repetirlo en vivo.` : ""; o.className = "resultado-origen grabado"; }
    $("p-detalle").innerHTML = (r.detalle || []).map((x) => `<li>${escapar(String(x))}</li>`).join("");
    cambiarModo(modo);
  }

  /* ---------- medir en vivo ---------- */
  async function medir() {
    if (!actual || ocupado) return;
    ocupado = true;
    const c = actual, previsto = resultados[c.id]?.duracion_s || 45;
    const boton = $("medir"); boton.disabled = true;
    boton.querySelector(".boton-medir-texto").textContent = "Midiendo…";
    $("progreso").hidden = false; $("progreso-barra").style.width = "0";
    cambiarModo("problema");
    if (!sinMovimiento) vaivenChaski(c.t);
    $("repetir").hidden = true;
    Detras.iniciar(c.id, { previsto, color: c.color, etiqueta: "En vivo", alFase: seguirEtapa(c) });
    $("detras").scrollIntoView({ behavior: sinMovimiento ? "auto" : "smooth", block: "start" });
    const t0 = Date.now();
    const reloj = setInterval(() => {
      const s = (Date.now() - t0) / 1000;
      $("progreso-barra").style.width = `${Math.min(95, (s / previsto) * 100)}%`;
      $("estado").textContent = `El laboratorio está trabajando: ${Math.round(s)} s de unos ${Math.round(previsto)} s.`;
    }, 500);
    // eventos en vivo: se piden cada 0,4 s; solo valen los de la medición que empieza ahora (id nuevo)
    let idPrevio = -1, idVivo = null, leidos = 0, pidiendo = false;
    try { idPrevio = (await (await fetch("/api/eventos?desde=999999")).json()).id; } catch { /* sin eventos: solo el resultado */ }
    const traerEventos = async () => {
      if (pidiendo) return;
      pidiendo = true;
      try {
        const d = await (await fetch(`/api/eventos?desde=${leidos}`)).json();
        if (d.id > idPrevio && d.capa === c.id) {
          if (idVivo !== d.id) {                 // primera respuesta de esta medición
            idVivo = d.id;
            if (leidos !== 0) { leidos = 0; return; }
          }
          d.eventos.forEach((e) => Detras.evento(e)); leidos += d.eventos.length;
        }
      } catch { /* se reintenta en la siguiente vuelta */ } finally { pidiendo = false; }
    };
    const sondeo = setInterval(traerEventos, 400);
    try {
      const resp = await fetch(`/api/ejecutar?capa=${c.id}`, { method: "POST" });
      const r = await resp.json();
      if (resp.status === 409) throw new Error("Ya hay otra medición en marcha. Espera a que termine.");
      clearInterval(sondeo);
      while (pidiendo) await new Promise((ok) => setTimeout(ok, 50));
      await traerEventos(); await traerEventos();       // lo que quedó pendiente
      Detras.terminar(resp.ok && r.ok);
      if (r.ok) delete grabaciones[c.id];
      if (!r.ok || r.valor_antes == null) throw new Error((r.detalle || []).join(" ") || "El laboratorio no devolvió datos.");
      r.duracion_s = r.duracion_s ?? Math.round((Date.now() - t0) / 100) / 10;
      resultados[c.id] = r;
      $("progreso-barra").style.width = "100%";
      $("estado").textContent = "Listo.";
      if (actual === c) mostrarResultado(r, true);
    } catch (e) {
      Detras.terminar(false);
      $("estado").textContent = `No se pudo medir: ${e.message} Se muestra el último resultado grabado.`;
      if (actual === c) mostrarResultado(resultados[c.id], false);
    } finally {
      clearInterval(reloj); clearInterval(sondeo); vaiven = false; ocupado = false;
      revisarGrabacion(c.id);
      boton.disabled = false; boton.querySelector(".boton-medir-texto").textContent = "Medir en el laboratorio";
      if (!sinMovimiento) correr(0, c.t, 600);
    }
  }
  $("medir").addEventListener("click", medir);

  /* ---------- restaurar ---------- */
  $("restaurar").addEventListener("click", async () => {
    if (ocupado) return;
    ocupado = true;
    const b = $("restaurar"); const texto = b.textContent; b.textContent = "Restaurando…"; b.disabled = true;
    try {
      const r = await (await fetch("/api/ejecutar?capa=restaurar", { method: "POST" })).json();
      b.textContent = r.ok ? "Red restaurada" : "No se pudo restaurar";
    } catch { b.textContent = "Sin conexión con el laboratorio"; }
    setTimeout(() => { b.textContent = texto; b.disabled = false; }, 2500);
    ocupado = false;
  });

  /* ---------- vistas ---------- */
  function verVista(v) {
    document.querySelectorAll(".vista").forEach((b) => b.classList.toggle("activa", b.dataset.vista === v));
    $("vista-camino").hidden = v !== "camino"; $("vista-resumen").hidden = v !== "resumen";
  }
  document.querySelectorAll(".vista").forEach((b) => b.addEventListener("click", () => verVista(b.dataset.vista)));
  const color = Object.fromEntries(CAPAS.map((c) => [c.id, c.color]));
  $("tabla-resumen").innerHTML = RESUMEN.map(([id, capa, hizo, medido, arreglo]) =>
    `<tr class="${capa.startsWith("Servidor") ? "servidor" : ""}" style="--color:${color[id]}"><td>${capa}</td><td>${hizo}</td><td>${medido}</td><td>${arreglo}</td></tr>`).join("");

  /* ---------- pantalla completa y teclado ---------- */
  function pantallaCompleta() {
    if (document.fullscreenElement) document.exitFullscreen(); else document.documentElement.requestFullscreen?.();
  }
  $("pantalla").addEventListener("click", pantallaCompleta);
  document.addEventListener("keydown", (e) => {
    if (e.target.closest("input, textarea") || e.ctrlKey || e.metaKey || e.altKey) return;
    const k = e.key.toLowerCase();
    if (k >= "1" && k <= "5") { verVista("camino"); elegir(CAPAS[Number(k) - 1].id); }
    else if (k === "enter" && actual && !e.target.closest("button, summary")) medir();
    else if (k === "p") cambiarModo("problema");
    else if (k === "s") cambiarModo("solucion");
    else if (k === "f") pantallaCompleta();
    else if (k === "r") verVista("resumen");
    else if (k === "c") verVista("camino");
  });

  /* ---------- datos iniciales ---------- */
  fetch("/api/info").then((r) => r.json()).then((d) => {
    info = d;
    const [h, m] = location.hash.slice(1).split("/");   // p. ej. /#seguridad o /#red/solucion (útil para ensayar)
    if (h === "resumen") verVista("resumen");
    else if (CAPAS.some((c) => c.id === h)) elegir(h).then(async () => {
      if (m === "repetir") { await revisarGrabacion(h); repetir(); } else if (m) cambiarModo(m);
    });
    else if (actual) elegir(actual.id);
  })
    .catch(() => { $("leccion-vacia").innerHTML = "<p>No hay conexión con el laboratorio. Abre esta página con <code>python demo/menu.py</code>.</p>"; });
})();
