#!/bin/bash

source ../../scripts/utils/web_lan

fnc_lan_carregar

ERROR=""
vid=$(fnc_web_get vid)

if [ "$REQUEST_METHOD" = "POST" ]; then
	fnc_web_llegir_post
	vid=$(fnc_web_camp vid)
fi

# La VLAN debe existir
if ! [[ "$vid" =~ ^[0-9]+$ ]] || [ -z "${VLAN_NOM[$vid]+x}" ]; then
	fnc_web_capcalera "Modificar VLAN"
	fnc_web_titol "Modificar VLAN"
	fnc_web_error "La VLAN indicada no existe."
	echo "<a class=\"btn\" href=\"lan_configurar_vlan.cgi\">Volver a las VLANs</a>"
	fnc_web_peu
	exit 0
fi

nom="${VLAN_NOM[$vid]}"
ip_xarxa="${VLAN_XARXA[$vid]}"
ip_gateway="${VLAN_GW[$vid]}"

if [ "$REQUEST_METHOD" = "POST" ]; then
	nom=$(fnc_web_camp nom)
	ip_xarxa=$(fnc_web_camp ip_xarxa)
	ip_gateway=$(fnc_web_camp ip_gateway)

	if ! fnc_web_mateix_origen; then
		ERROR="Petición rechazada: origen no válido."
	else
		resposta=$(fnc_jsbach lan configurar vlan modificar "$vid" "$nom" "$ip_xarxa" "$ip_gateway" 2>&1)
		# Los errores de sqlite van a stderr y socat no los devuelve:
		# se comprueba que los datos guardados sean los pedidos
		desat=$(fnc_jsbach lan configurar vlan mostrar | grep "|$vid|")
		if grep -qi "error" <<< "$resposta"; then
			ERROR="$resposta"
		elif [ "$desat" != "$nom|$vid|$ip_xarxa|$ip_gateway" ]; then
			ERROR="No se ha podido guardar: la red o la puerta de enlace ya las usa otra VLAN."
		else
			resposta=$(fnc_lan_desar_ports_vlan "$vid")
			if grep -qi "error" <<< "$resposta"; then
				ERROR="$resposta"
			else
				fnc_web_redirigeix "lan_configurar_vlan.cgi?ok=modificada&vid=$vid"
			fi
		fi
	fi
fi

fnc_web_capcalera "Modificar VLAN $vid"
fnc_web_titol "VLAN $vid · ${VLAN_NOM[$vid]}" "Edita la red y los puertos untagged / tagged"
[ -n "$ERROR" ] && fnc_web_error "$ERROR"
fnc_lan_form_vlan modificar "$vid" "$nom" "$ip_xarxa" "$ip_gateway" "lan_modificar_vlan.cgi"
fnc_web_peu
