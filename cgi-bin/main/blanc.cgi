#!/bin/bash

source ../../scripts/utils/web_comu

fnc_web_capcalera "Inici" sidebar

/bin/cat << EOM
<div class="nav-title">Inici</div>
<a class="nav-item actiu" href="/jsbach/main/estat.cgi" target="body"><span class="ico">&#9673;</span>Tauler</a>
EOM

fnc_web_peu
