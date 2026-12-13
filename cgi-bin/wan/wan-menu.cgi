#!/bin/bash

source ../../scripts/utils/web_comu

fnc_web_capcalera "WAN" sidebar

/bin/cat << EOM
<div class="nav-title">WAN</div>
<a class="nav-item actiu" href="/jsbach/wan/wan.cgi?comand=estat" target="body"><span class="ico">&#9673;</span>Estat</a>
<a class="nav-item" href="/jsbach/wan/wan-configurar.cgi" target="body"><span class="ico">&#9881;</span>Configuració</a>
<div class="nav-title">Accions</div>
<a class="nav-item" href="/jsbach/wan/wan.cgi?comand=iniciar" target="body"><span class="ico">&#9654;</span>Iniciar</a>
<a class="nav-item" href="/jsbach/wan/wan.cgi?comand=aturar" target="body"><span class="ico">&#9632;</span>Aturar</a>
EOM

fnc_web_peu
