#!/bin/bash

source ../../scripts/utils/web_comu

fnc_web_capcalera "DEBUG-LOG" sidebar

/bin/cat << EOM
<div class="nav-title">Debug</div>
<a class="nav-item actiu" href="/dvelazquez/debug/debug.cgi" target="body"><span class="ico">&#9002;</span>Terminal</a>
<a class="nav-item" href="/dvelazquez/debug/debug.cgi?veure=tot" target="body"><span class="ico">&#9776;</span>Todo (con consultas)</a>
<div class="nav-title">Archivo</div>
<a class="nav-item" href="/dvelazquez/debug/debug-dades.cgi?format=text&amp;n=20000&amp;veure=tot"><span class="ico">&#8595;</span>Descargar log</a>
EOM

fnc_web_peu
