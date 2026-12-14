#!/bin/bash

# Botón "Guardar Config" de la barra superior
#   GET   estado de la configuración guardada (guardada|, data|, canvis|...)
#   POST  accio=guardar: guarda la configuración en uso para el próximo arranque

source ../../scripts/utils/web_comu

echo "Content-Type: text/plain; charset=utf-8"
echo "Cache-Control: no-store"

if [ "$REQUEST_METHOD" = "POST" ]; then
	fnc_web_llegir_post
	if ! fnc_web_mateix_origen; then
		echo "Status: 403 Forbidden"
		echo ""
		echo "Error: petición rechazada (origen no válido)"
	elif [ "$(fnc_web_camp accio)" != "guardar" ]; then
		echo "Status: 400 Bad Request"
		echo ""
		echo "Error: acción desconocida"
	else
		echo ""
		fnc_dvelazquez config guardar
	fi
else
	echo ""
	fnc_dvelazquez config estat
fi
