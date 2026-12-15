/* DVelázquez - interacción de la interfaz web */
(function () {
  "use strict";

  var TEXT = { U: "Untagged", T: "Tagged", N: "—" };

  function $all(sel, ctx) { return Array.prototype.slice.call((ctx || document).querySelectorAll(sel)); }

  function marcaActiu(items, actiu) {
    items.forEach(function (el) { el.classList.toggle("actiu", el === actiu); });
  }

  /* ---------- Navegación: elemento activo del menú lateral y superior ---------- */
  function initNavegacio() {
    var nav = $all(".nav-item");
    nav.forEach(function (a) {
      a.addEventListener("click", function () { marcaActiu(nav, a); });
    });

    var topnav = document.querySelector(".topnav");
    if (topnav) {
      topnav.addEventListener("click", function (e) {
        var b = e.target.closest("button");
        if (b) marcaActiu($all("button", topnav), b);
      });
    }
  }

  /* ---------- Confirmaciones (data-confirm) ---------- */
  function initConfirmacions() {
    $all("form[data-confirm]").forEach(function (f) {
      f.addEventListener("submit", function (e) {
        if (!window.confirm(f.getAttribute("data-confirm"))) e.preventDefault();
      });
    });
    // Botones con su propia confirmación (p. ej. Borrar dentro de un formulario)
    $all("button[data-confirm]").forEach(function (b) {
      b.addEventListener("click", function (e) {
        if (!window.confirm(b.getAttribute("data-confirm"))) e.preventDefault();
      });
    });
  }

  /* ---------- Inicio → Servicios: filtro, actualización y puntos del menú ---------- */
  function initServeis() {
    var items = $all(".srv-item");
    if (!items.length) return;
    // Puntos de color del menú de la izquierda (otro marco de la misma web)
    try {
      var menu = window.top.frames["menu"] && window.top.frames["menu"].document;
      if (menu) {
        items.forEach(function (it) {
          var p = menu.querySelector("#nav-" + it.id + " .srv-punt");
          if (p) p.className = "srv-punt srv-" + it.getAttribute("data-estat");
        });
      }
    } catch (e) { /* sin marcos */ }
    // Filtro: clic en Activos / Inactivos / Con error (otra vez: todos)
    var filtre = "";
    $all(".srv-tile[data-filtre]").forEach(function (t) {
      t.addEventListener("click", function (e) {
        e.preventDefault();
        var f = t.getAttribute("data-filtre");
        filtre = filtre === f ? "" : f;
        $all(".srv-tile").forEach(function (x) { x.classList.toggle("srv-tile-sel", x.getAttribute("data-filtre") === filtre); });
        items.forEach(function (it) { it.hidden = !!filtre && it.getAttribute("data-estat") !== filtre; });
        $all(".srv-grup").forEach(function (g) { g.hidden = !g.querySelector(".srv-item:not([hidden])"); });
      });
    });
    // Actualizar cada 15 s (se recuerda mientras dure la sesión)
    var auto = document.getElementById("srv-auto");
    if (auto) {
      auto.checked = sessionStorage.getItem("srv-auto") === "1";
      auto.addEventListener("change", function () {
        sessionStorage.setItem("srv-auto", auto.checked ? "1" : "0");
        if (auto.checked) setTimeout(function () { location.reload(); }, 15000);
      });
      if (auto.checked) setTimeout(function () { if (auto.checked) location.reload(); }, 15000);
    }
  }

  /* ---------- Formularios que tardan (data-espera): el botón dice qué pasa ---------- */
  function initEspera() {
    $all("form[data-espera]").forEach(function (f) {
      f.addEventListener("submit", function (e) {
        if (e.defaultPrevented) return;
        var b = f.querySelector("button[type=submit]");
        if (!b) return;
        // Después de enviar: si se desactiva antes, el navegador no envía el formulario
        setTimeout(function () {
          b.disabled = true;
          b.textContent = f.getAttribute("data-espera");
        }, 0);
      });
    });
  }

  /* ---------- Bridge elegido en un formulario (select + "Nuevo bridge") ---------- */
  function bridgeDelForm(form) {
    var sel = form && form.querySelector("select[name='bridge']");
    if (!sel) {
      var ocult = form && form.querySelector("input[name='bridge']");
      return ocult ? ocult.value : "";
    }
    if (sel.value === "nou") {
      var nou = form.querySelector("input[name='bridge_nou']");
      return nou ? nou.value.trim() : "";
    }
    return sel.value;
  }

  /* ---------- Editor de VLAN: clic en un puerto -> Ninguna / Untagged / Tagged ---------- */
  // Hay una placa por formulario (en LAN → Bridge, una por interfaz)
  function posaEstatPort(port, estat) {
    var placa = port.closest(".faceplate");
    var form = port.closest("form");
    var vid = (form && form.querySelector("[name='vid']") ? form.querySelector("[name='vid']").value : "") || placa.getAttribute("data-vid");
    var bridge = bridgeDelForm(form) || placa.getAttribute("data-bridge") || "br0";
    var natiu = port.getAttribute("data-natiu") || "";
    var pbridge = port.getAttribute("data-pbridge") || "br0";
    var actiu = port.getAttribute("data-actiu") === "1";
    port.setAttribute("data-estat", estat);
    port.classList.remove("is-U", "is-T", "is-N");
    port.classList.add("is-" + estat);
    port.querySelector(".port-state").textContent = TEXT[estat];
    port.setAttribute("aria-label", port.getAttribute("data-iface") + ": " + TEXT[estat]);

    var nota = port.querySelector(".port-nota");
    if (nota) {
      var text = "", titol = "";
      if (estat !== "N" && actiu && pbridge !== bridge) {
        text = "sale de " + pbridge;
        titol = "El puerto se mueve de " + pbridge + " a " + bridge + " y pierde sus VLANs de " + pbridge;
      } else if (estat === "U" && natiu && natiu !== vid && pbridge === bridge) {
        text = "antes VLAN " + natiu;
        titol = "Este puerto dejará de tener la VLAN " + natiu + " como nativa";
      }
      nota.textContent = text;
      nota.title = titol;
    }

    var ambit = form || document;
    var input = ambit.querySelector("input[type='hidden'][name='p_" + port.getAttribute("data-iface") + "']");
    if (input) input.value = estat;
    actualitzaResum(placa);
  }

  function actualitzaResum(placa) {
    var form = placa.closest("form") || document;
    var resum = form.querySelector(".resum-ports") || document.getElementById("resum-ports");
    if (!resum) return;
    var u = $all(".port[data-estat='U']", placa).length;
    var t = $all(".port[data-estat='T']", placa).length;
    resum.textContent = u + " untagged · " + t + " tagged";
  }

  function initEditorVlan() {
    var SEGUENT = { N: "U", U: "T", T: "N" };
    $all(".faceplate[data-editor='vlan']").forEach(function (placa) {
      var form = placa.closest("form") || document;
      var ports = $all(".port[data-iface]", placa).filter(function (p) { return !p.classList.contains("is-W"); });
      ports.forEach(function (port) {
        port.addEventListener("click", function () {
          posaEstatPort(port, SEGUENT[port.getAttribute("data-estat")] || "U");
        });
        posaEstatPort(port, port.getAttribute("data-estat") || "N");
      });

      // Botones rápidos: todos tagged / ninguno
      $all("[data-tots]", form).forEach(function (b) {
        b.addEventListener("click", function () {
          ports.forEach(function (port) { posaEstatPort(port, b.getAttribute("data-tots")); });
        });
      });

      // Al cambiar el bridge o la VLAN se recalculan las notas
      var refresca = function () { ports.forEach(function (port) { posaEstatPort(port, port.getAttribute("data-estat")); }); };
      $all("select[name='bridge'], input[name='bridge_nou'], input[name='vid']", form).forEach(function (c) {
        c.addEventListener("input", refresca);
        c.addEventListener("change", refresca);
      });
    });
  }

  /* ---------- Formularios de interfaz: bridge nuevo y red calculada ---------- */
  function ip2n(ip) {
    var p = ip.split(".");
    if (p.length !== 4) return null;
    var n = 0;
    for (var i = 0; i < 4; i++) {
      var o = Number(p[i]);
      if (p[i] === "" || isNaN(o) || o < 0 || o > 255) return null;
      n = n * 256 + o;
    }
    return n;
  }

  function n2ip(n) {
    return [Math.floor(n / 16777216) % 256, Math.floor(n / 65536) % 256, Math.floor(n / 256) % 256, n % 256].join(".");
  }

  function initFormsIface() {
    $all("form").forEach(function (form) {
      var sel = form.querySelector("select[name='bridge']");
      var nou = form.querySelector("input[name='bridge_nou']");
      if (sel && nou) {
        var mostra = function () {
          var es = sel.value === "nou";
          nou.hidden = !es;
          nou.required = es;
        };
        sel.addEventListener("change", mostra);
        mostra();
      }

      var ip = form.querySelector("input[name='ip']");
      var cidr = form.querySelector("input[name='cidr']");
      var sortida = form.querySelector(".xarxa-calc");
      if (ip && cidr && sortida) {
        var calcula = function () {
          var n = ip2n(ip.value.trim()), c = Number(cidr.value);
          if (n === null || !(c >= 8 && c <= 30)) { sortida.textContent = "—"; return; }
          var bloc = Math.pow(2, 32 - c);
          sortida.textContent = n2ip(n - (n % bloc)) + "/" + c;
        };
        ip.addEventListener("input", calcula);
        cidr.addEventListener("input", calcula);
        calcula();
      }
    });

    // Al llegar con #ed-... se abre ese editor
    if (location.hash.indexOf("#ed-") === 0) {
      var d = document.getElementById(location.hash.substring(1));
      if (d && d.tagName === "DETAILS") d.open = true;
    }
  }

  /* ---------- Editor de puerto: una sola VLAN untagged ---------- */
  function initEditorPort() {
    var taula = document.querySelector("[data-editor='port']");
    if (!taula) return;
    var radios = $all(".seg input[type='radio']", taula);

    // Solo se ven (y cuentan) las VLANs del bridge elegido
    var selBridge = document.querySelector("select[data-filtra-bridge]");
    function filtraBridge() {
      if (!selBridge) return;
      $all("tr[data-bridge]", taula).forEach(function (tr) {
        var es = tr.getAttribute("data-bridge") === selBridge.value;
        tr.hidden = !es;
        if (!es) {
          var cap = tr.querySelector("input[value='N']");
          if (cap) cap.checked = true;
        }
      });
    }
    if (selBridge) {
      selBridge.addEventListener("change", function () { filtraBridge(); refresca(); });
      filtraBridge();
    }

    function refresca() {
      var u = null, t = [];
      $all(".seg input:checked", taula).forEach(function (r) {
        if (r.value === "U") u = r.getAttribute("data-nom");
        if (r.value === "T") t.push(r.getAttribute("data-nom"));
      });
      var sel = document.querySelector(".port.is-sel");
      if (sel) {
        var estat = u ? "U" : (t.length ? "T" : "N");
        sel.classList.remove("is-U", "is-T", "is-N");
        sel.classList.add("is-" + estat);
        sel.querySelector(".port-state").textContent = TEXT[estat];
      }
      var resum = document.getElementById("resum-port");
      if (resum) {
        resum.innerHTML = "";
        var afegeix = function (text, cls) {
          var c = document.createElement("span");
          c.className = "chip " + cls;
          c.textContent = text;
          resum.appendChild(c);
        };
        if (u) afegeix("Nativa: " + u, "chip-u");
        t.forEach(function (n) { afegeix(n, "chip-t"); });
        if (!u && !t.length) afegeix("Sin VLANs (fuera del bridge)", "");
      }
    }

    radios.forEach(function (r) {
      r.addEventListener("change", function () {
        if (r.checked && r.value === "U") {
          radios.forEach(function (altre) {
            if (altre !== r && altre.value === "U" && altre.checked && !altre.closest("tr").hidden) {
              var cap = taula.querySelector("input[name='" + altre.name + "'][value='N']");
              if (cap) cap.checked = true;
            }
          });
        }
        refresca();
      });
    });
    refresca();
  }

  /* ---------- WAN: mostrar campos del modo manual ---------- */
  function initWan() {
    var manual = document.getElementById("mode-manual");
    var seccio = document.getElementById("seccio-manual");
    if (!manual || !seccio) return;
    function refresca() {
      seccio.style.display = manual.checked ? "" : "none";
      $all("input", seccio).forEach(function (i) { i.required = manual.checked; });
    }
    $all("input[name='mode']").forEach(function (r) { r.addEventListener("change", refresca); });
    refresca();

    // Elegir la interfaz WAN haciendo clic en el puerto
    $all(".faceplate[data-editor='wan'] .port[data-iface]").forEach(function (port) {
      port.addEventListener("click", function () {
        var iface = port.getAttribute("data-iface");
        $all(".faceplate[data-editor='wan'] .port").forEach(function (p) {
          var es = p === port;
          p.classList.toggle("is-W", es);
          p.classList.toggle("is-sel", es);
          p.querySelector(".port-state").textContent = es ? "WAN" : "";
        });
        document.getElementById("wan-int").value = iface;
      });
    });
  }

  /* ---------- DEBUG-LOG: pseudo terminal con autorrefresco ---------- */
  function initTerminal() {
    var term = document.getElementById("terminal");
    if (!term) return;
    var veure = document.getElementById("term-veure");
    var n = document.getElementById("term-n");
    var cerca = document.getElementById("term-cerca");
    var errors = document.getElementById("term-errors");
    var auto = document.getElementById("term-auto");
    var estat = document.getElementById("term-estat");
    var primer = true, carregant = false, temporitzador = null, darrer = "";

    function filtra() {
      var text = cerca.value.trim().toLowerCase();
      $all(".t-bloc", term).forEach(function (b) {
        var visible = (!errors.checked || b.getAttribute("data-error") === "1") &&
          (!text || b.textContent.toLowerCase().indexOf(text) !== -1);
        b.hidden = !visible;
      });
    }

    function carrega() {
      if (carregant) return;
      carregant = true;
      // URL sin credenciales (fetch rechaza las URL con usuario:contraseña@)
      var base = location.origin + location.pathname.replace(/[^\/]*$/, "");
      var url = base + term.getAttribute("data-font") + "?n=" + encodeURIComponent(n.value) + "&veure=" + encodeURIComponent(veure.value);
      fetch(url, { cache: "no-store", credentials: "same-origin" })
        .then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.text(); })
        .then(function (html) {
          var alFinal = term.scrollTop + term.clientHeight >= term.scrollHeight - 40;
          if (html !== darrer) {
            darrer = html;
            term.innerHTML = html;
            filtra();
            if (alFinal || primer) term.scrollTop = term.scrollHeight;
          }
          primer = false;
          estat.textContent = "actualizado " + new Date().toLocaleTimeString();
        })
        .catch(function (e) { estat.textContent = "error: " + e.message; })
        .then(function () { carregant = false; });
    }

    function programa() {
      clearInterval(temporitzador);
      if (auto.checked) temporitzador = setInterval(function () { if (!document.hidden) carrega(); }, 3000);
    }

    veure.addEventListener("change", function () { primer = true; carrega(); });
    n.addEventListener("change", function () { primer = true; carrega(); });
    cerca.addEventListener("input", filtra);
    errors.addEventListener("change", filtra);
    auto.addEventListener("change", programa);
    carrega();
    programa();
  }

  /* ---------- Modo oscuro: si se cambia en otra pestaña, se aplica también aquí ---------- */
  window.addEventListener("storage", function (e) {
    if (e.key !== "dvelazquez-tema") return;
    if (e.newValue === "fosc") document.documentElement.setAttribute("data-tema", "fosc");
    else document.documentElement.removeAttribute("data-tema");
    var b = document.getElementById("tema-switch");
    if (b) b.setAttribute("aria-checked", e.newValue === "fosc" ? "true" : "false");
  });

  /* ---------- Botones "Copiar" (data-copia = id del texto a copiar) ---------- */
  function initCopia() {
    $all("button[data-copia]").forEach(function (b) {
      b.addEventListener("click", function () {
        var el = document.getElementById(b.getAttribute("data-copia"));
        if (!el) return;
        var text = el.textContent, fet = function () {
          var abans = b.textContent; b.textContent = "Copiado \u2713";
          setTimeout(function () { b.textContent = abans; }, 1500);
        };
        if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(text).then(fet, function () {});
        else {
          var r = document.createRange(); r.selectNodeContents(el);
          var sel = window.getSelection(); sel.removeAllRanges(); sel.addRange(r);
          try { document.execCommand("copy"); fet(); } catch (err) {}
          sel.removeAllRanges();
        }
      });
    });
  }

  /* ---------- TFTP: campos que dependen de otros ---------- */
  function initTftp() {
    var f = document.getElementById("form-tftp");
    if (!f) return;
    // Muestra unos campos solo si la opción "nom" vale "valor" ("^id" = el control
    // segmentado que contiene el elemento id)
    function depen(nom, valor, ids) {
      var actual = (f.querySelector("input[name='" + nom + "']:checked") || {}).value;
      ids.forEach(function (id) {
        var el = id.charAt(0) === "^" ? (document.getElementById(id.slice(1)) || {}).parentNode : document.getElementById(id);
        if (el) el.hidden = actual !== valor;
      });
    }
    function refresca() {
      depen("ip_mode", "manual", ["fila-ip", "ip", "fila-ip-hint"]);
      depen("clients_mode", "manual", ["fila-clients", "clients", "fila-clients-hint"]);
      depen("pujada", "1", ["fila-fpujada", "fitxer_pujada", "fila-auto", "^autoaplica-a", "fila-auto-hint"]);
      depen("publica", "1", ["fila-fbaixada", "fitxer_baixada"]);
    }
    f.addEventListener("change", refresca);
    refresca();
  }

  /* ---------- Campos que dependen de otro (data-si="nombre=valor") ---------- */
  function initDepen() {
    $all("form.form-depen").forEach(function (f) {
      function refresca() {
        f.querySelectorAll("[data-si]").forEach(function (el) {
          var c = el.getAttribute("data-si").split("="), sel = f.querySelector("input[name='" + c[0] + "']:checked");
          el.hidden = !sel || sel.value !== c[1];
        });
      }
      f.addEventListener("change", refresca);
      refresca();
    });
  }

  /* ---------- Firewall → Conexiones: mapa de IPs, filtros, tabla y listas ---------- */
  var FW_SERVEIS = { "6/22": "SSH", "6/23": "Telnet", "6/80": "HTTP", "6/8080": "HTTP", "6/443": "HTTPS", "17/443": "HTTPS",
    "6/53": "DNS", "17/53": "DNS", "17/67": "DHCP", "17/69": "TFTP", "17/123": "NTP", "6/445": "SMB", "6/3389": "RDP",
    "6/5900": "VNC", "17/51820": "WireGuard", "6/1234": "Servicio DVelázquez", "6/25": "SMTP", "6/21": "FTP",
    "17/161": "SNMP", "6/3306": "MySQL", "17/5060": "SIP", "6/5060": "SIP", "17/1900": "SSDP", "17/5353": "mDNS",
    "17/137": "NetBIOS", "17/138": "NetBIOS", "6/139": "NetBIOS", "1/0": "Ping" };
  var FW_ZONA = { inet: "Internet", lan: "LAN", vpn: "VPN", altre: "Otra interfaz" };
  var SVGNS = "http://www.w3.org/2000/svg";

  function fwPort(k) {
    var p = k.split("/"), s = FW_SERVEIS[k] ? " · " + FW_SERVEIS[k] : "";
    if (p[0] === "6") return p[1] + "/tcp" + s;
    if (p[0] === "17") return p[1] + "/udp" + s;
    if (p[0] === "1") return "ICMP" + s;
    return "protocolo " + p[0];
  }
  function fwFa(s) { return s < 60 ? "hace " + s + " s" : s < 3600 ? "hace " + Math.floor(s / 60) + " min" : "hace " + Math.floor(s / 3600) + " h"; }
  function fwN(n) { return n.toLocaleString("es-ES"); }
  function el(tag, attrs, pare) {
    var e = document.createElementNS(SVGNS, tag);
    Object.keys(attrs || {}).forEach(function (k) { e.setAttribute(k, attrs[k]); });
    if (pare) pare.appendChild(e);
    return e;
  }
  function html(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  }

  function initFw() {
    var dades = document.getElementById("fw-dades");
    if (!dades) return;
    var meva = (document.getElementById("fw-meva") || {}).textContent || "";
    var files = dades.textContent.split("\n").filter(function (l) { return l.indexOf("|") > 0; }).map(function (l) {
      var c = l.split("|");
      return { ip: c[0], tot: +c[1] || 0, rt: +c[2] || 0, pa: +c[3] || 0, zona: c[4] || c[6], tipus: c[5] || "altre", ifc: c[6],
        ports: (c[7] || "").split(",").filter(Boolean).map(function (p) { var i = p.lastIndexOf(":"); return { k: p.slice(0, i), n: +p.slice(i + 1) }; }),
        fa: +c[8] || 0, estat: c[9] || "-", nom: c[10] || "", llista: c[11] || "" };
    });

    // Filtros (se recuerdan al recargar)
    var st = { origen: "tot", finestra: 3600, top: 40, viu: false };
    try { Object.assign(st, JSON.parse(sessionStorage.getItem("fw-filtres") || "{}")); } catch (e) { /* sin estado */ }
    function radio(nom, v) { var r = document.querySelector("input[name='" + nom + "'][value='" + v + "']"); if (r) r.checked = true; }
    radio("f_origen", st.origen); radio("f_finestra", st.finestra); radio("f_top", st.top);
    var viu = document.getElementById("f_viu");
    if (viu) viu.checked = !!st.viu;
    function desa() { try { sessionStorage.setItem("fw-filtres", JSON.stringify(st)); } catch (e) { /* nada */ } }
    function passa(f) { return (st.origen === "tot" || f.tipus === st.origen) && f.fa <= st.finestra; }

    var caixa = document.getElementById("fw-svg"), detall = document.getElementById("fw-detall"), seleccio = null;

    function accio(f, op) {
      var form = document.getElementById("fw-accio");
      if (op === "treu") {
        var t = document.getElementById("fw-accio-treu");
        t.adreca.value = f.ip; t.submit(); return;
      }
      if (op === "b0" && !window.confirm("¿Bloquear " + f.ip + " de forma permanente?")) return;
      form.adreca.value = f.ip; form.op.value = op;
      form.comentari.value = ("Desde el mapa: " + f.tot + " intentos, puertos " + f.ports.slice(0, 3).map(function (p) { return p.k.split("/")[1]; }).join(" ")).slice(0, 80);
      form.submit();
    }

    function mostra(f, fixa) {
      detall.textContent = "";
      if (!f) { detall.appendChild(html("p", "muted", "Pasa el ratón por una IP para ver sus datos; haz clic para bloquearla o marcarla de confianza.")); return; }
      var cap = html("div", "fw-det-cap");
      cap.appendChild(html("b", "mono", f.ip));
      if (f.ip === meva) cap.appendChild(html("span", "chip chip-t", "tú"));
      detall.appendChild(cap);
      if (f.nom) detall.appendChild(html("div", "muted", f.nom));
      var z = html("div", "fw-det-zona"); var pt = html("span", "fw-pt fw-c-" + f.tipus); z.appendChild(pt); z.appendChild(document.createTextNode(f.zona + " · " + f.ifc)); detall.appendChild(z);
      var dl = html("dl", "fw-det-dl");
      [["Intentos", fwN(f.tot)], ["Al router", fwN(f.rt)], ["A través", fwN(f.pa)], ["Última vez", fwFa(f.fa)]].forEach(function (p) {
        dl.appendChild(html("dt", "", p[0])); dl.appendChild(html("dd", "", p[1]));
      });
      detall.appendChild(dl);
      var ul = html("ul", "fw-det-ports");
      f.ports.forEach(function (p) { var li = html("li"); li.appendChild(html("span", "", fwPort(p.k))); li.appendChild(html("b", "mono", fwN(p.n))); ul.appendChild(li); });
      detall.appendChild(ul);
      var est = { bloqueig: ["badge badge-err", "Bloqueada"], auto: ["badge badge-err", "Bloqueada (automático)"], confianca: ["badge badge-ok", "De confianza"] }[f.estat];
      if (est) detall.appendChild(html("span", est[0], est[1]));
      if (!fixa) { if (f.estat === "-") detall.appendChild(html("p", "muted fw-det-nota", "Haz clic en el punto para bloquearla.")); return; }
      var bt = html("div", "fw-det-accions");
      function boto(text, op, cls) { var b = html("button", "btn btn-sm " + (cls || ""), text); b.type = "button"; b.addEventListener("click", function () { accio(f, op); }); bt.appendChild(b); }
      if (f.estat === "-") {
        if (f.ip === meva) bt.appendChild(html("p", "muted", "Es la IP desde la que usas el panel: no se puede bloquear desde aquí."));
        else { boto("Bloquear 1 h", "b3600", "btn-danger"); boto("Bloquear 1 día", "b86400", "btn-danger"); boto("Bloquear siempre", "b0", "btn-danger"); }
        boto("De confianza", "conf");
      } else if (f.llista) {
        boto("Quitar de la lista", "treu");
      } else {
        var a = html("a", "btn btn-sm", "Ver en las listas"); a.href = "#llistes"; bt.appendChild(a);
      }
      detall.appendChild(bt);
    }

    function graf() {
      caixa.textContent = "";
      var tots = files.filter(passa);
      var sel = tots.slice().sort(function (a, b) { return b.tot - a.tot; }).slice(0, st.top);
      if (!sel.length) { caixa.appendChild(html("p", "fw-buit muted", "No se ha visto ninguna conexión con estos filtros.")); return; }
      var W = 860, H = 540, cx = W / 2, cy = H / 2, ex = 1.45;
      var svg = el("svg", { viewBox: "0 0 " + W + " " + H, role: "img", "aria-label": "Mapa de las IPs que hacen peticiones al router, agrupadas por interfaz" }, caixa);
      var gE = el("g", { class: "fw-arestes" }, svg), gZ = el("g", {}, svg), gN = el("g", {}, svg), gL = el("g", { class: "fw-etiq" }, svg);
      var max = sel[0].tot || 1;

      // Zonas: Internet a la izquierda, luego VLANs, VPN y otras
      var zones = {}, ordre = [];
      sel.forEach(function (f) {
        if (!zones[f.zona]) { zones[f.zona] = { nom: f.zona, tipus: f.tipus, ips: [], tot: 0 }; ordre.push(f.zona); }
        zones[f.zona].ips.push(f); zones[f.zona].tot += f.tot;
      });
      var pes = { inet: 0, lan: 1, vpn: 2, altre: 3 };
      ordre.sort(function (a, b) { return (pes[zones[a].tipus] - pes[zones[b].tipus]) || a.localeCompare(b); });
      var suma = 0; ordre.forEach(function (z) { suma += Math.max(zones[z].ips.length, 2); });
      var gap = ordre.length > 1 ? 0.16 : 0, total = 2 * Math.PI - gap * ordre.length;
      var primer = Math.max(zones[ordre[0]].ips.length, 2) / suma * total;
      var ang = Math.PI - primer / 2, maxZ = 0;
      ordre.forEach(function (z) { maxZ = Math.max(maxZ, zones[z].tot); });

      // Router en el centro
      var r = el("g", { class: "fw-router" }, gZ);
      el("rect", { x: cx - 62, y: cy - 21, width: 124, height: 42, rx: 10 }, r);
      el("text", { x: cx, y: cy + 5, "text-anchor": "middle" }, r).textContent = "DVelázquez";

      var nodes = [];
      ordre.forEach(function (zn) {
        var z = zones[zn], amp = Math.max(z.ips.length, 2) / suma * total, mig = ang + amp / 2;
        var hx = cx + Math.cos(mig) * 125 * ex, hy = cy + Math.sin(mig) * 125;
        el("line", { x1: cx, y1: cy, x2: hx, y2: hy, class: "fw-e fw-s-" + z.tipus, "stroke-width": (2 + 5 * Math.sqrt(z.tot / maxZ)).toFixed(1) }, gE);
        var hub = el("g", { class: "fw-hub fw-s-" + z.tipus }, gZ);
        el("circle", { cx: hx, cy: hy, r: 13 }, hub);
        var tz = el("text", { x: hx, y: hy + (Math.sin(mig) >= 0 ? 30 : -21), "text-anchor": "middle" }, hub);
        tz.textContent = z.nom + " · " + z.ips.length;
        // IPs de la zona, en su arco (dos filas si no caben)
        var n = z.ips.length, dues = n * 22 > amp * 225 * 1.2;
        z.ips.forEach(function (f, i) {
          var a = n === 1 ? mig : ang + amp * (i + 0.5) / n;
          var rad = 228 + (dues ? (i % 2 ? 26 : -16) : 0);
          var x = cx + Math.cos(a) * rad * ex, y = cy + Math.sin(a) * rad;
          x = Math.max(14, Math.min(W - 14, x)); y = Math.max(14, Math.min(H - 14, y));
          var mida = 4 + 9 * Math.sqrt(f.tot / max);
          var c = f.estat === "bloqueig" || f.estat === "auto" ? "bloq" : f.tipus;
          var mx = (x + hx) / 2 + (cx - (x + hx) / 2) * 0.12, my = (y + hy) / 2 + (cy - (y + hy) / 2) * 0.12;
          var e = el("path", { d: "M" + x.toFixed(1) + " " + y.toFixed(1) + " Q" + mx.toFixed(1) + " " + my.toFixed(1) + " " + hx.toFixed(1) + " " + hy.toFixed(1),
            class: "fw-e fw-s-" + c + (c === "bloq" ? " fw-e-bloq" : ""), "stroke-width": (1 + 3.5 * Math.sqrt(f.tot / max)).toFixed(1) }, gE);
          var g = el("g", { class: "fw-node fw-f-" + c + (f.estat === "confianca" ? " fw-node-conf" : ""), tabindex: 0 }, gN);
          el("title", {}, g).textContent = f.ip + (f.nom ? " (" + f.nom + ")" : "") + " · " + fwN(f.tot) + " intentos";
          el("circle", { cx: x, cy: y, r: mida.toFixed(1), class: "fw-punt" }, g);
          if (c === "bloq" && mida >= 7) el("text", { x: x, y: y + 4, "text-anchor": "middle", class: "fw-marca" }, g).textContent = "✕";
          if (f.estat === "confianca" && mida >= 7) el("text", { x: x, y: y + 4, "text-anchor": "middle", class: "fw-marca" }, g).textContent = "✓";
          el("circle", { cx: x, cy: y, r: Math.max(mida + 6, 12), class: "fw-hit" }, g);
          nodes.push({ f: f, g: g, e: e, x: x, y: y, a: a, mida: mida });
          g.addEventListener("mouseenter", function () { focus(f, g, e); if (!seleccio) mostra(f, false); });
          g.addEventListener("mouseleave", function () { if (!seleccio) { desfocus(); mostra(null); } else focus(seleccio.f, seleccio.g, seleccio.e); });
          function tria() { seleccio = { f: f, g: g, e: e }; focus(f, g, e); mostra(f, true); }
          g.addEventListener("click", function (ev) { ev.stopPropagation(); tria(); });
          g.addEventListener("keydown", function (ev) { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); tria(); } });
        });
        ang += amp + gap;
      });
      // Etiquetas: las 10 IPs con más intentos
      nodes.slice().sort(function (a, b) { return b.f.tot - a.f.tot; }).slice(0, 10).forEach(function (nd) {
        var dx = Math.cos(nd.a), dy = Math.sin(nd.a);
        var t = el("text", { x: (nd.x + dx * (nd.mida + 6)).toFixed(1), y: (nd.y + dy * (nd.mida + 6) + 4).toFixed(1), "text-anchor": dx > 0.25 ? "start" : dx < -0.25 ? "end" : "middle" }, gL);
        t.textContent = nd.f.ip;
      });
      function focus(f, g, e) {
        svg.classList.add("fw-focus");
        nodes.forEach(function (nd) { nd.g.classList.toggle("on", nd.g === g); nd.e.classList.toggle("on", nd.e === e); });
      }
      function desfocus() { svg.classList.remove("fw-focus"); nodes.forEach(function (nd) { nd.g.classList.remove("on"); nd.e.classList.remove("on"); }); }
      svg.addEventListener("click", function () { seleccio = null; desfocus(); mostra(null); });
      if (seleccio) {
        var s = nodes.filter(function (nd) { return nd.f.ip === seleccio.f.ip; })[0];
        if (s) { seleccio = { f: s.f, g: s.g, e: s.e }; focus(s.f, s.g, s.e); mostra(s.f, true); } else seleccio = null;
      }
      if (sel.length < tots.length) caixa.appendChild(html("p", "fw-nota muted", "Se muestran las " + sel.length + " IPs con más intentos de " + tots.length + "."));
    }

    function ports() {
      var cont = document.getElementById("fw-ports"), acc = {};
      if (!cont) return;
      cont.textContent = "";
      files.filter(passa).forEach(function (f) { f.ports.forEach(function (p) { acc[p.k] = (acc[p.k] || 0) + p.n; }); });
      var ll = Object.keys(acc).sort(function (a, b) { return acc[b] - acc[a]; }).slice(0, 8);
      if (!ll.length) { cont.appendChild(html("p", "muted", "—")); return; }
      var mx = acc[ll[0]];
      ll.forEach(function (k) {
        var fila = html("div", "fw-port");
        fila.appendChild(html("span", "fw-port-nom", fwPort(k)));
        var b = html("span", "fw-port-barra"); var i = html("i"); i.style.width = Math.max(2, acc[k] / mx * 100) + "%"; b.appendChild(i); fila.appendChild(b);
        fila.appendChild(html("b", "mono", fwN(acc[k])));
        cont.appendChild(fila);
      });
    }

    // Tabla: filtros, búsqueda, orden y selección
    var taula = document.getElementById("fw-taula"), cerca = document.getElementById("fw-cerca");
    function filtraTaula() {
      if (!taula) return;
      var q = (cerca && cerca.value || "").trim().toLowerCase();
      $all("tbody tr", taula).forEach(function (tr) {
        var ok = (st.origen === "tot" || tr.getAttribute("data-tipus") === st.origen) && +tr.getAttribute("data-fa") <= st.finestra &&
          (!q || tr.textContent.toLowerCase().indexOf(q) >= 0);
        tr.hidden = !ok;
        if (!ok) { var c = tr.querySelector("input[type=checkbox]"); if (c) c.checked = false; }
      });
      compta();
    }
    function compta() {
      var n = taula ? $all("tbody input[type=checkbox]:checked", taula).length : 0, t = document.getElementById("fw-nsel");
      if (t) t.textContent = n ? n + (n === 1 ? " IP marcada:" : " IPs marcadas:") : "Marca varias IPs para:";
      $all("#fw-massiu button").forEach(function (b) { b.disabled = !n; });
    }
    if (taula) {
      taula.addEventListener("change", compta);
      var tots = document.getElementById("fw-tots");
      if (tots) tots.addEventListener("change", function () {
        $all("tbody tr", taula).forEach(function (tr) { if (!tr.hidden) tr.querySelector("input[type=checkbox]").checked = tots.checked; });
        compta();
      });
      $all("th[data-ordre]", taula).forEach(function (th) {
        th.classList.add("fw-ordenable");
        th.addEventListener("click", function () {
          var idx = Array.prototype.indexOf.call(th.parentNode.children, th), num = th.getAttribute("data-ordre") === "num";
          var asc = th.getAttribute("data-dir") !== "asc";
          $all("th", taula).forEach(function (o) { o.removeAttribute("data-dir"); });
          th.setAttribute("data-dir", asc ? "asc" : "desc");
          var body = taula.tBodies[0];
          $all("tr", body).sort(function (a, b) {
            var x = a.children[idx], y = b.children[idx];
            x = x.getAttribute("data-v") || x.textContent; y = y.getAttribute("data-v") || y.textContent;
            var c = num ? (+x - +y) : x.localeCompare(y, "es", { numeric: true });
            return asc ? c : -c;
          }).forEach(function (tr) { body.appendChild(tr); });
        });
      });
      if (cerca) cerca.addEventListener("input", filtraTaula);
    }

    // Listas: filtro por lista
    var ll = document.getElementById("fw-llistes");
    $all("input[name='f_llista']").forEach(function (r) {
      r.addEventListener("change", function () {
        if (ll) $all("tbody tr", ll).forEach(function (tr) { tr.hidden = r.value !== "tot" && tr.getAttribute("data-llista") !== r.value; });
      });
    });

    function pinta() { graf(); ports(); filtraTaula(); }
    $all("#fw-filtres input[type=radio]").forEach(function (r) {
      r.addEventListener("change", function () {
        if (r.name === "f_origen") st.origen = r.value;
        if (r.name === "f_finestra") st.finestra = +r.value;
        if (r.name === "f_top") st.top = +r.value;
        desa(); pinta();
      });
    });

    // Actualizar cada 10 s (sin interrumpir si se está usando la página)
    var temps = null;
    function programa() {
      clearTimeout(temps);
      if (!st.viu) return;
      temps = setTimeout(function () {
        var ocupat = seleccio || document.querySelector("details.fw-menu[open]") || (taula && taula.querySelector("tbody input:checked")) ||
          (document.activeElement && /INPUT|SELECT|TEXTAREA/.test(document.activeElement.tagName) && document.activeElement.type !== "checkbox");
        if (ocupat) { programa(); return; }
        try { sessionStorage.setItem("fw-scroll", String(window.scrollY)); } catch (e) { /* nada */ }
        window.location.replace(window.location.pathname + window.location.hash);
      }, 10000);
    }
    if (viu) viu.addEventListener("change", function () { st.viu = viu.checked; desa(); programa(); });
    try {
      var sc = sessionStorage.getItem("fw-scroll");
      if (sc !== null) { sessionStorage.removeItem("fw-scroll"); window.scrollTo(0, +sc); }
    } catch (e) { /* nada */ }
    pinta();
    programa();
  }

  /* ---------- Monitor → Equipos: filtros al momento y actualizar cada minuto ---------- */
  function initEquips() {
    var filtres = document.getElementById("eq-filtres");
    if (!filtres) return;
    $all("select, input[type=checkbox]", filtres).forEach(function (c) {
      c.addEventListener("change", function () { filtres.submit(); });
    });
    var auto = document.getElementById("eq-auto");
    if (!auto) return;
    auto.checked = sessionStorage.getItem("eq-auto") === "1";
    function programa() {
      setTimeout(function () {
        if (!auto.checked) return;
        // No se recarga mientras se escribe una etiqueta o una búsqueda
        var a = document.activeElement;
        if (a && a.tagName === "INPUT" && (a.type === "text" || a.type === "search")) { programa(); return; }
        location.reload();
      }, 60000);
    }
    auto.addEventListener("change", function () {
      sessionStorage.setItem("eq-auto", auto.checked ? "1" : "0");
      if (auto.checked) programa();
    });
    if (auto.checked) programa();
  }
  /* ---------- Monitor → Tráfico por equipo y por VLAN (gráficas SVG) ---------- */
  // Colores (styles.css, validados para modo claro y oscuro): la dirección
  // (bajada / subida) lleva siempre azul / naranja; cada VLAN, uno de los seis
  // siguientes por su orden en la configuración (el color va con la VLAN, no con
  // su puesto); a partir de la séptima se suman en «Otras» (gris)
  var TR_BAIXA = "var(--tr-baixa)", TR_PUJA = "var(--tr-puja)", TR_ALTRES = "var(--tr-v0)";

  function trNum(v, dec) { return v.toLocaleString("es-ES", { maximumFractionDigits: dec, minimumFractionDigits: 0 }); }
  function trBps(b) {
    if (b === null || b === undefined) return "—";
    var u = ["bit/s", "kbit/s", "Mbit/s", "Gbit/s"], i = 0;
    while (b >= 1000 && i < 3) { b /= 1000; i++; }
    return trNum(b, i === 0 ? 0 : b < 10 ? 2 : b < 100 ? 1 : 0) + " " + u[i];
  }
  function trBytes(n) {
    var u = ["B", "kB", "MB", "GB", "TB"], i = 0;
    while (n >= 1000 && i < 4) { n /= 1000; i++; }
    return trNum(n, i === 0 ? 0 : n < 10 ? 2 : n < 100 ? 1 : 0) + " " + u[i];
  }
  function trPas(x) {
    var p = Math.pow(10, Math.floor(Math.log10(x))), f = x / p;
    return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 2.5 ? 2.5 : f <= 5 ? 5 : 10) * p;
  }
  function trHora(t, pas) {
    var d = new Date(t * 1000);
    if (pas >= 1800) return d.toLocaleDateString("es-ES", { weekday: "short", day: "numeric" }) + " " + d.toLocaleTimeString("es-ES", { hour: "2-digit", minute: "2-digit" });
    return d.toLocaleTimeString("es-ES", { hour: "2-digit", minute: "2-digit" });
  }
  function trKey(color, cls) { var i = html("i", "tr-key" + (cls ? " " + cls : "")); i.style.background = color; return i; }

  // Gráfica de líneas (bits/s) con huecos donde no hubo recogida, crosshair y tooltip.
  //   o.pas/des/fins  puntos (segundos)   o.cob {t: segundos con datos}
  //   o.series [{nom, color, vals {t: bytes}, area}]   o.alt alto   o.buit texto sin datos
  function trGrafica(caixa, o) {
    caixa._trOpts = o;
    caixa.textContent = "";
    var n = Math.max(1, Math.round((o.fins - o.des) / o.pas) + 1), ts = [], i;
    for (i = 0; i < n; i++) ts.push(o.des + i * o.pas);
    var hiHa = false;
    o.series.forEach(function (s) {
      s.r = ts.map(function (t) {
        var c = o.cob[t];
        if (!c) return s.vals[t] ? s.vals[t] * 8 / o.pas : null;
        return (s.vals[t] || 0) * 8 / c;
      });
      if (s.r.some(function (v) { return v !== null; })) hiHa = true;
    });
    caixa._tr = { ts: ts, series: o.series, pas: o.pas };
    if (!hiHa || !o.series.length) { caixa.appendChild(html("p", "muted tr-buit", o.buit || "Todavía no hay datos en este periodo.")); return; }

    var W = Math.max(caixa.clientWidth || 860, 320), H = o.alt || 210;
    var etiq = o.series.length >= 2 && o.series.length <= 4;
    var mL = 74, mR = etiq ? 104 : 18, mT = 12, mB = 28, pw = W - mL - mR, ph = H - mT - mB;
    var max = 0;
    o.series.forEach(function (s) { s.r.forEach(function (v) { if (v > max) max = v; }); });
    if (max <= 0) max = 1000;
    var pas = trPas(max / 4), top = Math.ceil(max / pas) * pas;
    function x(k) { return mL + (n === 1 ? pw / 2 : k * pw / (n - 1)); }
    function y(v) { return mT + ph - v / top * ph; }

    var svg = el("svg", { viewBox: "0 0 " + W + " " + H, class: "tr-svg", role: "img", "aria-label": o.titol || "Gráfica de tráfico" }, caixa);
    // Rejilla y eje Y (bits/s)
    var gG = el("g", { class: "tr-reixa" }, svg);
    for (var v = 0; v <= top + pas / 2; v += pas) {
      el("line", { x1: mL, x2: mL + pw, y1: y(v).toFixed(1), y2: y(v).toFixed(1), class: v === 0 ? "tr-base" : "tr-linia" }, gG);
      el("text", { x: mL - 8, y: (y(v) + 4).toFixed(1), "text-anchor": "end", class: "tr-eix" }, gG).textContent = trBps(v);
    }
    // Eje X: marcas en horas redondas
    var cada = o.pas <= 60 ? 600 : o.pas <= 300 ? 10800 : 86400, ultX = -1e9;
    ts.forEach(function (t, k) {
      var d = new Date(t * 1000), loc = t - d.getTimezoneOffset() * 60;
      if (loc % cada !== 0) return;
      var xx = x(k);
      if (xx - ultX < 64) return;
      ultX = xx;
      el("line", { x1: xx.toFixed(1), x2: xx.toFixed(1), y1: mT + ph, y2: mT + ph + 4, class: "tr-base" }, gG);
      var tx = el("text", { x: xx.toFixed(1), y: H - 8, "text-anchor": "middle", class: "tr-eix" }, gG);
      tx.textContent = cada >= 86400 ? d.toLocaleDateString("es-ES", { weekday: "short", day: "numeric" }) : trHora(t, 60);
    });

    // Series: área (si la tiene) y línea, cortadas donde no hay datos
    var gS = el("g", {}, svg);
    o.series.forEach(function (s) {
      var segs = [], seg = null;
      s.r.forEach(function (v, k) {
        if (v === null) { seg = null; return; }
        if (!seg) { seg = []; segs.push(seg); }
        seg.push([x(k), y(v)]);
      });
      if (s.area) {
        var da = segs.map(function (sg) {
          return "M" + sg[0][0].toFixed(1) + "," + y(0).toFixed(1) + sg.map(function (p) { return "L" + p[0].toFixed(1) + "," + p[1].toFixed(1); }).join("") +
            "L" + sg[sg.length - 1][0].toFixed(1) + "," + y(0).toFixed(1) + "Z";
        }).join("");
        var a = el("path", { d: da, class: "tr-area" }, gS);
        a.style.fill = s.color;
      }
      var dl = segs.map(function (sg) {
        return sg.map(function (p, j) { return (j ? "L" : "M") + p[0].toFixed(1) + "," + p[1].toFixed(1); }).join("") + (sg.length === 1 ? "l0.1,0" : "");
      }).join("");
      var l = el("path", { d: dl, class: "tr-serie" }, gS);
      l.style.stroke = s.color;
    });

    // Etiquetas directas al final de cada línea (si no se pisan; si no, basta la leyenda)
    if (etiq) {
      var fins = o.series.map(function (s) {
        for (var k = n - 1; k >= 0; k--) if (s.r[k] !== null) return { s: s, k: k, y: y(s.r[k]) };
        return null;
      }).filter(Boolean).sort(function (a, b) { return a.y - b.y; });
      var xoc = fins.some(function (f, j) { return j > 0 && f.y - fins[j - 1].y < 14; });
      if (!xoc) {
        var gE = el("g", { class: "tr-etiq" }, svg);
        fins.forEach(function (f) {
          el("circle", { cx: x(f.k).toFixed(1), cy: f.y.toFixed(1), r: 4, class: "tr-punt" }, gE).style.fill = f.s.color;
          el("text", { x: (x(f.k) + 9).toFixed(1), y: (f.y + 4).toFixed(1) }, gE).textContent = f.s.nom;
        });
      }
    }

    // Crosshair: la línea vertical busca el punto más cercano; el tooltip enseña todas las series
    var creu = el("line", { y1: mT, y2: mT + ph, class: "tr-creu", visibility: "hidden" }, svg);
    var gP = el("g", { visibility: "hidden" }, svg);
    var punts = o.series.map(function (s) { var c = el("circle", { r: 4, class: "tr-punt" }, gP); c.style.fill = s.color; return c; });
    var tip = html("div", "tr-tip"); tip.hidden = true; caixa.appendChild(tip);
    var hit = el("rect", { x: mL, y: mT, width: pw, height: ph, class: "tr-hit", tabindex: 0, focusable: "true" }, svg);
    var actual = -1;
    function mostra(k) {
      actual = k;
      var xx = x(k);
      creu.setAttribute("x1", xx.toFixed(1)); creu.setAttribute("x2", xx.toFixed(1));
      creu.setAttribute("visibility", "visible"); gP.setAttribute("visibility", "visible");
      o.series.forEach(function (s, j) {
        var vv = s.r[k];
        punts[j].setAttribute("visibility", vv === null ? "hidden" : "visible");
        if (vv !== null) { punts[j].setAttribute("cx", xx.toFixed(1)); punts[j].setAttribute("cy", y(vv).toFixed(1)); }
      });
      tip.textContent = "";
      var cap = o.pas >= 1800 ? trHora(ts[k], o.pas) + " – " + trHora(ts[k] + o.pas, 60) : trHora(ts[k], 60) + (o.pas > 60 ? " – " + trHora(ts[k] + o.pas, 60) : "");
      tip.appendChild(html("div", "tr-tip-cap", cap));
      o.series.forEach(function (s) {
        var fila = html("div", "tr-tip-fila");
        fila.appendChild(trKey(s.color, "tr-key-linia"));
        fila.appendChild(html("b", "", s.r[k] === null ? "sin datos" : trBps(s.r[k])));
        fila.appendChild(html("span", "muted", s.nom));
        tip.appendChild(fila);
      });
      tip.hidden = false;
      var esc = caixa.clientWidth / W, lx = xx * esc + 14;
      if (lx + tip.offsetWidth > caixa.clientWidth - 4) lx = xx * esc - tip.offsetWidth - 14;
      tip.style.left = Math.max(0, lx) + "px";
      tip.style.top = (mT * esc) + "px";
    }
    function amaga() { creu.setAttribute("visibility", "hidden"); gP.setAttribute("visibility", "hidden"); tip.hidden = true; actual = -1; }
    hit.addEventListener("pointermove", function (e) {
      var r = svg.getBoundingClientRect(), px = (e.clientX - r.left) * W / r.width;
      mostra(Math.max(0, Math.min(n - 1, Math.round((px - mL) / pw * (n - 1)))));
    });
    hit.addEventListener("pointerleave", amaga);
    hit.addEventListener("focus", function () { mostra(n - 1); });
    hit.addEventListener("blur", amaga);
    hit.addEventListener("keydown", function (e) {
      if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
        e.preventDefault();
        mostra(Math.max(0, Math.min(n - 1, (actual < 0 ? n - 1 : actual) + (e.key === "ArrowLeft" ? -1 : 1))));
      }
    });
  }

  // Tabla con los datos de una o varias gráficas (vista accesible: lo mismo sin pasar el ratón)
  function trTaula(det) {
    var cont = det.querySelector("div");
    cont.textContent = "";
    var grafs = det.getAttribute("data-graf").split(",").map(function (id) { return document.getElementById(id); }).filter(function (g) { return g && g._tr; });
    if (!grafs.length) { cont.appendChild(html("p", "muted", "Sin datos.")); return; }
    var t = html("table", "tr-taula-t"), th = html("thead"), tr = html("tr");
    tr.appendChild(html("th", "", "Hora"));
    grafs.forEach(function (g) {
      g._tr.series.forEach(function (s) { tr.appendChild(html("th", "num", s.nom + (g._trOpts.sufix ? " · " + g._trOpts.sufix : ""))); });
    });
    th.appendChild(tr); t.appendChild(th);
    var tb = html("tbody"), ts = grafs[0]._tr.ts, pas = grafs[0]._tr.pas;
    for (var k = ts.length - 1; k >= 0; k--) {
      var fila = html("tr"), buida = true;
      fila.appendChild(html("td", "mono", trHora(ts[k], pas >= 1800 ? pas : 60)));
      grafs.forEach(function (g) {
        g._tr.series.forEach(function (s) { var v = s.r[k]; if (v !== null) buida = false; fila.appendChild(html("td", "num", v === null ? "—" : trBps(v))); });
      });
      if (!buida) tb.appendChild(fila);
    }
    t.appendChild(tb);
    cont.appendChild(html("p", "muted", "Velocidad media de cada punto (bits por segundo). Las horas sin recogida no salen."));
    cont.appendChild(t);
  }

  function trLlegenda(caixa, items) {
    caixa.textContent = "";
    items.forEach(function (it) {
      var s = html("span", "tr-ll-item");
      s.appendChild(trKey(it.color, "tr-key-linia"));
      s.appendChild(document.createTextNode(it.nom));
      if (it.extra) s.appendChild(html("span", "muted", "· " + it.extra));
      caixa.appendChild(s);
    });
  }

  // Mini gráfica de una fila (gris; el último punto en el color de acento)
  function trSparkline(vals) {
    var W = 96, H = 24, n = vals.length, max = 0;
    vals.forEach(function (v) { if (v > max) max = v; });
    var svg = el("svg", { viewBox: "0 0 " + W + " " + H, class: "tr-spark", "aria-hidden": "true" });
    if (!n || max <= 0) return svg;
    var d = "", ult = null;
    vals.forEach(function (v, k) {
      if (v === null) return;
      var xx = 2 + k * (W - 4) / Math.max(1, n - 1), yy = H - 3 - v / max * (H - 6);
      d += (ult === null || ult !== k - 1 ? "M" : "L") + xx.toFixed(1) + "," + yy.toFixed(1);
      ult = k;
      svg._ult = [xx, yy];
    });
    el("path", { d: d, class: "tr-spark-l" }, svg);
    if (svg._ult) el("circle", { cx: svg._ult[0].toFixed(1), cy: svg._ult[1].toFixed(1), r: 2.5, class: "tr-spark-p" }, svg);
    return svg;
  }

  function trBarra(v, max, color) {
    var b = html("span", "tr-barra"), i = html("i");
    i.style.width = (max > 0 ? Math.max(v > 0 ? 2 : 0, v / max * 100) : 0).toFixed(1) + "%";
    i.style.background = color;
    b.appendChild(i);
    return b;
  }

  function initTrafic() {
    var app = document.getElementById("tr-app");
    if (!app) return;
    var wan = app.getAttribute("data-wan") || "";
    // Interfaces de la LAN en el orden de la configuración: interfaz|nombre|VID|red
    var IFS = {}, ORDRE = [];
    (document.getElementById("tr-ifs") || {}).textContent.split("\n").forEach(function (l) {
      var c = l.split("|");
      if (c.length < 2 || !c[0]) return;
      IFS[c[0]] = { nom: c[1], vid: c[2] || "", xarxa: c[3] || "" };
      ORDRE.push(c[0]);
    });
    function nomIf(ifc) {
      if (!ifc) return "—";
      if (ifc === wan) return "Internet";
      return IFS[ifc] ? IFS[ifc].nom + (IFS[ifc].vid ? " (" + IFS[ifc].vid + ")" : "") : ifc;
    }
    function slot(ifc) {
      var k = ORDRE.indexOf(ifc);
      if (k < 0) { ORDRE.push(ifc); k = ORDRE.length - 1; }
      return k;
    }
    function colorIf(ifc) { var k = slot(ifc); return k < 6 ? "var(--tr-v" + (k + 1) + ")" : TR_ALTRES; }

    var st = { periode: "24h", viu: true };
    try { Object.assign(st, JSON.parse(sessionStorage.getItem("tr-estat") || "{}")); } catch (e) { /* sin estado */ }
    if (!/^(1h|24h|7d)$/.test(st.periode)) st.periode = "24h";
    function desa() { try { sessionStorage.setItem("tr-estat", JSON.stringify(st)); } catch (e) { /* nada */ } }
    var radio = document.querySelector("input[name='tr-periode'][value='" + st.periode + "']");
    if (radio) radio.checked = true;
    var viu = document.getElementById("tr-viu");
    viu.checked = !!st.viu;

    function demana(url) {
      return fetch(url, { cache: "no-store", credentials: "same-origin" }).then(function (r) { return r.ok ? r.text() : ""; });
    }
    function linies(t) { return t.split("\n").filter(function (l) { return l.indexOf("|") > 0; }).map(function (l) { return l.split("|"); }); }

    /* --- Ahora --- */
    function pintaAra(t) {
      var ls = linies(t), tot = [0, 0], ifs = [], ips = [], err = /^Error/m.test(t);
      ls.forEach(function (c) {
        if (c[0] === "tot") tot = [+c[1] || 0, +c[2] || 0];
        else if (c[0] === "if" && c[1] !== wan) ifs.push({ ifc: c[1], p: +c[2] || 0, b: +c[3] || 0 });
        else if (c[0] === "ip") ips.push({ ip: c[1], ifc: c[2], p: +c[3] || 0, b: +c[4] || 0, nom: c[5] || "" });
      });
      var dt = +((ls.filter(function (c) { return c[0] === "dt"; })[0] || [])[1] || 0);
      var vlans = document.getElementById("tr-ara-vlans"), equips = document.getElementById("tr-ara-equips");
      if (err || !t) {
        ["tr-t-baixa", "tr-t-puja", "tr-t-equips"].forEach(function (id) { document.getElementById(id).textContent = "—"; });
        vlans.textContent = ""; equips.textContent = "";
        vlans.appendChild(html("p", "muted", "La recogida está parada: no se puede medir la velocidad ahora."));
        return;
      }
      document.getElementById("tr-t-baixa").textContent = dt ? trBps(tot[1]) : "midiendo...";
      document.getElementById("tr-t-puja").textContent = dt ? trBps(tot[0]) : "midiendo...";
      var actius = ips.filter(function (e) { return e.p + e.b > 0; });
      document.getElementById("tr-t-equips").textContent = dt ? String(actius.length) : "—";
      document.getElementById("tr-ara-hora").textContent = new Date().toLocaleTimeString("es-ES");

      // Por VLAN: una fila por interfaz con dos barras (bajada / subida) en la misma escala
      ifs.sort(function (a, b) { return slot(a.ifc) - slot(b.ifc); });
      var max = 0;
      ifs.forEach(function (f) { max = Math.max(max, f.p, f.b); });
      vlans.textContent = "";
      if (!ifs.length) vlans.appendChild(html("p", "muted", "Todavía no ha pasado tráfico por ninguna VLAN."));
      ifs.forEach(function (f) {
        var fila = html("div", "tr-metre");
        var nom = html("div", "tr-metre-nom");
        nom.appendChild(trKey(colorIf(f.ifc)));
        nom.appendChild(document.createTextNode(nomIf(f.ifc)));
        nom.appendChild(html("span", "muted mono", " " + f.ifc));
        fila.appendChild(nom);
        [["b", TR_BAIXA, "bajada"], ["p", TR_PUJA, "subida"]].forEach(function (d) {
          var r = html("div", "tr-metre-fila");
          r.title = d[2];
          r.appendChild(trBarra(f[d[0]], max, d[1]));
          r.appendChild(html("span", "tr-metre-v", dt ? trBps(f[d[0]]) : "—"));
          fila.appendChild(r);
        });
        vlans.appendChild(fila);
      });

      // Equipos que más usan ahora
      equips.textContent = "";
      if (!dt) { equips.appendChild(html("p", "muted", "Midiendo... (la primera lectura sirve de punto de partida)")); return; }
      if (!actius.length) { equips.appendChild(html("p", "muted", "Ningún equipo de la LAN está usando la red ahora mismo.")); return; }
      var tab = html("table", "tr-taula-eq"), hd = html("tr");
      ["Equipo", "VLAN", "Bajada", "Subida"].forEach(function (c, j) { hd.appendChild(html("th", j > 1 ? "num" : "", c)); });
      var thd = html("thead"); thd.appendChild(hd); tab.appendChild(thd);
      var tb = html("tbody"), mx = 0;
      actius.forEach(function (e) { mx = Math.max(mx, e.p, e.b); });
      actius.slice(0, 10).forEach(function (e) {
        var r = html("tr"), c1 = html("td");
        c1.appendChild(html("div", "tr-eq-nom", e.nom || e.ip));
        if (e.nom) c1.appendChild(html("div", "muted mono", e.ip));
        r.appendChild(c1);
        r.appendChild(html("td", "", nomIf(e.ifc)));
        [["b", TR_BAIXA], ["p", TR_PUJA]].forEach(function (d) {
          var td = html("td", "num");
          td.appendChild(trBarra(e[d[0]], mx, d[1]));
          td.appendChild(html("span", "", trBps(e[d[0]])));
          r.appendChild(td);
        });
        tb.appendChild(r);
      });
      tab.appendChild(tb);
      equips.appendChild(tab);
    }
    function ara() {
      return demana("monitor_trafic_dades.cgi?ara=1").then(pintaAra).catch(function () { /* sin conexión: se reintenta */ });
    }

    /* --- Historial: Internet, VLANs y equipos --- */
    var D = null;
    function parseDades(t) {
      var d = { pas: 300, des: 0, fins: 0, cob: {}, ser: {}, suma: {}, top: [] };
      linies(t).forEach(function (c) {
        if (c[0] === "pas") d.pas = +c[1];
        else if (c[0] === "des") d.des = +c[1];
        else if (c[0] === "fins") d.fins = +c[1];
        else if (c[0] === "c") d.cob[+c[1]] = +c[2];
        else if (c[0] === "s") {
          var s = d.ser[c[1]] || (d.ser[c[1]] = { p: {}, b: {} });
          s.p[+c[2]] = +c[3]; s.b[+c[2]] = +c[4];
        } else if (c[0] === "suma") d.suma[c[1]] = [+c[2], +c[3]];
        else if (c[0] === "top") d.top.push({ ip: c[1], ifc: c[2], p: +c[3], b: +c[4], nom: c[5] || "" });
      });
      return d;
    }
    function base(extra) { return Object.assign({ pas: D.pas, des: D.des, fins: D.fins, cob: D.cob }, extra); }
    var BUIT = "Todavía no hay datos en este periodo: la primera recogida se hace un minuto después de iniciar Enrutar.";

    function pintaHistorial() {
      if (!D) return;
      // Internet
      var tot = D.ser.tot || { p: {}, b: {} }, sm = D.suma.tot || [0, 0];
      document.getElementById("tr-wan-suma").textContent = "Bajado " + trBytes(sm[1]) + " · subido " + trBytes(sm[0]);
      trLlegenda(document.getElementById("tr-wan-llegenda"), [{ nom: "Bajada", color: TR_BAIXA }, { nom: "Subida", color: TR_PUJA }]);
      trGrafica(document.getElementById("tr-wan-graf"), base({
        titol: "Velocidad de Internet: bajada y subida", buit: BUIT, alt: 220,
        series: [{ nom: "Bajada", color: TR_BAIXA, vals: tot.b, area: true }, { nom: "Subida", color: TR_PUJA, vals: tot.p }]
      }));
      // VLANs (las que pasan de seis se suman en «Otras»)
      var ifs = Object.keys(D.ser).filter(function (k) { return k.indexOf("if:") === 0 && k.slice(3) !== wan; }).map(function (k) { return k.slice(3); });
      ifs.sort(function (a, b) { return slot(a) - slot(b); });
      var grups = [], altres = null;
      ifs.forEach(function (ifc) {
        var s = D.ser["if:" + ifc], sm2 = D.suma["if:" + ifc] || [0, 0];
        if (slot(ifc) < 6) { grups.push({ nom: nomIf(ifc), color: colorIf(ifc), p: s.p, b: s.b, sm: sm2 }); return; }
        if (!altres) { altres = { nom: "Otras", color: TR_ALTRES, p: {}, b: {}, sm: [0, 0] }; }
        Object.keys(s.p).forEach(function (t) { altres.p[t] = (altres.p[t] || 0) + s.p[t]; altres.b[t] = (altres.b[t] || 0) + s.b[t]; });
        altres.sm[0] += sm2[0]; altres.sm[1] += sm2[1];
      });
      if (altres) grups.push(altres);
      trLlegenda(document.getElementById("tr-vlans-llegenda"), grups.map(function (g) { return { nom: g.nom, color: g.color, extra: "↓ " + trBytes(g.sm[1]) + " ↑ " + trBytes(g.sm[0]) }; }));
      trGrafica(document.getElementById("tr-vlans-baixa"), base({
        titol: "Bajada por VLAN", buit: BUIT, sufix: "bajada",
        series: grups.map(function (g) { return { nom: g.nom, color: g.color, vals: g.b }; })
      }));
      trGrafica(document.getElementById("tr-vlans-puja"), base({
        titol: "Subida por VLAN", buit: BUIT, sufix: "subida",
        series: grups.map(function (g) { return { nom: g.nom, color: g.color, vals: g.p }; })
      }));
      pintaEquips();
      $all("details.tr-taula[open]").forEach(trTaula);
      if (detallIp) mostraDetall(detallIp);
    }

    var detallIp = null;
    function pintaEquips() {
      var cont = document.getElementById("tr-equips");
      cont.textContent = "";
      if (!D.top.length) { cont.appendChild(html("p", "muted", "Ningún equipo de la LAN ha usado la red en este periodo.")); return; }
      var n = Math.round((D.fins - D.des) / D.pas) + 1, mx = 0;
      D.top.forEach(function (e) { mx = Math.max(mx, e.p, e.b); });
      var tab = html("table", "tr-taula-eq tr-clicable"), hd = html("tr");
      ["Equipo", "VLAN", "Bajado", "Subido", "Evolución"].forEach(function (c, j) { hd.appendChild(html("th", j > 1 && j < 4 ? "num" : "", c)); });
      var thd = html("thead"); thd.appendChild(hd); tab.appendChild(thd);
      var tb = html("tbody");
      D.top.forEach(function (e) {
        var r = html("tr"), c1 = html("td");
        r.tabIndex = 0;
        r.setAttribute("data-ip", e.ip);
        c1.appendChild(html("div", "tr-eq-nom", e.nom || e.ip));
        c1.appendChild(html("div", "muted mono", e.nom ? e.ip : "sin nombre (DHCP)"));
        r.appendChild(c1);
        var cv = html("td"); cv.appendChild(trKey(e.ifc && e.ifc !== wan ? colorIf(e.ifc) : TR_ALTRES)); cv.appendChild(document.createTextNode(nomIf(e.ifc)));
        r.appendChild(cv);
        [["b", TR_BAIXA], ["p", TR_PUJA]].forEach(function (d) {
          var td = html("td", "num");
          td.appendChild(trBarra(e[d[0]], mx, d[1]));
          td.appendChild(html("span", "", trBytes(e[d[0]])));
          r.appendChild(td);
        });
        var s = D.ser["ip:" + e.ip] || { p: {}, b: {} }, vals = [];
        for (var k = 0; k < n; k++) {
          var t = D.des + k * D.pas, c = D.cob[t];
          vals.push(c ? ((s.p[t] || 0) + (s.b[t] || 0)) * 8 / c : null);
        }
        var tdS = html("td"); tdS.appendChild(trSparkline(vals)); r.appendChild(tdS);
        r.classList.toggle("tr-sel", e.ip === detallIp);
        function obre() { mostraDetall(e.ip); }
        r.addEventListener("click", obre);
        r.addEventListener("keydown", function (ev) { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); obre(); } });
        tb.appendChild(r);
      });
      tab.appendChild(tb);
      cont.appendChild(tab);
    }
    function mostraDetall(ip) {
      var e = D && D.top.filter(function (x) { return x.ip === ip; })[0], box = document.getElementById("tr-detall");
      if (!e) { box.hidden = true; detallIp = null; return; }
      detallIp = ip;
      $all("#tr-equips tr[data-ip]").forEach(function (r) { r.classList.toggle("tr-sel", r.getAttribute("data-ip") === ip); });
      box.hidden = false;
      document.getElementById("tr-detall-titol").textContent = (e.nom ? e.nom + " · " : "") + e.ip + " · " + nomIf(e.ifc);
      var s = D.ser["ip:" + ip] || { p: {}, b: {} };
      trLlegenda(document.getElementById("tr-detall-llegenda"), [{ nom: "Bajada", color: TR_BAIXA, extra: trBytes(e.b) }, { nom: "Subida", color: TR_PUJA, extra: trBytes(e.p) }]);
      trGrafica(document.getElementById("tr-detall-graf"), base({
        titol: "Tráfico del equipo " + ip, buit: "Sin datos de este equipo.", alt: 180,
        series: [{ nom: "Bajada", color: TR_BAIXA, vals: s.b, area: true }, { nom: "Subida", color: TR_PUJA, vals: s.p }]
      }));
      var det = box.querySelector("details.tr-taula");
      if (det.open) trTaula(det);
    }
    document.getElementById("tr-detall-tanca").addEventListener("click", function () {
      detallIp = null; document.getElementById("tr-detall").hidden = true;
      $all("#tr-equips tr.tr-sel").forEach(function (r) { r.classList.remove("tr-sel"); });
    });

    function historial() {
      var cards = $all(".tr-card, #equips");
      cards.forEach(function (c) { c.classList.add("tr-cargant"); });
      return demana("monitor_trafic_dades.cgi?p=" + st.periode).then(function (t) {
        D = parseDades(t);
        pintaHistorial();
        document.getElementById("tr-hist-hora").textContent = "Actualizado a las " + new Date().toLocaleTimeString("es-ES");
      }).catch(function () { /* se reintenta */ }).then(function () {
        cards.forEach(function (c) { c.classList.remove("tr-cargant"); });
      });
    }

    $all("input[name='tr-periode']").forEach(function (r) {
      r.addEventListener("change", function () { st.periode = r.value; desa(); historial(); });
    });
    document.getElementById("tr-actualitza").addEventListener("click", function () { historial(); ara(); });
    viu.addEventListener("change", function () { st.viu = viu.checked; desa(); });
    $all("details.tr-taula").forEach(function (d) { d.addEventListener("toggle", function () { if (d.open) trTaula(d); }); });
    var ampla = 0, tmr = null;
    window.addEventListener("resize", function () {
      clearTimeout(tmr);
      tmr = setTimeout(function () {
        if (Math.abs(document.body.clientWidth - ampla) < 8) return;
        ampla = document.body.clientWidth;
        pintaHistorial();
      }, 200);
    });
    ampla = document.body.clientWidth;

    // En vivo: velocidad cada 5 s y gráficas cada minuto (solo con la pestaña a la vista)
    var tic = 0;
    setInterval(function () {
      if (!viu.checked || document.hidden) return;
      tic++;
      ara();
      if (tic % 12 === 0) historial();
    }, 5000);
    ara();
    historial();
  }
  /* ---------- fin Tráfico por equipo y por VLAN ---------- */
  /* ---------- Monitor → Vigilancia: gráfica de latencia y pérdida por objetivo ---------- */
  // Dos gráficas por objetivo (nunca dos escalas en una): latencia (ms) arriba y
  // pérdida (%) abajo, con el mismo eje de tiempo, una línea vertical que sigue
  // al ratón (o a las flechas del teclado) y un recuadro con los valores
  function vgNum(n) {
    return n.toLocaleString("es-ES", { maximumFractionDigits: n < 10 ? 2 : n < 100 ? 1 : 0 });
  }
  function vgSostre(v) {
    // Máximo «redondo» del eje: 1, 2, 5, 10, 20, 50...
    if (!(v > 0)) return 1;
    var p = Math.pow(10, Math.floor(Math.log10(v))), f = v / p;
    return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 5 ? 5 : 10) * p;
  }
  var VG_DIES = ["dom", "lun", "mar", "mié", "jue", "vie", "sáb"];
  function vgHora(t, dia) {
    var d = new Date(t * 1000), hh = ("0" + d.getHours()).slice(-2) + ":" + ("0" + d.getMinutes()).slice(-2);
    return dia ? VG_DIES[d.getDay()] + " " + d.getDate() + " " + hh : hh;
  }

  function vgDibuixa(caixa, punts, o) {
    var W = Math.max(280, Math.round(caixa.clientWidth || 360));
    var ML = 44, MR = 10, H1 = 104, G = 34, H2 = 40, MB = 20, TOP = 24;
    var y1 = TOP, y2 = TOP + H1 + G, H = y2 + H2 + MB;
    var x0 = o.ara - o.span, pw = W - ML - MR;
    var X = function (t) { return ML + (t - x0) / o.span * pw; };
    caixa.textContent = "";
    if (!punts.length) {
      caixa.appendChild(html("p", "muted vg-buit", "Todavía no hay datos en este rango: activa la vigilancia o pulsa «Comprobar ahora»."));
      return;
    }
    var maxRtt = 0;
    punts.forEach(function (p) { if (p.rtt !== null && p.rtt > maxRtt) maxRtt = p.rtt; });
    // El umbral entra en la escala solo si está cerca de los datos (si no, aplastaría la línea)
    var refDins = o.umbral > 0 && o.umbral <= maxRtt * 2;
    var sostre = vgSostre(Math.max(maxRtt * 1.15, refDins ? o.umbral * 1.1 : 0, 0.5));
    var Y1 = function (v) { return y1 + H1 - v / sostre * H1; };
    var Y2 = function (v) { return y2 + H2 - v / 100 * H2; };

    var svg = el("svg", { viewBox: "0 0 " + W + " " + H, width: W, height: H, tabindex: "0", role: "img",
      "aria-label": "Latencia y pérdida de " + o.nom + " (" + (o.span > 86400 ? "7 días" : "24 horas") + "). Usa las flechas para recorrer los valores." });
    // Títulos y cuadrícula (líneas finas, sin trazos)
    el("text", { x: 0, y: 11, class: "vg-titol" }, svg).textContent = "Latencia (ms)";
    el("text", { x: 0, y: y2 - 13, class: "vg-titol" }, svg).textContent = "Pérdida (%)";
    [0, sostre / 2, sostre].forEach(function (v) {
      el("line", { x1: ML, x2: W - MR, y1: Y1(v), y2: Y1(v), class: v === 0 ? "vg-eix" : "vg-grid" }, svg);
      el("text", { x: ML - 6, y: Y1(v) + 3.5, "text-anchor": "end", class: "vg-tick" }, svg).textContent = vgNum(v);
    });
    [0, 100].forEach(function (v) {
      el("line", { x1: ML, x2: W - MR, y1: Y2(v), y2: Y2(v), class: v === 0 ? "vg-eix" : "vg-grid" }, svg);
      el("text", { x: ML - 6, y: Y2(v) + 3.5, "text-anchor": "end", class: "vg-tick" }, svg).textContent = v;
    });
    // Eje de tiempo: cada 6 h (24 h) o cada día (7 días)
    var pas = o.span > 86400 ? 86400 : 21600, d0 = new Date((x0 + pas) * 1000);
    if (pas === 86400) d0.setHours(0, 0, 0, 0); else d0.setHours(Math.ceil(d0.getHours() / 6) * 6, 0, 0, 0);
    for (var tt = d0.getTime() / 1000; tt < o.ara; tt += pas) {
      if (tt <= x0) continue;
      var xt = X(tt), dd = new Date(tt * 1000);
      el("line", { x1: xt, x2: xt, y1: y1, y2: y2 + H2, class: "vg-grid" }, svg);
      el("text", { x: xt, y: H - 5, "text-anchor": "middle", class: "vg-tick" }, svg).textContent =
        pas === 86400 ? VG_DIES[dd.getDay()] + " " + dd.getDate() : ("0" + dd.getHours()).slice(-2) + ":00";
    }
    // Pérdida: columnas finas desde la base
    var bw = Math.max(1, o.pas / o.span * pw - (o.pas / o.span * pw > 4 ? 1 : 0));
    punts.forEach(function (p) {
      if (p.perdua > 0) el("rect", { x: X(p.t), y: Y2(p.perdua), width: bw, height: Y2(0) - Y2(p.perdua), class: "vg-barra" }, svg);
    });
    // Latencia: línea de 2 px con un velo debajo; se corta donde no hay respuesta
    var trams = [], tram = [];
    punts.forEach(function (p, i) {
      var salt = i > 0 && p.t - punts[i - 1].t > o.pas * 1.5;
      if (p.rtt === null || salt) { if (tram.length) trams.push(tram); tram = []; }
      if (p.rtt !== null) tram.push(p);
    });
    if (tram.length) trams.push(tram);
    trams.forEach(function (tr) {
      var xm = function (p) { return X(p.t + o.pas / 2); };
      if (tr.length === 1) { el("circle", { cx: xm(tr[0]), cy: Y1(tr[0].rtt), r: 4, class: "vg-punt" }, svg); return; }
      var d = tr.map(function (p, i) { return (i ? "L" : "M") + xm(p).toFixed(1) + " " + Y1(p.rtt).toFixed(1); }).join("");
      el("path", { d: d + "L" + xm(tr[tr.length - 1]).toFixed(1) + " " + Y1(0) + "L" + xm(tr[0]).toFixed(1) + " " + Y1(0) + "Z", class: "vg-area" }, svg);
      el("path", { d: d, class: "vg-linia" }, svg);
    });
    // Umbrales: línea discontinua con su nombre y valor
    if (refDins) {
      el("line", { x1: ML, x2: W - MR, y1: Y1(o.umbral), y2: Y1(o.umbral), class: "vg-ref" }, svg);
      el("text", { x: W - MR, y: Y1(o.umbral) - 4, "text-anchor": "end", class: "vg-ref-txt" }, svg).textContent = "umbral " + vgNum(o.umbral) + " ms";
    }
    el("line", { x1: ML, x2: W - MR, y1: Y2(o.umbralPerdua), y2: Y2(o.umbralPerdua), class: "vg-ref" }, svg);
    el("text", { x: W - MR, y: Y2(o.umbralPerdua) - 4, "text-anchor": "end", class: "vg-ref-txt" }, svg).textContent = "umbral " + o.umbralPerdua + " %";
    // Último valor de latencia, al final de la línea
    var ult = null;
    for (var k = punts.length - 1; k >= 0; k--) if (punts[k].rtt !== null) { ult = punts[k]; break; }
    if (ult) el("text", { x: Math.min(X(ult.t + o.pas / 2) + 6, W - MR), y: Y1(ult.rtt) - 6, "text-anchor": X(ult.t) > W - 70 ? "end" : "start", class: "vg-ref-txt" }, svg).textContent = vgNum(ult.rtt) + " ms";

    // Capa de lectura: línea vertical + recuadro (los datos también están en «Ver como tabla»)
    var creu = el("line", { x1: 0, x2: 0, y1: y1, y2: y2 + H2, class: "vg-creu", visibility: "hidden" }, svg);
    el("rect", { x: ML, y: y1, width: pw, height: y2 + H2 - y1, class: "vg-hit" }, svg);
    caixa.appendChild(svg);
    var tip = html("div", "vg-tip");
    tip.hidden = true;
    caixa.appendChild(tip);
    var actual = -1;
    function mostra(i) {
      if (i < 0 || i >= punts.length) return;
      actual = i;
      var p = punts[i], xc = X(p.t + o.pas / 2);
      creu.setAttribute("x1", xc); creu.setAttribute("x2", xc); creu.setAttribute("visibility", "visible");
      tip.textContent = "";
      tip.appendChild(html("div", "vg-tip-h", vgHora(p.t, o.span > 86400) + " – " + vgHora(p.t + o.pas, false)));
      var f1 = html("div", "vg-tip-f"); f1.appendChild(html("i"));
      f1.appendChild(html("b", "", p.rtt === null ? "sin respuesta" : vgNum(p.rtt) + " ms"));
      f1.appendChild(document.createTextNode(p.rtt === null ? "" : " latencia media" + (p.max !== null ? " · máx. " + vgNum(p.max) + " ms" : "")));
      var f2 = html("div", "vg-tip-f"); f2.appendChild(html("i"));
      f2.appendChild(html("b", "", p.perdua + " %")); f2.appendChild(document.createTextNode(" pérdida"));
      tip.appendChild(f1); tip.appendChild(f2);
      tip.hidden = false;
      var esq = xc / W * caixa.clientWidth + 12;
      if (esq + tip.offsetWidth > caixa.clientWidth) esq = Math.max(0, xc / W * caixa.clientWidth - tip.offsetWidth - 12);
      tip.style.left = esq + "px"; tip.style.top = "18px";
    }
    function amaga() { creu.setAttribute("visibility", "hidden"); tip.hidden = true; }
    function mesProper(t) {
      var mi = 0, md = Infinity;
      punts.forEach(function (p, i) { var dd = Math.abs(p.t + o.pas / 2 - t); if (dd < md) { md = dd; mi = i; } });
      return mi;
    }
    svg.addEventListener("pointermove", function (e) {
      var r = svg.getBoundingClientRect(), x = (e.clientX - r.left) / r.width * W;
      if (x < ML || x > W - MR) { amaga(); return; }
      mostra(mesProper(x0 + (x - ML) / pw * o.span));
    });
    svg.addEventListener("pointerleave", amaga);
    svg.addEventListener("focus", function () { mostra(actual >= 0 ? actual : punts.length - 1); });
    svg.addEventListener("blur", amaga);
    svg.addEventListener("keydown", function (e) {
      if (e.key === "ArrowLeft") { mostra(Math.max(0, actual - 1)); e.preventDefault(); }
      else if (e.key === "ArrowRight") { mostra(Math.min(punts.length - 1, actual + 1)); e.preventDefault(); }
      else if (e.key === "Escape") amaga();
    });
  }

  // Tabla con los mismos datos, agrupados por hora (24 h) o por día (7 días)
  function vgTaula(cos, punts, o) {
    cos.textContent = "";
    if (!punts.length) { cos.appendChild(html("p", "muted", "Sin datos.")); return; }
    var grup = o.span > 86400 ? 86400 : 3600, files = {}, ordre = [];
    punts.forEach(function (p) {
      var d = new Date(p.t * 1000);
      if (grup === 86400) d.setHours(0, 0, 0, 0); else d.setMinutes(0, 0, 0);
      var k = d.getTime() / 1000;
      if (!files[k]) { files[k] = { t: k, s: 0, n: 0, max: null, p: 0, np: 0 }; ordre.push(k); }
      var f = files[k];
      if (p.rtt !== null) { f.s += p.rtt; f.n++; }
      if (p.max !== null && (f.max === null || p.max > f.max)) f.max = p.max;
      f.p += p.perdua; f.np++;
    });
    var t = html("table"), th = html("thead"), tr = html("tr");
    [grup === 86400 ? "Día" : "Hora", "Latencia media", "Latencia máx.", "Pérdida media"].forEach(function (c) { tr.appendChild(html("th", "", c)); });
    th.appendChild(tr); t.appendChild(th);
    var tb = html("tbody");
    ordre.reverse().forEach(function (k) {
      var f = files[k], r = html("tr"), d = new Date(k * 1000);
      r.appendChild(html("td", "", grup === 86400 ? VG_DIES[d.getDay()] + " " + d.getDate() + "/" + (d.getMonth() + 1) : vgHora(k, true)));
      r.appendChild(html("td", "", f.n ? vgNum(f.s / f.n) + " ms" : "sin respuesta"));
      r.appendChild(html("td", "", f.max !== null ? vgNum(f.max) + " ms" : "—"));
      r.appendChild(html("td", "", vgNum(f.p / f.np) + " %"));
      tb.appendChild(r);
    });
    t.appendChild(tb);
    cos.appendChild(t);
  }

  function initVigila() {
    var cont = document.getElementById("objectius");
    if (!cont || !cont.classList.contains("vg-tiles")) return;
    var grafs = $all(".vg-graf[data-id]", cont);
    var rang = "24h", dades = null;
    try { rang = sessionStorage.getItem("vg-rang") || "24h"; } catch (e) { /* nada */ }
    var r = document.querySelector("input[name='vg_rang'][value='" + rang + "']");
    if (r) r.checked = true; else rang = "24h";
    var umbral = +cont.getAttribute("data-rtt") || 0, umbralPerdua = +cont.getAttribute("data-perdua") || 0;

    function pinta() {
      if (!dades) return;
      grafs.forEach(function (g) {
        var id = g.getAttribute("data-id"), tile = g.closest(".vg-tile");
        var o = { ara: dades.ara, span: rang === "7d" ? 604800 : 86400, pas: rang === "7d" ? 3600 : 300,
          umbral: umbral, umbralPerdua: umbralPerdua, nom: tile ? tile.getAttribute("data-nom") : "" };
        var punts = dades.series[id] || [];
        vgDibuixa(g, punts, o);
        var cos = tile && tile.querySelector(".vg-taula-cos");
        if (cos) vgTaula(cos, punts, o);
      });
    }
    function carrega() {
      grafs.forEach(function (g) { g.classList.add("vg-carregant"); });
      fetch("monitor_vigila.cgi?serie=tots&rang=" + rang, { cache: "no-store", credentials: "same-origin" })
        .then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.text(); })
        .then(function (t) {
          var d = { ara: Math.floor(Date.now() / 1000), series: {} };
          t.split("\n").forEach(function (l) {
            var c = l.split("|");
            if (c[0] === "ara") { d.ara = +c[1] || d.ara; return; }
            if (c.length !== 5 || !/^\d+$/.test(c[0])) return;
            (d.series[c[0]] = d.series[c[0]] || []).push({ t: +c[1], rtt: c[2] === "" ? null : +c[2], max: c[3] === "" ? null : +c[3], perdua: +c[4] || 0 });
          });
          dades = d;
          pinta();
        })
        .catch(function (e) {
          grafs.forEach(function (g) { g.textContent = ""; g.appendChild(html("p", "muted vg-buit", "No se ha podido cargar la gráfica (" + e.message + ").")); });
        })
        .then(function () { grafs.forEach(function (g) { g.classList.remove("vg-carregant"); }); });
    }
    $all("input[name='vg_rang']").forEach(function (i) {
      i.addEventListener("change", function () {
        rang = i.value;
        try { sessionStorage.setItem("vg-rang", rang); } catch (e) { /* nada */ }
        carrega();
      });
    });
    var mida = null;
    window.addEventListener("resize", function () { clearTimeout(mida); mida = setTimeout(pinta, 150); });

    // Actualizar cada 30 s: se recarga la página (estado y gráficas) y se vuelve al mismo sitio
    var viu = document.getElementById("vg-viu");
    try {
      viu.checked = sessionStorage.getItem("vg-viu") === "1";
      var sc = sessionStorage.getItem("vg-scroll");
      if (sc !== null) { sessionStorage.removeItem("vg-scroll"); window.scrollTo(0, +sc); }
    } catch (e) { /* nada */ }
    var temps = null;
    function programa() {
      clearTimeout(temps);
      if (!viu || !viu.checked) return;
      temps = setTimeout(function () {
        var ocupat = document.activeElement && /INPUT|SELECT|TEXTAREA/.test(document.activeElement.tagName) && document.activeElement.type !== "checkbox" && document.activeElement.type !== "radio";
        if (ocupat || document.hidden) { programa(); return; }
        try { sessionStorage.setItem("vg-scroll", String(window.scrollY)); } catch (e) { /* nada */ }
        window.location.replace(window.location.pathname);
      }, 30000);
    }
    if (viu) viu.addEventListener("change", function () {
      try { sessionStorage.setItem("vg-viu", viu.checked ? "1" : "0"); } catch (e) { /* nada */ }
      programa();
    });
    programa();
    carrega();
  }

  document.addEventListener("DOMContentLoaded", function () {
    initNavegacio();
    initCopia();
    initTftp();
    initDepen();
    initConfirmacions();
    initEditorVlan();
    initFormsIface();
    initEditorPort();
    initWan();
    initTerminal();
    initFw();
    initEspera();
    initServeis();
    initEquips();
    initTrafic();         // Monitor → Tráfico por equipo y por VLAN
    initVigila();
  });
})();
