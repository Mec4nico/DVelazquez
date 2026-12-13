#!/bin/bash

source ../../scripts/utils/web_lan

######################################################################
###  Borrar (POST)
######################################################################

MISSATGE=""
ERROR=""

if [ "$REQUEST_METHOD" = "POST" ]; then
	fnc_web_llegir_post
	vid=$(fnc_web_camp vid)

	if ! fnc_web_mateix_origen; then
		ERROR="Petición rechazada: origen no válido."
	elif [ "$(fnc_web_camp accio)" = "esborrar" ]; then
		if [[ "$vid" =~ ^[0-9]+$ ]] && [ "$vid" -le 2 ]; then
			ERROR="Las VLANs 1 (Admin) y 2 (DMZ) están protegidas."
		else
			resposta=$(fnc_jsbach lan configurar vlan esborrar "$vid")
			if grep -qi "error" <<< "$resposta"; then
				ERROR="$resposta"
			else
				fnc_web_redirigeix "lan_configurar_vlan.cgi?ok=esborrada&vid=$vid"
			fi
		fi
	fi
fi

######################################################################
###  Página
######################################################################

fnc_web_capcalera "VLANs"
fnc_lan_carregar

fnc_web_titol "VLANs" "Redes virtuales del bridge br0 y puertos que pertenecen a ellas"

vid_ok=$(fnc_web_get vid)
[[ "$vid_ok" =~ ^[0-9]+$ ]] || vid_ok=""
case "$(fnc_web_get ok)" in
creada) fnc_web_ok "VLAN $vid_ok creada." ;;
modificada) fnc_web_ok "VLAN $vid_ok guardada." ;;
esborrada) fnc_web_ok "VLAN $vid_ok borrada." ;;
esac
[ -n "$ERROR" ] && fnc_web_error "$ERROR"
fnc_lan_avis_aplicar

echo "<div class=\"toolbar\">"
echo "  <a class=\"btn btn-primary\" href=\"lan_nova_vlan.cgi\">+ Crear VLAN</a>"
echo "  <span class=\"spacer\"></span>"
fnc_lan_llegenda
echo "</div>"

echo "<table>"
echo "<tr><th>Nombre</th><th>VID</th><th>Red</th><th>Puerta de enlace</th><th>Puertos</th><th></th></tr>"

for vid in "${VLAN_VIDS[@]}"; do
	echo "<tr>"
	echo "  <td><b>$(fnc_web_html "${VLAN_NOM[$vid]}")</b></td>"
	echo "  <td>$vid</td>"
	echo "  <td class=\"mono\">$(fnc_web_html "${VLAN_XARXA[$vid]}")</td>"
	echo "  <td class=\"mono\">$(fnc_web_html "${VLAN_GW[$vid]}")</td>"
	echo "  <td>$(fnc_lan_ports_mini "$vid")</td>"
	echo "  <td class=\"accions\">"
	echo "    <a class=\"btn btn-sm\" href=\"lan_modificar_vlan.cgi?vid=$vid\">Modificar</a>"
	if [ "$vid" -gt 2 ]; then
		echo "    <form class=\"inline\" method=\"POST\" action=\"lan_configurar_vlan.cgi\" data-confirm=\"¿Borrar la VLAN $vid? También se quitará de todos los puertos.\">"
		echo "      <input type=\"hidden\" name=\"accio\" value=\"esborrar\"><input type=\"hidden\" name=\"vid\" value=\"$vid\">"
		echo "      <button class=\"btn-sm btn-danger\">Borrar</button>"
		echo "    </form>"
	else
		echo "    <span class=\"chip\" title=\"VLAN del sistema\">Protegida</span>"
	fi
	echo "  </td>"
	echo "</tr>"
done

[ ${#VLAN_VIDS[@]} -eq 0 ] && echo "<tr><td colspan=\"6\" class=\"muted\">No hay ninguna VLAN.</td></tr>"
echo "</table>"

fnc_web_peu
