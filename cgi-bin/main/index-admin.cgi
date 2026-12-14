#!/bin/bash

echo "Content-Type:text/html;charset=utf-8"
echo ""
source ../../scripts/utils/web_usuaris

PROMPT=$(fnc_jsbach prompt)
grep -qx 'canvis|1' <<< "$(fnc_jsbach config estat)" && CLASSE_CONFIG=" pendent" || CLASSE_CONFIG=""
NOM_HOST=$(hostname 2>/dev/null)

echo "<!DOCTYPE html>"
echo "<html lang='es'>"
echo "<head>"
echo "<meta charset='utf-8'>"
echo "<title>Administrando el router</title>"

cat ../utils/styles.css

echo "<script src='/jsbach/utils/jsbach.js' defer></script>"
echo "</head>"
echo "<body class='topbar'>"

echo "<script>"

echo "function inici(){"
echo "window.top.frames['menu'].location.href='/jsbach/main/blanc.cgi';"
echo "window.top.frames['body'].location.href='/jsbach/main/estat.cgi';"
echo "}"

echo "function wan(){"
echo "window.top.frames['menu'].location.href='/jsbach/wan/wan-menu.cgi';"
echo "window.top.frames['body'].location.href='/jsbach/wan/wan.cgi?comand=estat&';"
echo "}"
echo "function enrutar(){"
echo "window.top.frames['menu'].location.href='/jsbach/enrutar/enrutar-menu.cgi';"
echo "window.top.frames['body'].location.href='/jsbach/enrutar/enrutar.cgi?comand=estat&';"
echo "}"
echo "function lan(){"
echo "window.top.frames['menu'].location.href='/jsbach/lan/lan-menu.cgi';"
echo "window.top.frames['body'].location.href='/jsbach/lan/lan.cgi?comand=estat&';"
echo "}"
echo "function switchMenu(){"
echo "window.top.frames['menu'].location.href='/jsbach/switch/switch-menu.cgi';"
echo "window.top.frames['body'].location.href='/jsbach/lan/lan_configurar_bridge.cgi';"
echo "}"
echo "function debuglog(){"
echo "window.top.frames['menu'].location.href='/jsbach/debug/debug-menu.cgi';"
echo "window.top.frames['body'].location.href='/jsbach/debug/debug.cgi';"
echo "}"
#nova funcio

echo "</script>"

/bin/cat <<EOM
<div class="topbar-inner">
  <div class="brand"><span class="brand-logo">J</span> JSBach <small>$(fnc_web_html "$NOM_HOST") · $(fnc_web_html "$PROMPT")</small></div>
  <nav class="topnav">
EOM

echo "  <button onclick='inici()' class='actiu'>INICIO</button>"
echo "  <button onclick='wan()'>WAN</button>"
echo "  <button onclick='enrutar()'>ENRUTAR</button>"
echo "  <button onclick='lan()'>LAN</button>"
echo "  <button onclick='switchMenu()'>SWITCH</button>"
echo "  <button onclick='debuglog()'>DEBUG-LOG</button>"
#nou boto

/bin/cat <<EOM
  </nav>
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
  fetch('/jsbach/config/config.cgi', {cache: 'no-store', credentials: 'same-origin'})
    .then(function(r){ return r.ok ? r.text() : ''; })
    .then(function(t){ if (t) pintaConfig(t); })
    .catch(function(){});
}
function desaConfig(){
  var b = document.getElementById('desa-config'), txt = b.querySelector('.txt');
  b.disabled = true; txt.textContent = 'Guardando...';
  fetch('/jsbach/config/config.cgi', {method: 'POST', credentials: 'same-origin',
      headers: {'Content-Type': 'application/x-www-form-urlencoded'}, body: 'accio=guardar'})
    .then(function(r){ return r.text().then(function(t){ return {ok: r.ok, t: t}; }); })
    .then(function(r){
      if (r.ok && /^OK/.test(r.t)) {
        b.classList.remove('pendent'); b.classList.add('desat');
        txt.textContent = 'Guardado \u2713';
        var cos = window.top.frames['body'];
        try { if (cos.location.pathname === '/jsbach/main/estat.cgi') cos.location.reload(); } catch (e) {}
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

