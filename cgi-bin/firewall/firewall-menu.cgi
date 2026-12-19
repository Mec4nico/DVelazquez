#!/bin/bash

# Menú del Firewall (nftables)

source ../../scripts/utils/web_comu

fnc_web_capcalera "Firewall" sidebar

/bin/cat << EOM
<div class="nav-grup nav-grup-firewall">
  <div class="nav-title">Firewall</div>
  <div class="nav-sub">Cortafuegos del router · nftables</div>
  <a class="nav-item actiu" href="/dvelazquez/firewall/firewall.cgi" target="body"><span class="ico">&#128737;</span>Resumen</a>
  <a class="nav-item" href="/dvelazquez/firewall/firewall_ips.cgi" target="body"><span class="ico">&#128205;</span>Conexiones</a>
</div>
<div class="nav-title">Resumen</div>
<a class="nav-item" href="/dvelazquez/firewall/firewall.cgi#estat" target="body"><span class="ico">&#9211;</span>Activar / desactivar</a>
<a class="nav-item" href="/dvelazquez/firewall/firewall.cgi#vlans" target="body"><span class="ico">&#8644;</span>Aislamiento entre VLANs</a>
<a class="nav-item" href="/dvelazquez/firewall/firewall.cgi#motor" target="body"><span class="ico">&#9881;</span>Motor</a>
<a class="nav-item" href="/dvelazquez/firewall/firewall.cgi#taules" target="body"><span class="ico">&#9638;</span>Tablas cargadas</a>
<a class="nav-item" href="/dvelazquez/firewall/firewall.cgi#regles" target="body"><span class="ico">&#9776;</span>Reglas activas</a>
<div class="nav-title">Conexiones</div>
<a class="nav-item" href="/dvelazquez/firewall/firewall_ips.cgi#grafo" target="body"><span class="ico">&#9673;</span>Mapa de conexiones</a>
<a class="nav-item" href="/dvelazquez/firewall/firewall_ips.cgi#ips" target="body"><span class="ico">&#9783;</span>IPs que hacen peticiones</a>
<a class="nav-item" href="/dvelazquez/firewall/firewall_ips.cgi#llistes" target="body"><span class="ico">&#10006;</span>Listas (bloqueo / confianza)</a>
<a class="nav-item" href="/dvelazquez/firewall/firewall_ips.cgi?nou=1#afegir" target="body"><span class="ico">+</span>Añadir dirección</a>
<a class="nav-item" href="/dvelazquez/firewall/firewall_ips.cgi#auto" target="body"><span class="ico">&#9889;</span>Bloqueo automático</a>
EOM

fnc_web_peu
