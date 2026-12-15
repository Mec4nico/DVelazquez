#!/bin/bash

echo "Content-Type:text/html;charset=utf-8"
echo ""
source ../../scripts/utils/web_usuaris

PROMPT=$(fnc_dvelazquez prompt)
grep -qx 'canvis|1' <<< "$(fnc_dvelazquez config estat)" && CLASSE_CONFIG=" pendent" || CLASSE_CONFIG=""
NOM_HOST=$(hostname 2>/dev/null)

echo "<!DOCTYPE html>"
echo "<html lang='es'>"
echo "<head>"
echo "<meta charset='utf-8'>"
echo "<title>Administrando el router</title>"

cat ../utils/styles.css

echo "<script src='/dvelazquez/utils/dvelazquez.js' defer></script>"
echo "</head>"
echo "<body class='topbar'>"

echo "<script>"

echo "function inici(){"
echo "window.top.frames['menu'].location.href='/dvelazquez/main/blanc.cgi';"
echo "window.top.frames['body'].location.href='/dvelazquez/main/estat.cgi';"
echo "}"

echo "function wan(){"
echo "window.top.frames['menu'].location.href='/dvelazquez/wan/wan-menu.cgi';"
echo "window.top.frames['body'].location.href='/dvelazquez/wan/wan.cgi?comand=estat&';"
echo "}"
echo "function enrutar(){"
echo "window.top.frames['menu'].location.href='/dvelazquez/enrutar/enrutar-menu.cgi';"
echo "window.top.frames['body'].location.href='/dvelazquez/enrutar/enrutar.cgi?comand=estat&';"
echo "}"
echo "function lan(){"
echo "window.top.frames['menu'].location.href='/dvelazquez/lan/lan-menu.cgi';"
echo "window.top.frames['body'].location.href='/dvelazquez/lan/lan.cgi?comand=estat&';"
echo "}"
echo "function firewall(){"
echo "window.top.frames['menu'].location.href='/dvelazquez/firewall/firewall-menu.cgi';"
echo "window.top.frames['body'].location.href='/dvelazquez/firewall/firewall.cgi';"
echo "}"
echo "function gestio(){"
echo "window.top.frames['menu'].location.href='/dvelazquez/gestio/gestio-menu.cgi';"
echo "window.top.frames['body'].location.href='/dvelazquez/gestio/gestio_tftp.cgi';"
echo "}"
# --- MONITOR (inventario de equipos, tráfico...) ---
echo "function monitor(){"
echo "window.top.frames['menu'].location.href='/dvelazquez/monitor/monitor-menu.cgi';"
echo "window.top.frames['body'].location.href='/dvelazquez/monitor/monitor_equips.cgi';"
echo "}"
# --- fin MONITOR ---
echo "function debuglog(){"
echo "window.top.frames['menu'].location.href='/dvelazquez/debug/debug-menu.cgi';"
echo "window.top.frames['body'].location.href='/dvelazquez/debug/debug.cgi';"
echo "}"
#nova funcio

echo "</script>"

/bin/cat <<EOM
<div class="topbar-inner">
  <div class="brand"><span class="brand-logo">D</span> DVelázquez <small>$(fnc_web_html "$NOM_HOST") · $(fnc_web_html "$PROMPT")</small></div>
  <nav class="topnav">
EOM

echo "  <button onclick='inici()' class='actiu'>INICIO</button>"
echo "  <button onclick='wan()'>WAN</button>"
echo "  <button onclick='enrutar()'>ENRUTAR</button>"
echo "  <button onclick='lan()'>LAN</button>"
echo "  <button onclick='firewall()' title='Cortafuegos del router (nftables): quién se conecta, bloqueos y reglas cargadas'>FIREWALL</button>"
echo "  <button onclick='gestio()' title='Gestión interna del router: TFTP para bajar y subir la configuración (VLAN Admin) y VPN WireGuard para entrar desde Internet'>GESTIÓN</button>"
echo "  <button onclick='monitor()' title='Monitor de la red: equipos conectados y nuevos, tráfico por equipo y por VLAN, vigilancia de la WAN y de los equipos'>MONITOR</button>"  # MONITOR
echo "  <button onclick='debuglog()'>DEBUG-LOG</button>"
#nou boto

/bin/cat <<EOM
  </nav>
  <button type="button" class="tema-switch" id="tema-switch" role="switch" aria-checked="false" aria-label="Modo oscuro" onclick="canviaTema()">
    <span class="tema-nuvol"></span><span class="tema-estels">&#10022;&#10022;</span>
    <span class="tema-bola">
      <svg class="tema-sol" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4.2" fill="currentColor"/><path d="M12 1.8v2.4M12 19.8v2.4M4.8 4.8l1.7 1.7M17.5 17.5l1.7 1.7M1.8 12h2.4M19.8 12h2.4M4.8 19.2l1.7-1.7M17.5 6.5l1.7-1.7"/></svg>
      <svg class="tema-lluna" viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M20.6 14.2A8.6 8.6 0 0 1 9.8 3.4a8.6 8.6 0 1 0 10.8 10.8z"/></svg>
    </span>
  </button>
  <button type="button" class="desa-config$CLASSE_CONFIG" id="desa-config" onclick="desaConfig()" title="Guarda la configuración actual para que se cargue al reiniciar el router">
    <span class="punt"></span><span class="txt">Guardar Config</span>
  </button>
  <button class="compte-boto" onclick="window.top.toggleCompte()" aria-label="Menú de la cuenta" title="Cuenta">
    <span class="avatar">$(fnc_web_html "${USUARI_ACTUAL:0:1}")</span>
    <span class="hamb">&#9776;</span>
  </button>
</div>
EOM

/bin/cat <<'EOM'
<script>
// Modo claro / oscuro: se guarda en el navegador y se aplica a la ventana y a
// los tres marcos (barra, menú y página) sin recargar
function aplicaTema(fosc){
  var docs = [document];
  try { docs.push(window.top.document); for (var i = 0; i < window.top.frames.length; i++) docs.push(window.top.frames[i].document); } catch (e) {}
  docs.forEach(function(d){
    try { if (fosc) d.documentElement.setAttribute('data-tema', 'fosc'); else d.documentElement.removeAttribute('data-tema'); } catch (e) {}
  });
  var b = document.getElementById('tema-switch');
  b.setAttribute('aria-checked', fosc ? 'true' : 'false');
  b.title = fosc ? 'Modo oscuro (clic: modo claro)' : 'Modo claro (clic: modo oscuro)';
}
function canviaTema(){
  var fosc = document.documentElement.getAttribute('data-tema') !== 'fosc';
  try { localStorage.setItem('dvelazquez-tema', fosc ? 'fosc' : 'clar'); } catch (e) {}
  aplicaTema(fosc);
}
aplicaTema(document.documentElement.getAttribute('data-tema') === 'fosc');

// Guardar Config: la configuración en uso pasa a ser la que se carga al encender el PC
function pintaConfig(t){
  var b = document.getElementById('desa-config');
  var canvis = /^canvis\|1$/m.test(t);
  var data = (t.match(/^data\|(.*)$/m) || [])[1] || '';
  b.classList.toggle('pendent', canvis);
  if (!canvis) b.title = 'Configuración guardada el ' + data + ': se cargará al reiniciar el router';
  else if (data) b.title = 'Hay cambios sin guardar: si se reinicia el router se perderán (guardada por última vez el ' + data + ')';
  else b.title = 'No se ha guardado nunca: si se reinicia el router arrancará con la configuración por defecto';
}
function estatConfig(){
  fetch('/dvelazquez/config/config.cgi', {cache: 'no-store', credentials: 'same-origin'})
    .then(function(r){ return r.ok ? r.text() : ''; })
    .then(function(t){ if (t) pintaConfig(t); })
    .catch(function(){});
}
function desaConfig(){
  var b = document.getElementById('desa-config'), txt = b.querySelector('.txt');
  b.disabled = true; txt.textContent = 'Guardando...';
  fetch('/dvelazquez/config/config.cgi', {method: 'POST', credentials: 'same-origin',
      headers: {'Content-Type': 'application/x-www-form-urlencoded'}, body: 'accio=guardar'})
    .then(function(r){ return r.text().then(function(t){ return {ok: r.ok, t: t}; }); })
    .then(function(r){
      if (r.ok && /^OK/.test(r.t)) {
        b.classList.remove('pendent'); b.classList.add('desat');
        txt.textContent = 'Guardado \u2713';
        var cos = window.top.frames['body'];
        try { if (cos.location.pathname === '/dvelazquez/main/estat.cgi') cos.location.reload(); } catch (e) {}
      } else {
        b.classList.add('error'); txt.textContent = 'Error al guardar';
        alert(r.t.trim() || 'No se ha podido guardar la configuración');
      }
    })
    .catch(function(){ b.classList.add('error'); txt.textContent = 'Error al guardar'; })
    .then(function(){
      setTimeout(function(){
        b.disabled = false; b.classList.remove('desat', 'error');
        txt.textContent = 'Guardar Config'; estatConfig();
      }, 2000);
    });
}
estatConfig();
</script>
EOM

echo "</body>"
echo "</html>"

