#!/bin/bash

# Menú de Gestión interna: servicios del propio router que solo se pueden usar
# desde la VLAN Admin (por ahora, el TFTP para bajar y subir la configuración)

source ../../scripts/utils/web_comu

fnc_web_capcalera "Gestión" sidebar

/bin/cat << EOM
<div class="nav-grup nav-grup-gestio">
  <div class="nav-title">Gestión interna</div>
  <div class="nav-sub">Servicios del router · solo VLAN Admin</div>
  <a class="nav-item actiu" href="/dvelazquez/gestio/gestio_tftp.cgi" target="body"><span class="ico">&#8645;</span>TFTP</a>
</div>
<div class="nav-title">TFTP</div>
<a class="nav-item" href="/dvelazquez/gestio/gestio_tftp.cgi#acces" target="body"><span class="ico">&#9000;</span>Cómo acceder</a>
<a class="nav-item" href="/dvelazquez/gestio/gestio_tftp.cgi#fitxers" target="body"><span class="ico">&#128462;</span>Archivos</a>
<a class="nav-item" href="/dvelazquez/gestio/gestio_tftp.cgi#configuracio" target="body"><span class="ico">&#9881;</span>Configuración</a>
<a class="nav-item" href="/dvelazquez/gestio/gestio_tftp.cgi#registre" target="body"><span class="ico">&#9776;</span>Registro</a>
EOM

fnc_web_peu
