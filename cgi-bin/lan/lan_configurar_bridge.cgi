#!/bin/bash

source ../../scripts/utils/web_lan

fnc_web_capcalera "Puertos"
fnc_lan_carregar

fnc_web_titol "Puertos" "Puertos físicos del router: VLAN nativa (untagged) y VLANs etiquetadas (tagged)"

iface_ok=$(fnc_web_get interface)
[ "$(fnc_web_get ok)" = "port" ] && [ -n "${PORT_NUM[$iface_ok]}" ] && fnc_web_ok "Puerto $iface_ok guardado."
fnc_lan_avis_aplicar

echo "<div class=\"card\">"
echo "  <div class=\"card-head\"><h3>Frontal</h3><span class=\"muted\">Haz clic en un puerto para configurarlo</span></div>"
fnc_lan_frontal_resum
fnc_lan_llegenda
echo "</div>"

echo "<table>"
echo "<tr><th>#</th><th>Interfaz</th><th>Enlace</th><th>VLAN nativa</th><th>VLANs tagged</th><th></th></tr>"
for iface in "${PORT_IFACES[@]}"; do
	vel=$(fnc_web_velocitat "${PORT_VEL[$iface]}")
	echo "<tr>"
	echo "  <td>${PORT_NUM[$iface]}</td>"
	echo "  <td class=\"mono\">$(fnc_web_html "$iface")</td>"
	if [ "${PORT_ESTAT[$iface]}" = "up" ]; then
		echo "  <td><span class=\"badge badge-ok\">Conectado</span> <span class=\"muted\">$vel</span></td>"
	else
		echo "  <td><span class=\"badge badge-off\">Sin enlace</span></td>"
	fi

	if [ "${PORT_ROL[$iface]}" = "wan" ]; then
		echo "  <td colspan=\"2\"><span class=\"chip\" style=\"background:var(--warn-soft);color:var(--warn)\">WAN</span> <span class=\"muted\">Puerto de Internet (se configura en WAN)</span></td>"
		echo "  <td></td>"
	else
		if [ "${PORT_UNTAG[$iface]}" != "0" ]; then
			echo "  <td><span class=\"chip chip-u\">$(fnc_web_html "$(fnc_lan_nom_vlan "${PORT_UNTAG[$iface]}")")</span></td>"
		else
			echo "  <td class=\"muted\">—</td>"
		fi
		echo -n "  <td>"
		if [ "${PORT_TAGS[$iface]}" != "0" ]; then
			for t in ${PORT_TAGS[$iface]//,/ }; do
				echo -n "<span class=\"chip chip-t\">$(fnc_web_html "$(fnc_lan_nom_vlan "$t")")</span>"
			done
		else
			echo -n "<span class=\"muted\">—</span>"
		fi
		echo "</td>"
		echo "  <td class=\"accions\"><a class=\"btn btn-sm\" href=\"lan_modificar_bridge.cgi?interface=$(fnc_web_html "$iface")\">Modificar</a></td>"
	fi
	echo "</tr>"
done
[ ${#PORT_IFACES[@]} -eq 0 ] && echo "<tr><td colspan=\"6\" class=\"muted\">No se ha detectado ningún puerto físico.</td></tr>"
echo "</table>"
echo "<p class=\"muted\">Al iniciar la LAN se leen todos los puertos físicos (menos la WAN) y entran en el bridge <b>br0</b>. Los que no se han configurado nunca van a la VLAN 1 (Admin) sin etiquetar. Cada VLAN es una subinterfaz <span class=\"mono\">br0.&lt;VID&gt;</span> con su red (LAN → VLANs). Para sacar un puerto del bridge, déjalo sin ninguna VLAN.</p>"

fnc_web_peu
