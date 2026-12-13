#!/bin/bash

source ../../scripts/utils/web_comu

fnc_web_capcalera "MODEL"

comand=$(fnc_web_get comand)

case $comand in
iniciar|aturar)
	[ "$comand" = "aturar" ] && txt_accio="Detener" || txt_accio="Iniciar"
	fnc_web_titol "MODEL · $txt_accio" "Resultado de la acción"
	sortida=$(fnc_jsbach model "$comand")
	fnc_web_resposta "$(fnc_jsbach model estat)"
	[ -n "$sortida" ] && echo "<h3>Salida</h3><pre>$(fnc_web_html "$sortida")</pre>"
	;;
configurar)
	opcio=$(fnc_web_get opcio)
	argument=$(fnc_web_get argument)
	fnc_web_titol "MODEL · Configurar"
	fnc_web_resposta "$(fnc_jsbach model configurar "$opcio" "$argument")"
	;;
*)
	fnc_web_titol "MODEL"
	fnc_web_resposta "$(fnc_jsbach model estat)"
	;;
esac

fnc_web_peu
