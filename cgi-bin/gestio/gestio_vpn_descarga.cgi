#!/bin/bash

# Gestión interna → VPN: descarga el archivo .conf de un cliente (lleva su clave
# privada si la ha creado el router). La orden se registra en el DEBUG-LOG, su
# respuesta no

source ../../scripts/utils/web_comu

# Lleva secretos: solo la cuenta admin (Apache también lo restringe)
if [ "$REMOTE_USER" != admin ]; then
	echo "Status: 403 Forbidden"
	echo "Content-type: text/plain; charset=utf-8"
	echo ""
	echo "Solo la cuenta admin"
	exit 0
fi

nom=$(fnc_web_get client)
if [[ "$nom" =~ ^[A-Za-z0-9][A-Za-z0-9_.-]{0,31}$ ]]; then
	conf=$(fnc_dvelazquez gestio vpn client config "$nom")
else
	conf="Error: cliente no válido"
fi

if [[ "$conf" != "# DVelázquez"* ]]; then
	fnc_web_capcalera "VPN"
	fnc_web_error "${conf:-Error: no se ha podido obtener la configuración}"
	echo "<p><a class=\"btn\" href=\"gestio_vpn.cgi#clients\">Volver a la VPN</a></p>"
	fnc_web_peu
	exit 0
fi

echo "Content-Type: application/octet-stream"
echo "Content-Disposition: attachment; filename=\"$nom.conf\""
echo "Cache-Control: no-store"
echo "X-Content-Type-Options: nosniff"
echo ""
printf '%s\n' "$conf"
