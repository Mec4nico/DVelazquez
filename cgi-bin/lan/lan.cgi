#!/bin/bash

source ../../scripts/utils/web_lan

ACCIONS="iniciar aturar reiniciar"

# Las acciones (iniciar/detener...) solo por POST desde la propia web y
# después se redirige aquí (?fet=...): un enlace abierto desde otro sitio
# (correo, chat) no hace nada (CSRF) y F5 no repite la acción
fnc_web_accio_post lan.cgi lan $ACCIONS

fnc_web_capcalera "LAN"
[ -n "$ACCIO_ERROR" ] && fnc_web_error "$ACCIO_ERROR"
fnc_web_accio_get $ACCIONS

fet=$(fnc_web_accio_feta $ACCIONS)
case $fet in
iniciar|aturar|reiniciar)
	case $fet in
	iniciar) txt_comand="Iniciar" ;;
	aturar) txt_comand="Detener" ;;
	*) txt_comand="Reiniciar" ;;
	esac
	fnc_web_titol "LAN · $txt_comand" "Resultado de la acción"
	sortida=$(fnc_web_get m)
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
