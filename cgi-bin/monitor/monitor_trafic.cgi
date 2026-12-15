#!/bin/bash

# Monitor → Tráfico por equipo y por VLAN: quién usa la conexión ahora y en las
# últimas 24 h / 7 días, como el Torch de MikroTik o el Traffic Graph de pfSense.
# Las gráficas las dibuja dvelazquez.js (SVG) con los datos de monitor_trafic_dades.cgi

source ../../scripts/utils/web_lan

ERROR=""

# Texto para la URL (%XX de cada byte)
fnc_url() {
	printf '%s' "$1" | head -c 900 | od -An -tx1 | tr -d ' \n' | sed 's/../%&/g'
}

fnc_trafic_resposta() {
	local m e
	m=$(grep -v '^Error' <<< "$1" | grep -v '^\s*$')
	e=$(grep '^Error' <<< "$1")
	fnc_web_redirigeix "monitor_trafic.cgi?m=$(fnc_url "$m")&e=$(fnc_url "$e")#estat"
}

if [ "$REQUEST_METHOD" = "POST" ]; then
	fnc_web_llegir_post
	if ! fnc_web_mateix_origen; then
		ERROR="Petición rechazada: origen no válido."
	else
		case "$(fnc_web_camp accio)" in
		activar) fnc_trafic_resposta "$(fnc_dvelazquez monitor trafic activar)" ;;
		desactivar) fnc_trafic_resposta "$(fnc_dvelazquez monitor trafic desactivar)" ;;
		recollir) fnc_trafic_resposta "$(fnc_dvelazquez monitor trafic recollir)" ;;
		buidar) fnc_trafic_resposta "$(fnc_dvelazquez monitor trafic buidar)" ;;
		*) ERROR="Acción desconocida." ;;
		esac
	fi
fi

[ -z "$ERROR" ] && ERROR=$(fnc_web_get e)
MISSATGE=$(fnc_web_get m)

declare -A E=()
while IFS='|' read -r k v; do [ -n "$k" ] && E[$k]="$v"; done < <(fnc_dvelazquez monitor trafic estat)

h() { fnc_web_html "$1"; }
fnc_data() { [[ "$1" =~ ^[0-9]+$ ]] && date -d "@$1" '+%d/%m/%Y %H:%M' || echo "—"; }
fnc_fa() {
	local d
	[[ "$1" =~ ^[0-9]+$ ]] || { echo "—"; return; }
	d=$(($(date +%s) - $1))
	if [ "$d" -lt 60 ]; then echo "hace $d s"
	elif [ "$d" -lt 3600 ]; then echo "hace $((d / 60)) min"
	else echo "el $(fnc_data "$1")"; fi
}
fnc_mida() {
	local b="${1:-0}"
	[[ "$b" =~ ^[0-9]+$ ]] || b=0
	if [ "$b" -ge 1048576 ]; then awk -v b="$b" 'BEGIN { printf "%.1f MB", b / 1048576 }' | tr . ,
	else echo "$((b / 1024)) kB"; fi
}
fnc_boto() {
	echo "<form method=\"post\" action=\"monitor_trafic.cgi\" class=\"form-inline\"${4:+ data-confirm=\"$4\"}><input type=\"hidden\" name=\"accio\" value=\"$1\"><button type=\"submit\" class=\"btn-sm ${3:-}\">$2</button></form>"
}

if [ "${E[actiu]}" = 1 ] && [ "${E[taula]}" = 1 ] && [ "${E[servei]}" != failed ]; then badge=$(fnc_web_badge ACTIVAT)
elif [ "${E[configurat]}" = 1 ] && [ "${E[enrutar]}" = 1 ]; then badge="<span class=\"badge badge-err\">Error</span>"
else badge=$(fnc_web_badge DESACTIVAT); fi

fnc_web_capcalera "Tráfico"
fnc_web_titol "Monitor · Tráfico por equipo y por VLAN" "Quién usa la conexión ahora y en las últimas 24 horas o 7 días: por equipo y por VLAN, bajada y subida por separado."
[ -n "$MISSATGE" ] && echo "<div class=\"msg-ok\">$(h "$MISSATGE" | sed 's/$/<br>/' | tr -d '\n' | sed 's/<br>$//')</div>"
[ -n "$ERROR" ] && echo "<div class=\"msg-error\">$(h "$ERROR" | sed 's/$/<br>/' | tr -d '\n' | sed 's/<br>$//')</div>"
if [ "${E[configurat]}" != 1 ]; then
	echo "<div class=\"msg-avis\">La recogida de tráfico está desactivada: las gráficas solo enseñan lo que se guardó antes. <a href=\"#estat\">Activarla</a>.</div>"
elif [ "${E[enrutar]}" != 1 ]; then
	echo "<div class=\"msg-avis\">El enrutamiento está detenido: sin él no pasa tráfico por el router y no se cuenta nada. Arranca solo al <a href=\"/dvelazquez/enrutar/enrutar.cgi?comand=estat\">iniciar Enrutar</a>.</div>"
fi

# Interfaces de la LAN con su nombre (el orden fija el color de cada VLAN):
# interfaz|nombre|VID|red
echo "<div id=\"tr-app\" data-wan=\"$(h "${E[wan]}")\">"
echo "<script type=\"text/plain\" id=\"tr-ifs\">"
fnc_dvelazquez lan configurar vlan mostrar | while IFS='|' read -r nom vid xarxa gw br; do
	[[ "$vid" =~ ^[0-9]+$ ]] || continue
	h "${br:-br0}.$vid|$nom|$vid|$xarxa"; echo
done
[ -n "${E[vpn]}" ] && { h "${E[vpn]}|VPN||"; echo; }
echo "</script>"

######################################################################
###  Ahora
######################################################################
cat <<EOM
<div class="card" id="ara">
  <div class="card-head"><h3>Ahora</h3>
    <div class="tr-viu"><label><input type="checkbox" id="tr-viu" checked> En vivo (cada 5 s)</label><span class="muted" id="tr-ara-hora"></span></div>
  </div>
  <div class="tr-tiles" id="tr-tiles">
    <div class="tr-tile"><span class="tr-tile-et"><i class="tr-key tr-k-baixa"></i>Internet · bajada</span><b id="tr-t-baixa">—</b></div>
    <div class="tr-tile"><span class="tr-tile-et"><i class="tr-key tr-k-puja"></i>Internet · subida</span><b id="tr-t-puja">—</b></div>
    <div class="tr-tile"><span class="tr-tile-et">Equipos con tráfico</span><b id="tr-t-equips">—</b></div>
  </div>
  <div class="tr-ara">
    <div><h4>Por VLAN</h4><div class="tr-metres" id="tr-ara-vlans"><p class="muted">Midiendo...</p></div></div>
    <div><h4>Equipos que más usan ahora</h4><div id="tr-ara-equips"><p class="muted">Midiendo...</p></div></div>
  </div>
  <p class="muted tr-nota">Velocidad media desde la lectura anterior (unos segundos). <span class="tr-llegenda-inline"><i class="tr-key tr-k-baixa"></i>bajada: lo que recibe el equipo o la VLAN · <i class="tr-key tr-k-puja"></i>subida: lo que envía.</span></p>
</div>
EOM

######################################################################
###  Historial: Internet y VLANs
######################################################################
cat <<EOM
<div class="tr-filtres" id="historial">
  <span class="tr-filtres-et">Periodo</span>
  <div class="tr-periodes" role="radiogroup" aria-label="Periodo de las gráficas">
    <label><input type="radio" name="tr-periode" value="1h"><span>Última hora</span></label>
    <label><input type="radio" name="tr-periode" value="24h" checked><span>24 horas</span></label>
    <label><input type="radio" name="tr-periode" value="7d"><span>7 días</span></label>
  </div>
  <span class="spacer"></span>
  <span class="muted" id="tr-hist-hora"></span>
  <button type="button" class="btn-sm" id="tr-actualitza">Actualizar</button>
</div>
<div class="card tr-card" id="tr-wan">
  <div class="card-head"><h3>Internet (WAN)</h3><span class="muted tr-suma" id="tr-wan-suma"></span></div>
  <div class="tr-llegenda" id="tr-wan-llegenda"></div>
  <div class="tr-graf" id="tr-wan-graf"><p class="muted tr-buit">Cargando...</p></div>
  <details class="tr-taula" data-graf="tr-wan-graf"><summary>Ver los datos en una tabla</summary><div></div></details>
</div>
<div class="card tr-card" id="tr-vlans">
  <div class="card-head"><h3>Por VLAN</h3><span class="muted">Lo que va hacia cada VLAN (bajada) y lo que sale de ella (subida); entre VLANs cuenta en las dos</span></div>
  <div class="tr-llegenda" id="tr-vlans-llegenda"></div>
  <h4 class="tr-subtitol">Bajada (hacia la VLAN)</h4>
  <div class="tr-graf" id="tr-vlans-baixa"><p class="muted tr-buit">Cargando...</p></div>
  <h4 class="tr-subtitol">Subida (desde la VLAN)</h4>
  <div class="tr-graf" id="tr-vlans-puja"><p class="muted tr-buit">Cargando...</p></div>
  <details class="tr-taula" data-graf="tr-vlans-baixa,tr-vlans-puja"><summary>Ver los datos en una tabla</summary><div></div></details>
</div>

<div class="card" id="equips">
  <div class="card-head"><h3>Equipos que más usan</h3><span class="muted">En el periodo elegido · haz clic en un equipo para ver su gráfica</span></div>
  <div id="tr-equips"><p class="muted">Cargando...</p></div>
  <div class="tr-detall" id="tr-detall" hidden>
    <div class="card-head"><h3 id="tr-detall-titol">Equipo</h3><button type="button" class="btn-sm" id="tr-detall-tanca">Cerrar</button></div>
    <div class="tr-llegenda" id="tr-detall-llegenda"></div>
    <div class="tr-graf" id="tr-detall-graf"></div>
    <details class="tr-taula" data-graf="tr-detall-graf"><summary>Ver los datos en una tabla</summary><div></div></details>
  </div>
</div>
</div>
EOM

######################################################################
###  Estado y datos
######################################################################
echo "<div class=\"card\" id=\"estat\"><div class=\"card-head\"><h3>Estado y datos</h3>$badge</div>"
if [ "${E[servei]}" = failed ]; then
	echo "<div class=\"msg-error\">La última recogida ha fallado. Mira el DEBUG-LOG o vuelve a iniciar Enrutar.</div>"
elif [ "${E[configurat]}" = 1 ] && [ "${E[enrutar]}" = 1 ] && { [ "${E[actiu]}" != 1 ] || [ "${E[taula]}" != 1 ]; }; then
	echo "<div class=\"msg-error\">Activado y con el enrutamiento en marcha, pero la recogida no está funcionando: pulsa <b>Activar</b> otra vez.</div>"
fi
echo "<div class=\"stat-row\"><span class=\"muted\">Recogida</span><b>$([ "${E[actiu]}" = 1 ] && echo "cada ${E[interval]} s · última $(fnc_fa "${E[darrera]}")" || echo "parada")</b></div>"
echo "<div class=\"stat-row\"><span class=\"muted\">Datos desde</span><b>$(fnc_data "${E[primer]}")</b></div>"
echo "<div class=\"stat-row\"><span class=\"muted\">Equipos vistos (24 h)</span><b>$(h "${E[equips_24h]:-0}")</b></div>"
echo "<div class=\"stat-row\"><span class=\"muted\">Minutos con datos (24 h)</span><b>$(h "${E[minuts_24h]:-0}") de 1440</b></div>"
echo "<div class=\"stat-row\"><span class=\"muted\">Base de datos</span><b><span class=\"mono\">/var/lib/dvelazquez/trafic/trafic.db</span> · $(fnc_mida "${E[mida]}")</b></div>"
echo "<div class=\"stat-row\"><span class=\"muted\">Cuánto se guarda</span><b>puntos de 1 minuto durante 24 h y de 15 minutos durante 7 días</b></div>"
echo "<div class=\"form-actions\">"
if [ "${E[configurat]}" = 1 ]; then
	fnc_boto desactivar "Desactivar" btn-danger
	[ "${E[taula]}" = 1 ] && fnc_boto recollir "Recoger ahora"
	[ "${E[actiu]}" != 1 ] && [ "${E[enrutar]}" = 1 ] && fnc_boto activar "Activar" btn-primary
else
	fnc_boto activar "Activar" btn-primary
fi
fnc_boto buidar "Borrar los datos guardados" btn-danger "¿Borrar todo el historial de tráfico guardado?"
echo "</div>"
echo "<p class=\"muted\">Se cuenta con nftables (tabla propia <span class=\"mono\">inet dvelazquez_trafic</span>) lo que atraviesa el router: lo que va a Internet y entre VLANs. El tráfico hacia el propio router (la web, el DNS) no cuenta. Va con el enrutamiento: arranca al iniciar Enrutar y se para al detenerlo.</p>"
echo "</div>"

fnc_web_peu
