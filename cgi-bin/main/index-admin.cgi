#!/bin/bash

echo "Content-Type:text/html;charset=utf-8"
echo ""
source ../../scripts/utils/web_usuaris

PROMPT=$(fnc_jsbach prompt)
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
echo "  <button onclick='debuglog()'>DEBUG-LOG</button>"
#nou boto

/bin/cat <<EOM
  </nav>
  <button class="compte-boto" onclick="window.top.toggleCompte()" aria-label="Menú de la cuenta" title="Cuenta">
    <span class="avatar">$(fnc_web_html "${USUARI_ACTUAL:0:1}")</span>
    <span class="hamb">&#9776;</span>
  </button>
</div>
EOM

echo "</body>"
echo "</html>"

