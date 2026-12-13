#!/bin/bash

source ../../scripts/utils/web_lan

fnc_lan_carregar

ERROR=""
iface=$(fnc_web_get interface)

if [ "$REQUEST_METHOD" = "POST" ]; then
	fnc_web_llegir_post
	iface=$(fnc_web_camp interface)
fi

if [ -z "${PORT_NUM[$iface]}" ] || [ "${PORT_ROL[$iface]}" != "lan" ]; then
	fnc_web_capcalera "Port"
	fnc_web_titol "Port"
	fnc_web_error "El port indicat no existeix o no és un port LAN."
	echo "<a class=\"btn\" href=\"lan_configurar_bridge.cgi\">Tornar als ports</a>"
	fnc_web_peu
	exit 0
fi

# VLANs que es mostren: les definides + les que el port tingui sense definir
mapfile -t VIDS_PORT < <( {
	printf '%s\n' "${VLAN_VIDS[@]}"
	[ "${PORT_UNTAG[$iface]}" != "0" ] && echo "${PORT_UNTAG[$iface]}"
	[ "${PORT_TAGS[$iface]}" != "0" ] && tr ',' '\n' <<< "${PORT_TAGS[$iface]}"
} | grep -E '^[0-9]+$' | sort -n -u )

if [ "$REQUEST_METHOD" = "POST" ]; then
	if ! fnc_web_mateix_origen; then
		ERROR="Petició rebutjada: origen no vàlid."
	else
		untag=0
		tags=()
		for vid in "${VIDS_PORT[@]}"; do
			case "$(fnc_web_camp "v_$vid")" in
			U) [ "$untag" = "0" ] && untag="$vid" || tags+=("$vid") ;;
			T) tags+=("$vid") ;;
			esac
		done
		llista=$(IFS=,; echo "${tags[*]}")
		resposta=$(fnc_jsbach lan configurar bridge establir "$iface" "$untag" "${llista:-0}")
		if grep -qi "error" <<< "$resposta"; then
			ERROR="$resposta"
		else
			fnc_web_redirigeix "lan_configurar_bridge.cgi?ok=port&interface=$iface"
		fi
	fi
fi

fnc_web_capcalera "Port $iface"
fnc_web_titol "Port ${PORT_NUM[$iface]} · $iface" "Tria la VLAN nativa (untagged) i les VLANs etiquetades (tagged) del port"
[ -n "$ERROR" ] && fnc_web_error "$ERROR"

# Frontal: el port seleccionat ressaltat; els altres porten al seu editor
echo "<div class=\"card\">"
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
echo "<table data-editor=\"port\">"
echo "<tr><th>VLAN</th><th>VID</th><th>Xarxa</th><th>Pertinença</th></tr>"
for vid in "${VIDS_PORT[@]}"; do
	estat=$(fnc_web_port_estat_vlan "${PORT_UNTAG[$iface]}" "${PORT_TAGS[$iface]}" "$vid")
	nom_vlan=$(fnc_web_html "$(fnc_lan_nom_vlan "$vid")")
	echo "<tr>"
	if [ -n "${VLAN_NOM[$vid]}" ]; then
		echo "  <td><b>$(fnc_web_html "${VLAN_NOM[$vid]}")</b></td>"
		echo "  <td>$vid</td><td class=\"mono\">$(fnc_web_html "${VLAN_XARXA[$vid]}")</td>"
	else
		echo "  <td><b>VLAN $vid</b> <span class=\"chip\">sense xarxa</span></td><td>$vid</td><td class=\"muted\">—</td>"
	fi
	echo "  <td><div class=\"seg\" role=\"radiogroup\" aria-label=\"$nom_vlan\">"
	for opcio in U T N; do
		marcat=""
		[ "$estat" = "$opcio" ] && marcat=" checked"
		echo "    <input type=\"radio\" id=\"v_${vid}_$opcio\" name=\"v_$vid\" value=\"$opcio\" data-nom=\"$nom_vlan\"$marcat><label class=\"seg-$opcio\" for=\"v_${vid}_$opcio\">$(fnc_web_text_estat "$opcio")</label>"
	done
	echo "  </div></td>"
	echo "</tr>"
done
[ ${#VIDS_PORT[@]} -eq 0 ] && echo "<tr><td colspan=\"4\" class=\"muted\">No hi ha cap VLAN definida.</td></tr>"
echo "</table>"
echo "<div class=\"form-actions\">"
echo "  <button type=\"submit\">Desar port</button>"
echo "  <a class=\"btn\" href=\"lan_configurar_bridge.cgi\">Cancel·lar</a>"
echo "</div>"
echo "</form>"

fnc_web_peu
