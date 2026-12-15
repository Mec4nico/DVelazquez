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
  });
})();
