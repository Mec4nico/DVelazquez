#!/bin/bash

# Menú de Monitor: lo que pasa en la red (inventario de equipos y aviso de
# equipos nuevos, gráficas de tráfico por equipo y por VLAN, vigilancia de la
# WAN y de los equipos)

source ../../scripts/utils/web_comu

fnc_web_capcalera "Monitor" sidebar

/bin/cat << EOM
<div class="nav-grup nav-grup-monitor">
  <div class="nav-title">Monitor</div>
  <div class="nav-sub">Lo que pasa en la red</div>
  <a class="nav-item actiu" href="/dvelazquez/monitor/monitor_equips.cgi" target="body"><span class="ico">&#128421;</span>Equipos</a>
  <a class="nav-item" href="/dvelazquez/monitor/monitor_trafic.cgi" target="body"><span class="ico">&#128200;</span>Tráfico</a>
  <a class="nav-item" href="/dvelazquez/monitor/monitor_vigila.cgi" target="body"><span class="ico">&#9673;</span>Vigilancia</a>
</div>
<!-- Inventario de equipos y alertas de equipo nuevo -->
<div class="nav-title">Equipos <span class="nav-nota">· inventario</span></div>
<a class="nav-item" href="/dvelazquez/monitor/monitor_equips.cgi?nous=1#nous" target="body"><span class="ico">&#9888;</span>Equipos nuevos</a>
<a class="nav-item" href="/dvelazquez/monitor/monitor_equips.cgi?estat=online#equips" target="body"><span class="ico">&#9673;</span>En línea</a>
<a class="nav-item" href="/dvelazquez/monitor/monitor_equips.cgi#equips" target="body"><span class="ico">&#9776;</span>Inventario</a>
<!-- Tráfico por equipo y por VLAN -->
<div class="nav-title">Tráfico <span class="nav-nota">· por equipo y VLAN</span></div>
<a class="nav-item" href="/dvelazquez/monitor/monitor_trafic.cgi#ara" target="body"><span class="ico">&#9889;</span>Ahora</a>
<a class="nav-item" href="/dvelazquez/monitor/monitor_trafic.cgi#historial" target="body"><span class="ico">&#128200;</span>Internet y VLANs</a>
<a class="nav-item" href="/dvelazquez/monitor/monitor_trafic.cgi#equips" target="body"><span class="ico">&#128101;</span>Equipos que más usan</a>
<a class="nav-item" href="/dvelazquez/monitor/monitor_trafic.cgi#estat" target="body"><span class="ico">&#9881;</span>Estado y datos</a>
<!-- Vigilancia (latencia y caídas) -->
<div class="nav-title">Vigilancia <span class="nav-nota">· latencia y caídas</span></div>
<a class="nav-item" href="/dvelazquez/monitor/monitor_vigila.cgi#estat" target="body"><span class="ico">&#9673;</span>Estado</a>
<a class="nav-item" href="/dvelazquez/monitor/monitor_vigila.cgi#objectius" target="body"><span class="ico">&#8767;</span>Objetivos</a>
<a class="nav-item" href="/dvelazquez/monitor/monitor_vigila.cgi#afegir" target="body"><span class="ico">+</span>Añadir objetivo</a>
<a class="nav-item" href="/dvelazquez/monitor/monitor_vigila.cgi#historial" target="body"><span class="ico">&#9776;</span>Historial</a>
<a class="nav-item" href="/dvelazquez/monitor/monitor_vigila.cgi#configuracio" target="body"><span class="ico">&#9881;</span>Configuración</a>
EOM

fnc_web_peu
