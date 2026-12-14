#!/bin/bash

source ../../scripts/utils/web_comu

fnc_web_capcalera "MODEL" sidebar

/bin/cat << EOM
<div class="nav-title">MODEL</div>
<a class="nav-item actiu" href="/dvelazquez/model/model.cgi?comand=estat" target="body"><span class="ico">&#9673;</span>Estado</a>
<a class="nav-item" href="/dvelazquez/model/model-configurar.cgi" target="body"><span class="ico">&#9881;</span>Configuración</a>
<div class="nav-title">Acciones</div>
<a class="nav-item" href="/dvelazquez/model/model.cgi?comand=iniciar" target="body"><span class="ico">&#9654;</span>Iniciar</a>
<a class="nav-item" href="/dvelazquez/model/model.cgi?comand=aturar" target="body"><span class="ico">&#9632;</span>Detener</a>
EOM

fnc_web_peu
