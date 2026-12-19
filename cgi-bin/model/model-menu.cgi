#!/bin/bash

source ../../scripts/utils/web_comu

fnc_web_capcalera "MODEL" sidebar

/bin/cat << EOM
<div class="nav-title">MODEL</div>
<a class="nav-item actiu" href="/dvelazquez/model/model.cgi?comand=estat" target="body"><span class="ico">&#9673;</span>Estado</a>
<a class="nav-item" href="/dvelazquez/model/model-configurar.cgi" target="body"><span class="ico">&#9881;</span>Configuración</a>
<div class="nav-title">Acciones</div>
<form class="nav-form" method="post" action="/dvelazquez/model/model.cgi" target="body">
  <button class="nav-item" name="comand" value="iniciar"><span class="ico">&#9654;</span>Iniciar</button>
  <button class="nav-item" name="comand" value="aturar"><span class="ico">&#9632;</span>Detener</button>
</form>
EOM

fnc_web_peu
