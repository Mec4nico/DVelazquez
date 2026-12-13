#!/bin/bash

source ../../scripts/utils/web_usuaris

fnc_web_capcalera "Compte" sidebar

cat << EOM
<div class="nav-title">Compte</div>
<a class="nav-item actiu" href="/jsbach/usuaris/usuaris-contrasenya.cgi" target="body"><span class="ico">&#128273;</span>Canviar contrasenya</a>
EOM

if [ "$USUARI_ACTUAL" = "$USUARI_ADMIN" ]; then
	echo '<div class="nav-title">Administració</div>'
	echo '<a class="nav-item" href="/jsbach/usuaris/usuaris-gestio.cgi" target="body"><span class="ico">&#128101;</span>Gestionar usuaris</a>'
	echo '<a class="nav-item" href="/jsbach/usuaris/usuaris-desinstalar.cgi" target="body"><span class="ico">&#128465;</span>Desinstal·lar JSBach</a>'
fi

fnc_web_peu
