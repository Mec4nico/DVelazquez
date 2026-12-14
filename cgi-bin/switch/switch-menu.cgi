#!/bin/bash

# Menú SWITCH: los puertos del bridge (qué VLAN lleva cada uno) y el DHCP.
# Las páginas son las de la LAN (cgi-bin/lan): aquí solo cambia el menú.

source ../../scripts/utils/web_comu

fnc_web_capcalera "Switch" sidebar

/bin/cat << EOM
<div class="nav-title">Switch</div>
<a class="nav-item actiu" href="/jsbach/lan/lan_configurar_bridge.cgi" target="body"><span class="ico">&#9638;</span>Puertos</a>
<a class="nav-item" href="/jsbach/lan/lan_dhcp.cgi" target="body"><span class="ico">&#127991;</span>DHCP</a>
EOM

fnc_web_peu
