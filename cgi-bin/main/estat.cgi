#!/bin/bash

# Panel General (inicio): resumen de todos los módulos

source ../../scripts/utils/web_lan

# Diagnóstico: "Reparar" (POST) arregla lo que se puede arreglar solo
REPARAT=""
ERROR_POST=""
if [ "$REQUEST_METHOD" = "POST" ]; then
	fnc_web_llegir_post
	if ! fnc_web_mateix_origen; then
		ERROR_POST="Petición rechazada: origen no válido."
	elif [ "$(fnc_web_camp accio)" = "reparar" ]; then
		REPARAT=$(fnc_dvelazquez config diagnosi reparar)
	fi
fi
if [ -n "$REPARAT" ]; then
	DIAGNOSI=$(grep -v '^reparat|' <<< "$REPARAT")
else
	DIAGNOSI=$(fnc_dvelazquez config diagnosi)
fi

fnc_web_capcalera "Panel General"
fnc_lan_carregar

fnc_web_titol "Panel General" "Resumen del estado del router (el estado de cada servicio está en Inicio → Servicios)"
[ -n "$ERROR_POST" ] && fnc_web_error "$ERROR_POST"

# Diagnóstico
if [ -n "$REPARAT" ]; then
	if grep -q '^reparat|' <<< "$REPARAT"; then
		echo "<div class=\"msg-ok\"><b>Reparado:</b><br>$(grep '^reparat|' <<< "$REPARAT" | cut -d'|' -f3- | while read -r l; do echo "· $(fnc_web_html "$l")<br>"; done)</div>"
	else
		echo "<div class=\"msg-avis\">No había nada que se pudiera reparar automáticamente.</div>"
	fi
fi
if grep -q '^ok|' <<< "$DIAGNOSI"; then
	echo "<div class=\"diagnosi diagnosi-ok\" id=\"diagnosi\"><span class=\"diag-ico\">&#10003;</span><div><b>Diagnóstico:</b> todo correcto <span class=\"muted\">(puertos, WAN, VLANs, redes, DHCP y programas)</span></div></div>"
else
	nerr=$(grep -c '^error|' <<< "$DIAGNOSI")
	navis=$(grep -c '^avis|' <<< "$DIAGNOSI")
	[ "$nerr" -gt 0 ] && cls="diagnosi-error" || cls="diagnosi-avis"
	echo "<div class=\"card diagnosi $cls\" id=\"diagnosi\"><div class=\"card-head\"><h3>Diagnóstico: $nerr error(es), $navis aviso(s)</h3>"
	if grep -q '^[a-z]*|[a-z_]*|1|' <<< "$DIAGNOSI"; then
		echo "<form method=\"post\" action=\"estat.cgi\"><input type=\"hidden\" name=\"accio\" value=\"reparar\"><button type=\"submit\" class=\"btn-sm btn-primary\">Reparar automáticamente</button></form>"
	fi
	echo "</div><ul class=\"diag-llista\">"
	while IFS='|' read -r nivell codi reparable text; do
		[ -n "$nivell" ] || continue
		[ "$nivell" = error ] && et="<span class=\"badge badge-err\">Error</span>" || et="<span class=\"badge badge-warn\">Aviso</span>"
		[ "$reparable" = 1 ] && rep=" <span class=\"muted\">· se puede reparar</span>" || rep=""
		echo "<li>$et $(fnc_web_html "$text")$rep</li>"
	done <<< "$DIAGNOSI"
	echo "</ul></div>"
fi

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
declare -A FW=()
while IFS='|' read -r k v; do [ -n "$k" ] && FW[$k]=$v; done < <(fnc_dvelazquez firewall estat)
IFS='|' read -r fw_bloq fw_conf <<< "${FW[llista]}"
if [ "${FW[instalat]}" != 1 ]; then estat_fw="Sin nftables"
elif [ "${FW[actiu]}" = 1 ] && [ "${FW[taula]}" = 1 ]; then estat_fw=ACTIVAT
elif [ "${FW[actiu]}" = 1 ]; then estat_fw="Sin cargar"
else estat_fw=DESACTIVAT; fi
declare -A VPN=()
while IFS='|' read -r k v; do [ -n "$k" ] && VPN[$k]=$v; done < <(fnc_dvelazquez gestio vpn estat)
if [ "${VPN[actiu]}" = 1 ]; then estat_vpn=ACTIVAT
elif [ "${VPN[configurat]}" = 1 ] && [ "${VPN[instalat]}" != 1 ]; then estat_vpn="Sin WireGuard"
elif [ "${VPN[configurat]}" = 1 ]; then estat_vpn="Sin arrancar"
else estat_vpn=DESACTIVAT; fi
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

# --- Monitor → Vigilancia: «¿hay Internet?» (solo si está activada)
fila_internet=""
declare -A VGR=()
while IFS='|' read -r k v; do [ -n "$k" ] && VGR[$k]=$v; done < <(fnc_dvelazquez monitor vigila resum)
if [ "${VGR[configurat]}" = 1 ]; then
	case "${VGR[internet]}" in
	1) vg_i="<span class=\"badge badge-ok\">&#10003; Sí</span>" ;;
	0) vg_i="<span class=\"badge badge-err\">&#10005; No responde</span>" ;;
	pausa) vg_i="<span class=\"badge badge-off\">En pausa</span>" ;;
	"") vg_i="<span class=\"muted\">sin objetivos de Internet</span>" ;;
	*) vg_i="<span class=\"muted\">comprobando...</span>" ;;
	esac
	fila_internet="<div class=\"stat-row\"><span class=\"muted\">¿Hay Internet?</span><a href=\"/dvelazquez/monitor/monitor_vigila.cgi\">$vg_i</a></div>"
fi
# --- fin Vigilancia

ports_lan=0
for p in "${PORT_IFACES[@]}"; do
	[ "${PORT_ROL[$p]}" = "lan" ] && ports_lan=$((ports_lan + 1))
done

/bin/cat <<EOM
<div class="grid grid-estat">
  <div class="card">
    <div class="card-head"><span class="stat-label">Internet (WAN)</span>$(fnc_web_badge "$estat_wan")</div>
    <div class="stat-row"><span class="muted">Interfaz</span><span class="mono">$(fnc_web_html "${wan_int:-—}")</span></div>
    <div class="stat-row"><span class="muted">Modo</span><b>$(fnc_web_html "${wan_mode^^}")</b></div>
    <div class="stat-row"><span class="muted">Dirección</span><span class="mono">$(fnc_web_html "${wan_ip:-—}")</span></div>
    $fila_internet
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
  <div class="card" id="estat-firewall">
    <div class="card-head"><span class="stat-label">Firewall</span>$(fnc_web_badge "$estat_fw")</div>
    <div class="stat-row"><span class="muted">Bloqueadas · confianza</span><b>${fw_bloq:-0} · ${fw_conf:-0}</b></div>
    <div class="stat-row"><span class="muted">Bloqueo automático</span><b>$([ "${FW[auto]}" = 1 ] && echo "Activado" || echo "Desactivado")</b></div>
    <div class="stat-row"><span class="muted">IPs vistas (1 h)</span><a href="/dvelazquez/firewall/firewall_ips.cgi"><b>$([ "$estat_fw" = ACTIVAT ] && fnc_web_html "${FW[vistes]:-0}" || echo "—")</b></a></div>
  </div>
  <div class="card" id="estat-vpn">
    <div class="card-head"><span class="stat-label">VPN</span>$(fnc_web_badge "$estat_vpn")</div>
    <div class="stat-row"><span class="muted">Escucha en</span><span class="mono">$([ "$estat_vpn" = ACTIVAT ] && fnc_web_html "${VPN[interficie]} · UDP ${VPN[port]}" || echo "—")</span></div>
    <div class="stat-row"><span class="muted" title="Clientes conectados ahora de los que están activos">Conectados</span><a href="/dvelazquez/gestio/gestio_vpn.cgi#clients"><b>$(fnc_web_html "${VPN[connectats]:-0} de ${VPN[actius]:-0}")</b></a></div>
    <div class="stat-row"><span class="muted">Se conectan a</span><span class="mono">$(fnc_web_html "${VPN[endpoint]:-—}")</span></div>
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
