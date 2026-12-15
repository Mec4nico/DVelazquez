#!/bin/bash

source ../../scripts/utils/web_comu

fnc_web_capcalera "WAN"

comand=$(fnc_web_get comand)
# Las acciones (iniciar/detener...) solo desde la propia web: un enlace
# abierto desde otro sitio (correo, chat) no lleva el origen y se rechaza (CSRF)
if [ -n "$comand" ] && ! fnc_web_mateix_origen; then
	fnc_web_error "Acción rechazada: origen no válido. Usa los botones de la web."
	comand=""
fi

# Resumen de la configuración y de la dirección actual de la WAN
fnc_resum_wan() {
	local conf mode int ip pe dns ip_actual
	conf=$(fnc_dvelazquez wan configurar mostrar parametres)
	read -r mode int ip pe dns <<< "$conf"
	ip_actual=$(ip -4 -br addr show dev "$int" 2>/dev/null | awk '{print $3}')

	echo "<div class=\"card\"><div class=\"card-head\"><h3>Configuración</h3>"
	echo "<a class=\"btn btn-sm\" href=\"wan-configurar.cgi\">Editar</a></div>"
	echo "<div class=\"stat-row\"><span class=\"muted\">Modo</span><b>$(fnc_web_html "${mode^^}")</b></div>"
	echo "<div class=\"stat-row\"><span class=\"muted\">Interfaz</span><span class=\"mono\">$(fnc_web_html "$int")</span></div>"
	echo "<div class=\"stat-row\"><span class=\"muted\">Dirección actual</span><span class=\"mono\">$(fnc_web_html "${ip_actual:-—}")</span></div>"
	if [ "$mode" = "manual" ]; then
		echo "<div class=\"stat-row\"><span class=\"muted\">Puerta de enlace</span><span class=\"mono\">$(fnc_web_html "$pe")</span></div>"
		echo "<div class=\"stat-row\"><span class=\"muted\">DNS</span><span class=\"mono\">$(fnc_web_html "$dns")</span></div>"
	fi
	echo "</div>"
}

case $comand in
iniciar|aturar)
	[ "$comand" = "aturar" ] && txt_accio="Detener" || txt_accio="Iniciar"
	fnc_web_titol "WAN · $txt_accio" "Resultado de la acción"
	sortida=$(fnc_dvelazquez wan "$comand")
	fnc_web_resposta "$(fnc_dvelazquez wan estat)"
	[ -n "$sortida" ] && echo "<h3>Salida</h3><pre>$(fnc_web_html "$sortida")</pre>"
	;;
*)
	fnc_web_titol "WAN" "Conexión a Internet"
	fnc_web_resposta "$(fnc_dvelazquez wan estat)"
	fnc_resum_wan
	;;
esac

fnc_web_peu
