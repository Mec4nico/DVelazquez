#!/bin/bash

source ../../scripts/utils/web_lan

######################################################################
###  Borrar (POST)
######################################################################

MISSATGE=""
ERROR=""

if [ "$REQUEST_METHOD" = "POST" ]; then
	fnc_web_llegir_post
	clau=$(fnc_web_camp iface)
	[ -z "$clau" ] && clau=$(fnc_web_camp vid)
	iface=$(fnc_lan_iface "$clau")

	if ! fnc_web_mateix_origen; then
		ERROR="Petición rechazada: origen no válido."
	elif [ "$(fnc_web_camp accio)" = "esborrar" ]; then
		if ! fnc_web_valida_iface_bridge "$iface"; then
			ERROR="Error: VLAN no válida."
		elif [ "$iface" = "br0.1" ] || [ "$iface" = "br0.2" ]; then
			ERROR="Las VLANs 1 y 2 de br0 están protegidas (sin ellas no se podría administrar el router)."
		elif fnc_web_ordre ok lan configurar vlan esborrar "$iface"; then
			fnc_web_redirigeix "lan_configurar_vlan.cgi?ok=esborrada&iface=$iface"
		else
			ERROR="$ERROR_ORDRE"
		fi
	fi
fi

######################################################################
###  Página
######################################################################

fnc_web_capcalera "VLANs"
fnc_lan_carregar

fnc_web_titol "VLANs" "Cada VLAN es una interfaz bridge <bridge>.<VID> (br0.10, br1.10...) con su red y los puertos físicos que la llevan" bridge

iface_ok=$(fnc_web_get iface)
[[ "$iface_ok" =~ ^br[0-9]+\.[0-9]+$ ]] || iface_ok=""
case "$(fnc_web_get ok)" in
creada) fnc_web_ok "VLAN $iface_ok creada." ;;
modificada) fnc_web_ok "VLAN $iface_ok guardada." ;;
esborrada) fnc_web_ok "VLAN $iface_ok borrada." ;;
esac
[ -n "$ERROR" ] && fnc_web_error "$ERROR"
fnc_lan_avis_aplicar

echo "<div class=\"toolbar\">"
echo "  <a class=\"btn btn-primary\" href=\"lan_nova_vlan.cgi\">+ Crear VLAN</a>"
echo "  <span class=\"spacer\"></span>"
fnc_lan_llegenda
echo "</div>"

echo "<table>"
echo "<tr><th>Nombre</th><th>VID</th><th>Interfaz bridge</th><th>Red</th><th>Puerta de enlace</th><th>Puertos físicos</th><th></th></tr>"

for iface in "${IF_LIST[@]}"; do
	echo "<tr>"
	echo "  <td><b>$(fnc_web_html "${IF_NOM[$iface]}")</b></td>"
	echo "  <td>${IF_VID[$iface]}</td>"
	echo "  <td class=\"mono\">$iface</td>"
	echo "  <td class=\"mono\">$(fnc_web_html "${IF_XARXA[$iface]}")</td>"
	echo "  <td class=\"mono\">$(fnc_web_html "${IF_GW[$iface]}")</td>"
	echo "  <td>$(fnc_lan_ports_mini "$iface")</td>"
	echo "  <td class=\"accions\">"
	echo "    <a class=\"btn btn-sm\" href=\"lan_modificar_vlan.cgi?iface=$iface\">Modificar</a>"
	if [ "$iface" != "br0.1" ] && [ "$iface" != "br0.2" ]; then
		echo "    <form class=\"inline\" method=\"POST\" action=\"lan_configurar_vlan.cgi\" data-confirm=\"¿Borrar la VLAN $iface? También se quitará de todos sus puertos.\">"
		echo "      <input type=\"hidden\" name=\"accio\" value=\"esborrar\"><input type=\"hidden\" name=\"iface\" value=\"$iface\">"
		echo "      <button class=\"btn-sm btn-danger\">Borrar</button>"
		echo "    </form>"
	else
		echo "    <span class=\"chip\" title=\"VLAN del sistema\">Protegida</span>"
	fi
	echo "  </td>"
	echo "</tr>"
done

[ ${#IF_LIST[@]} -eq 0 ] && echo "<tr><td colspan=\"7\" class=\"muted\">No hay ninguna VLAN.</td></tr>"
echo "</table>"
echo "<p class=\"muted\">Para cambiar la VLAN o el bridge de una interfaz, o crear varias con la misma VLAN en bridges distintos, usa <a href=\"lan_bridge.cgi\">LAN → Bridge</a>.</p>"

fnc_web_peu
