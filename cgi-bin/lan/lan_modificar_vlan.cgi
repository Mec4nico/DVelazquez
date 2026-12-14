#!/bin/bash

source ../../scripts/utils/web_lan

fnc_lan_carregar

ERROR=""
iface=$(fnc_web_get iface)
[ -z "$iface" ] && iface=$(fnc_web_get vid)

if [ "$REQUEST_METHOD" = "POST" ]; then
	fnc_web_llegir_post
	iface=$(fnc_web_camp iface)
	[ -z "$iface" ] && iface=$(fnc_web_camp vid)
fi
[ -n "$iface" ] && iface=$(fnc_lan_iface "$iface")

# La interfaz debe existir
if [ -z "$iface" ] || [ -z "${IF_NOM[$iface]+x}" ]; then
	fnc_web_capcalera "Modificar VLAN"
	fnc_web_titol "Modificar VLAN"
	fnc_web_error "La VLAN indicada no existe."
	echo "<a class=\"btn\" href=\"lan_configurar_vlan.cgi\">Volver a las VLANs</a>"
	fnc_web_peu
	exit 0
fi

nom="${IF_NOM[$iface]}"
ip_xarxa="${IF_XARXA[$iface]}"
ip_gateway="${IF_GW[$iface]}"

if [ "$REQUEST_METHOD" = "POST" ]; then
	nom=$(fnc_web_camp nom)
	ip_xarxa=$(fnc_web_camp ip_xarxa)
	ip_gateway=$(fnc_web_camp ip_gateway)

	if ! fnc_web_mateix_origen; then
		ERROR="Petición rechazada: origen no válido."
	else
		resposta=$(fnc_dvelazquez lan configurar vlan modificar "$iface" "$nom" "$ip_xarxa" "$ip_gateway" 2>&1)
		# Los errores de sqlite van a stderr y socat no los devuelve:
		# se comprueba que los datos guardados sean los pedidos
		desat=$(fnc_dvelazquez lan configurar vlan mostrar | grep "|${IF_VID[$iface]}|.*|${IF_BR[$iface]}$")
		if grep -qi "error" <<< "$resposta"; then
			ERROR="$resposta"
		elif [ "$desat" != "$nom|${IF_VID[$iface]}|$ip_xarxa|$ip_gateway|${IF_BR[$iface]}" ]; then
			ERROR="No se ha podido guardar: la red o la puerta de enlace ya las usa otra VLAN."
		else
			resposta=$(fnc_lan_desar_ports_vlan "$iface")
			if grep -qi "error" <<< "$resposta"; then
				ERROR="$resposta"
			else
				fnc_web_redirigeix "lan_configurar_vlan.cgi?ok=modificada&iface=$iface"
			fi
		fi
	fi
fi

fnc_web_capcalera "Modificar VLAN $iface"
fnc_web_titol "VLAN ${IF_VID[$iface]} · ${IF_NOM[$iface]}" "Interfaz $iface: edita la red y los puertos untagged / tagged"
[ -n "$ERROR" ] && fnc_web_error "$ERROR"
fnc_lan_form_vlan modificar "$iface" "$nom" "$ip_xarxa" "$ip_gateway" "lan_modificar_vlan.cgi"
fnc_web_peu
