#!/bin/bash

# DEBUG-LOG: pseudo terminal con todo lo que ejecuta el servicio dvelazquez
# (órdenes, comandos de Linux, salida, errores y códigos de retorno)

source ../../scripts/utils/web_comu

# Lleva todo lo que se ejecuta (y lo que se ha escrito): solo la cuenta admin
# (Apache también lo restringe: <LocationMatch ...debug/> Require user admin)
if [ "$REMOTE_USER" != admin ]; then
	echo "Status: 403 Forbidden"
	echo "Content-type: text/plain; charset=utf-8"
	echo ""
	echo "Solo la cuenta admin"
	exit 0
fi

if [ "$REQUEST_METHOD" = "POST" ]; then
	fnc_web_llegir_post
	if fnc_web_mateix_origen && [ "$(fnc_web_camp accio)" = "buidar" ]; then
		fnc_dvelazquez log buidar >/dev/null
		fnc_web_redirigeix "debug.cgi?ok=buidat"
	fi
fi

veure=$(fnc_web_get veure)
[ "$veure" = "tot" ] || veure="accions"
sel_acc=" selected"; sel_tot=""
[ "$veure" = "tot" ] && { sel_acc=""; sel_tot=" selected"; }
mida=$(fnc_dvelazquez log mida)
[[ "$mida" =~ ^[0-9]+$ ]] || mida=0
NOM_HOST=$(hostname 2>/dev/null)

fnc_web_capcalera "DEBUG-LOG"
fnc_web_titol "DEBUG-LOG" "Todo lo que ejecuta el router: órdenes recibidas, comandos de Linux, su salida, errores y códigos de retorno"
[ "$(fnc_web_get ok)" = "buidat" ] && fnc_web_ok "Log vaciado."

/bin/cat <<EOM
<div class="toolbar term-toolbar">
  <label class="term-opcio">Mostrar
    <select id="term-veure">
      <option value="accions"$sel_acc>Acciones</option>
      <option value="tot"$sel_tot>Todo (con consultas)</option>
    </select>
  </label>
  <label class="term-opcio">Líneas
    <select id="term-n">
      <option>200</option><option selected>1000</option><option>5000</option><option>20000</option>
    </select>
  </label>
  <input type="text" id="term-cerca" placeholder="Buscar (orden, comando, error...)" aria-label="Buscar">
  <label class="term-check"><input type="checkbox" id="term-errors"> Solo errores</label>
  <label class="term-check"><input type="checkbox" id="term-auto" checked> Auto (3 s)</label>
  <span class="spacer"></span>
  <a class="btn btn-sm" href="debug-dades.cgi?format=text&amp;n=20000&amp;veure=tot">Descargar</a>
  <form method="post" action="debug.cgi" class="inline" data-confirm="¿Vaciar todo el DEBUG-LOG?">
    <input type="hidden" name="accio" value="buidar">
    <button type="submit" class="btn btn-sm btn-danger">Vaciar</button>
  </form>
</div>

<div class="term">
  <div class="term-barra">
    <span class="term-punts"><i></i><i></i><i></i></span>
    <span class="term-titol">root@$(fnc_web_html "$NOM_HOST"): /var/log/dvelazquez/debug.log</span>
    <span class="term-estat" id="term-estat">$(( mida / 1024 )) KB</span>
  </div>
  <div class="term-cos" id="terminal" data-font="debug-dades.cgi" tabindex="0">Cargando…</div>
</div>

<div class="legend term-llegenda">
  <span><b class="t-prompt">dvelazquez&gt;</b> orden recibida</span>
  <span><b class="t-dolar">#</b> comando de Linux</span>
  <span><b class="t-out-m">text</b> salida</span>
  <span><b class="t-err-m">text</b> error</span>
  <span><b class="t-sil-m">text</b> error esperado (silenciado por el script)</span>
  <span><b class="t-res-m">text</b> respuesta a la web</span>
</div>
EOM

fnc_web_peu
