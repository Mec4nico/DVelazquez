#!/bin/bash

source ../../scripts/utils/web_comu

ACCIONS="iniciar aturar"

# Plantilla de módulo (desenvolupament/scr_crear_nova_funcio): las acciones
# solo por POST desde la propia web y después se redirige aquí (?fet=...)
fnc_web_accio_post model.cgi model $ACCIONS

fnc_web_capcalera "MODEL"
[ -n "$ACCIO_ERROR" ] && fnc_web_error "$ACCIO_ERROR"
fnc_web_accio_get $ACCIONS

comand=$(fnc_web_accio_feta $ACCIONS)

case $comand in
iniciar|aturar)
	[ "$comand" = "aturar" ] && txt_accio="Detener" || txt_accio="Iniciar"
	fnc_web_titol "MODEL · $txt_accio" "Resultado de la acción"
	sortida=$(fnc_web_get m)
	fnc_web_resposta "$(fnc_dvelazquez model estat)"
	[ -n "$sortida" ] && echo "<h3>Salida</h3><pre>$(fnc_web_html "$sortida")</pre>"
	;;
*)
	fnc_web_titol "MODEL"
	fnc_web_resposta "$(fnc_dvelazquez model estat)"
	;;
esac

fnc_web_peu
