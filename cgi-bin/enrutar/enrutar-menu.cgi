#!/bin/bash

source ../../scripts/utils/web_comu

fnc_web_capcalera "Enrutar" sidebar

/bin/cat << EOM
<div class="nav-title">Enrutament</div>
<a class="nav-item actiu" href="/jsbach/enrutar/enrutar.cgi?comand=estat" target="body"><span class="ico">&#9673;</span>Estat</a>
<div class="nav-title">Accions</div>
<a class="nav-item" href="/jsbach/enrutar/enrutar.cgi?comand=iniciar" target="body"><span class="ico">&#9654;</span>Iniciar</a>
<a class="nav-item" href="/jsbach/enrutar/enrutar.cgi?comand=aturar" target="body"><span class="ico">&#9632;</span>Aturar</a>
EOM

fnc_web_peu
