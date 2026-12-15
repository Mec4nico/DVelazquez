#!/bin/bash

source ../../scripts/utils/web_lan

fnc_web_capcalera "LAN"

comand=$(fnc_web_get comand)
# Las acciones (iniciar/detener...) solo desde la propia web: un enlace
# abierto desde otro sitio (correo, chat) no lleva el origen y se rechaza (CSRF)
if [ -n "$comand" ] && ! fnc_web_mateix_origen; then
	fnc_web_error "Acción rechazada: origen no válido. Usa los botones de la web."
	comand=""
fi

case $comand in
iniciar|aturar|reiniciar)
	case $comand in
	iniciar) txt_comand="Iniciar" ;;
	aturar) txt_comand="Detener" ;;
	*) txt_comand="Reiniciar" ;;
	esac
	fnc_web_titol "LAN · $txt_comand" "Resultado de la acción"
	sortida=$(fnc_dvelazquez lan "$comand" 2>&1)
	estat=$(fnc_dvelazquez lan estat)
	fnc_web_resposta "$(head -n 1 <<< "$estat")"
	[ -n "$sortida" ] && echo "<h3>Salida</h3><pre>$(fnc_web_html "$sortida")</pre>"
	;;
*)
	estat=$(fnc_dvelazquez lan estat)
	fnc_lan_carregar
	fnc_web_titol "LAN" "${#BRIDGES[@]} bridge(s) ($(IFS=,; echo "${BRIDGES[*]}" | sed 's/,/, /g')) con ${#IF_LIST[@]} VLANs"
	fnc_web_resposta "$(head -n 1 <<< "$estat")"

	echo "<div class=\"card card-fisic\"><div class=\"card-head\"><h3>Puertos físicos $(fnc_web_tipus fisic)</h3><a class=\"btn btn-sm\" href=\"lan_configurar_bridge.cgi\">Configurar</a></div>"
	fnc_lan_frontal_resum
	fnc_lan_llegenda
	echo "</div>"

	detall=$(tail -n +2 <<< "$estat")
	if [ -n "$(tr -d '[:space:]=' <<< "$detall")" ]; then
		echo "<h3>Detalle del sistema</h3><pre>$(fnc_web_html "$detall")</pre>"
	fi
	;;
esac

fnc_web_peu
