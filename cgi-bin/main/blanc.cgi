#!/bin/bash

# Menú de Inicio: Panel General y Servicios (un acceso por servicio, con un
# punto de color: verde activo, gris inactivo, rojo error)

source ../../scripts/utils/web_comu

fnc_web_capcalera "Inicio" sidebar

/bin/cat << EOM
<div class="nav-title">Inicio</div>
<a class="nav-item actiu" href="/dvelazquez/main/estat.cgi" target="body"><span class="ico">&#9673;</span>Panel General</a>
<a class="nav-item" href="/dvelazquez/main/serveis.cgi" target="body"><span class="ico">&#9776;</span>Servicios</a>
<div class="nav-title">Servicios</div>
EOM
while IFS='|' read -r id nom e _; do
	[ -n "$id" ] || continue
	curt=${nom%% (*}
	echo "<a class=\"nav-item nav-srv\" id=\"nav-srv-$(fnc_web_html "$id")\" href=\"/dvelazquez/main/serveis.cgi#srv-$(fnc_web_html "$id")\" target=\"body\" title=\"$(fnc_web_html "$nom")\"><span class=\"srv-punt srv-$e\"></span>$(fnc_web_html "$curt")</a>"
done < <(fnc_dvelazquez config serveis)

fnc_web_peu
