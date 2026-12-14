#!/bin/bash

# Panel de inicio: resumen de todos los módulos

source ../../scripts/utils/web_lan

fnc_web_capcalera "Panel"
fnc_lan_carregar

fnc_web_titol "Panel" "Resumen del estado del router"

# Configuración guardada (botón "Guardar Config" de la barra superior)
declare -A CONFIG=()
while IFS='|' read -r clau valor; do
	[ -n "$clau" ] && CONFIG[$clau]="$valor"
done < <(fnc_dvelazquez config estat)
if [ "${CONFIG[guardada]}" != "1" ]; then
	echo "<div class=\"msg-avis\">No hay ninguna configuración guardada: si se reinicia el router arrancará con la configuración por defecto. Pulsa <b>Guardar Config</b> (arriba a la derecha) para conservar la actual.</div>"
elif [ "${CONFIG[canvis]}" = "1" ]; then
	echo "<div class=\"msg-avis\">Hay cambios sin guardar: si se reinicia el router se perderán y volverá la configuración guardada el $(fnc_web_html "${CONFIG[data]}"). Pulsa <b>Guardar Config</b> (arriba a la derecha) para conservarlos.</div>"
fi

estat_wan=$(fnc_dvelazquez wan estat | head -n 1)
detall_enr=$(fnc_dvelazquez enrutar estat detall)
estat_enr=$(head -n 1 <<< "$detall_enr")
grep -qx 'nat|1' <<< "$detall_enr" && nat_enr="Sí (MASQUERADE)" || nat_enr="No"
estat_lan=$(fnc_dvelazquez lan estat | head -n 1)
read -r wan_mode wan_int _ <<< "$(fnc_dvelazquez wan configurar mostrar parametres)"
wan_ip=$(ip -4 -br addr show dev "$wan_int" 2>/dev/null | awk '{print $3}')

declare -A DHCP_ESTAT=()
while IFS='|' read -r clau valor; do
	[ -n "$clau" ] && DHCP_ESTAT[$clau]="$valor"
done < <(fnc_dvelazquez lan dhcp estat)
if [ "${DHCP_ESTAT[actiu]}" = "1" ]; then
	txt_dhcp="Activo · $(tr ',' '\n' <<< "${DHCP_ESTAT[vlans]}" | grep -c .) VLAN(s), ${DHCP_ESTAT[concessions]:-0} equipo(s)"
else
	txt_dhcp="No"
fi

ports_lan=0
for p in "${PORT_IFACES[@]}"; do
	[ "${PORT_ROL[$p]}" = "lan" ] && ports_lan=$((ports_lan + 1))
done

/bin/cat <<EOM
<div class="grid">
  <div class="card">
    <div class="card-head"><span class="stat-label">Internet (WAN)</span>$(fnc_web_badge "$estat_wan")</div>
    <div class="stat-row"><span class="muted">Interfaz</span><span class="mono">$(fnc_web_html "${wan_int:-—}")</span></div>
    <div class="stat-row"><span class="muted">Modo</span><b>$(fnc_web_html "${wan_mode^^}")</b></div>
    <div class="stat-row"><span class="muted">Dirección</span><span class="mono">$(fnc_web_html "${wan_ip:-—}")</span></div>
  </div>
  <div class="card">
    <div class="card-head"><span class="stat-label">Enrutamiento</span>$(fnc_web_badge "$estat_enr")</div>
    <div class="stat-row"><span class="muted">Reenvío IPv4</span><b>$(sysctl -n net.ipv4.ip_forward 2>/dev/null | sed 's/1/Sí/;s/0/No/')</b></div>
    <div class="stat-row"><span class="muted">NAT</span><b>$nat_enr</b></div>
    <div class="stat-row"><span class="muted">Salida por</span><span class="mono">$(fnc_web_html "${wan_int:-—}")</span></div>
  </div>
  <div class="card">
    <div class="card-head"><span class="stat-label">LAN</span>$(fnc_web_badge "$estat_lan")</div>
    <div class="stat-row"><span class="muted">VLANs</span><b>${#IF_LIST[@]}</b> <span class="muted">en ${#BRIDGES[@]} bridge(s)</span></div>
    <div class="stat-row"><span class="muted">Puertos físicos LAN</span><b>$ports_lan</b></div>
    <div class="stat-row"><span class="muted">DHCP</span><a href="/dvelazquez/lan/lan_dhcp.cgi"><b>$(fnc_web_html "$txt_dhcp")</b></a></div>
  </div>
</div>
EOM

echo "<div class=\"card card-fisic\"><div class=\"card-head\"><h3>Puertos físicos $(fnc_web_tipus fisic)</h3><span class=\"muted\">Haz clic en un puerto físico para configurarlo</span></div>"
fnc_lan_frontal_resum
fnc_lan_llegenda
echo "</div>"

echo "<div class=\"card card-bridge\"><div class=\"card-head\"><h3>VLANs $(fnc_web_tipus bridge)</h3><a class=\"btn btn-sm\" href=\"/dvelazquez/lan/lan_configurar_vlan.cgi\">Gestionar</a></div>"
echo "<table><tr><th>Nombre</th><th>VID</th><th>Interfaz bridge</th><th>Red</th><th>Puertos físicos</th></tr>"
for iface in "${IF_LIST[@]}"; do
	echo "<tr><td><b>$(fnc_web_html "${IF_NOM[$iface]}")</b></td><td>${IF_VID[$iface]}</td><td class=\"mono\">$iface</td><td class=\"mono\">$(fnc_web_html "${IF_XARXA[$iface]}")</td><td>$(fnc_lan_ports_mini "$iface")</td></tr>"
done
echo "</table></div>"

#nova funcio

fnc_web_peu
