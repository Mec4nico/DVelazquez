#!/bin/bash

source ../../scripts/utils/web_usuaris

fnc_web_capcalera "Cuenta" sidebar

cat << EOM
<div class="nav-title">Cuenta</div>
<a class="nav-item actiu" href="/dvelazquez/usuaris/usuaris-contrasenya.cgi" target="body"><span class="ico">&#128273;</span>Cambiar contraseña</a>
EOM

if [ "$USUARI_ACTUAL" = "$USUARI_ADMIN" ]; then
	echo '<div class="nav-title">Administración</div>'
	echo '<a class="nav-item" href="/dvelazquez/usuaris/usuaris-gestio.cgi" target="body"><span class="ico">&#128101;</span>Gestionar usuarios</a>'
	echo '<a class="nav-item" href="/dvelazquez/usuaris/usuaris-fabrica.cgi" target="body"><span class="ico">&#8634;</span>Configuración de fábrica</a>'
	echo '<a class="nav-item" href="/dvelazquez/usuaris/usuaris-desinstalar.cgi" target="body"><span class="ico">&#128465;</span>Desinstalar DVelázquez</a>'
fi

fnc_web_peu
