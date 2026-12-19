#!/bin/bash

# Bridges de la LAN: esquema visual (interfaces → bridge → puertos) de cada
# bridge (br0, br1...), editor de las interfaces de bridge (nombre, bridge,
# VLAN, IP/CIDR y puertos), configuración (STP y memoria de las MAC) y
# equipos conectados (tabla MAC)

source ../../scripts/utils/web_lan

ERROR=""
# Formulario abierto del editor ("nova" o una interfaz) y valores enviados
ED_CLAU=""
declare -A ED=()

fnc_lan_carregar

if [ "$REQUEST_METHOD" = "POST" ]; then
	fnc_web_llegir_post
	if ! fnc_web_mateix_origen; then
		ERROR="Petición rechazada: origen no válido."
	else
		case "$(fnc_web_camp accio)" in
		desar)
			stp=$(fnc_web_camp stp)
			ageing=$(fnc_web_camp ageing)
			if ! [[ "$stp" =~ ^[01]$ ]]; then
				ERROR="Error: STP debe ser 0 (desactivado) o 1 (activado)."
			elif ! fnc_web_valida_enter "$ageing" 10 1000000; then
				ERROR="Error: el tiempo de memoria de las MAC debe estar entre 10 y 1000000 segundos."
			elif fnc_web_ordre text lan bridge configurar "$stp" "$ageing"; then
				fnc_web_redirigeix "lan_bridge.cgi?ok=desat"
			else
				ERROR="$ERROR_ORDRE"
			fi
			;;
		buidar)
			if fnc_web_ordre text lan bridge buidar; then
				fnc_web_redirigeix "lan_bridge.cgi?ok=buidat"
			else
				ERROR="$ERROR_ORDRE"
			fi
			;;
		iface_desar)
			antiga=$(fnc_web_camp iface)
			ED_CLAU="${antiga:-nova}"
			ED[nom]=$(fnc_web_camp nom)
			ED[bridge]=$(fnc_lan_bridge_form)
			ED[vid]=$(fnc_web_camp vid)
			ED[ip]=$(fnc_web_camp ip | tr -d ' ')
			ED[cidr]=$(fnc_web_camp cidr | tr -d ' ')
			nova="${ED[bridge]}.${ED[vid]}"
			if [ -n "$antiga" ] && ! fnc_web_valida_iface_bridge "$antiga"; then
				ERROR="Error: interfaz no válida."
				ED_CLAU=""
				ED=()
			elif ! fnc_web_valida_nom "${ED[nom]}"; then
				ERROR="Error: nombre no válido. Letras, cifras, _ . - (sin espacios, máximo 32)."
			elif [ -z "${ED[bridge]}" ]; then
				ERROR="Error: bridge no válido. Debe ser br0 ... br99."
			elif ! fnc_web_valida_vid "${ED[vid]}"; then
				ERROR="Error: VID no válido. Debe ser un número entre 1 y 4094."
			elif ! fnc_web_valida_ip_cidr "${ED[ip]}/${ED[cidr]}"; then
				ERROR="Error: IP/CIDR no válida. Formato: 10.0.10.1 / 24."
			elif ! fnc_web_ordre ok lan configurar vlan editar "$ED_CLAU" "${ED[bridge]}" "${ED[vid]}" "${ED[nom]}" "${ED[ip]}/${ED[cidr]}"; then
				ERROR="$ERROR_ORDRE"
			elif ! fnc_lan_desar_ports_vlan "$nova"; then
				ERROR="Interfaz guardada, pero los puertos no: $ERROR_ORDRE"
				ED_CLAU="$nova"
			else
				fnc_web_redirigeix "lan_bridge.cgi?ok=iface&iface=$nova#ed-${nova//./_}"
			fi
			;;
		iface_esborrar)
			iface=$(fnc_web_camp iface)
			if ! fnc_web_valida_iface_bridge "$iface"; then
				ERROR="Error: interfaz no válida."
			elif fnc_web_ordre ok lan configurar vlan esborrar "$iface"; then
				fnc_web_redirigeix "lan_bridge.cgi?ok=esborrada&iface=$iface"
			else
				ERROR="$ERROR_ORDRE"
				ED_CLAU="$iface"
			fi
			;;
		*)
			ERROR="Acción desconocida."
			;;
		esac
	fi
	# Tras un error se vuelve a cargar (algo puede haber cambiado)
	fnc_lan_carregar
fi

# Estado de los bridges
declare -A BR=()
while IFS='|' read -r clau valor; do
	[ -n "$clau" ] && BR[$clau]="$valor"
done < <(fnc_dvelazquez lan bridge estat)

# Puertos miembros (puerto → estado STP) y subinterfaces activas (interfaz → dirección)
declare -A MEMBRE=() IF_IP=() IF_ESTAT=()
while IFS='|' read -r iface estat; do
	[ -n "$iface" ] && MEMBRE[$iface]="$estat"
done < <(fnc_dvelazquez lan bridge ports)
while IFS='|' read -r nom vid adreca estat; do
	[ -n "$nom" ] && IF_IP[$nom]="$adreca" && IF_ESTAT[$nom]="$estat"
done < <(fnc_dvelazquez lan bridge interficies)

actiu="${BR[actiu]}"
stp="${BR[stp_conf]:-0}"
ageing="${BR[ageing_conf]:-300}"

# Si se pide editar una interfaz (clic en el esquema)
if [ -z "$ED_CLAU" ]; then
	ED_CLAU=$(fnc_web_get edit)
	[[ "$ED_CLAU" =~ ^(nova|br[0-9]+\.[0-9]+)$ ]] || ED_CLAU=""
fi

fnc_web_capcalera "Bridge"
fnc_web_titol "Bridges e interfaces bridge" "Cada bridge une puertos físicos y separa el tráfico por VLANs. Cada interfaz bridge (<bridge>.<VLAN>) es una red del router con su IP" bridge

iface_ok=$(fnc_web_get iface)
[[ "$iface_ok" =~ ^br[0-9]+\.[0-9]+$ ]] || iface_ok=""
case "$(fnc_web_get ok)" in
desat) fnc_web_ok "Configuración de los bridges guardada." ;;
buidat) fnc_web_ok "Tabla MAC vaciada: los bridges volverán a aprender los equipos a medida que envíen tráfico." ;;
iface) fnc_web_ok "Interfaz $iface_ok guardada." ;;
esborrada) fnc_web_ok "Interfaz $iface_ok borrada." ;;
esac
[ -n "$ERROR" ] && fnc_web_error "$ERROR"

if [ "$actiu" != "1" ]; then
	echo "<div class=\"msg-avis\">La LAN está detenida: los bridges no existen. Se muestra la configuración guardada."
	echo " $(fnc_web_boto_accio /dvelazquez/lan/lan.cgi iniciar "Iniciar la LAN")</div>"
else
	fnc_lan_avis_aplicar
fi

######################################################################
###  Esquema: un bloque por bridge
######################################################################

# ¿Existe ahora el bridge?
fnc_br_actiu() {
	[[ ",${BR[bridges]}," == *",$1,"* ]]
}

echo "<div class=\"card\"><div class=\"card-head\"><h3>Esquema</h3>$(fnc_web_badge "$([ "$actiu" = "1" ] && echo ACTIVAT || echo DESACTIVAT)")</div>"

for br in "${BRIDGES[@]}"; do
	if fnc_br_actiu "$br"; then
		br_on=1
		[ "${BR[stp]}" != "0" ] && txt_stp="STP activado" || txt_stp="STP desactivado"
		info="$txt_stp · memoria MAC ${BR[ageing]} s"
		[ "$br" = "br0" ] && info="MAC ${BR[mac]} · $info"
	else
		br_on=0
		[ "$actiu" = "1" ] && info="Se crea al reiniciar la LAN" || info="Bridge con VLANs (se crea al iniciar la LAN)"
	fi

	echo "<div class=\"topo\" id=\"topo-$br\">"

	# Nivel 3: una subinterfaz <bridge>.<vid> por VLAN (puerta de enlace del router)
	echo "<div class=\"topo-capa\"><div class=\"topo-etiqueta\">Interfaces bridge de $br (IP del router) $(fnc_web_tipus bridge)</div><div class=\"topo-fila\">"
	for iface in ${BR_IFACES[$br]}; do
		adreca="${IF_IP[$iface]:-${IF_GW[$iface]}}"
		cls="topo-if"
		{ [ "$br_on" != "1" ] || [ -z "${IF_ESTAT[$iface]}" ]; } && cls+=" is-off"
		[ "$ED_CLAU" = "$iface" ] && cls+=" is-sel"
		echo "<a class=\"$cls\" href=\"lan_bridge.cgi?edit=$iface#ed-${iface//./_}\" title=\"Editar la interfaz\">"
		echo "  <span class=\"topo-if-nom\">$(fnc_web_html "${IF_NOM[$iface]}")</span>"
		echo "  <span class=\"topo-if-vid\">VLAN ${IF_VID[$iface]} · <span class=\"mono\">$iface</span></span>"
		echo "  <span class=\"mono\">$(fnc_web_html "$adreca")</span>"
		echo "  $(fnc_lan_ports_mini "$iface")"
		echo "</a>"
	done
	[ -z "${BR_IFACES[$br]}" ] && echo "<span class=\"muted\">Sin interfaces: el bridge solo conmuta (el router no tiene IP en él)</span>"
	echo "</div></div>"

	# El bridge
	[ "$br_on" = "1" ] && cls_bus="topo-bus" || cls_bus="topo-bus is-off"
	echo "<div class=\"$cls_bus\"><span class=\"topo-bus-nom\">$br</span><span class=\"topo-bus-info\">$(fnc_web_html "$info")</span></div>"

	# Nivel 2: sus puertos
	echo "<div class=\"topo-capa\"><div class=\"topo-fila topo-ports\">"
	ports_etiqueta="<div class=\"topo-etiqueta topo-etiqueta-baix\">Puertos físicos de $br $(fnc_web_tipus fisic)</div>"
	n=0
	for p in "${PORT_IFACES[@]}"; do
		[ "${PORT_ROL[$p]}" = "lan" ] && [ "${PORT_BR[$p]}" = "$br" ] && fnc_lan_port_te_vlans "$p" || continue
		n=$((n + 1))
		if [ "$br_on" = "1" ]; then
			case "${MEMBRE[$p]}" in
			forwarding) estat=F; text="Forwarding" ;;
			listening|learning|blocking) estat=B; text="${MEMBRE[$p]^}" ;;
			disabled) estat=D; text="Sin enlace" ;;
			*) estat=D; text="Al reiniciar" ;;
			esac
		else
			estat=D; text="Detenido"
		fi
		fnc_lan_port a "$p" "$estat" "$text" "href=\"lan_modificar_bridge.cgi?interface=$(fnc_web_html "$p")\"" ""
	done
	[ "$n" -eq 0 ] && echo "<span class=\"muted\">Ningún puerto físico: asígnale puertos desde el editor de una de sus interfaces bridge</span>"
	echo "</div>$ports_etiqueta</div>"
	echo "</div>"
done

# Puertos fuera de los bridges: la WAN y los que no tienen ninguna VLAN
fora=""
for p in "${PORT_IFACES[@]}"; do
	if [ "${PORT_ROL[$p]}" = "wan" ]; then
		fora+=$(fnc_lan_port a "$p" W "WAN · fuera" "href=\"/dvelazquez/wan/wan-configurar.cgi\"" "")
	elif ! fnc_lan_port_te_vlans "$p"; then
		fora+=$(fnc_lan_port a "$p" O "Fuera" "href=\"lan_modificar_bridge.cgi?interface=$(fnc_web_html "$p")\"" "")
	fi
done
if [ -n "$fora" ]; then
	echo "<div class=\"topo topo-fora\"><div class=\"topo-etiqueta\">Puertos físicos fuera de los bridges $(fnc_web_tipus fisic)</div><div class=\"topo-fila\">$fora</div></div>"
fi

cat <<'EOM'
<div class="legend">
  <span><i class="is-F"></i>Forwarding (pasa tráfico)</span>
  <span><i class="is-B"></i>Listening / Learning / Blocking (STP)</span>
  <span><i class="is-D"></i>En el bridge, sin enlace</span>
  <span><i class="is-O"></i>Fuera de los bridges (sin VLANs)</span>
  <span><i class="is-W"></i>WAN</span>
</div>
<p class="muted">Arriba, con la etiqueta azul, las <b>interfaces bridge</b>: haz clic para editarlas (abajo). Debajo del bridge, con la etiqueta verde, los <b>puertos físicos</b>: haz clic para configurar el conector. Los puertos físicos que no se han configurado nunca están en <b>br0</b>, VLAN 1.</p>
</div>
EOM

######################################################################
###  Editor de interfaces de bridge
######################################################################

# Formulario de una interfaz
#   $1 interfaz existente (vacío = nueva)
fnc_form_iface() {
	local iface="$1" clau nom br vid ip cidr protegida=0 obert="" id
	if [ -n "$iface" ]; then
		clau="$iface"
		nom="${IF_NOM[$iface]}"
		br="${IF_BR[$iface]}"
		vid="${IF_VID[$iface]}"
		ip="${IF_GW[$iface]%/*}"
		cidr="${IF_GW[$iface]#*/}"
		{ [ "$iface" = "br0.1" ] || [ "$iface" = "br0.2" ]; } && protegida=1
	else
		clau="nova"
		nom=""; br="br0"; vid=""; ip=""; cidr="24"
	fi
	id="${clau//./_}"

	# Valores enviados (tras un error) del formulario abierto
	if [ "$ED_CLAU" = "$clau" ]; then
		obert=" open"
		if [ -n "${ED[nom]+x}" ]; then
			nom="${ED[nom]}"; vid="${ED[vid]}"; ip="${ED[ip]}"; cidr="${ED[cidr]}"
			[ "$protegida" = 1 ] && vid="${IF_VID[$iface]}"
			[ "$protegida" = 0 ] && [ -n "${ED[bridge]}" ] && br="${ED[bridge]}"
		fi
	fi

	echo "<details class=\"if-ed\" id=\"ed-$id\"$obert>"
	if [ -n "$iface" ]; then
		echo "<summary><span class=\"if-ed-nom\">$(fnc_web_html "${IF_NOM[$iface]}")</span>"
		echo "  <span class=\"mono\">$iface</span><span class=\"muted\">VLAN ${IF_VID[$iface]}</span>"
		echo "  <span class=\"mono\">$(fnc_web_html "${IF_GW[$iface]}")</span>"
		echo "  $(fnc_lan_ports_mini "$iface")"
		[ "$protegida" = 1 ] && echo "  <span class=\"chip\" title=\"Interfaz del sistema: no se puede borrar ni cambiar de VLAN o de bridge\">Protegida</span>"
		echo "</summary>"
	else
		echo "<summary class=\"if-ed-nova\">+ Añadir interfaz bridge</summary>"
	fi

	echo "<form method=\"post\" action=\"lan_bridge.cgi#ed-$id\" autocomplete=\"off\" class=\"form-iface\">"
	echo "<input type=\"hidden\" name=\"iface\" value=\"$iface\">"
	echo "<div class=\"if-ed-ports\" style=\"border:0;padding:0\"><b>Datos de la interfaz bridge</b> $(fnc_web_tipus bridge)</div>"
	echo "<div class=\"form-grid\">"
	echo "  <label for=\"nom-$id\">Nombre</label>"
	echo "  <input type=\"text\" id=\"nom-$id\" name=\"nom\" value=\"$(fnc_web_html "$nom")\" required maxlength=\"32\" pattern=\"$PATRO_NOM\" placeholder=\"Invitados\">"
	echo "  <label for=\"br-$id\">Bridge</label>"
	if [ "$protegida" = 1 ]; then
		echo "  <div><b class=\"mono\">$br</b><input type=\"hidden\" name=\"bridge\" value=\"$br\"></div>"
	else
		echo "  <div class=\"camp-bridge\"><select id=\"br-$id\" name=\"bridge\">$(fnc_lan_opcions_bridge "$br")</select>"
		echo "  <input type=\"text\" name=\"bridge_nou\" value=\"$(fnc_lan_bridge_lliure)\" pattern=\"br[0-9]{1,2}\" class=\"mono bridge-nou\" aria-label=\"Nombre del bridge nuevo\" hidden></div>"
		echo "  <span class=\"hint\">La misma VLAN puede estar en varios bridges, con otra red y otros puertos</span>"
	fi
	echo "  <label for=\"vid-$id\">VLAN ID</label>"
	if [ "$protegida" = 1 ]; then
		echo "  <div><b>$vid</b><input type=\"hidden\" name=\"vid\" value=\"$vid\"></div>"
	else
		echo "  <input type=\"number\" id=\"vid-$id\" name=\"vid\" value=\"$(fnc_web_html "$vid")\" required min=\"1\" max=\"4094\" placeholder=\"10\">"
	fi
	echo "  <label for=\"ip-$id\">IP del router / CIDR</label>"
	echo "  <div class=\"rang camp-ip\"><input type=\"text\" id=\"ip-$id\" name=\"ip\" value=\"$(fnc_web_html "$ip")\" required pattern=\"$PATRO_IP\" class=\"mono\" placeholder=\"10.0.10.1\">"
	echo "  <span class=\"muted\">/</span><input type=\"number\" name=\"cidr\" value=\"$(fnc_web_html "$cidr")\" required min=\"8\" max=\"30\" class=\"mono camp-cidr\" aria-label=\"CIDR\"></div>"
	echo "  <span class=\"hint\">Puerta de enlace de los equipos de esta VLAN. Red: <b class=\"mono xarxa-calc\"></b></span>"
	echo "</div>"
	echo "<div class=\"if-ed-ports\"><b>Puertos físicos que llevan esta interfaz bridge</b> $(fnc_web_tipus fisic) <span class=\"muted\">· clic: — → Untagged → Tagged. Un puerto físico está en un solo bridge: si marcas uno de otro bridge, se mueve a este.</span></div>"
	fnc_lan_selector_ports "$iface" "$br"
	echo "<div class=\"form-actions\">"
	echo "  <button type=\"submit\" name=\"accio\" value=\"iface_desar\">$([ -n "$iface" ] && echo "Guardar interfaz" || echo "Crear interfaz")</button>"
	if [ -n "$iface" ] && [ "$protegida" = 0 ]; then
		echo "  <button type=\"submit\" name=\"accio\" value=\"iface_esborrar\" class=\"btn-danger\" formnovalidate data-confirm=\"¿Borrar la interfaz $iface? Se quitará de sus puertos y se borrará su DHCP.\">Borrar</button>"
	fi
	echo "</div>"
	echo "</form>"
	echo "</details>"
}

echo "<div class=\"card card-bridge\" id=\"editor\"><div class=\"card-head\"><h3>Editar interfaces bridge $(fnc_web_tipus bridge)</h3><a class=\"btn btn-sm btn-primary\" href=\"lan_bridge.cgi?edit=nova#ed-nova\">+ Añadir interfaz bridge</a></div>"
echo "<p class=\"muted\">Cada interfaz bridge <span class=\"mono\">&lt;bridge&gt;.&lt;VLAN&gt;</span> es una red virtual del router: elige su nombre, el bridge, la VLAN, la IP con su CIDR y qué <b>puertos físicos</b> la llevan. Para un bridge nuevo elige <b>Nuevo bridge…</b>. Los cambios se aplican al reiniciar la LAN.</p>"
for iface in "${IF_LIST[@]}"; do
	fnc_form_iface "$iface"
done
fnc_form_iface ""
echo "</div>"

######################################################################
###  Configuración
######################################################################
stp_on=""; stp_off=" checked"
[ "$stp" = "1" ] && { stp_on=" checked"; stp_off=""; }

cat <<EOM
<div class="card"><h3>Configuración (todos los bridges)</h3>
<form method="post" action="lan_bridge.cgi">
<input type="hidden" name="accio" value="desar">
<div class="form-grid">
  <label>Spanning Tree (STP)</label>
  <div class="seg">
    <input type="radio" id="stp0" name="stp" value="0"$stp_off><label class="seg-N" for="stp0">Desactivado</label>
    <input type="radio" id="stp1" name="stp" value="1"$stp_on><label class="seg-on" for="stp1">Activado</label>
  </div>
  <div class="hint">Evita bucles si conectas varios switches entre sí. Con STP, un puerto que se activa (cable conectado o LAN iniciada) tarda unos 30 s en pasar tráfico: Listening → Learning → Forwarding.</div>
  <label for="ageing">Memoria de las MAC (segundos)</label>
  <input type="number" id="ageing" name="ageing" min="10" max="1000000" required value="$(fnc_web_html "$ageing")">
  <div class="hint">Tiempo que el bridge recuerda en qué puerto está cada equipo si no recibe tráfico suyo (por defecto 300).</div>
</div>
<div class="form-actions"><button type="submit">Guardar</button></div>
</form>
</div>
EOM

######################################################################
###  Equipos conectados (tabla MAC)
######################################################################
echo "<div class=\"card\"><div class=\"card-head\"><h3>Equipos conectados</h3>"
if [ "$actiu" = "1" ]; then
	echo "<form method=\"post\" action=\"lan_bridge.cgi\" class=\"inline\" data-confirm=\"¿Vaciar la tabla MAC de los bridges?\"><input type=\"hidden\" name=\"accio\" value=\"buidar\"><button type=\"submit\" class=\"btn btn-sm btn-danger\">Vaciar tabla MAC</button></form>"
fi
echo "</div>"

if [ "$actiu" != "1" ]; then
	echo "<p class=\"muted\">La LAN está detenida.</p>"
else
	files=""
	while IFS='|' read -r mac port vlan ip; do
		[ -n "$mac" ] || continue
		if [ "$vlan" != "0" ]; then
			txt_vlan=$(fnc_lan_nom_vlan "$vlan" "${PORT_BR[$port]:-br0}")
		else
			txt_vlan="—"
		fi
		files+="<tr><td class=\"mono\">$(fnc_web_html "$mac")</td><td class=\"mono\">$(fnc_web_html "${ip:-—}")</td>"
		files+="<td><b>${PORT_NUM[$port]:-?}</b> <span class=\"muted mono\">$(fnc_web_html "$port")</span></td>"
		files+="<td class=\"mono\">$(fnc_web_html "${PORT_BR[$port]:-—}")</td>"
		files+="<td><span class=\"chip\">$(fnc_web_html "$txt_vlan")</span></td></tr>"
	done < <(fnc_dvelazquez lan bridge fdb | sort -t'|' -k2,2V -k3,3n)

	if [ -n "$files" ]; then
		echo "<table><thead><tr><th>MAC</th><th>IP</th><th>Puerto</th><th>Bridge</th><th>VLAN</th></tr></thead><tbody>$files</tbody></table>"
		echo "<p class=\"muted\">Equipos que los bridges han visto enviar tráfico. La IP aparece si el equipo ha hablado con el router.</p>"
	else
		echo "<p class=\"muted\">Todavía no se ha detectado ningún equipo: aparecerán cuando envíen tráfico.</p>"
	fi
fi
echo "</div>"

fnc_web_peu
