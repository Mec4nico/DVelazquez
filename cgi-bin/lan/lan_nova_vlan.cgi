#!/bin/bash

source ../../scripts/utils/web_lan

fnc_lan_carregar

ERROR=""
vid="" nom="" ip_xarxa="" ip_gateway="" bridge="br0"

if [ "$REQUEST_METHOD" = "POST" ]; then
	fnc_web_llegir_post
	if ! fnc_web_mateix_origen; then
		# No se vuelve a mostrar nada de lo enviado: el formulario sale vacío
		ERROR="Petición rechazada: origen no válido."
	else
		vid=$(fnc_web_camp vid)
		nom=$(fnc_web_camp nom)
		ip_xarxa=$(fnc_web_camp ip_xarxa)
		ip_gateway=$(fnc_web_camp ip_gateway)
		if [ -z "$(fnc_web_camp bridge)" ]; then
			bridge=br0
		elif ! bridge=$(fnc_lan_bridge_form); then
			bridge=""
		fi

		if [ -z "$bridge" ]; then
			ERROR="Error: bridge no válido. Debe ser br0 ... br99."
			bridge=br0
		elif ! fnc_web_valida_vid "$vid"; then
			ERROR="Error: VID no válido. Debe ser un número entre 1 y 4094."
		elif ! fnc_web_valida_nom "$nom"; then
			ERROR="Error: nombre no válido. Letras, cifras, _ . - (sin espacios, máximo 32)."
		elif ! fnc_web_valida_ip_cidr "$ip_xarxa"; then
			ERROR="Error: red no válida. Formato: 10.0.10.0/24."
		elif ! fnc_web_valida_ip_cidr "$ip_gateway"; then
			ERROR="Error: puerta de enlace no válida. Formato: 10.0.10.1/24."
		elif [ -n "${IF_NOM[$bridge.$vid]+x}" ]; then
			ERROR="Ya existe la VLAN $vid en $bridge ($bridge.$vid): elige otro bridge para repetirla."
		elif ! fnc_web_ordre ok lan configurar vlan guardar "$vid" "$nom" "$ip_xarxa" "$ip_gateway" "$bridge"; then
			ERROR="$ERROR_ORDRE"
		elif ! fnc_dvelazquez lan configurar vlan mostrar | grep -q "|$vid|.*|$bridge$"; then
			ERROR="No se ha podido crear la VLAN: la red o la puerta de enlace ya están en uso."
		elif ! fnc_lan_desar_ports_vlan "$bridge.$vid"; then
			ERROR="VLAN creada, pero los puertos no se han podido guardar: $ERROR_ORDRE"
		else
			fnc_web_redirigeix "lan_configurar_vlan.cgi?ok=creada&iface=$bridge.$vid"
		fi
	fi
fi

fnc_web_capcalera "Crear VLAN"
fnc_web_titol "Crear VLAN" "Define la red y elige qué puertos pertenecen a ella"
[ -n "$ERROR" ] && fnc_web_error "$ERROR"
fnc_lan_form_vlan nova "$vid" "$nom" "$ip_xarxa" "$ip_gateway" "lan_nova_vlan.cgi" "$bridge"
fnc_web_peu
