/* JSBach - interacció de la interfície web */
(function () {
  "use strict";

  var TEXT = { U: "Untagged", T: "Tagged", N: "—" };

  function $all(sel, ctx) { return Array.prototype.slice.call((ctx || document).querySelectorAll(sel)); }

  function marcaActiu(items, actiu) {
    items.forEach(function (el) { el.classList.toggle("actiu", el === actiu); });
  }

  /* ---------- Navegació: element actiu del menu lateral i superior ---------- */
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

  /* ---------- Confirmacions (data-confirm) ---------- */
  function initConfirmacions() {
    $all("form[data-confirm]").forEach(function (f) {
      f.addEventListener("submit", function (e) {
        if (!window.confirm(f.getAttribute("data-confirm"))) e.preventDefault();
      });
    });
  }

  /* ---------- Editor de VLAN: clic a un port -> Cap / Untagged / Tagged ---------- */
  function posaEstatPort(port, estat) {
    var vid = port.closest(".faceplate").getAttribute("data-vid");
    var natiu = port.getAttribute("data-natiu") || "";
    port.setAttribute("data-estat", estat);
    port.classList.remove("is-U", "is-T", "is-N");
    port.classList.add("is-" + estat);
    port.querySelector(".port-state").textContent = TEXT[estat];
    port.setAttribute("aria-label", port.getAttribute("data-iface") + ": " + TEXT[estat]);

    var nota = port.querySelector(".port-nota");
    if (nota) {
      var substitueix = estat === "U" && natiu && natiu !== vid;
      nota.textContent = substitueix ? "abans VLAN " + natiu : "";
      nota.title = substitueix ? "Aquest port deixarà de tenir la VLAN " + natiu + " com a nativa" : "";
    }

    var input = document.getElementById("p_" + port.getAttribute("data-iface"));
    if (input) input.value = estat;
    actualitzaResum();
  }

  function actualitzaResum() {
    var resum = document.getElementById("resum-ports");
    if (!resum) return;
    var u = $all(".faceplate[data-editor='vlan'] .port[data-estat='U']").length;
    var t = $all(".faceplate[data-editor='vlan'] .port[data-estat='T']").length;
    resum.textContent = u + " untagged · " + t + " tagged";
  }

  function initEditorVlan() {
    var placa = document.querySelector(".faceplate[data-editor='vlan']");
    if (!placa) return;
    var SEGUENT = { N: "U", U: "T", T: "N" };

    $all(".port[data-iface]", placa).forEach(function (port) {
      if (port.classList.contains("is-W")) return;
      port.addEventListener("click", function () {
        posaEstatPort(port, SEGUENT[port.getAttribute("data-estat")] || "U");
      });
      posaEstatPort(port, port.getAttribute("data-estat") || "N");
    });

    // Botons ràpids: tots tagged / cap
    $all("[data-tots]").forEach(function (b) {
      b.addEventListener("click", function () {
        $all(".port[data-iface]", placa).forEach(function (port) {
          if (!port.classList.contains("is-W")) posaEstatPort(port, b.getAttribute("data-tots"));
        });
      });
    });
  }

  /* ---------- Editor de port: una sola VLAN untagged ---------- */
  function initEditorPort() {
    var taula = document.querySelector("[data-editor='port']");
    if (!taula) return;
    var radios = $all(".seg input[type='radio']", taula);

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
        if (!u && !t.length) afegeix("Sense VLANs (fora del bridge)", "");
      }
    }

    radios.forEach(function (r) {
      r.addEventListener("change", function () {
        if (r.checked && r.value === "U") {
          radios.forEach(function (altre) {
            if (altre !== r && altre.value === "U" && altre.checked) {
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

  /* ---------- WAN: mostrar camps del mode manual ---------- */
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

    // Triar la interfície WAN clicant el port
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

  /* ---------- DEBUG-LOG: pseudo terminal amb auto-refresc ---------- */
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
      // URL sense credencials (fetch rebutja les URL amb usuari:contrasenya@)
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
          estat.textContent = "actualitzat " + new Date().toLocaleTimeString();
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

  document.addEventListener("DOMContentLoaded", function () {
    initNavegacio();
    initConfirmacions();
    initEditorVlan();
    initEditorPort();
    initWan();
    initTerminal();
  });
})();
