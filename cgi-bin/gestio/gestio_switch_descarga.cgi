#!/bin/bash

# Gestión interna → TFTP: descarga una copia de la configuración de un switch
# TP-Link Omada guardada en el router. La orden se registra en el DEBUG-LOG, su
# respuesta (la configuración) no

source ../../scripts/utils/web_comu

# Lleva secretos: solo la cuenta admin (Apache también lo restringe)
if [ "$REMOTE_USER" != admin ]; then
	echo "Status: 403 Forbidden"
	echo "Content-type: text/plain; charset=utf-8"
	echo ""
	echo "Solo la cuenta admin"
	exit 0
fi

nom=$(fnc_web_get nom)
if [[ "$nom" =~ ^sw-[0-9.]{7,15}-[0-9]{8}-[0-9]{6}\.cfg$ ]]; then
	resposta=$(fnc_dvelazquez gestio tftp switch veure "$nom")
else
	resposta="Error: copia no válida"
fi

if [ "$(head -n 1 <<< "$resposta")" != "OK $nom" ]; then
	fnc_web_capcalera "TFTP"
	fnc_web_error "${resposta:-Error: no se ha podido leer la copia}"
	echo "<p><a class=\"btn\" href=\"gestio_tftp.cgi#switch\">Volver al TFTP</a></p>"
	fnc_web_peu
	exit 0
fi

echo "Content-Type: application/octet-stream"
echo "Content-Disposition: attachment; filename=\"$nom\""
echo "Cache-Control: no-store"
echo "X-Content-Type-Options: nosniff"
echo ""
tail -n +2 <<< "$resposta" | base64 -d
