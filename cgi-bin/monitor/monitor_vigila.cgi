#!/bin/bash

# Monitor → Vigilancia: ping periódico a la puerta de enlace de la WAN, a hosts
# de Internet («¿hay Internet?») y a los equipos importantes (PLC, cámaras...).
# Estado (activo / caído / degradado), latencia y pérdida, gráfica de 24 h o
# 7 días por objetivo e historial de caídas. Las gráficas las dibuja
# dvelazquez.js (initVigila) con los datos de ?serie=tots&rang=24h|7d

source ../../scripts/utils/web_lan

ERROR=""

# Texto para la URL (%XX de cada byte)
fnc_url() {
	printf '%s' "$1" | head -c 900 | od -An -tx1 | tr -d ' \n' | sed 's/../%&/g'
}

fnc_vg_resposta() {
	local m e
	m=$(grep -v '^Error' <<< "$1" | grep -v '^\s*$')
	e=$(grep '^Error' <<< "$1")
	fnc_web_redirigeix "monitor_vigila.cgi?m=$(fnc_url "$m")&e=$(fnc_url "$e")${2:+#$2}"
}

# Series para las gráficas (texto plano: id|t|rtt|rtt_max|perdua)
if [ "$REQUEST_METHOD" != "POST" ] && [ "$(fnc_web_get serie)" = tots ]; then
	rang=$(fnc_web_get rang)
	[[ "$rang" =~ ^(24h|7d)$ ]] || rang=24h
	echo "Content-Type: text/plain; charset=utf-8"
	echo "Cache-Control: no-store"
	echo ""
	echo "ara|$(date +%s)"
	fnc_dvelazquez monitor vigila serie tots "$rang" | grep -E '^[0-9]+\|[0-9]+\|[0-9.]*\|[0-9.]*\|[0-9]+$'
	exit 0
fi

if [ "$REQUEST_METHOD" = "POST" ]; then
	fnc_web_llegir_post
	if ! fnc_web_mateix_origen; then
		ERROR="Petición rechazada: origen no válido."
	else
		camp() { fnc_web_camp "$1" | tr -d '[:space:]'; }
		case "$(fnc_web_camp accio)" in
		activar) fnc_vg_resposta "$(fnc_dvelazquez monitor vigila activar)" estat ;;
		desactivar) fnc_vg_resposta "$(fnc_dvelazquez monitor vigila desactivar)" estat ;;
		comprovar) fnc_vg_resposta "$(fnc_dvelazquez monitor vigila comprovar)" objectius ;;
		afegir)
			# El nombre es texto libre: va codificado %XX (el servicio separa por espacios)
			nom=$(fnc_web_camp nom)
			tipus=$(camp tipus)
			if [ "$tipus" = pe ]; then
				ordre=(monitor vigila afegir "$(fnc_url "$nom")" pe)
			else
				[[ "$tipus" =~ ^(equip|internet)$ ]] || tipus=equip
				[ "$tipus" = internet ] && ip=$(camp ip_inet) || ip=$(camp ip)
				[[ "$ip" =~ ^[0-9.]{1,15}$ ]] || ip=x
				ordre=(monitor vigila afegir "$(fnc_url "$nom")" "$ip" "$tipus")
			fi
			if [ -z "$(tr -d '[:space:]' <<< "$nom")" ]; then
				fnc_vg_resposta "Error: falta el nombre del objetivo" afegir
			else
				fnc_vg_resposta "$(fnc_dvelazquez "${ordre[@]}")" afegir
			fi
			;;
		esborrar)
			id=$(camp id)
			[[ "$id" =~ ^[0-9]{1,3}$ ]] || id=0
			fnc_vg_resposta "$(fnc_dvelazquez monitor vigila esborrar "$id")" objectius
			;;
		desar)
			ordre=(monitor vigila guardar)
			for k in interval paquets baixa puja perdua rtt; do
				v=$(camp "$k")
				[[ "$v" =~ ^[0-9]{1,5}$ ]] || v=x
				ordre+=("$k=$v")
			done
			fnc_vg_resposta "$(fnc_dvelazquez "${ordre[@]}")" configuracio
			;;
		*) ERROR="Acción desconocida." ;;
		esac
	fi
fi

[ -z "$ERROR" ] && ERROR=$(fnc_web_get e)
MISSATGE=$(fnc_web_get m)

declare -A C=() E=()
OBJ=()
while IFS='|' read -r k v; do [ -n "$k" ] && [ "$k" != objectiu ] && C[$k]="$v"; done < <(fnc_dvelazquez monitor vigila mostrar)
while IFS= read -r l; do
	case "$l" in
	objectiu\|*) OBJ+=("${l#objectiu|}") ;;
	*\|*) E[${l%%|*}]="${l#*|}" ;;
	esac
done < <(fnc_dvelazquez monitor vigila estat)
mapfile -t HIST < <(fnc_dvelazquez monitor vigila historial 50 | grep '|')

h() { fnc_web_html "$1"; }
fnc_data() { [[ "$1" =~ ^[0-9]+$ ]] && date -d "@$1" '+%d/%m/%Y %H:%M:%S' || echo "—"; }
fnc_hora() { [[ "$1" =~ ^[0-9]+$ ]] && date -d "@$1" '+%d/%m %H:%M' || echo "—"; }
fnc_fa() {
	local d
	[[ "$1" =~ ^[0-9]+$ ]] || { echo ""; return; }
	d=$(( $(date +%s) - $1 ))
	if [ "$d" -lt 60 ]; then echo "hace $d s"
	elif [ "$d" -lt 3600 ]; then echo "hace $((d / 60)) min"
	elif [ "$d" -lt 86400 ]; then echo "hace $((d / 3600)) h $(((d % 3600) / 60)) min"
	else echo "desde el $(date -d "@$1" '+%d/%m %H:%M')"; fi
}
fnc_durada() {
	local s=$1
	[[ "$s" =~ ^[0-9]+$ ]] || { echo "—"; return; }
	if [ "$s" -lt 60 ]; then echo "$s s"
	elif [ "$s" -lt 3600 ]; then echo "$((s / 60)) min $((s % 60)) s"
	elif [ "$s" -lt 86400 ]; then echo "$((s / 3600)) h $(((s % 3600) / 60)) min"
	else echo "$((s / 86400)) d $(((s % 86400) / 3600)) h"; fi
}
# RTT con coma decimal
fnc_ms() { [ -n "$1" ] && echo "${1/./,} ms" || echo "—"; }
# Etiqueta de estado: icono + texto (el color nunca va solo)
fnc_badge_vg() {
	case "$1" in
	amunt) echo "<span class=\"badge vg-badge badge-ok\"><span aria-hidden=\"true\">&#10003;</span> Activo</span>" ;;
	baixa) echo "<span class=\"badge vg-badge badge-err\"><span aria-hidden=\"true\">&#10005;</span> Caído</span>" ;;
	degradat) echo "<span class=\"badge vg-badge badge-warn\"><span aria-hidden=\"true\">!</span> Degradado</span>" ;;
	pausa) echo "<span class=\"badge vg-badge badge-off\"><span aria-hidden=\"true\">&#8214;</span> En pausa</span>" ;;
	*) echo "<span class=\"badge vg-badge badge-off\"><span aria-hidden=\"true\">&#8230;</span> Comprobando</span>" ;;
	esac
}
fnc_boto() {
	echo "<form method=\"post\" action=\"monitor_vigila.cgi\" class=\"inline\"${4:+ data-espera=\"$4\"}><input type=\"hidden\" name=\"accio\" value=\"$1\"><button type=\"submit\" class=\"btn-sm ${3:-}\">$2</button></form>"
}

n_a=0; n_b=0; n_d=0; n_p=0
for o in "${OBJ[@]}"; do
	IFS='|' read -r _ _ _ _ _ e _ <<< "$o"
	case "$e" in amunt) n_a=$((n_a + 1)) ;; baixa) n_b=$((n_b + 1)) ;; degradat) n_d=$((n_d + 1)) ;; pausa) n_p=$((n_p + 1)) ;; esac
done

if [ "${C[actiu]}" = 1 ] && [ "${E[actiu]}" != 1 ]; then badge="<span class=\"badge badge-err\">Error</span>"
elif [ "${E[actiu]}" = 1 ] && [ "$n_b" -gt 0 ]; then badge="<span class=\"badge badge-err\">Activa · $n_b caído(s)</span>"
elif [ "${E[actiu]}" = 1 ]; then badge=$(fnc_web_badge ACTIVAT)
else badge=$(fnc_web_badge DESACTIVAT); fi

fnc_web_capcalera "Vigilancia"
fnc_web_titol "Monitor · Vigilancia" "Ping periódico a la puerta de enlace de la WAN, a Internet y a los equipos importantes: si responden, con qué latencia y cuántos paquetes se pierden. Cada caída queda en el historial y en el registro de eventos."
[ -n "$MISSATGE" ] && echo "<div class=\"msg-ok\">$(h "$MISSATGE" | sed 's/$/<br>/' | tr -d '\n' | sed 's/<br>$//')</div>"
[ -n "$ERROR" ] && echo "<div class=\"msg-error\">$(h "$ERROR" | sed 's/$/<br>/' | tr -d '\n' | sed 's/<br>$//')</div>"

######################################################################
###  Estado
######################################################################
echo "<div class=\"card\" id=\"estat\"><div class=\"card-head\"><h3>Vigilancia</h3>$badge</div>"
if [ "${C[actiu]}" = 1 ] && [ "${E[actiu]}" != 1 ]; then
	echo "<div class=\"msg-error\">Activada, pero el temporizador no está en marcha: desactívala y actívala otra vez.</div>"
elif [ "${C[actiu]}" != 1 ]; then
	echo "<div class=\"msg-avis\">Desactivada: no se comprueba nada solo. Puedes hacer una comprobación con <b>Comprobar ahora</b>.</div>"
fi
case "${E[internet]}" in
1) inet="<span class=\"badge vg-badge badge-ok\"><span aria-hidden=\"true\">&#10003;</span> Sí</span>" ;;
0) inet="<span class=\"badge vg-badge badge-err\"><span aria-hidden=\"true\">&#10005;</span> No: ningún host de Internet responde</span>" ;;
pausa) inet="<span class=\"badge vg-badge badge-off\"><span aria-hidden=\"true\">&#8214;</span> En pausa: la WAN está detenida</span>" ;;
"") inet="<span class=\"muted\">no hay objetivos de Internet</span>" ;;
*) inet="<span class=\"muted\">comprobando...</span>" ;;
esac
echo "<div class=\"stat-row\"><span class=\"muted\">¿Hay Internet?</span><b>$inet</b></div>"
echo "<div class=\"stat-row\"><span class=\"muted\">Objetivos</span><b>${#OBJ[@]} <span class=\"muted\">· $n_a activo(s), $n_b caído(s), $n_d degradado(s)$([ "$n_p" -gt 0 ] && echo ", $n_p en pausa")</span></b></div>"
echo "<div class=\"stat-row\"><span class=\"muted\">Última comprobación</span><b>$(fnc_data "${E[darrera]}") <span class=\"muted\">$(fnc_fa "${E[darrera]}")</span></b></div>"
[ -n "${E[proper]}" ] && echo "<div class=\"stat-row\"><span class=\"muted\">Próxima</span><b>$(fnc_data "${E[proper]}") <span class=\"muted\">(cada ${C[interval]} s)</span></b></div>"
echo "<div class=\"stat-row\"><span class=\"muted\">Criterio</span><b class=\"vg-criteri\">caído tras ${C[baixa]} ronda(s) sin respuesta · recuperado tras ${C[puja]} buena(s) · degradado con pérdida &ge; ${C[perdua]} % o latencia &ge; ${C[rtt]} ms</b></div>"
echo "<div class=\"form-actions\">"
if [ "${C[actiu]}" = 1 ]; then
	fnc_boto desactivar "Desactivar" btn-danger
else
	fnc_boto activar "Activar vigilancia" btn-primary
fi
fnc_boto comprovar "Comprobar ahora" "" "Comprobando..."
echo "</div></div>"

######################################################################
###  Objetivos (una tarjeta por objetivo con su gráfica)
######################################################################
cat <<EOM
<div class="vg-filtres" role="group" aria-label="Rango de las gráficas">
  <span class="vg-filtre-nom">Rango</span>
  <div class="seg"><input type="radio" id="vg-r24" name="vg_rang" value="24h" checked><label class="seg-on" for="vg-r24">Últimas 24 h</label><input type="radio" id="vg-r7" name="vg_rang" value="7d"><label class="seg-on" for="vg-r7">7 días</label></div>
  <label class="vg-viu"><input type="checkbox" id="vg-viu"> Actualizar cada 30 s</label>
  <span class="muted" id="vg-hora">$(date '+%H:%M:%S')</span>
</div>
EOM
echo "<div id=\"objectius\" class=\"vg-tiles\" data-rtt=\"$(h "${C[rtt]}")\" data-perdua=\"$(h "${C[perdua]}")\">"
if [ ${#OBJ[@]} -eq 0 ]; then
	echo "<div class=\"card\"><p class=\"muted\">No hay ningún objetivo. Añade la puerta de enlace, hosts de Internet o equipos en <a href=\"#afegir\">Añadir objetivo</a>.</p></div>"
fi
for o in "${OBJ[@]}"; do
	IFS='|' read -r id tipus nom ip ip_ef e des rtt perdua t motiu <<< "$o"
	case "$tipus" in
	pe) tt="Puerta de enlace WAN"; ipm=${ip_ef:-sin puerta de enlace} ;;
	internet) tt="Internet"; ipm=$ip ;;
	*) tt="Equipo"; ipm=$ip ;;
	esac
	echo "<div class=\"card vg-tile vg-e-$(h "$e")\" id=\"vg-$id\" data-id=\"$id\" data-nom=\"$(h "$nom")\">"
	echo "<div class=\"vg-cap\"><div class=\"vg-nom\"><b>$(h "$nom")</b><span class=\"muted\"><span class=\"mono\">$(h "$ipm")</span> · $tt</span></div>$(fnc_badge_vg "$e")</div>"
	echo "<div class=\"vg-xifres\">"
	echo "<div><span class=\"stat-label\">Latencia</span><b>$(h "$(fnc_ms "$rtt")")</b></div>"
	echo "<div><span class=\"stat-label\">Pérdida</span><b>$([ -n "$perdua" ] && echo "$perdua %" || echo "—")</b></div>"
	echo "<div><span class=\"stat-label\">Desde</span><b class=\"vg-desde\" title=\"$(fnc_data "$des")\">$(h "$(fnc_fa "$des" | sed 's/^hace //; s/^desde el //')")</b></div>"
	echo "</div>"
	if [ -n "$motiu" ] && [[ "$e" =~ ^(baixa|degradat|pausa|desconegut)$ ]]; then
		echo "<div class=\"vg-motiu muted\">$(h "$motiu")</div>"
	fi
	echo "<div class=\"vg-graf\" data-id=\"$id\" aria-label=\"Latencia y pérdida de $(h "$nom")\"><p class=\"muted vg-buit\">Cargando la gráfica...</p></div>"
	echo "<details class=\"vg-taula\"><summary>Ver como tabla</summary><div class=\"vg-taula-cos\"></div></details>"
	echo "<form method=\"post\" action=\"monitor_vigila.cgi\" class=\"vg-esborra\" data-confirm=\"¿Dejar de vigilar $(h "$nom")? Se borran sus datos.\"><input type=\"hidden\" name=\"accio\" value=\"esborrar\"><input type=\"hidden\" name=\"id\" value=\"$id\"><button type=\"submit\" class=\"btn-sm btn-danger\">Quitar</button></form>"
	echo "</div>"
done
echo "</div>"

######################################################################
###  Añadir objetivo
######################################################################
cat <<EOM
<div class="card" id="afegir"><h3>Añadir objetivo</h3>
<form method="post" action="monitor_vigila.cgi" class="form-depen">
<input type="hidden" name="accio" value="afegir">
<div class="form-grid">
  <label>Tipo</label>
  <div class="seg"><input type="radio" id="t-equip" name="tipus" value="equip" checked><label class="seg-on" for="t-equip">Equipo</label><input type="radio" id="t-inet" name="tipus" value="internet"><label class="seg-on" for="t-inet">Internet</label><input type="radio" id="t-pe" name="tipus" value="pe"><label class="seg-on" for="t-pe">Puerta de enlace WAN</label></div>
  <div class="hint" data-si="tipus=equip">Un equipo importante: un PLC, una cámara, un servidor... (en la LAN o detrás de la WAN).</div>
  <div class="hint" data-si="tipus=internet">Un host de Internet que siempre responde (p. ej. 1.1.1.1 o 9.9.9.9): si responde alguno, hay Internet.</div>
  <div class="hint" data-si="tipus=pe">La puerta de enlace de la WAN (la del operador): se averigua sola en cada ronda.</div>
  <label for="vg-nom">Nombre</label>
  <input type="text" id="vg-nom" name="nom" maxlength="40" required placeholder="p. ej. PLC nave 2">
  <label for="vg-ip" data-si="tipus=equip">IP</label>
  <input type="text" id="vg-ip" name="ip" class="mono" maxlength="15" data-si="tipus=equip" placeholder="10.0.2.50" pattern="[0-9.]{7,15}">
  <label for="vg-ip2" data-si="tipus=internet">IP</label>
  <input type="text" id="vg-ip2" name="ip_inet" class="mono" maxlength="15" data-si="tipus=internet" placeholder="9.9.9.9" pattern="[0-9.]{7,15}">
</div>
<div class="form-actions"><button type="submit">Añadir</button></div>
</form>
</div>
EOM

######################################################################
###  Historial de caídas
######################################################################
echo "<div class=\"card\" id=\"historial\"><div class=\"card-head\"><h3>Historial de caídas</h3><a class=\"btn btn-sm\" href=\"monitor_vigila.cgi#historial\">Actualizar</a></div>"
if [ ${#HIST[@]} -eq 0 ]; then
	echo "<p class=\"muted\">Ninguna caída ni degradación todavía.</p>"
else
	echo "<table><thead><tr><th>Objetivo</th><th>Estado</th><th>Empieza</th><th>Acaba</th><th class=\"vg-num\">Duración</th></tr></thead><tbody>"
	for l in "${HIST[@]}"; do
		IFS='|' read -r ini fi id nom ip e dur <<< "$l"
		[ -n "$fi" ] && acaba=$(fnc_data "$fi") || acaba="<span class=\"badge vg-badge badge-off\">sigue</span>"
		echo "<tr><td><b>$(h "$nom")</b> <span class=\"muted mono\">$(h "$ip")</span></td><td>$(fnc_badge_vg "$e")</td><td>$(fnc_data "$ini")</td><td>$acaba</td><td class=\"vg-num\">$(h "$(fnc_durada "$dur")")</td></tr>"
	done
	echo "</tbody></table>"
fi
echo "<p class=\"muted\">Cada cambio también se apunta en el registro de eventos del router (<span class=\"mono\">/var/lib/dvelazquez/esdeveniments</span>), del que leerán las alertas.</p></div>"

######################################################################
###  Configuración
######################################################################
cat <<EOM
<div class="card" id="configuracio"><h3>Configuración</h3>
<form method="post" action="monitor_vigila.cgi">
<input type="hidden" name="accio" value="desar">
<div class="form-grid">
  <label for="interval">Comprobar cada</label>
  <input type="number" id="interval" name="interval" min="10" max="600" required value="$(h "${C[interval]}")">
  <div class="hint">Segundos (10-600). Cada ronda tarda 1-2 s: los pings van en paralelo.</div>
  <label for="paquets">Pings por ronda</label>
  <input type="number" id="paquets" name="paquets" min="1" max="10" required value="$(h "${C[paquets]}")">
  <div class="hint">Por objetivo (1-10), cada 0,2 s. Con más, la pérdida es más precisa.</div>
  <label for="baixa">Caído tras</label>
  <input type="number" id="baixa" name="baixa" min="1" max="10" required value="$(h "${C[baixa]}")">
  <div class="hint">Rondas seguidas sin ninguna respuesta (1-10). Evita avisar por un corte de un instante.</div>
  <label for="puja">Recuperado tras</label>
  <input type="number" id="puja" name="puja" min="1" max="10" required value="$(h "${C[puja]}")">
  <div class="hint">Rondas buenas seguidas (1-10) para darlo otra vez por activo.</div>
  <label for="perdua">Degradado con pérdida desde</label>
  <input type="number" id="perdua" name="perdua" min="1" max="100" required value="$(h "${C[perdua]}")">
  <div class="hint">% de paquetes perdidos en una ronda (1-100).</div>
  <label for="rtt">o latencia desde</label>
  <input type="number" id="rtt" name="rtt" min="1" max="5000" required value="$(h "${C[rtt]}")">
  <div class="hint">Milisegundos (1-5000) de media en una ronda.</div>
</div>
<div class="form-actions"><button type="submit">Guardar$([ "${C[actiu]}" = 1 ] && echo " y aplicar")</button></div>
</form>
</div>
EOM

fnc_web_peu
