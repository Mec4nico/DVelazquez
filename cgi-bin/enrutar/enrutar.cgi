#!/bin/bash

source ../../scripts/utils/web_comu

ACCIONS="iniciar aturar"

# Las acciones (iniciar/detener) solo por POST desde la propia web y después
# se redirige aquí (?fet=...): un enlace abierto desde otro sitio (correo,
# chat) no hace nada (CSRF) y F5 no repite la acción
fnc_web_accio_post enrutar.cgi enrutar $ACCIONS

fnc_web_capcalera "Enrutar"
[ -n "$ACCIO_ERROR" ] && fnc_web_error "$ACCIO_ERROR"
fnc_web_accio_get $ACCIONS
comand=$(fnc_web_accio_feta $ACCIONS)

fnc_info_enrutar() {
	echo "<div class=\"card\"><h3>Qué hace</h3>"
	echo "<p class=\"muted\">Activa el reenvío IPv4 (ip_forward) y el enmascaramiento (NAT MASQUERADE) de las redes LAN hacia la interfaz WAN: los equipos de las VLANs salen a Internet con la dirección de la WAN.</p></div>"
}

# Tarjeta con el detalle: reenvío, regla MASQUERADE y paquetes traducidos
fnc_detall_enrutar() {
	local clau valor forward=0 nat=0 wan="" paquets=0
	while IFS='|' read -r clau valor; do
		case "$clau" in
		forward) forward=$valor ;;
		nat) nat=$valor ;;
		wan) wan=$valor ;;
		paquets) paquets=$valor ;;
		esac
	done <<< "$(fnc_dvelazquez enrutar estat detall | tail -n +2)"

	local b_fwd b_nat
	[ "$forward" = "1" ] && b_fwd="<span class=\"badge badge-ok\">Activo</span>" || b_fwd="<span class=\"badge badge-off\">Inactivo</span>"
	[ "$nat" = "1" ] && b_nat="<span class=\"badge badge-ok\">Activo</span>" || b_nat="<span class=\"badge badge-off\">Inactivo</span>"

	echo "<div class=\"card\"><h3>Detalle</h3>"
	echo "<div class=\"stat-row\"><span class=\"muted\">Reenvío IPv4 (ip_forward)</span>$b_fwd</div>"
	echo "<div class=\"stat-row\"><span class=\"muted\">NAT · MASQUERADE</span>$b_nat</div>"
	echo "<div class=\"stat-row\"><span class=\"muted\">Interfaz de salida (WAN)</span><span class=\"mono\">$(fnc_web_html "${wan:-—}")</span></div>"
	echo "<div class=\"stat-row\"><span class=\"muted\">Conexiones nuevas traducidas</span><b>$(fnc_web_html "$paquets")</b></div>"
	echo "</div>"
}

case $comand in
iniciar|aturar)
	[ "$comand" = "aturar" ] && txt_accio="Detener" || txt_accio="Iniciar"
	fnc_web_titol "Enrutar · $txt_accio" "Resultado de la acción"
	sortida=$(fnc_web_get m)
	fnc_web_resposta "$(fnc_dvelazquez enrutar estat)"
	fnc_detall_enrutar
	[ -n "$sortida" ] && echo "<div class=\"card\"><h3>Salida</h3><pre>$(fnc_web_html "$sortida")</pre></div>"
	;;
*)
	fnc_web_titol "Enrutamiento" "Reenvío y NAT hacia Internet"
	fnc_web_resposta "$(fnc_dvelazquez enrutar estat)"
	fnc_detall_enrutar
	fnc_info_enrutar
	;;
esac

fnc_web_peu
