#!/bin/bash

source ../../scripts/utils/web_lan

fnc_lan_carregar

ERROR=""
vid="" nom="" ip_xarxa="" ip_gateway=""

if [ "$REQUEST_METHOD" = "POST" ]; then
	fnc_web_llegir_post
	vid=$(fnc_web_camp vid)
	nom=$(fnc_web_camp nom)
	ip_xarxa=$(fnc_web_camp ip_xarxa)
	ip_gateway=$(fnc_web_camp ip_gateway)

	if ! fnc_web_mateix_origen; then
		ERROR="Petición rechazada: origen no válido."
	elif [ -n "${VLAN_NOM[$vid]+x}" ]; then
		ERROR="Ya existe una VLAN con el VID $vid."
	else
		resposta=$(fnc_jsbach lan configurar vlan guardar "$vid" "$nom" "$ip_xarxa" "$ip_gateway")
		if grep -qi "error" <<< "$resposta"; then
			ERROR="$resposta"
		elif ! fnc_jsbach lan configurar vlan mostrar | grep -q "|$vid|"; then
			ERROR="No se ha podido crear la VLAN: la red o la puerta de enlace ya están en uso."
		else
			resposta=$(fnc_lan_desar_ports_vlan "$vid")
			if grep -qi "error" <<< "$resposta"; then
				ERROR="VLAN creada, pero los puertos no se han podido guardar: $resposta"
			else
				fnc_web_redirigeix "lan_configurar_vlan.cgi?ok=creada&vid=$vid"
			fi
		fi
	fi
fi

fnc_web_capcalera "Crear VLAN"
fnc_web_titol "Crear VLAN" "Define la red y elige qué puertos pertenecen a ella"
[ -n "$ERROR" ] && fnc_web_error "$ERROR"
fnc_lan_form_vlan nova "$vid" "$nom" "$ip_xarxa" "$ip_gateway" "lan_nova_vlan.cgi"
fnc_web_peu
