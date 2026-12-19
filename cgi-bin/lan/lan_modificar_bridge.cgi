#!/bin/bash

source ../../scripts/utils/web_lan

fnc_lan_carregar

ERROR=""
iface=$(fnc_web_get interface)

if [ "$REQUEST_METHOD" = "POST" ]; then
	fnc_web_llegir_post
	iface=$(fnc_web_camp interface)
fi

# El puerto debe ser uno de los que devuelve el servicio (nombre validado)
if ! fnc_web_valida_iface "$iface" || [ -z "${PORT_NUM[$iface]}" ] || [ "${PORT_ROL[$iface]}" != "lan" ]; then
	fnc_web_capcalera "Puerto"
	fnc_web_titol "Puerto"
	fnc_web_error "El puerto indicado no existe o no es un puerto LAN."
	echo "<a class=\"btn\" href=\"lan_configurar_bridge.cgi\">Volver a los puertos</a>"
	fnc_web_peu
	exit 0
fi

br_port="${PORT_BR[$iface]}"

# Filas de la tabla: "bridge.vid" de las interfaces definidas + las VLANs que
# el puerto tenga sin interfaz definida (en su bridge)
mapfile -t FILES < <( {
	printf '%s\n' "${IF_LIST[@]}"
	[ "${PORT_UNTAG[$iface]}" != "0" ] && echo "$br_port.${PORT_UNTAG[$iface]}"
	[ "${PORT_TAGS[$iface]}" != "0" ] && tr ',' '\n' <<< "${PORT_TAGS[$iface]}" | sed "s/^/$br_port./"
} | grep -E '^br[0-9]+\.[0-9]+$' | sort -t. -k1.3,1n -k2,2n -u )

if [ "$REQUEST_METHOD" = "POST" ]; then
	if ! fnc_web_mateix_origen; then
		ERROR="Petición rechazada: origen no válido."
	else
		bridge=$(fnc_web_camp bridge)
		[ -z "$bridge" ] && bridge="$br_port"
	fi
	if [ -n "$ERROR" ]; then
		:
	elif ! fnc_web_valida_bridge "$bridge"; then
		ERROR="Error: bridge no válido. Debe ser br0 ... br99."
	else
		untag=0
		tags=()
		for fila in "${FILES[@]}"; do
			[ "${fila%%.*}" = "$bridge" ] || continue
			vid="${fila#*.}"
			valor=$(fnc_web_camp "v_${fila//./_}")
			# Formularios antiguos: v_<vid> (bridge br0)
			[ -z "$valor" ] && [ "$bridge" = "br0" ] && valor=$(fnc_web_camp "v_$vid")
			case "$valor" in
			U) [ "$untag" = "0" ] && untag="$vid" || tags+=("$vid") ;;
			T) tags+=("$vid") ;;
			esac
		done
		llista=$(IFS=,; echo "${tags[*]}")
		if fnc_web_ordre ok lan configurar bridge establir "$iface" "$untag" "${llista:-0}" "$bridge"; then
			fnc_web_redirigeix "lan_configurar_bridge.cgi?ok=port&interface=$iface"
		else
			ERROR="$ERROR_ORDRE"
		fi
	fi
fi

fnc_web_capcalera "Puerto físico $iface"
fnc_web_titol "Puerto físico ${PORT_NUM[$iface]} · $iface" "Elige a qué bridge pertenece este conector y qué VLANs (interfaces bridge) lleva: la nativa (untagged) y las etiquetadas (tagged)" fisic
[ -n "$ERROR" ] && fnc_web_error "$ERROR"

# Frontal: el puerto seleccionado resaltado; los demás llevan a su editor
echo "<div class=\"card card-fisic\">"
echo "<div class=\"faceplate\">"
for p in "${PORT_IFACES[@]}"; do
	estat=$(fnc_lan_estat_port "$p")
	if [ "$estat" = "W" ]; then
		fnc_lan_port div "$p" W "WAN"
	elif [ "$p" = "$iface" ]; then
		fnc_lan_port div "$p" "$estat" "" "" "is-sel"
	else
		fnc_lan_port a "$p" "$estat" "$(fnc_lan_text_port "$p")" "href=\"lan_modificar_bridge.cgi?interface=$(fnc_web_html "$p")\""
	fi
done
echo "</div>"
echo "<div id=\"resum-port\"></div>"
echo "</div>"

echo "<form method=\"POST\" action=\"lan_modificar_bridge.cgi\">"
echo "<input type=\"hidden\" name=\"interface\" value=\"$(fnc_web_html "$iface")\">"
echo "<div class=\"card card-fisic\"><h3>Bridge del puerto físico</h3><div class=\"form-grid\">"
echo "  <label for=\"bridge\">Bridge</label>"
echo "  <select id=\"bridge\" name=\"bridge\" data-filtra-bridge>"
for br in "${BRIDGES[@]}"; do
	[ "$br" = "$br_port" ] && sel=" selected" || sel=""
	echo "    <option value=\"$br\"$sel>$br</option>"
done
echo "  </select>"
echo "  <span class=\"hint\">Un puerto está en un solo bridge: al cambiarlo pierde las VLANs del anterior. Para crear un bridge nuevo, añade una interfaz en <a href=\"lan_bridge.cgi\">LAN → Bridge</a>.</span>"
echo "</div></div>"
echo "<h3>VLANs que lleva el puerto $(fnc_web_tipus bridge)</h3>"
echo "<table data-editor=\"port\">"
echo "<tr><th>VLAN</th><th>VID</th><th>Interfaz bridge</th><th>Red</th><th>Pertenencia</th></tr>"
for fila in "${FILES[@]}"; do
	br="${fila%%.*}"
	vid="${fila#*.}"
	if [ "$br" = "$br_port" ]; then
		estat=$(fnc_web_port_estat_vlan "${PORT_UNTAG[$iface]}" "${PORT_TAGS[$iface]}" "$vid")
	else
		estat=N
	fi
	nom_vlan=$(fnc_web_html "$(fnc_lan_nom_vlan "$vid" "$br")")
	camp="v_${fila//./_}"
	echo "<tr data-bridge=\"$br\">"
	if [ -n "${IF_NOM[$fila]}" ]; then
		echo "  <td><b>$(fnc_web_html "${IF_NOM[$fila]}")</b></td>"
		echo "  <td>$vid</td><td class=\"mono\">$fila</td><td class=\"mono\">$(fnc_web_html "${IF_XARXA[$fila]}")</td>"
	else
		echo "  <td><b>VLAN $vid</b> <span class=\"chip\">sin red</span></td><td>$vid</td><td class=\"mono\">$fila</td><td class=\"muted\">—</td>"
	fi
	echo "  <td><div class=\"seg\" role=\"radiogroup\" aria-label=\"$nom_vlan\">"
	for opcio in U T N; do
		marcat=""
		[ "$estat" = "$opcio" ] && marcat=" checked"
		echo "    <input type=\"radio\" id=\"${camp}_$opcio\" name=\"$camp\" value=\"$opcio\" data-nom=\"$nom_vlan\"$marcat><label class=\"seg-$opcio\" for=\"${camp}_$opcio\">$(fnc_web_text_estat "$opcio")</label>"
	done
	echo "  </div></td>"
	echo "</tr>"
done
[ ${#FILES[@]} -eq 0 ] && echo "<tr><td colspan=\"5\" class=\"muted\">No hay ninguna VLAN definida.</td></tr>"
echo "</table>"
echo "<div class=\"form-actions\">"
echo "  <button type=\"submit\">Guardar puerto físico</button>"
echo "  <a class=\"btn\" href=\"lan_configurar_bridge.cgi\">Cancelar</a>"
echo "</div>"
echo "</form>"

fnc_web_peu
