#!/bin/bash

# Menú de Gestión interna: servicios del propio router (TFTP para bajar y subir
# la configuración desde la VLAN Admin, y VPN WireGuard para entrar desde Internet)

source ../../scripts/utils/web_comu

fnc_web_capcalera "Gestión" sidebar

/bin/cat << EOM
<div class="nav-grup nav-grup-gestio">
  <div class="nav-title">Gestión interna</div>
  <div class="nav-sub">Servicios del propio router</div>
  <a class="nav-item actiu" href="/dvelazquez/gestio/gestio_tftp.cgi" target="body"><span class="ico">&#8645;</span>TFTP</a>
  <a class="nav-item" href="/dvelazquez/gestio/gestio_vpn.cgi" target="body"><span class="ico">&#128274;</span>VPN</a>
</div>
<div class="nav-title">TFTP <span class="nav-nota">· solo VLAN Admin</span></div>
<a class="nav-item" href="/dvelazquez/gestio/gestio_tftp.cgi#acces" target="body"><span class="ico">&#9000;</span>Cómo acceder</a>
<a class="nav-item" href="/dvelazquez/gestio/gestio_tftp.cgi#fitxers" target="body"><span class="ico">&#128462;</span>Archivos</a>
<a class="nav-item" href="/dvelazquez/gestio/gestio_tftp.cgi#switch" target="body"><span class="ico">&#8862;</span>Copia de un switch</a>
<a class="nav-item" href="/dvelazquez/gestio/gestio_tftp.cgi#configuracio" target="body"><span class="ico">&#9881;</span>Configuración</a>
<a class="nav-item" href="/dvelazquez/gestio/gestio_tftp.cgi#registre" target="body"><span class="ico">&#9776;</span>Registro</a>
<div class="nav-title">VPN <span class="nav-nota">· WireGuard</span></div>
<a class="nav-item" href="/dvelazquez/gestio/gestio_vpn.cgi#estat" target="body"><span class="ico">&#9673;</span>Estado</a>
<a class="nav-item" href="/dvelazquez/gestio/gestio_vpn.cgi#requisits" target="body"><span class="ico">&#10003;</span>Qué hace falta</a>
<a class="nav-item" href="/dvelazquez/gestio/gestio_vpn.cgi#clients" target="body"><span class="ico">&#128101;</span>Clientes</a>
<a class="nav-item" href="/dvelazquez/gestio/gestio_vpn.cgi?nou=1#form-client" target="body"><span class="ico">+</span>Añadir cliente</a>
<a class="nav-item" href="/dvelazquez/gestio/gestio_vpn.cgi#configuracio" target="body"><span class="ico">&#9881;</span>Configuración</a>
EOM

fnc_web_peu
