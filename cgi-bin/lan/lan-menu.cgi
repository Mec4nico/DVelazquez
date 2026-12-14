#!/bin/bash

# Menú LAN, en tres secciones:
#   LAN      redes: estado, VLANs y bridges (interfaces bridge <bridge>.<vid>)
#   Switch   puertos físicos (qué bridge y VLANs lleva cada conector) y DHCP
#   Acciones iniciar / detener / reiniciar la LAN

source ../../scripts/utils/web_comu

fnc_web_capcalera "LAN" sidebar

/bin/cat << EOM
<div class="nav-grup nav-grup-bridge">
  <div class="nav-title">LAN</div>
  <div class="nav-sub">Redes e interfaces bridge</div>
  <a class="nav-item actiu" href="/dvelazquez/lan/lan.cgi?comand=estat" target="body"><span class="ico">&#9673;</span>Estado</a>
  <a class="nav-item" href="/dvelazquez/lan/lan_configurar_vlan.cgi" target="body"><span class="ico">&#9776;</span>VLANs</a>
  <a class="nav-item" href="/dvelazquez/lan/lan_bridge.cgi" target="body"><span class="ico">&#8644;</span>Bridge</a>
</div>
<div class="nav-grup nav-grup-fisic">
  <div class="nav-title">Switch</div>
  <div class="nav-sub">Puertos físicos del router</div>
  <a class="nav-item" href="/dvelazquez/lan/lan_configurar_bridge.cgi" target="body"><span class="ico">&#9638;</span>Puertos</a>
  <a class="nav-item" href="/dvelazquez/lan/lan_dhcp.cgi" target="body"><span class="ico">&#127991;</span>DHCP</a>
</div>
<div class="nav-title">Acciones</div>
<a class="nav-item" href="/dvelazquez/lan/lan.cgi?comand=iniciar" target="body"><span class="ico">&#9654;</span>Iniciar</a>
<a class="nav-item" href="/dvelazquez/lan/lan.cgi?comand=aturar" target="body"><span class="ico">&#9632;</span>Detener</a>
<a class="nav-item" href="/dvelazquez/lan/lan.cgi?comand=reiniciar" target="body"><span class="ico">&#8635;</span>Reiniciar</a>
EOM

fnc_web_peu
