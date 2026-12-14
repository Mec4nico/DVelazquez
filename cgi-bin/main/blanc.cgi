#!/bin/bash

source ../../scripts/utils/web_comu

fnc_web_capcalera "Inicio" sidebar

/bin/cat << EOM
<div class="nav-title">Inicio</div>
<a class="nav-item actiu" href="/dvelazquez/main/estat.cgi" target="body"><span class="ico">&#9673;</span>Panel</a>
EOM

fnc_web_peu
