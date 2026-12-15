#!/bin/bash

# Gestión interna → DNS local: el router como servidor DNS de la LAN, con
# nombres locales (plc1.lan), bloqueo de publicidad y malware con listas
# descargadas, permitidos / bloqueados propios, modo por VLAN y estadísticas

source ../../scripts/utils/web_lan

ERROR=""

# Texto para la URL o para el CLI (%XX de cada byte)
fnc_url() {
	printf '%s' "$1" | head -c 900 | od -An -tx1 | tr -d ' \n' | sed 's/../%&/g'
}

fnc_dns_resposta() {
	local m e
	m=$(grep -v '^Error' <<< "$1" | grep -v '^\s*$')
	e=$(grep '^Error' <<< "$1")
	fnc_web_redirigeix "gestio_dns.cgi?m=$(fnc_url "$m")&e=$(fnc_url "$e")${2:+#$2}"
}

if [ "$REQUEST_METHOD" = "POST" ]; then
	fnc_web_llegir_post
	if ! fnc_web_mateix_origen; then
		ERROR="Petición rechazada: origen no válido."
	else
		camp() { fnc_web_camp "$1" | tr -d '[:space:]'; }
		case "$(fnc_web_camp accio)" in
		activar) fnc_dns_resposta "$(fnc_dvelazquez gestio dns activar)" estat ;;
		desactivar) fnc_dns_resposta "$(fnc_dvelazquez gestio dns desactivar)" estat ;;
		aplicar) fnc_dns_resposta "$(fnc_dvelazquez gestio dns aplicar)" estat ;;
		desar)
			fnc_dns_resposta "$(fnc_dvelazquez gestio dns guardar "servidors=$(camp servidors)" "domini=$(camp domini)" \
				"bloqueig=$(camp bloqueig)" "resposta=$(camp resposta)" "registre=$(camp registre)")" configuracio
			;;
		vlans)
			# Solo las excepciones: lo que no se dice es «bloqueig»
			v=""
			while IFS='|' read -r iface _; do
				[ -n "$iface" ] || continue
				m=$(camp "m_${iface//./_}")
				case "$m" in dns | no) v+="${v:+,}$iface:$m" ;; esac
			done < <(fnc_dvelazquez gestio dns vlans)
			fnc_dns_resposta "$(fnc_dvelazquez gestio dns guardar "vlans=$v")" vlans
			;;
		llistes)
			v=""
			while IFS='|' read -r id _ _ _ tipus _; do
				[ "$tipus" = coneguda ] || continue
				[ "$(camp "l_$id")" = 1 ] && v+="${v:+,}$id"
			done < <(fnc_dvelazquez gestio dns llistes)
			fnc_dns_resposta "$(fnc_dvelazquez gestio dns guardar "llistes=$v")" llistes
			;;
		actualitzar) fnc_dns_resposta "$(fnc_dvelazquez gestio dns llistes actualitzar fons)" llistes ;;
		url_afegir) fnc_dns_resposta "$(fnc_dvelazquez gestio dns url afegir "$(fnc_url "$(camp url)")")" llistes ;;
		url_esborrar) fnc_dns_resposta "$(fnc_dvelazquez gestio dns url esborrar "$(fnc_url "$(camp url)")")" llistes ;;
		permetre | bloquejar | treure)
			a=$(fnc_web_camp accio)
			fnc_dns_resposta "$(fnc_dvelazquez gestio dns "$a" "$(fnc_url "$(camp domini)")")" "$([ "$(camp tornar)" = estadistiques ] && echo estadistiques || echo propis)"
			;;
		buidar) fnc_dns_resposta "$(fnc_dvelazquez gestio dns registre esborrar)" estadistiques ;;
		*) ERROR="Acción desconocida." ;;
		esac
	fi
fi

[ -z "$ERROR" ] && ERROR=$(fnc_web_get e)
MISSATGE=$(fnc_web_get m)

declare -A C=() E=() S=() NOM_IP=()
PERM=(); BLOQ=(); URLS=()
while IFS='|' read -r k v; do
	case "$k" in
	permes) PERM+=("$v") ;;
	bloquejat) BLOQ+=("$v") ;;
	url) URLS+=("$v") ;;
	?*) C[$k]="$v" ;;
	esac
done < <(fnc_dvelazquez gestio dns mostrar)
while IFS='|' read -r k v; do [ -n "$k" ] && E[$k]="$v"; done < <(fnc_dvelazquez gestio dns estat)
mapfile -t VLANS < <(fnc_dvelazquez gestio dns vlans | grep '|')
mapfile -t LLISTES < <(fnc_dvelazquez gestio dns llistes | grep '|')
mapfile -t NOMS < <(fnc_dvelazquez gestio dns noms | grep '|')
TOP=(); CLIENTS=()
while IFS='|' read -r k a b; do
	case "$k" in
	top) TOP+=("$a|$b") ;;
	client) CLIENTS+=("$a|$b") ;;
	?*) S[$k]="$a" ;;
	esac
done < <(fnc_dvelazquez gestio dns estadistiques 10)
for n in "${NOMS[@]}"; do
	IFS='|' read -r ip nom <<< "$n"
	[ -z "${NOM_IP[$ip]}" ] && NOM_IP[$ip]=$nom
done

h() { fnc_web_html "$1"; }
fnc_data() { [[ "$1" =~ ^[0-9]+$ ]] && date -d "@$1" '+%d/%m/%Y %H:%M' || echo "—"; }
fnc_n() { [[ "$1" =~ ^[0-9]+$ ]] && printf "%'d" "$1" 2>/dev/null || echo "${1:-0}"; }
fnc_boto() {
	echo "<form method=\"post\" action=\"gestio_dns.cgi\" class=\"form-inline\"${4:+ data-confirm=\"$4\"}><input type=\"hidden\" name=\"accio\" value=\"$1\"><button type=\"submit\" class=\"btn-sm ${3:-}\">$2</button></form>"
}
fnc_seg() {
	local a="" b=""
	[ "$2" = "$5" ] && b=" checked" || a=" checked"
	echo "<div class=\"seg\"><input type=\"radio\" id=\"$1-a\" name=\"$1\" value=\"$3\"$a><label class=\"seg-N\" for=\"$1-a\">$4</label><input type=\"radio\" id=\"$1-b\" name=\"$1\" value=\"$5\"$b><label class=\"seg-on\" for=\"$1-b\">$6</label></div>"
}
# Botón para quitar / permitir un dominio. $1 acción, $2 dominio, $3 texto, $4 clase, $5 sección a la que volver
fnc_boto_domini() {
	echo "<form method=\"post\" action=\"gestio_dns.cgi\" class=\"form-inline\"><input type=\"hidden\" name=\"accio\" value=\"$1\"><input type=\"hidden\" name=\"domini\" value=\"$(h "$2")\"><input type=\"hidden\" name=\"tornar\" value=\"${5:-propis}\"><button type=\"submit\" class=\"btn-sm ${4:-}\">$3</button></form>"
}

IFS='|' read -r c_t c_n c_msg _ <<< "${E[compilat]}"
IFS='|' read -r d_t d_ok d_ko d_msg <<< "${E[darrera]}"

if [ -n "${E[error]}" ]; then badge="<span class=\"badge badge-err\">Error</span>"
elif [ "${E[actiu]}" = 1 ]; then badge=$(fnc_web_badge ACTIVAT)
else badge=$(fnc_web_badge DESACTIVAT); fi

fnc_web_capcalera "DNS local"
fnc_web_titol "Gestión interna · DNS local" "El router como servidor DNS de la LAN: resuelve los nombres de los equipos (plc1.${C[domini]:-lan}), reenvía el resto a Internet y bloquea publicidad, rastreadores y malware con listas que se descargan solas."
[ -n "$MISSATGE" ] && echo "<div class=\"msg-ok\">$(h "$MISSATGE" | sed 's/$/<br>/' | tr -d '\n' | sed 's/<br>$//')</div>"
[ -n "$ERROR" ] && echo "<div class=\"msg-error\">$(h "$ERROR" | sed 's/$/<br>/' | tr -d '\n' | sed 's/<br>$//')</div>"

######################################################################
###  Estado
######################################################################
echo "<div class=\"card\" id=\"estat\"><div class=\"card-head\"><h3>DNS local</h3>$badge</div>"
if [ -n "${E[error]}" ]; then
	echo "<div class=\"msg-error\">Activado y con la LAN en marcha, pero $(h "${E[error]}"). Pulsa <b>Aplicar</b> o mira el <a href=\"../debug/debug.cgi\">DEBUG-LOG</a>.</div>"
elif [ "${C[actiu]}" = 1 ] && [ "${E[lan]}" != 1 ]; then
	echo "<div class=\"msg-avis\">Activado, pero la LAN está detenida: arrancará al iniciarla.</div>"
elif [ "${C[actiu]}" = 1 ] && [ -z "${E[vlans_dns]}" ]; then
	echo "<div class=\"msg-avis\">Activado, pero ninguna VLAN usa el DNS del router: elige en <a href=\"#vlans\">VLANs</a>.</div>"
fi
echo "<div class=\"stat-row\"><span class=\"muted\">Con bloqueo</span><b class=\"mono\">$(h "${E[adreces]:-—}")</b></div>"
echo "<div class=\"stat-row\"><span class=\"muted\">Sin bloqueo</span><b class=\"mono\">$(h "${E[adreces_sf]:-—}")</b></div>"
if [ "${C[bloqueig]}" = 1 ]; then
	echo "<div class=\"stat-row\"><span class=\"muted\">Dominios bloqueados</span><b>$(fnc_n "${c_n:-0}") <span class=\"muted\">· $(h "${c_msg:-sin compilar todavía}")</span></b></div>"
else
	echo "<div class=\"stat-row\"><span class=\"muted\">Bloqueo</span><b>Desactivado <span class=\"muted\">(solo DNS y nombres locales)</span></b></div>"
fi
echo "<div class=\"stat-row\"><span class=\"muted\">Nombres locales</span><b>${E[noms]:-0} <span class=\"muted\">(<a href=\"#noms\">ver</a>)</span></b></div>"
echo "<div class=\"stat-row\"><span class=\"muted\">Servidores de Internet</span><b class=\"mono\">$(h "${C[servidors]//,/, }")</b></div>"
echo "<div class=\"stat-row\"><span class=\"muted\">Cortafuegos del DNS</span><b>$([ "${E[tallafocs]}" = 1 ] && echo "Cargado <span class=\"muted\">(solo desde cada VLAN; nunca desde la WAN)</span>" || echo "<span class=\"muted\">sin cargar</span>")</b></div>"
echo "<div class=\"form-actions\">"
if [ "${C[actiu]}" = 1 ]; then
	fnc_boto desactivar "Desactivar" btn-danger
	fnc_boto aplicar "Aplicar (reiniciar el DNS)"
else
	fnc_boto activar "Activar DNS local" btn-primary
fi
echo "</div>"
echo "<p class=\"muted\">Al activarlo, el DHCP da a cada VLAN que lo usa la IP del router en esa VLAN como DNS (y el dominio <span class=\"mono\">$(h "${C[domini]}")</span>). Los equipos con IP fija: pon como DNS la puerta de enlace de su VLAN. Para probarlo desde un equipo: <span class=\"mono\">nslookup router.$(h "${C[domini]}")</span>.</p>"
echo "</div>"

######################################################################
###  Configuración
######################################################################
cat <<EOM
<div class="card" id="configuracio"><h3>Configuración</h3>
<form method="post" action="gestio_dns.cgi" id="form-dns" class="form-depen">
<input type="hidden" name="accio" value="desar">
<div class="form-grid">
  <label for="servidors">Servidores DNS de Internet</label>
  <input type="text" id="servidors" name="servidors" class="mono" maxlength="100" required value="$(h "${C[servidors]}")" placeholder="1.1.1.1,9.9.9.9">
  <div class="hint">De 1 a 4 IPv4 separadas por comas, a los que el router pregunta lo que no sabe (p. ej. Cloudflare <span class="mono">1.1.1.1</span>, Quad9 <span class="mono">9.9.9.9</span>). Puerto opcional con <span class="mono">#</span>.</div>
  <label for="domini">Dominio local</label>
  <input type="text" id="domini" name="domini" class="mono" maxlength="63" required value="$(h "${C[domini]}")" placeholder="lan">
  <div class="hint">Los equipos se llaman <span class="mono">&lt;nombre&gt;.$(h "${C[domini]}")</span> (el nombre de su reserva DHCP o el que da el propio equipo). Nunca se pregunta a Internet por él.</div>
  <label>Bloqueo de publicidad y malware</label>
  $(fnc_seg bloqueig "${C[bloqueig]}" 0 "Desactivado" 1 "Activado")
  <label data-si="bloqueig=1">Respuesta a lo bloqueado</label>
  <div data-si="bloqueig=1">$(fnc_seg resposta "${C[resposta]}" nxdomain "No existe (NXDOMAIN)" nul "0.0.0.0 (recomendado)")</div>
  <div class="hint" data-si="bloqueig=1">«0.0.0.0» hace que los anuncios fallen al momento; «No existe» es lo que contestaría un DNS sin ese nombre.</div>
  <label>Estadísticas</label>
  $(fnc_seg registre "${C[registre]}" 0 "No apuntar consultas" 1 "Apuntar consultas")
  <div class="hint">Para las estadísticas se apuntan las consultas (qué equipo pregunta por qué dominio) en <span class="mono">/var/log/dvelazquez/dns</span> (solo root, como mucho unos 8 MB: lo más antiguo se borra).</div>
</div>
<div class="form-actions"><button type="submit">Guardar$([ "${C[actiu]}" = 1 ] && echo " y aplicar")</button></div>
</form>
</div>
EOM

######################################################################
###  VLANs
######################################################################
echo "<div class=\"card\" id=\"vlans\"><h3>VLANs <span class=\"muted\">· quién usa el DNS del router</span></h3>"
if [ ${#VLANS[@]} -eq 0 ]; then
	echo "<p class=\"muted\">No hay ninguna VLAN. Crea una en <a href=\"../lan/lan_configurar_vlan.cgi\">LAN → VLANs</a>.</p>"
else
	echo "<form method=\"post\" action=\"gestio_dns.cgi\"><input type=\"hidden\" name=\"accio\" value=\"vlans\">"
	echo "<table><thead><tr><th>VLAN</th><th>Interfaz</th><th>DNS (IP del router)</th><th>Modo</th><th>Estado</th></tr></thead><tbody>"
	for l in "${VLANS[@]}"; do
		IFS='|' read -r iface ip nom mode inst creada <<< "$l"
		opts=""
		for o in bloqueig dns no; do
			case $o in bloqueig) t="DNS del router con bloqueo" ;; dns) t="DNS del router sin bloqueo" ;; no) t="No usa el DNS del router" ;; esac
			[ "$o" = "$mode" ] && sel=" selected" || sel=""
			opts+="<option value=\"$o\"$sel>$t</option>"
		done
		if [ "$inst" = - ]; then est="<span class=\"muted\">DNS de la página DHCP</span>"
		elif [ "${C[actiu]}" != 1 ]; then est="<span class=\"muted\">DNS local desactivado</span>"
		elif [ "$creada" != 1 ]; then est="<span class=\"badge badge-warn\">al reiniciar la LAN</span>"
		elif [ "$inst" = principal ] && [ "${C[bloqueig]}" = 1 ]; then est="<span class=\"badge badge-ok\">con bloqueo</span>"
		else est="<span class=\"badge badge-ok\">sin bloqueo</span>"; fi
		echo "<tr><td><b>$(h "$nom")</b></td><td class=\"mono\">$(h "$iface")</td><td class=\"mono\">$(h "$ip")</td><td><select name=\"m_${iface//./_}\" aria-label=\"Modo de $(h "$iface")\">$opts</select></td><td>$est</td></tr>"
	done
	echo "</tbody></table>"
	echo "<div class=\"form-actions\"><button type=\"submit\">Guardar VLANs</button></div></form>"
	echo "<p class=\"muted\">dnsmasq no filtra por equipo: las VLANs con bloqueo y las de sin bloqueo las atienden dos servidores distintos, cada uno solo en las IPs del router de sus VLANs. Desde una VLAN solo se puede preguntar a la IP del router en esa VLAN (y nunca desde la WAN). «No usa el DNS del router»: el DHCP reparte los DNS de su tarjeta en <a href=\"../lan/lan_dhcp.cgi\">LAN → Switch → DHCP</a>.</p>"
fi
echo "</div>"

######################################################################
###  Listas de bloqueo
######################################################################
echo "<div class=\"card\" id=\"llistes\"><div class=\"card-head\"><h3>Listas de bloqueo</h3>"
[ "${E[actualitzant]}" = 1 ] && echo "<span class=\"badge badge-warn\">Descargando...</span>"
echo "</div>"
[ "${C[bloqueig]}" != 1 ] && echo "<div class=\"msg-avis\">El bloqueo está desactivado (en <a href=\"#configuracio\">Configuración</a>): las listas se guardan pero no se usan.</div>"
echo "<form method=\"post\" action=\"gestio_dns.cgi\"><input type=\"hidden\" name=\"accio\" value=\"llistes\">"
echo "<table><thead><tr><th></th><th>Lista</th><th>Última descarga</th><th>Dominios</th><th>Estado</th></tr></thead><tbody>"
for l in "${LLISTES[@]}"; do
	IFS='|' read -r id nom url a tipus t_int res t_ok dom desc msg <<< "$l"
	if [ "$res" = ok ]; then est="<span class=\"badge badge-ok\">OK</span>"
	elif [ "$res" = error ]; then est="<span class=\"badge badge-err\">Error</span> <span class=\"muted\">$(h "$msg")</span>"
	elif [ "$a" = 1 ]; then est="<span class=\"muted\">pendiente de descargar</span>"
	else est="<span class=\"muted\">—</span>"; fi
	[ "$res" = ok ] && [ "${desc:-0}" -gt 0 ] 2>/dev/null && est+=" <span class=\"muted\">($(fnc_n "$desc") líneas descartadas)</span>"
	if [ "$tipus" = coneguda ]; then
		chk=""; [ "$a" = 1 ] && chk=" checked"
		sel="<input type=\"checkbox\" name=\"l_$(h "$id")\" value=\"1\"$chk aria-label=\"Usar $(h "$id")\">"
	else
		sel="<span class=\"chip\">propia</span>"
	fi
	echo "<tr><td>$sel</td><td><b>$(h "$nom")</b><br><span class=\"muted mono\">$(h "$url")</span></td><td>$(fnc_data "$t_ok")</td><td>$(fnc_n "${dom:-0}")</td><td>$est</td></tr>"
done
echo "</tbody></table>"
echo "<div class=\"form-actions\"><button type=\"submit\">Guardar listas</button></div></form>"
echo "<div class=\"form-actions\">"
fnc_boto actualitzar "Actualizar ahora"
echo "</div>"
if [ -n "$d_t" ]; then
	echo "<p class=\"muted\">Última actualización: $(fnc_data "$d_t") · ${d_ok:-0} correcta(s), ${d_ko:-0} con error. $([ -n "${E[proper]}" ] && echo "Próxima: $(fnc_data "${E[proper]}") (una vez al día).")</p>"
else
	echo "<p class=\"muted\">Las listas se descargan solas unos minutos después de activar el DNS local y luego una vez al día. Si una descarga falla, se sigue usando la anterior.</p>"
fi
# Listas propias
if [ ${#URLS[@]} -gt 0 ]; then
	echo "<table><thead><tr><th>Lista propia</th><th></th></tr></thead><tbody>"
	for u in "${URLS[@]}"; do
		echo "<tr><td class=\"mono\">$(h "$u")</td><td class=\"accions\"><form method=\"post\" action=\"gestio_dns.cgi\" class=\"form-inline\" data-confirm=\"¿Quitar esta lista?\"><input type=\"hidden\" name=\"accio\" value=\"url_esborrar\"><input type=\"hidden\" name=\"url\" value=\"$(h "$u")\"><button type=\"submit\" class=\"btn-sm btn-danger\">Quitar</button></form></td></tr>"
	done
	echo "</tbody></table>"
fi
cat <<EOM
<form method="post" action="gestio_dns.cgi">
<input type="hidden" name="accio" value="url_afegir">
<div class="form-grid">
  <label for="url">Añadir una lista (URL)</label>
  <input type="url" id="url" name="url" class="mono" maxlength="300" required placeholder="https://ejemplo.org/lista.txt">
  <div class="hint">Solo HTTPS. Formatos: archivo hosts (<span class="mono">0.0.0.0 dominio</span>), un dominio por línea, <span class="mono">*.dominio</span> o <span class="mono">||dominio^</span>. Cada línea se comprueba: lo que no es un dominio se descarta. Como mucho 40 MB y 1,5 millones de dominios por lista.</div>
</div>
<div class="form-actions"><button type="submit">Añadir lista</button></div>
</form>
</div>
EOM

######################################################################
###  Permitidos y bloqueados propios
######################################################################
echo "<div class=\"card\" id=\"propis\"><h3>Permitidos y bloqueados</h3>"
echo "<div class=\"dns-dues\"><div><h4>Permitidos <span class=\"muted\">(ganan a las listas)</span></h4>"
if [ ${#PERM[@]} -eq 0 ]; then echo "<p class=\"muted\">Ninguno.</p>"; else
	echo "<table><tbody>"
	for d in "${PERM[@]}"; do echo "<tr><td class=\"mono\">$(h "$d")</td><td class=\"accions\">$(fnc_boto_domini treure "$d" Quitar btn-danger)</td></tr>"; done
	echo "</tbody></table>"
fi
echo "</div><div><h4>Bloqueados <span class=\"muted\">(con sus subdominios)</span></h4>"
if [ ${#BLOQ[@]} -eq 0 ]; then echo "<p class=\"muted\">Ninguno.</p>"; else
	echo "<table><tbody>"
	for d in "${BLOQ[@]}"; do echo "<tr><td class=\"mono\">$(h "$d")</td><td class=\"accions\">$(fnc_boto_domini treure "$d" Quitar btn-danger)</td></tr>"; done
	echo "</tbody></table>"
fi
echo "</div></div>"
cat <<EOM
<form method="post" action="gestio_dns.cgi">
<div class="form-grid">
  <label for="domini-propi">Dominio</label>
  <input type="text" id="domini-propi" name="domini" class="mono" maxlength="253" required placeholder="ads.ejemplo.com">
  <div class="hint">Un dominio incluye sus subdominios. Un dominio permitido se quita de las listas de bloqueo (sus subdominios bloqueados siguen bloqueados); si una lista bloquea <span class="mono">ejemplo.com</span>, permitir <span class="mono">cdn.ejemplo.com</span> deja pasar solo ese.</div>
</div>
<div class="form-actions"><button type="submit" name="accio" value="permetre">Permitir</button> <button type="submit" name="accio" value="bloquejar" class="btn-danger">Bloquear</button></div>
</form>
</div>
EOM

######################################################################
###  Estadísticas
######################################################################
echo "<div class=\"card\" id=\"estadistiques\"><div class=\"card-head\"><h3>Estadísticas</h3><a class=\"btn btn-sm\" href=\"gestio_dns.cgi#estadistiques\">Actualizar</a></div>"
if [ "${S[registre]}" != 1 ]; then
	echo "<p class=\"muted\">No se apuntan las consultas (en <a href=\"#configuracio\">Configuración</a> → Estadísticas).</p>"
else
	q=${S[consultes]:-0}; b=${S[bloquejades]:-0}
	pct=0; [ "$q" -gt 0 ] 2>/dev/null && pct=$((b * 100 / q))
	cat <<EOM
<div class="srv-resum">
  <div class="srv-tile srv-tile-ok"><span class="srv-n">$(fnc_n "$q")</span><span>Consultas</span></div>
  <div class="srv-tile srv-tile-err"><span class="srv-n">$(fnc_n "$b")</span><span>Bloqueadas ($pct %)</span></div>
  <div class="srv-tile srv-tile-off"><span class="srv-n">$(fnc_n "${S[cache]:-0}")</span><span>Desde la caché</span></div>
  <div class="srv-tile srv-tile-off"><span class="srv-n">$(fnc_n "${S[locals]:-0}")</span><span>Nombres locales</span></div>
</div>
EOM
	[ -n "${S[des_de]}" ] && echo "<p class=\"muted\">Desde $(h "${S[des_de]}") (lo que cabe en el registro).</p>"
	echo "<div class=\"dns-dues\"><div><h4>Dominios más bloqueados</h4>"
	if [ ${#TOP[@]} -eq 0 ]; then echo "<p class=\"muted\">Ninguno todavía.</p>"; else
		echo "<table><thead><tr><th>Dominio</th><th>Veces</th><th></th></tr></thead><tbody>"
		for t in "${TOP[@]}"; do
			IFS='|' read -r d n <<< "$t"
			echo "<tr><td class=\"mono\">$(h "$d")</td><td>$(fnc_n "$n")</td><td class=\"accions\">$(fnc_boto_domini permetre "$d" Permitir "" estadistiques)</td></tr>"
		done
		echo "</tbody></table>"
	fi
	echo "</div><div><h4>Equipos que más preguntan</h4>"
	if [ ${#CLIENTS[@]} -eq 0 ]; then echo "<p class=\"muted\">Ninguno todavía.</p>"; else
		echo "<table><thead><tr><th>Equipo</th><th>Consultas</th></tr></thead><tbody>"
		for t in "${CLIENTS[@]}"; do
			IFS='|' read -r ip n <<< "$t"
			echo "<tr><td><span class=\"mono\">$(h "$ip")</span>$([ -n "${NOM_IP[$ip]}" ] && echo " <span class=\"muted\">$(h "${NOM_IP[$ip]}")</span>")</td><td>$(fnc_n "$n")</td></tr>"
		done
		echo "</tbody></table>"
	fi
	echo "</div></div>"
	echo "<div class=\"form-actions\">$(fnc_boto buidar "Vaciar estadísticas" btn-danger "¿Borrar el registro de consultas?")</div>"
fi
echo "</div>"

######################################################################
###  Nombres locales
######################################################################
echo "<div class=\"card\" id=\"noms\"><h3>Nombres locales</h3>"
if [ ${#NOMS[@]} -eq 0 ]; then
	echo "<p class=\"muted\">Ninguno todavía: salen el router, las <a href=\"../lan/lan_dhcp.cgi#reserves\">reservas DHCP</a> con nombre y los equipos que piden IP por DHCP diciendo su nombre.</p>"
else
	echo "<table><thead><tr><th>Nombre</th><th>IP</th></tr></thead><tbody>"
	for n in "${NOMS[@]}"; do
		IFS='|' read -r ip nom <<< "$n"
		echo "<tr><td class=\"mono\"><b>$(h "$nom")</b></td><td class=\"mono\">$(h "$ip")</td></tr>"
	done
	echo "</tbody></table>"
	echo "<p class=\"muted\">El router contesta en cada VLAN con su propia IP (<span class=\"mono\">router.$(h "${C[domini]}")</span>). Un nombre de reserva DHCP gana al que dice el equipo.</p>"
fi
echo "</div>"

fnc_web_peu
