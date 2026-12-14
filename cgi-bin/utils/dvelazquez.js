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
  });
})();
