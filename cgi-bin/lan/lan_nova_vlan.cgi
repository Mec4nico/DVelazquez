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
		ERROR="Petició rebutjada: origen no vàlid."
	elif [ -n "${VLAN_NOM[$vid]+x}" ]; then
		ERROR="Ja existeix una VLAN amb el VID $vid."
	else
		resposta=$(fnc_jsbach lan configurar vlan guardar "$vid" "$nom" "$ip_xarxa" "$ip_gateway")
		if grep -qi "error" <<< "$resposta"; then
			ERROR="$resposta"
		elif ! fnc_jsbach lan configurar vlan mostrar | grep -q "|$vid|"; then
			ERROR="No s'ha pogut crear la VLAN: la xarxa o la porta d'enllaç ja estan en ús."
		else
			resposta=$(fnc_lan_desar_ports_vlan "$vid")
			if grep -qi "error" <<< "$resposta"; then
				ERROR="VLAN creada, però els ports no s'han pogut desar: $resposta"
			else
				fnc_web_redirigeix "lan_configurar_vlan.cgi?ok=creada&vid=$vid"
			fi
		fi
	fi
fi

fnc_web_capcalera "Crear VLAN"
fnc_web_titol "Crear VLAN" "Defineix la xarxa i tria quins ports hi pertanyen"
[ -n "$ERROR" ] && fnc_web_error "$ERROR"
fnc_lan_form_vlan nova "$vid" "$nom" "$ip_xarxa" "$ip_gateway" "lan_nova_vlan.cgi"
fnc_web_peu
