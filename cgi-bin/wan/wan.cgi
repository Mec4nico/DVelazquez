#!/bin/bash

source ../../scripts/utils/web_comu

fnc_web_capcalera "WAN"

comand=$(fnc_web_get comand)

# Resum de la configuració i de l'adreça actual de la WAN
fnc_resum_wan() {
	local conf mode int ip pe dns ip_actual
	conf=$(fnc_jsbach wan configurar mostrar parametres)
	read -r mode int ip pe dns <<< "$conf"
	ip_actual=$(ip -4 -br addr show dev "$int" 2>/dev/null | awk '{print $3}')

	echo "<div class=\"card\"><div class=\"card-head\"><h3>Configuració</h3>"
	echo "<a class=\"btn btn-sm\" href=\"wan-configurar.cgi\">Editar</a></div>"
	echo "<div class=\"stat-row\"><span class=\"muted\">Mode</span><b>$(fnc_web_html "${mode^^}")</b></div>"
	echo "<div class=\"stat-row\"><span class=\"muted\">Interfície</span><span class=\"mono\">$(fnc_web_html "$int")</span></div>"
	echo "<div class=\"stat-row\"><span class=\"muted\">Adreça actual</span><span class=\"mono\">$(fnc_web_html "${ip_actual:-—}")</span></div>"
	if [ "$mode" = "manual" ]; then
		echo "<div class=\"stat-row\"><span class=\"muted\">Porta d'enllaç</span><span class=\"mono\">$(fnc_web_html "$pe")</span></div>"
		echo "<div class=\"stat-row\"><span class=\"muted\">DNS</span><span class=\"mono\">$(fnc_web_html "$dns")</span></div>"
	fi
	echo "</div>"
}

case $comand in
iniciar|aturar)
	fnc_web_titol "WAN · ${comand^}" "Resultat de l'acció"
	sortida=$(fnc_jsbach wan "$comand")
	fnc_web_resposta "$(fnc_jsbach wan estat)"
	[ -n "$sortida" ] && echo "<h3>Sortida</h3><pre>$(fnc_web_html "$sortida")</pre>"
	;;
*)
	fnc_web_titol "WAN" "Connexió a Internet"
	fnc_web_resposta "$(fnc_jsbach wan estat)"
	fnc_resum_wan
	;;
esac

fnc_web_peu
