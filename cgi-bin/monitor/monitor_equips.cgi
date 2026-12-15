#!/bin/bash

# Monitor → Equipos de la red: inventario de todos los equipos vistos en la LAN
# (MAC, fabricante, IP, VLAN, puerto, nombre, primera y última vez, en línea) y
# aviso de los equipos nuevos (MAC desconocida) para aprobarlos u olvidarlos

source ../../scripts/utils/web_lan

ERROR=""
REGEX_MAC='^[0-9a-f]{2}(:[0-9a-f]{2}){5}$'

# Texto para la URL o el CLI (%XX de cada byte)
fnc_url() {
	printf '%s' "$1" | head -c 900 | od -An -v -tx1 | tr -d ' \n' | sed 's/../%&/g'
}

# Filtros (validados): VLAN, estado (online / offline), solo nuevos y búsqueda
fnc_filtres() {
	F_VLAN=$1; F_ESTAT=$2; F_NOUS=$3; F_Q=$4
	[[ "$F_VLAN" =~ ^br[0-9]{1,2}\.[1-9][0-9]{0,3}$ ]] || F_VLAN=""
	[[ "$F_ESTAT" =~ ^(online|offline)$ ]] || F_ESTAT=""
	[ "$F_NOUS" = 1 ] || F_NOUS=""
	F_Q=$(printf '%s' "$F_Q" | tr -d '[:cntrl:]' | head -c 40)
}

# Query string de los filtros (para los enlaces y para volver después de un POST)
fnc_filtres_qs() {
	local qs=""
	[ -n "$F_VLAN" ] && qs+="&vlan=$F_VLAN"
	[ -n "$F_ESTAT" ] && qs+="&estat=$F_ESTAT"
	[ -n "$F_NOUS" ] && qs+="&nous=1"
	[ -n "$F_Q" ] && qs+="&q=$(fnc_url "$F_Q")"
	echo "$qs"
}

fnc_equips_resposta() {
	local m e
	m=$(grep -v '^Error' <<< "$1" | grep -v '^\s*$')
	e=$(grep '^Error' <<< "$1")
	fnc_web_redirigeix "monitor_equips.cgi?m=$(fnc_url "$m")&e=$(fnc_url "$e")$(fnc_filtres_qs)${2:+#$2}"
}

if [ "$REQUEST_METHOD" = "POST" ]; then
	fnc_web_llegir_post
	if ! fnc_web_mateix_origen; then
		ERROR="Petición rechazada: origen no válido."
	else
		fnc_filtres "$(fnc_web_camp f_vlan)" "$(fnc_web_camp f_estat)" "$(fnc_web_camp f_nous)" "$(fnc_web_camp f_q)"
		mac=$(fnc_web_camp mac | tr -d '[:space:]' | tr 'A-F' 'a-f')
		accio=$(fnc_web_camp accio)
		case "$accio" in
		aprovar | oblidar | etiqueta)
			if ! [[ "$mac" =~ $REGEX_MAC ]]; then
				ERROR="MAC no válida."
			elif [ "$accio" = etiqueta ]; then
				etq=$(fnc_web_camp etiqueta)
				fnc_equips_resposta "$(fnc_dvelazquez monitor equips etiqueta "$mac" ${etq:+"$(fnc_url "$etq")"})" equips
			else
				fnc_equips_resposta "$(fnc_dvelazquez monitor equips "$accio" "$mac")" "$([ "$accio" = aprovar ] && echo nous || echo equips)"
			fi
			;;
		aprovar_tots) fnc_equips_resposta "$(fnc_dvelazquez monitor equips aprovar tots)" equips ;;
		recollir) fnc_equips_resposta "$(fnc_dvelazquez monitor equips recollir)" ;;
		aplicar) fnc_equips_resposta "$(fnc_dvelazquez monitor equips aplicar)" ;;
		*) ERROR="Acción desconocida." ;;
		esac
	fi
else
	fnc_filtres "$(fnc_web_get vlan)" "$(fnc_web_get estat)" "$(fnc_web_get nous)" "$(fnc_web_get q)"
fi

[ -z "$ERROR" ] && ERROR=$(fnc_web_get e)
MISSATGE=$(fnc_web_get m)

declare -A E=() VLAN_NOM=()
VLANS=()
while IFS='|' read -r k v; do [ -n "$k" ] && E[$k]="$v"; done < <(fnc_dvelazquez monitor equips estat)
while IFS='|' read -r nom vid _ _ br; do
	[[ "$vid" =~ ^[0-9]+$ ]] || continue
	VLAN_NOM[${br:-br0}.$vid]=$nom
	VLANS+=("${br:-br0}.$vid")
done < <(fnc_dvelazquez lan configurar vlan mostrar)
mapfile -t EQUIPS < <(fnc_dvelazquez monitor equips mostrar | grep -E '^[0-9a-f]{2}(:[0-9a-f]{2}){5}\|')

h() { fnc_web_html "$1"; }
fnc_data() { [[ "$1" =~ ^[0-9]+$ ]] && date -d "@$1" '+%d/%m/%Y %H:%M:%S' || echo "—"; }
# Hace cuánto: "hace 40 s", "hace 5 min", "hace 3 h", "hace 2 días"
fnc_fa() {
	local d
	[[ "$1" =~ ^[0-9]+$ ]] || { echo "—"; return; }
	d=$(($(date +%s) - $1))
	[ "$d" -lt 0 ] && d=0
	if [ "$d" -lt 60 ]; then echo "hace $d s"
	elif [ "$d" -lt 3600 ]; then echo "hace $((d / 60)) min"
	elif [ "$d" -lt 86400 ]; then echo "hace $((d / 3600)) h"
	else echo "hace $((d / 86400)) días"; fi
}
# Lista separada por comas, legible ("—" si está vacía)
fnc_llista() { [ -n "$1" ] && echo "${1//,/, }" || echo "—"; }
# "SCADA (br0.2)" de una lista de interfaces
fnc_vlans() {
	local v t=""
	for v in ${1//,/ }; do
		t+="${t:+, }${VLAN_NOM[$v]:+${VLAN_NOM[$v]} }($v)"
	done
	echo "${t:-—}"
}
# Campos ocultos con los filtros (para volver a la misma vista después de un POST)
fnc_ocults() {
	echo "<input type=\"hidden\" name=\"f_vlan\" value=\"$(h "$F_VLAN")\"><input type=\"hidden\" name=\"f_estat\" value=\"$(h "$F_ESTAT")\"><input type=\"hidden\" name=\"f_nous\" value=\"$(h "$F_NOUS")\"><input type=\"hidden\" name=\"f_q\" value=\"$(h "$F_Q")\">"
}
# Botón de una acción sobre un equipo: $1 acción, $2 MAC, $3 texto, $4 clases, $5 confirmación
fnc_boto() {
	echo "<form method=\"post\" action=\"monitor_equips.cgi\" class=\"form-inline\"${5:+ data-confirm=\"$(h "$5")\"}><input type=\"hidden\" name=\"accio\" value=\"$1\"><input type=\"hidden\" name=\"mac\" value=\"$2\">$(fnc_ocults)<button type=\"submit\" class=\"btn-sm ${4:-}\">$3</button></form>"
}

n_total=${E[total]:-0}; n_online=${E[online]:-0}; n_nous=${E[nous]:-0}

fnc_web_capcalera "Equipos de la red"
fnc_web_titol "Monitor · Equipos de la red" "Todos los equipos vistos en la LAN: dónde están (VLAN y puerto), su IP y su nombre, y aviso de los que no se conocían (equipos nuevos)."
[ -n "$MISSATGE" ] && echo "<div class=\"msg-ok\">$(h "$MISSATGE" | sed 's/$/<br>/' | tr -d '\n' | sed 's/<br>$//')</div>"
[ -n "$ERROR" ] && echo "<div class=\"msg-error\">$(h "$ERROR" | sed 's/$/<br>/' | tr -d '\n' | sed 's/<br>$//')</div>"

if [ "${E[lan]}" != 1 ]; then
	echo "<div class=\"msg-avis\">La LAN está detenida: no se recogen equipos. Se enseña el último inventario.</div>"
elif [ "${E[actiu]}" != 1 ]; then
	echo "<div class=\"msg-error\">La LAN está en marcha pero no se recogen los equipos automáticamente. <form method=\"post\" action=\"monitor_equips.cgi\" class=\"form-inline\"><input type=\"hidden\" name=\"accio\" value=\"aplicar\">$(fnc_ocults)<button type=\"submit\" class=\"btn-sm\">Arrancar la recogida</button></form></div>"
fi

######################################################################
###  Resumen
######################################################################
cat <<EOM
<div class="srv-resum eq-resum">
  <a class="srv-tile$([ -z "$F_ESTAT$F_NOUS" ] && echo " srv-tile-sel")" href="monitor_equips.cgi"><span class="srv-n">$n_total</span><span>Equipos</span></a>
  <a class="srv-tile srv-tile-ok$([ "$F_ESTAT" = online ] && echo " srv-tile-sel")" href="monitor_equips.cgi?estat=online"><span class="srv-n">$n_online</span><span>En línea</span></a>
  <a class="srv-tile $([ "$n_nous" -gt 0 ] 2>/dev/null && echo "srv-tile-err" || echo "srv-tile-off")$([ -n "$F_NOUS" ] && echo " srv-tile-sel")" href="monitor_equips.cgi?nous=1"><span class="srv-n">$n_nous</span><span>Nuevos sin aprobar</span></a>
  <div class="srv-accions">
    <span class="muted">Última recogida: $(h "$(fnc_fa "${E[darrera]}")")$([ "${E[actiu]}" = 1 ] && echo " · cada ${E[interval]} s")</span>
    <label class="srv-auto"><input type="checkbox" id="eq-auto"> Actualizar cada minuto</label>
    <form method="post" action="monitor_equips.cgi" class="form-inline" data-espera="Recogiendo..."><input type="hidden" name="accio" value="recollir">$(fnc_ocults)<button type="submit" class="btn-sm"$([ "${E[lan]}" != 1 ] && echo " disabled")>Recoger ahora</button></form>
  </div>
</div>
EOM

######################################################################
###  Equipos nuevos
######################################################################
NOUS=()
for l in "${EQUIPS[@]}"; do
	IFS='|' read -r _ _ _ _ _ _ _ _ _ aprovat _ <<< "$l"
	[ "$aprovat" = 0 ] && NOUS+=("$l")
done
if [ ${#NOUS[@]} -gt 0 ]; then
	echo "<div class=\"card eq-nous\" id=\"nous\"><div class=\"card-head\"><h3>Equipos nuevos <span class=\"badge badge-err\">${#NOUS[@]}</span></h3>"
	echo "<form method=\"post\" action=\"monitor_equips.cgi\" class=\"form-inline\" data-confirm=\"¿Aprobar todos los equipos nuevos (${#NOUS[@]})? Pasarán a ser equipos conocidos.\"><input type=\"hidden\" name=\"accio\" value=\"aprovar_tots\">$(fnc_ocults)<button type=\"submit\" class=\"btn-sm btn-primary\">Aprobar todos</button></form></div>"
	echo "<p class=\"muted\">Equipos con una MAC que no estaba en el inventario. Si los conoces, apruébalos; si no, averigua qué son: en una red industrial (SCADA) un equipo desconocido es un incidente de seguridad. <b>Olvidar</b> lo borra del inventario (si sigue conectado volverá a salir como nuevo).</p>"
	echo "<table class=\"eq-taula\"><thead><tr><th>Equipo</th><th>IP</th><th>VLAN</th><th>Puerto</th><th>Nombre (DHCP)</th><th>Visto por primera vez</th><th></th></tr></thead><tbody>"
	for l in "${NOUS[@]}"; do
		IFS='|' read -r mac ip vlan port nom fab primer darrer online aprovat etq <<< "$l"
		echo "<tr><td><span class=\"eq-punt$([ "$online" = 1 ] && echo " eq-on")\" title=\"$([ "$online" = 1 ] && echo "En línea" || echo "Desconectado")\"></span> <span class=\"mono\">$(h "$mac")</span><div class=\"muted eq-fab\">$(h "${fab:-fabricante desconocido}")</div></td><td class=\"mono\">$(h "$(fnc_llista "$ip")")</td><td>$(h "$(fnc_vlans "$vlan")")</td><td class=\"mono\">$(h "$(fnc_llista "$port")")</td><td>$(h "${nom:-—}")</td><td title=\"$(h "$(fnc_data "$primer")")\">$(h "$(fnc_fa "$primer")")</td><td class=\"accions\">$(fnc_boto aprovar "$mac" Aprobar btn-primary) $(fnc_boto oblidar "$mac" Olvidar btn-danger "¿Olvidar el equipo $mac? Se borra del inventario.")</td></tr>"
	done
	echo "</tbody></table></div>"
fi

######################################################################
###  Inventario
######################################################################
echo "<div class=\"card\" id=\"equips\"><div class=\"card-head\"><h3>Inventario</h3><span class=\"muted\">Fabricantes: $(case "${E[fabricants]}" in ieee-data) echo "lista del IEEE (ieee-data)" ;; nmap) echo "lista de nmap" ;; wireshark) echo "lista de Wireshark" ;; *) echo "tabla reducida (instala ieee-data para la lista completa)" ;; esac)</span></div>"
echo "<form method=\"get\" action=\"monitor_equips.cgi\" class=\"fw-filtres eq-filtres\" id=\"eq-filtres\">"
echo "<label>VLAN <select name=\"vlan\"><option value=\"\">Todas</option>"
for v in "${VLANS[@]}"; do
	echo "<option value=\"$(h "$v")\"$([ "$v" = "$F_VLAN" ] && echo " selected")>$(h "${VLAN_NOM[$v]} ($v)")</option>"
done
echo "</select></label>"
echo "<label>Estado <select name=\"estat\"><option value=\"\">Todos</option><option value=\"online\"$([ "$F_ESTAT" = online ] && echo " selected")>En línea</option><option value=\"offline\"$([ "$F_ESTAT" = offline ] && echo " selected")>Desconectados</option></select></label>"
echo "<label class=\"fw-viu\"><input type=\"checkbox\" name=\"nous\" value=\"1\"$([ -n "$F_NOUS" ] && echo " checked")> Solo nuevos</label>"
echo "<label>Buscar <input type=\"search\" name=\"q\" value=\"$(h "$F_Q")\" maxlength=\"40\" placeholder=\"MAC, IP, nombre, etiqueta...\"></label>"
echo "<button type=\"submit\" class=\"btn-sm\">Filtrar</button>"
[ -n "$F_VLAN$F_ESTAT$F_NOUS$F_Q" ] && echo "<a class=\"btn btn-sm btn-ghost\" href=\"monitor_equips.cgi\">Quitar filtros</a>"
echo "</form>"

n=0
FILES=""
for l in "${EQUIPS[@]}"; do
	IFS='|' read -r mac ip vlan port nom fab primer darrer online aprovat etq <<< "$l"
	[ -n "$F_VLAN" ] && [[ ",$vlan," != *",$F_VLAN,"* ]] && continue
	[ "$F_ESTAT" = online ] && [ "$online" != 1 ] && continue
	[ "$F_ESTAT" = offline ] && [ "$online" = 1 ] && continue
	[ -n "$F_NOUS" ] && [ "$aprovat" != 0 ] && continue
	if [ -n "$F_Q" ]; then
		[[ "${l,,}" == *"${F_Q,,}"* ]] || continue
	fi
	n=$((n + 1))
	if [ "$aprovat" = 1 ]; then estat_ap="<span class=\"badge badge-ok\">Aprobado</span>"; else estat_ap="<span class=\"badge badge-err\">Nuevo</span>"; fi
	FILES+="<tr class=\"$([ "$online" = 1 ] && echo eq-fila-on || echo eq-fila-off)$([ "$aprovat" = 0 ] && echo " eq-fila-nou")\" data-mac=\"$(h "$mac")\">"
	FILES+="<td><span class=\"eq-punt$([ "$online" = 1 ] && echo " eq-on")\"></span> $([ "$online" = 1 ] && echo "En línea" || echo "<span class=\"muted\">Desconectado</span>")</td>"
	FILES+="<td>$([ -n "$etq" ] && echo "<b class=\"eq-etq-text\">$(h "$etq")</b><br>")<span class=\"mono\">$(h "$mac")</span><div class=\"muted eq-fab\">$(h "${fab:-fabricante desconocido}")</div></td>"
	FILES+="<td class=\"mono\">$(h "$(fnc_llista "$ip")")</td><td>$(h "$(fnc_vlans "$vlan")")</td><td class=\"mono\">$(h "$(fnc_llista "$port")")</td><td>$(h "${nom:-—}")</td>"
	FILES+="<td title=\"$(h "$(fnc_data "$primer")")\">$(h "$(fnc_fa "$primer")")</td><td title=\"$(h "$(fnc_data "$darrer")")\">$(h "$(fnc_fa "$darrer")")</td><td>$estat_ap</td>"
	FILES+="<td class=\"accions\"><form method=\"post\" action=\"monitor_equips.cgi\" class=\"form-inline eq-etq\"><input type=\"hidden\" name=\"accio\" value=\"etiqueta\"><input type=\"hidden\" name=\"mac\" value=\"$(h "$mac")\">$(fnc_ocults)<input type=\"text\" name=\"etiqueta\" maxlength=\"64\" value=\"$(h "$etq")\" placeholder=\"Etiqueta\" aria-label=\"Etiqueta de $(h "$mac")\"><button type=\"submit\" class=\"btn-sm\">Guardar</button></form> "
	[ "$aprovat" = 0 ] && FILES+="$(fnc_boto aprovar "$mac" Aprobar btn-primary) "
	FILES+="$(fnc_boto oblidar "$mac" Olvidar btn-danger "¿Olvidar el equipo $mac? Se borra del inventario (si sigue conectado volverá a salir como nuevo).")</td></tr>"
done
if [ ${#EQUIPS[@]} -eq 0 ]; then
	echo "<p class=\"muted\">Todavía no se ha visto ningún equipo.$([ "${E[lan]}" = 1 ] && echo " Pulsa <b>Recoger ahora</b> o espera un minuto.")</p>"
elif [ "$n" -eq 0 ]; then
	echo "<p class=\"muted\">Ningún equipo cumple los filtros.</p>"
else
	echo "<table class=\"eq-taula\"><thead><tr><th>Estado</th><th>Equipo</th><th>IP</th><th>VLAN</th><th>Puerto</th><th>Nombre (DHCP)</th><th>Primera vez</th><th>Última vez</th><th>Aprobado</th><th>Etiqueta y acciones</th></tr></thead><tbody>"
	echo "$FILES"
	echo "</tbody></table>"
	echo "<p class=\"muted\">$n de ${#EQUIPS[@]} equipo(s).</p>"
fi
cat <<EOM
<p class="muted"><b>En línea</b>: visto en los últimos minutos en la tabla MAC del bridge o con la IP confirmada. La IP sale de la tabla ARP del router o del DHCP; el nombre, del DHCP (o de la reserva). Un equipo aprobado que aparece en otra VLAN también se apunta como aviso. Los avisos van al registro de eventos <span class="mono">/var/lib/dvelazquez/esdeveniments</span> (para las alertas).</p>
</div>
EOM

fnc_web_peu
