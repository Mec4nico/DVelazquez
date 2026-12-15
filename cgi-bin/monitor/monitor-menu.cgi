#!/bin/bash

# Menú de Monitor: lo que pasa en la red (inventario de equipos y aviso de
# equipos nuevos)

source ../../scripts/utils/web_comu

fnc_web_capcalera "Monitor" sidebar

/bin/cat << EOM
<div class="nav-grup nav-grup-monitor">
  <div class="nav-title">Monitor</div>
  <div class="nav-sub">Lo que pasa en la red</div>
  <!-- Inventario de equipos y alertas de equipo nuevo -->
  <a class="nav-item actiu" href="/dvelazquez/monitor/monitor_equips.cgi" target="body"><span class="ico">&#128421;</span>Equipos</a>
  <!-- fin inventario de equipos -->
</div>
<!-- Inventario de equipos y alertas de equipo nuevo -->
<div class="nav-title">Equipos <span class="nav-nota">· inventario</span></div>
<a class="nav-item" href="/dvelazquez/monitor/monitor_equips.cgi?nous=1#nous" target="body"><span class="ico">&#9888;</span>Equipos nuevos</a>
<a class="nav-item" href="/dvelazquez/monitor/monitor_equips.cgi?estat=online#equips" target="body"><span class="ico">&#9673;</span>En línea</a>
<a class="nav-item" href="/dvelazquez/monitor/monitor_equips.cgi#equips" target="body"><span class="ico">&#9776;</span>Inventario</a>
<!-- fin inventario de equipos -->
EOM

fnc_web_peu
