#!/bin/bash

source ../../scripts/utils/web_lan

######################################################################
###  Esborrar (POST)
######################################################################

MISSATGE=""
ERROR=""

if [ "$REQUEST_METHOD" = "POST" ]; then
	fnc_web_llegir_post
	vid=$(fnc_web_camp vid)

	if ! fnc_web_mateix_origen; then
		ERROR="Petició rebutjada: origen no vàlid."
	elif [ "$(fnc_web_camp accio)" = "esborrar" ]; then
		if [[ "$vid" =~ ^[0-9]+$ ]] && [ "$vid" -le 2 ]; then
			ERROR="Les VLANs 1 (Admin) i 2 (DMZ) estan protegides."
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
###  Pàgina
######################################################################

fnc_web_capcalera "VLANs"
fnc_lan_carregar

fnc_web_titol "VLANs" "Xarxes virtuals del bridge br0 i ports que hi pertanyen"

vid_ok=$(fnc_web_get vid)
[[ "$vid_ok" =~ ^[0-9]+$ ]] || vid_ok=""
case "$(fnc_web_get ok)" in
creada) fnc_web_ok "VLAN $vid_ok creada." ;;
modificada) fnc_web_ok "VLAN $vid_ok desada." ;;
esborrada) fnc_web_ok "VLAN $vid_ok esborrada." ;;
esac
[ -n "$ERROR" ] && fnc_web_error "$ERROR"
fnc_lan_avis_aplicar

echo "<div class=\"toolbar\">"
echo "  <a class=\"btn btn-primary\" href=\"lan_nova_vlan.cgi\">+ Crear VLAN</a>"
echo "  <span class=\"spacer\"></span>"
fnc_lan_llegenda
echo "</div>"

echo "<table>"
echo "<tr><th>Nom</th><th>VID</th><th>Xarxa</th><th>Porta d'enllaç</th><th>Ports</th><th></th></tr>"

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
		echo "    <form class=\"inline\" method=\"POST\" action=\"lan_configurar_vlan.cgi\" data-confirm=\"Esborrar la VLAN $vid? També es traurà de tots els ports.\">"
		echo "      <input type=\"hidden\" name=\"accio\" value=\"esborrar\"><input type=\"hidden\" name=\"vid\" value=\"$vid\">"
		echo "      <button class=\"btn-sm btn-danger\">Esborrar</button>"
		echo "    </form>"
	else
		echo "    <span class=\"chip\" title=\"VLAN del sistema\">Protegida</span>"
	fi
	echo "  </td>"
	echo "</tr>"
done

[ ${#VLAN_VIDS[@]} -eq 0 ] && echo "<tr><td colspan=\"6\" class=\"muted\">No hi ha cap VLAN.</td></tr>"
echo "</table>"

fnc_web_peu
