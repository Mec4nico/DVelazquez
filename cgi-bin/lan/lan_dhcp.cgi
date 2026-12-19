#!/bin/bash

# Servidor DHCP de la LAN: un rango por interfaz de bridge (br0.10, br1.10...),
# como en un router con switch gestionado. Cada puerto recibe las direcciones de
# las VLANs que tiene: la untagged (PCs, impresoras...) y las tagged (switch,
# punto de acceso...).

source ../../scripts/utils/web_lan

ERROR=""

if [ "$REQUEST_METHOD" = "POST" ]; then
	fnc_web_llegir_post
	if ! fnc_web_mateix_origen; then
		ERROR="Petición rechazada: origen no válido."
	else
		case "$(fnc_web_camp accio)" in
		desar)
			iface=$(fnc_web_camp iface)
			[ -z "$iface" ] && iface=$(fnc_web_camp vid)
			iface=$(fnc_lan_iface "$iface")
			actiu=$(fnc_web_camp actiu)
			inici=$(fnc_web_camp inici)
			fi=$(fnc_web_camp fi)
			hores=$(fnc_web_camp hores)
			dns=$(fnc_web_camp dns | tr -d ' ')
			if ! fnc_web_valida_iface_bridge "$iface"; then
				ERROR="Error: VLAN no válida."
			elif ! [[ "$actiu" =~ ^[01]$ ]]; then
				ERROR="Error: estado no válido (0 desactivado, 1 activado)."
			elif ! fnc_web_valida_ip "$inici" || ! fnc_web_valida_ip "$fi"; then
				ERROR="Error: direcciones del rango no válidas. Formato: 10.0.1.100"
			elif ! fnc_web_valida_enter "$hores" 1 720; then
				ERROR="Error: duración de la concesión no válida (1 a 720 horas)."
			elif ! fnc_web_valida_llista_ips "$dns"; then
				ERROR="Error: DNS no válidos. IPv4 separadas por comas: 1.1.1.1,8.8.8.8"
			elif fnc_web_ordre ok lan dhcp guardar "$iface" "$actiu" "$inici" "$fi" "$hores" "$dns"; then
				fnc_web_redirigeix "lan_dhcp.cgi?ok=desat&iface=$iface#if-${iface//./_}"
			else
				ERROR="$ERROR_ORDRE"
			fi
			;;
		reservar)
			mac=$(fnc_web_camp mac | tr -d ' ')
			ip=$(fnc_web_camp ip | tr -d ' ')
			nom=$(fnc_web_camp nom | tr -d ' ')
			if ! fnc_web_valida_mac "$mac"; then
				ERROR="Error: MAC no válida. Formato: 00:11:22:33:44:55"
			elif ! fnc_web_valida_ip "$ip"; then
				ERROR="Error: IP no válida. Formato: 10.0.1.50"
			elif ! [[ "$nom" =~ ^[A-Za-z0-9-]{0,63}$ ]]; then
				ERROR="Error: nombre no válido. Letras, cifras y guiones (máximo 63)."
			elif fnc_web_ordre ok lan dhcp reservar "$mac" "$ip" ${nom:+"$nom"}; then
				fnc_web_redirigeix "lan_dhcp.cgi?ok=reservat#reserves"
			else
				ERROR="$ERROR_ORDRE"
			fi
			;;
		alliberar)
			mac=$(fnc_web_camp mac)
			if ! fnc_web_valida_mac "$mac"; then
				ERROR="Error: MAC no válida. Formato: 00:11:22:33:44:55"
			elif fnc_web_ordre ok lan dhcp alliberar "$mac"; then
				fnc_web_redirigeix "lan_dhcp.cgi?ok=alliberat#reserves"
			else
				ERROR="$ERROR_ORDRE"
			fi
			;;
		*)
			ERROR="Acción desconocida."
			;;
		esac
	fi
fi

fnc_lan_carregar

declare -A D_ACTIU=() D_INICI=() D_FI=() D_HORES=() D_DNS=() ESTAT=()
while IFS='|' read -r iface actiu inici fi hores dns; do
	[ -n "$iface" ] || continue
	D_ACTIU[$iface]="$actiu"; D_INICI[$iface]="$inici"; D_FI[$iface]="$fi"; D_HORES[$iface]="$hores"; D_DNS[$iface]="$dns"
done < <(fnc_dvelazquez lan dhcp mostrar)
while IFS='|' read -r clau valor; do
	[ -n "$clau" ] && ESTAT[$clau]="$valor"
done < <(fnc_dvelazquez lan dhcp estat)

declare -A RESERVA_IP=()
mapfile -t RESERVES < <(fnc_dvelazquez lan dhcp reserves | grep '|')
for r in "${RESERVES[@]}"; do
	IFS='|' read -r mac ip nom iface <<< "$r"
	RESERVA_IP[$mac]="$ip"
done
mapfile -t CONCESSIONS < <(fnc_dvelazquez lan dhcp concessions | grep '|' | sort -t'|' -k2,2V)
# DNS local (Gestión → DNS local): las VLANs que lo usan reciben la IP del router como DNS
declare -A DNS_LOCAL=()
while IFS='|' read -r iface ip _; do [ -n "$iface" ] && DNS_LOCAL[$iface]="$ip"; done < <(fnc_dvelazquez gestio dns dhcp)

lan_activa=0
[ "$(fnc_dvelazquez lan estat | head -n 1)" = "ACTIVAT" ] && lan_activa=1

# Tiempo que falta hasta una fecha (epoch): "11 h 52 min"
fnc_dhcp_falta() {
	local s=$(($1 - $(date +%s)))
	[ "$1" = "0" ] && { echo "nunca"; return; }
	[ "$s" -lt 0 ] && s=0
	if [ "$s" -ge 86400 ]; then
		echo "$((s / 86400)) d $((s % 86400 / 3600)) h"
	elif [ "$s" -ge 3600 ]; then
		echo "$((s / 3600)) h $((s % 3600 / 60)) min"
	else
		echo "$((s / 60)) min"
	fi
}

# Puertos que reciben la interfaz: "untagged" y "tagged" (números de puerto)
fnc_dhcp_ports_vlan() {
	local iface="$1" p u="" t=""
	for p in "${PORT_IFACES[@]}"; do
		case "$(fnc_lan_estat_port_vlan "$p" "${iface#*.}" "${iface%%.*}")" in
		U) u+="${u:+, }${PORT_NUM[$p]}" ;;
		T) t+="${t:+, }${PORT_NUM[$p]}" ;;
		esac
	done
	echo "$u|$t"
}

fnc_web_capcalera "DHCP"
fnc_web_titol "Switch · Servidor DHCP" "Reparte IPs a los equipos conectados a los puertos físicos: un rango por cada interfaz bridge (VLAN)" bridge

iface_ok=$(fnc_web_get iface)
fnc_web_valida_iface_bridge "$iface_ok" || iface_ok=""
case "$(fnc_web_get ok)" in
desat) fnc_web_ok "Configuración DHCP de $iface_ok guardada$([ "$lan_activa" = 1 ] && echo " y aplicada")." ;;
reservat) fnc_web_ok "Reserva guardada: el equipo recibirá siempre esta IP (al renovar la concesión)." ;;
alliberat) fnc_web_ok "Reserva borrada." ;;
esac
[ -n "$ERROR" ] && fnc_web_error "$ERROR"

######################################################################
###  Estado
######################################################################
n_vlans=0
[ -n "${ESTAT[vlans]}" ] && n_vlans=$(tr ',' '\n' <<< "${ESTAT[vlans]}" | grep -c .)
if [ "${ESTAT[actiu]}" = "1" ]; then
	badge=$(fnc_web_badge ACTIVAT)
else
	badge=$(fnc_web_badge DESACTIVAT)
fi

echo "<div class=\"card\"><div class=\"card-head\"><h3>Estado</h3>$badge</div>"
echo "<div class=\"stat-row\"><span class=\"muted\">Interfaces con DHCP</span><b>$n_vlans</b></div>"
echo "<div class=\"stat-row\"><span class=\"muted\">Equipos con IP</span><b>${ESTAT[concessions]:-0}</b></div>"
echo "<div class=\"stat-row\"><span class=\"muted\">Reservas (IP fija)</span><b>${ESTAT[reserves]:-0}</b></div>"
if [ "$lan_activa" != "1" ]; then
	echo "<div class=\"msg-avis\">La LAN está detenida: el servidor DHCP arrancará al iniciarla."
	echo " $(fnc_web_boto_accio /dvelazquez/lan/lan.cgi iniciar "Iniciar la LAN")</div>"
elif [ "$n_vlans" -gt 0 ] && [ "${ESTAT[actiu]}" != "1" ]; then
	echo "<div class=\"msg-avis\">Hay interfaces con DHCP activado pero el servidor no está en marcha (¿se creó la interfaz con la LAN activa?)."
	echo " $(fnc_web_boto_accio /dvelazquez/lan/lan.cgi reiniciar "Reiniciar la LAN")</div>"
fi
echo "<p class=\"muted\">Como en un router con switch gestionado, el DHCP es <b>por VLAN</b> (cada interfaz <span class=\"mono\">&lt;bridge&gt;.&lt;VID&gt;</span> tiene su red y su rango): cada puerto recibe las direcciones de la VLAN que tiene como <b>untagged</b> (PCs, impresoras...), y en un puerto <b>trunk</b> cada VLAN tagged recibe las suyas (switch, punto de acceso). Para dar DHCP a un puerto, asígnale la VLAN en <a href=\"lan_configurar_bridge.cgi\">LAN → Switch → Puertos</a>.</p>"
echo "</div>"

######################################################################
###  Una tarjeta por VLAN
######################################################################
for iface in "${IF_LIST[@]}"; do
	vid="${iface//./_}"
	actiu="${D_ACTIU[$iface]:-0}"
	IFS='|' read -r ports_u ports_t <<< "$(fnc_dhcp_ports_vlan "$iface")"
	gw="${IF_GW[$iface]%/*}"
	[ "$actiu" = "1" ] && chip="<span class=\"badge badge-ok\">DHCP activo</span>" || chip="<span class=\"badge badge-off\">DHCP desactivado</span>"
	on=""; off=" checked"
	[ "$actiu" = "1" ] && { on=" checked"; off=""; }

	echo "<div class=\"card\" id=\"if-$vid\"><div class=\"card-head\"><h3>$(fnc_web_html "${IF_NOM[$iface]}") <span class=\"muted\">· VLAN ${IF_VID[$iface]} · <span class=\"mono\">$iface · $(fnc_web_html "${IF_XARXA[$iface]}")</span></span></h3>$chip</div>"

	echo "<div class=\"dhcp-ports\">$(fnc_lan_ports_mini "$iface")<span>"
	if [ -z "$ports_u$ports_t" ]; then
		echo "<span class=\"muted\">Ningún puerto tiene esta VLAN: asígnala en <a href=\"lan_configurar_bridge.cgi\">LAN → Switch → Puertos</a> o en <a href=\"lan_bridge.cgi\">LAN → Bridge</a>.</span>"
	else
		[ -n "$ports_u" ] && echo "Reciben IP los puertos <b>$ports_u</b> (untagged)"
		[ -n "$ports_u" ] && [ -n "$ports_t" ] && echo " · "
		[ -n "$ports_t" ] && echo "trunk: <b>$ports_t</b> (tagged)"
	fi
	echo "</span></div>"

	hores_opts=""
	for h in 1 4 8 12 24 48 168; do
		case $h in 168) txt="7 días" ;; 48) txt="2 días" ;; 24) txt="1 día" ;; *) txt="$h h" ;; esac
		[ "$h" = "${D_HORES[$iface]}" ] && sel=" selected" || sel=""
		hores_opts+="<option value=\"$h\"$sel>$txt</option>"
	done
	# Duración personalizada (guardada desde el CLI)
	if [[ ! " 1 4 8 12 24 48 168 " == *" ${D_HORES[$iface]} "* ]]; then
		hores_opts+="<option value=\"$(fnc_web_html "${D_HORES[$iface]}")\" selected>$(fnc_web_html "${D_HORES[$iface]}") h</option>"
	fi

	cat <<EOM
<form method="post" action="lan_dhcp.cgi">
<input type="hidden" name="accio" value="desar">
<input type="hidden" name="iface" value="$iface">
<div class="form-grid">
  <label>Servidor DHCP</label>
  <div class="seg">
    <input type="radio" id="d$vid-0" name="actiu" value="0"$off><label class="seg-N" for="d$vid-0">Desactivado</label>
    <input type="radio" id="d$vid-1" name="actiu" value="1"$on><label class="seg-on" for="d$vid-1">Activado</label>
  </div>
  <label for="i$vid">Rango de direcciones</label>
  <div class="rang">
    <input type="text" id="i$vid" name="inici" required pattern="$PATRO_IP" value="$(fnc_web_html "${D_INICI[$iface]}")" class="mono">
    <span class="muted">hasta</span>
    <input type="text" name="fi" required pattern="$PATRO_IP" value="$(fnc_web_html "${D_FI[$iface]}")" class="mono" aria-label="Última dirección">
  </div>
  <div class="hint">Direcciones que se repartirán, dentro de <span class="mono">$(fnc_web_html "${IF_XARXA[$iface]}")</span>. Deja fuera del rango las IPs fijas (servidores, impresoras) y la puerta de enlace.</div>
  <label for="h$vid">Duración de la concesión</label>
  <select id="h$vid" name="hores">$hores_opts</select>
  <label for="n$vid">Servidores DNS</label>
  <input type="text" id="n$vid" name="dns" required value="$(fnc_web_html "${D_DNS[$iface]}")" class="mono" pattern="[0-9., ]{7,50}">
  <div class="hint">Separados por comas. Puerta de enlace que recibirán los equipos: <span class="mono">$(fnc_web_html "$gw")</span> (la del router en esta VLAN).$([ -n "${DNS_LOCAL[$iface]}" ] && echo " <b>Con el DNS local activado, esta VLAN recibe como DNS el router (<span class='mono'>$(fnc_web_html "${DNS_LOCAL[$iface]}")</span>)</b>: ver <a href='../gestio/gestio_dns.cgi#vlans'>Gestión → DNS local</a>.")</div>
</div>
<div class="form-actions"><button type="submit">Guardar</button></div>
</form>
</div>
EOM
done
[ ${#IF_LIST[@]} -eq 0 ] && echo "<div class=\"card\"><p class=\"muted\">No hay ninguna VLAN. Crea una en <a href=\"lan_configurar_vlan.cgi\">LAN → VLANs</a>.</p></div>"

######################################################################
###  Equipos con IP (concesiones)
######################################################################
echo "<div class=\"card\" id=\"concessions\"><h3>Equipos con IP</h3>"
if [ ${#CONCESSIONS[@]} -eq 0 ]; then
	echo "<p class=\"muted\">Todavía ningún equipo ha pedido dirección.</p>"
else
	echo "<table><thead><tr><th>Equipo</th><th>IP</th><th>MAC</th><th>VLAN</th><th>Puerto</th><th>Caduca</th><th></th></tr></thead><tbody>"
	for c in "${CONCESSIONS[@]}"; do
		IFS='|' read -r mac ip nom caduca iface port <<< "$c"
		nom_net=$(tr -cd 'A-Za-z0-9-' <<< "$nom" | cut -c1-63)
		echo "<tr><td><b>$(fnc_web_html "${nom:-—}")</b></td><td class=\"mono\">$(fnc_web_html "$ip")</td><td class=\"mono\">$(fnc_web_html "$mac")</td>"
		echo "<td><span class=\"chip\">$(fnc_web_html "$(fnc_lan_nom_iface "$iface")")</span></td>"
		if [ -n "$port" ]; then
			echo "<td><b>${PORT_NUM[$port]:-?}</b> <span class=\"muted mono\">$(fnc_web_html "$port")</span></td>"
		else
			echo "<td class=\"muted\">—</td>"
		fi
		echo "<td>$(fnc_dhcp_falta "$caduca")</td><td class=\"accions\">"
		if [ -n "${RESERVA_IP[$mac]}" ]; then
			echo "<span class=\"chip chip-u\">IP fija</span>"
		else
			echo "<form class=\"inline\" method=\"post\" action=\"lan_dhcp.cgi\"><input type=\"hidden\" name=\"accio\" value=\"reservar\"><input type=\"hidden\" name=\"mac\" value=\"$(fnc_web_html "$mac")\"><input type=\"hidden\" name=\"ip\" value=\"$(fnc_web_html "$ip")\"><input type=\"hidden\" name=\"nom\" value=\"$(fnc_web_html "$nom_net")\"><button class=\"btn-sm\" type=\"submit\" title=\"Reservar esta IP para este equipo\">Fijar IP</button></form>"
		fi
		echo "</td></tr>"
	done
	echo "</tbody></table>"
fi
echo "</div>"

######################################################################
###  Reservas
######################################################################
echo "<div class=\"card\" id=\"reserves\"><h3>Reservas (IP fija)</h3>"
echo "<p class=\"muted\">El equipo con esta MAC recibe siempre la misma IP. Puede estar fuera del rango (recomendado). Funciona en las VLANs con el DHCP activado.</p>"
if [ ${#RESERVES[@]} -gt 0 ]; then
	echo "<table><thead><tr><th>Equipo</th><th>MAC</th><th>IP</th><th>VLAN</th><th></th></tr></thead><tbody>"
	for r in "${RESERVES[@]}"; do
		IFS='|' read -r mac ip nom iface <<< "$r"
		echo "<tr><td><b>$(fnc_web_html "${nom:-—}")</b></td><td class=\"mono\">$(fnc_web_html "$mac")</td><td class=\"mono\">$(fnc_web_html "$ip")</td>"
		echo "<td><span class=\"chip\">$(fnc_web_html "$(fnc_lan_nom_iface "$iface")")</span></td><td class=\"accions\">"
		echo "<form class=\"inline\" method=\"post\" action=\"lan_dhcp.cgi\" data-confirm=\"¿Borrar la reserva de $(fnc_web_html "$ip")?\"><input type=\"hidden\" name=\"accio\" value=\"alliberar\"><input type=\"hidden\" name=\"mac\" value=\"$(fnc_web_html "$mac")\"><button class=\"btn-sm btn-danger\" type=\"submit\">Borrar</button></form>"
		echo "</td></tr>"
	done
	echo "</tbody></table>"
fi
cat <<EOM
<form method="post" action="lan_dhcp.cgi">
<input type="hidden" name="accio" value="reservar">
<div class="form-grid">
  <label for="r-mac">MAC</label>
  <input type="text" id="r-mac" name="mac" required class="mono" placeholder="00:11:22:33:44:55" pattern="([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}">
  <label for="r-ip">IP</label>
  <input type="text" id="r-ip" name="ip" required class="mono" placeholder="10.0.1.50" pattern="$PATRO_IP">
  <label for="r-nom">Nombre (opcional)</label>
  <input type="text" id="r-nom" name="nom" placeholder="impresora" pattern="[A-Za-z0-9\-]{0,63}">
</div>
<div class="form-actions"><button type="submit">Añadir reserva</button></div>
</form>
</div>
EOM

fnc_web_peu
