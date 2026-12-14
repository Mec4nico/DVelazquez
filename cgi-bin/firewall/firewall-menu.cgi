#!/bin/bash

# Menú del Firewall (nftables)

source ../../scripts/utils/web_comu

fnc_web_capcalera "Firewall" sidebar

/bin/cat << EOM
<div class="nav-grup nav-grup-firewall">
  <div class="nav-title">Firewall</div>
  <div class="nav-sub">Cortafuegos del router · nftables</div>
  <a class="nav-item actiu" href="/dvelazquez/firewall/firewall.cgi" target="body"><span class="ico">&#128737;</span>Resumen</a>
</div>
<div class="nav-title">Resumen</div>
<a class="nav-item" href="/dvelazquez/firewall/firewall.cgi#motor" target="body"><span class="ico">&#9881;</span>Motor</a>
<a class="nav-item" href="/dvelazquez/firewall/firewall.cgi#taules" target="body"><span class="ico">&#9638;</span>Tablas cargadas</a>
<a class="nav-item" href="/dvelazquez/firewall/firewall.cgi#regles" target="body"><span class="ico">&#9776;</span>Reglas activas</a>
EOM

fnc_web_peu
