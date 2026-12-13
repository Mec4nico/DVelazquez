#!/bin/bash

source ../../scripts/utils/web_comu

fnc_web_capcalera "Enrutar"

comand=$(fnc_web_get comand)

fnc_info_enrutar() {
	echo "<div class=\"card\"><h3>Què fa</h3>"
	echo "<p class=\"muted\">Activa el reenviament IPv4 (ip_forward) i l'emmascarament (NAT MASQUERADE) de les xarxes LAN cap a la interfície WAN: els equips de les VLANs surten a Internet amb l'adreça de la WAN.</p></div>"
}

# Targeta amb el detall: reenviament, regla MASQUERADE i paquets traduïts
fnc_detall_enrutar() {
	local clau valor forward=0 nat=0 wan="" paquets=0
	while IFS='|' read -r clau valor; do
		case "$clau" in
		forward) forward=$valor ;;
		nat) nat=$valor ;;
		wan) wan=$valor ;;
		paquets) paquets=$valor ;;
		esac
	done <<< "$(fnc_jsbach enrutar estat detall | tail -n +2)"

	local b_fwd b_nat
	[ "$forward" = "1" ] && b_fwd="<span class=\"badge badge-ok\">Actiu</span>" || b_fwd="<span class=\"badge badge-off\">Inactiu</span>"
	[ "$nat" = "1" ] && b_nat="<span class=\"badge badge-ok\">Actiu</span>" || b_nat="<span class=\"badge badge-off\">Inactiu</span>"

	echo "<div class=\"card\"><h3>Detall</h3>"
	echo "<div class=\"stat-row\"><span class=\"muted\">Reenviament IPv4 (ip_forward)</span>$b_fwd</div>"
	echo "<div class=\"stat-row\"><span class=\"muted\">NAT · MASQUERADE</span>$b_nat</div>"
	echo "<div class=\"stat-row\"><span class=\"muted\">Interfície de sortida (WAN)</span><span class=\"mono\">$(fnc_web_html "${wan:-—}")</span></div>"
	echo "<div class=\"stat-row\"><span class=\"muted\">Connexions noves traduïdes</span><b>$(fnc_web_html "$paquets")</b></div>"
	echo "</div>"
}

case $comand in
iniciar|aturar)
	fnc_web_titol "Enrutar · ${comand^}" "Resultat de l'acció"
	sortida=$(fnc_jsbach enrutar "$comand")
	fnc_web_resposta "$(fnc_jsbach enrutar estat)"
	fnc_detall_enrutar
	[ -n "$sortida" ] && echo "<div class=\"card\"><h3>Sortida</h3><pre>$(fnc_web_html "$sortida")</pre></div>"
	;;
*)
	fnc_web_titol "Enrutament" "Reenviament i NAT cap a Internet"
	fnc_web_resposta "$(fnc_jsbach enrutar estat)"
	fnc_detall_enrutar
	fnc_info_enrutar
	;;
esac

fnc_web_peu
