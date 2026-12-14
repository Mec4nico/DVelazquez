#!/bin/bash

source ../../scripts/utils/web_lan

fnc_lan_carregar

ERROR=""
vid="" nom="" ip_xarxa="" ip_gateway="" bridge="br0"

if [ "$REQUEST_METHOD" = "POST" ]; then
	fnc_web_llegir_post
	vid=$(fnc_web_camp vid)
	nom=$(fnc_web_camp nom)
	ip_xarxa=$(fnc_web_camp ip_xarxa)
	ip_gateway=$(fnc_web_camp ip_gateway)
	bridge=$(fnc_lan_bridge_form)
	[ -z "$bridge" ] && bridge=br0

	if ! fnc_web_mateix_origen; then
		ERROR="Petición rechazada: origen no válido."
	elif [ -n "${IF_NOM[$bridge.$vid]+x}" ]; then
		ERROR="Ya existe la VLAN $vid en $bridge ($bridge.$vid): elige otro bridge para repetirla."
	else
		resposta=$(fnc_dvelazquez lan configurar vlan guardar "$vid" "$nom" "$ip_xarxa" "$ip_gateway" "$bridge")
		if grep -qi "error" <<< "$resposta"; then
			ERROR="$resposta"
		elif ! fnc_dvelazquez lan configurar vlan mostrar | grep -q "|$vid|.*|$bridge$"; then
			ERROR="No se ha podido crear la VLAN: la red o la puerta de enlace ya están en uso."
		else
			resposta=$(fnc_lan_desar_ports_vlan "$bridge.$vid")
			if grep -qi "error" <<< "$resposta"; then
				ERROR="VLAN creada, pero los puertos no se han podido guardar: $resposta"
			else
				fnc_web_redirigeix "lan_configurar_vlan.cgi?ok=creada&iface=$bridge.$vid"
			fi
		fi
	fi
fi

fnc_web_capcalera "Crear VLAN"
fnc_web_titol "Crear VLAN" "Define la red y elige qué puertos pertenecen a ella"
[ -n "$ERROR" ] && fnc_web_error "$ERROR"
fnc_lan_form_vlan nova "$vid" "$nom" "$ip_xarxa" "$ip_gateway" "lan_nova_vlan.cgi" "$bridge"
fnc_web_peu
