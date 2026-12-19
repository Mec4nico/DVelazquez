#!/bin/bash

# Firewall → Conexiones: mapa de las IPs que hacen peticiones al router (o a
# través de él), con sus intentos y puertos, y listas de direcciones para
# bloquearlas o marcarlas de confianza (al estilo de las «address lists")

source ../../scripts/utils/web_lan

ERROR=""
MISSATGE=""
REGEX_ADRECA='^[0-9]{1,3}(\.[0-9]{1,3}){3}(/[0-9]{1,2})?$'

h() { fnc_web_html "$1"; }

# Texto para la URL o para el CLI (%XX de cada byte: el CLI separa por espacios)
fnc_url() {
	printf '%s' "$1" | head -c 900 | od -An -v -tx1 | tr -d ' \n' | sed 's/../%&/g'
}

fnc_resposta() {
	local m e
	m=$(grep -v '^Error' <<< "$1" | grep -v '^\s*$')
	e=$(grep '^Error' <<< "$1")
	fnc_web_redirigeix "firewall_ips.cgi?m=$(fnc_url "$m")&e=$(fnc_url "$e")${2:+&$2}${3:+#$3}"
}

fnc_ip2n() {
	local IFS=.
	# shellcheck disable=SC2086
	set -- $1
	echo $((($1 << 24) + ($2 << 16) + ($3 << 8) + $4))
}

# ¿La IP $2 está dentro de la dirección (IP o red) $1?
fnc_dins() {
	local p=32 n0 n
	[[ "$1" == */* ]] && p=${1#*/}
	[[ "$p" =~ ^[0-9]+$ ]] && [ "$p" -le 32 ] || return 1
	n0=$(fnc_ip2n "${1%/*}"); n=$(fnc_ip2n "$2")
	[ $(((n0 ^ n) >> (32 - p))) -eq 0 ]
}

# El panel no deja bloquear la IP desde la que se está usando
fnc_es_meva() {
	[[ "$REMOTE_ADDR" =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}$ ]] && [[ "$1" =~ $REGEX_ADRECA ]] && fnc_dins "$1" "$REMOTE_ADDR"
}

ERR_MEVA="Error: es la IP desde la que usas el panel ($REMOTE_ADDR): te quedarías fuera. Si de verdad quieres bloquearla, hazlo desde otro equipo."

# Bloquea o marca de confianza una IP. $1 dirección, $2 op (b<segundos> o conf), $3 comentario
fnc_rapid() {
	local a="$1" op="$2" com
	com=$(fnc_url "$3")
	case "$op" in
	conf) fnc_dvelazquez firewall llista afegir "adreca=$a" llista=confianca "comentari=$com" ;;
	b0 | b3600 | b86400 | b604800)
		if fnc_es_meva "$a"; then echo "$ERR_MEVA"; return; fi
		fnc_dvelazquez firewall llista afegir "adreca=$a" llista=bloqueig "durada=${op#b}" "comentari=$com" ;;
	*) echo "Error: acción no válida" ;;
	esac
}

if [ "$REQUEST_METHOD" = "POST" ]; then
	fnc_web_llegir_post
	if ! fnc_web_mateix_origen; then
		ERROR="Petición rechazada: origen no válido."
	else
		camp() { fnc_web_camp "$1" | tr -d '[:space:]'; }
		accio=$(fnc_web_camp accio)
		adreca=$(camp adreca)
		[[ "$adreca" =~ $REGEX_ADRECA ]] || adreca=""
		case "$accio" in
		aplicar)
			fnc_resposta "$(fnc_dvelazquez firewall aplicar)" "" ;;
		# Encender / apagar el firewall entero (activar / desactivar a secas son de una entrada de la lista)
		fw_activar | fw_desactivar)
			fnc_resposta "$(fnc_dvelazquez firewall "${accio#fw_}")" "" ;;
		oblidar)
			fnc_resposta "$(fnc_dvelazquez firewall oblidar)" "" grafo ;;
		rapid)
			fnc_resposta "$(fnc_rapid "${adreca:-x}" "$(camp op)" "$(fnc_web_camp comentari)")" "" "$(camp torna)" ;;
		massiu)
			op=$(camp op); r=""; n=0
			while IFS= read -r ip; do
				[[ "$ip" =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}$ ]] || continue
				n=$((n + 1)); [ "$n" -le 200 ] || break
				r+="$(fnc_rapid "$ip" "$op" "Desde Conexiones (selección)")"$'\n'
			done < <(tr '&' '\n' <<< "$POST_DATA" | sed -n 's/^ip=//p')
			[ -n "$r" ] || r="Error: no has marcado ninguna IP"
			fnc_resposta "$r" "" ips ;;
		afegir)
			llista=$(camp llista); durada=$(camp durada)
			if [ "$llista" != confianca ] && fnc_es_meva "$adreca"; then
				fnc_resposta "$ERR_MEVA" "" afegir
			fi
			r=$(fnc_dvelazquez firewall llista afegir "adreca=${adreca:-x}" "llista=$llista" \
				"abast=$(camp abast)" "durada=${durada:-0}" "comentari=$(fnc_url "$(fnc_web_camp comentari)")")
			if grep -q '^OK' <<< "$r"; then fnc_resposta "$r" "" llistes; else fnc_resposta "$r" "nou=1" afegir; fi ;;
		editar)
			llista=$(camp llista)
			if [ "$llista" != confianca ] && fnc_es_meva "$adreca"; then
				fnc_resposta "$ERR_MEVA" "" llistes
			fi
			r=$(fnc_dvelazquez firewall llista modificar "${adreca:-x}" "llista=$llista" "abast=$(camp abast)" \
				"comentari=$(fnc_url "$(fnc_web_camp comentari)")")
			if grep -q '^OK' <<< "$r"; then fnc_resposta "$r" "" llistes; else fnc_resposta "$r" "editar=$adreca" afegir; fi ;;
		esborrar | permanent)
			fnc_resposta "$(fnc_dvelazquez firewall llista "$accio" "${adreca:-x}")" "" llistes ;;
		activar | desactivar)
			if [ "$accio" = activar ] && fnc_es_meva "$adreca" && [ "$(camp llista)" != confianca ]; then
				fnc_resposta "$ERR_MEVA" "" llistes
			fi
			fnc_resposta "$(fnc_dvelazquez firewall llista actiu "${adreca:-x}" "$([ "$accio" = activar ] && echo 1 || echo 0)")" "" llistes ;;
		auto)
			fnc_resposta "$(fnc_dvelazquez firewall auto guardar "actiu=$(camp actiu)" "limit=$(camp limit)" "temps=$(camp temps)")" "" auto ;;
		*) ERROR="Acción desconocida." ;;
		esac
	fi
fi

[ -z "$ERROR" ] && ERROR=$(fnc_web_get e)
MISSATGE=$(fnc_web_get m)

######################################################################
###  Datos
######################################################################
declare -A E=() A=()
while IFS='|' read -r k v; do [ -n "$k" ] && E[$k]=$v; done < <(fnc_dvelazquez firewall estat)
while IFS='|' read -r k v; do [ -n "$k" ] && A[$k]=$v; done < <(fnc_dvelazquez firewall auto mostrar)
mapfile -t VISTES < <(fnc_dvelazquez firewall vistes | grep -E '^[0-9.]+\|[0-9]+\|' | head -n 2000)
mapfile -t LLISTES < <(fnc_dvelazquez firewall llistes | grep -E '^(fixa|temp|auto)\|')
ARA=$(date +%s)
EDITAR=$(fnc_web_get editar); [[ "$EDITAR" =~ $REGEX_ADRECA ]] || EDITAR=""
NOU=$(fnc_web_get nou)

# Direcciones exactas de las listas (para ofrecer «Quitar» desde el mapa o la tabla)
declare -A A_LLISTA=()
for l in "${LLISTES[@]}"; do
	IFS='|' read -r orig llista adr _ <<< "$l"
	A_LLISTA[$adr]="$orig|$llista"
done

# Totales
n_ips=${#VISTES[@]}; n_inet=0; n_int=0
for v in "${VISTES[@]}"; do
	IFS='|' read -r _ t _ _ _ tip _ <<< "$v"
	n_int=$((n_int + t)); [ "$tip" = inet ] && n_inet=$((n_inet + 1))
done
n_bloq=0; n_desc=0; n_auto=0; n_conf=0
for l in "${LLISTES[@]}"; do
	IFS='|' read -r orig llista _ _ _ actiu _ paq _ <<< "$l"
	[ "$actiu" = 1 ] || continue
	if [ "$llista" = confianca ]; then n_conf=$((n_conf + 1)); else n_bloq=$((n_bloq + 1)); fi
	[ "$orig" = auto ] && n_auto=$((n_auto + 1))
	n_desc=$((n_desc + paq))
done

fnc_fa() {
	local s="$1"
	if [ "$s" -lt 60 ]; then echo "hace ${s} s"
	elif [ "$s" -lt 3600 ]; then echo "hace $((s / 60)) min"
	else echo "hace $((s / 3600)) h"
	fi
}

fnc_en() {
	local s=$(($1 - ARA))
	[ "$s" -lt 0 ] && s=0
	if [ "$s" -lt 3600 ]; then echo "en $(((s + 59) / 60)) min"
	elif [ "$s" -lt 172800 ]; then echo "en $(((s + 1800) / 3600)) h"
	else echo "en $(((s + 43200) / 86400)) días"
	fi
}

fnc_n() { printf "%'d" "$1" 2>/dev/null || echo "$1"; }

fnc_servei() {
	case "$1" in
	6/22) echo SSH ;; 6/23) echo Telnet ;; 6/80 | 6/8080) echo HTTP ;; 6/443 | 17/443) echo HTTPS ;;
	*/53) echo DNS ;; 17/67) echo DHCP ;; 17/69) echo TFTP ;; 17/123) echo NTP ;; 6/445) echo SMB ;;
	6/3389) echo RDP ;; 6/5900) echo VNC ;; 17/51820) echo WireGuard ;; 6/1234) echo "Servicio DVelázquez" ;;
	6/25) echo SMTP ;; 6/21) echo FTP ;; 17/161) echo SNMP ;; 6/3306) echo MySQL ;; 17/5060 | 6/5060) echo SIP ;;
	17/1900) echo SSDP ;; 17/5353) echo mDNS ;; 17/137 | 17/138 | 6/139) echo NetBIOS ;; 1/0) echo Ping ;;
	esac
}

fnc_port_txt() {
	local pr=${1%/*} po=${1#*/} s
	s=$(fnc_servei "$1")
	case "$pr" in
	6) echo "$po/tcp${s:+ · $s}" ;;
	17) echo "$po/udp${s:+ · $s}" ;;
	1) echo "ICMP${s:+ · $s}" ;;
	*) echo "protocolo $pr" ;;
	esac
}

fnc_estat_badge() {
	case "$1" in
	bloqueig) echo "<span class=\"badge badge-err\">Bloqueada</span>" ;;
	auto) echo "<span class=\"badge badge-err\" title=\"Bloqueo automático: demasiadas conexiones por minuto\">Bloqueada (auto)</span>" ;;
	confianca) echo "<span class=\"badge badge-ok\">De confianza</span>" ;;
	*) echo "<span class=\"muted\">—</span>" ;;
	esac
}

# Control segmentado de 2 o más opciones: $1 nombre, $2 valor actual, y parejas valor texto
fnc_segn() {
	local nom="$1" actual="$2" i=0 c
	shift 2
	echo -n "<div class=\"seg\">"
	while [ $# -ge 2 ]; do
		c=""; [ "$1" = "$actual" ] && c=" checked"
		echo -n "<input type=\"radio\" id=\"$nom-$i\" name=\"$nom\" value=\"$1\"$c><label class=\"seg-on\" for=\"$nom-$i\">$2</label>"
		shift 2; i=$((i + 1))
	done
	echo "</div>"
}

fnc_select() {
	local nom="$1" actual="$2" s trobat=0
	shift 2
	echo -n "<select name=\"$nom\" id=\"$nom\">"
	while [ $# -ge 2 ]; do
		s=""; [ "$1" = "$actual" ] && { s=" selected"; trobat=1; }
		echo -n "<option value=\"$1\"$s>$2</option>"
		shift 2
	done
	# Un valor puesto a mano (CLI) que no está en la lista
	[ "$trobat" = 0 ] && [[ "$actual" =~ ^[0-9]+$ ]] && echo -n "<option value=\"$actual\" selected>$actual segundos</option>"
	echo "</select>"
}

######################################################################
###  Página
######################################################################
fnc_web_capcalera "Firewall · Conexiones"
fnc_web_titol "Firewall · Conexiones" "Quién está haciendo peticiones al router (o a través de él) en la última hora, y listas para bloquear direcciones o marcarlas de confianza."

[ -n "$ERROR" ] && while IFS= read -r l; do [ -n "$l" ] && fnc_web_error "$l"; done <<< "$ERROR"
[ -n "$MISSATGE" ] && while IFS= read -r l; do [ -n "$l" ] && fnc_web_ok "$l"; done <<< "$MISSATGE"
APAGAT=0; [ "${E[actiu]}" = 0 ] && APAGAT=1

if [ "${E[instalat]}" != 1 ]; then
	fnc_web_error "Falta nftables (paquete nftables): instálalo o vuelve a ejecutar el instalador de DVelázquez."
	fnc_web_peu
	exit 0
fi

if [ "$APAGAT" = 1 ]; then
	cat << EOM
<div class="card"><div class="card-head"><h3>Firewall desactivado</h3><span class="badge badge-off">Inactivo</span></div>
<p>El router deja pasar todo, como un Linux sin cortafuegos: no se aplican las listas ni el bloqueo automático, y no se apunta quién se conecta. Puedes preparar las listas igualmente: se aplicarán al activarlo.</p>
<form method="post"><input type="hidden" name="accio" value="fw_activar"><button type="submit">Activar firewall</button></form></div>
EOM
elif [ "${E[taula]}" != 1 ]; then
	cat << EOM
<div class="card"><div class="card-head"><h3>Cortafuegos sin cargar</h3><span class="badge badge-warn">Sin cargar</span></div>
<p>La tabla <span class="mono">inet dvelazquez</span> no está en el kernel: no se están mirando las conexiones ni se aplican las listas. Normalmente se carga sola al encender el router.</p>
<form method="post"><input type="hidden" name="accio" value="aplicar"><button type="submit">Cargar el cortafuegos</button></form></div>
EOM
	fnc_web_peu
	exit 0
fi

if [ "$APAGAT" != 1 ]; then
# Resumen
cat << EOM
<div class="fw-tiles">
  <div class="fw-tile"><span class="stat-label">IPs vistas</span><b>$(fnc_n "$n_ips")</b><span class="muted">en la última hora</span></div>
  <div class="fw-tile"><span class="stat-label">Desde Internet</span><b>$(fnc_n "$n_inet")</b><span class="muted">IPs que llegan por la WAN</span></div>
  <div class="fw-tile"><span class="stat-label">Intentos de conexión</span><b>$(fnc_n "$n_int")</b><span class="muted">conexiones nuevas</span></div>
  <div class="fw-tile"><span class="stat-label">Bloqueadas</span><b>$(fnc_n "$n_bloq")</b><span class="muted">$n_auto automáticas · $n_conf de confianza</span></div>
  <div class="fw-tile"><span class="stat-label">Paquetes descartados</span><b>$(fnc_n "$n_desc")</b><span class="muted">por las listas</span></div>
</div>
EOM

######################################################################
###  Mapa (grafo)
######################################################################
cat << EOM
<div class="card" id="grafo"><div class="card-head"><h3>Mapa de conexiones</h3>
<form method="post" class="form-inline" data-confirm="¿Vaciar la lista de IPs vistas? Las listas de bloqueo no cambian."><input type="hidden" name="accio" value="oblidar"><button type="submit" class="btn btn-sm">Vaciar IPs vistas</button></form></div>
<div class="fw-filtres" id="fw-filtres">
  <label>Origen $(fnc_segn f_origen tot tot Todas inet Internet lan LAN vpn VPN)</label>
  <label>Ventana $(fnc_segn f_finestra 3600 300 "5 min" 900 "15 min" 3600 "1 h")</label>
  <label>Mostrar $(fnc_segn f_top 40 20 20 40 40 100 100)</label>
  <label class="fw-viu"><input type="checkbox" id="f_viu"> Actualizar cada 10 s</label>
</div>
<div class="fw-mapa">
  <div class="fw-svg" id="fw-svg"><p class="muted">El mapa necesita JavaScript; la misma información está en la tabla de abajo.</p></div>
  <aside class="fw-lateral">
    <div id="fw-detall" class="fw-detall"><p class="muted">Pasa el ratón por una IP para ver sus datos; haz clic para bloquearla o marcarla de confianza.</p></div>
    <h4>Puertos más pedidos</h4>
    <div id="fw-ports" class="fw-ports"></div>
  </aside>
</div>
<div class="fw-llegenda">
  <span><i class="fw-pt fw-c-inet"></i>Internet</span><span><i class="fw-pt fw-c-lan"></i>LAN (VLANs)</span><span><i class="fw-pt fw-c-vpn"></i>VPN</span>
  <span><i class="fw-pt fw-c-bloq">✕</i>Bloqueada</span><span><i class="fw-pt fw-c-conf">✓</i>De confianza</span>
  <span class="muted">El tamaño de cada punto y el grosor de su línea = intentos de conexión</span>
</div>
</div>
<form method="post" id="fw-accio" hidden><input type="hidden" name="accio" value="rapid"><input type="hidden" name="adreca"><input type="hidden" name="op"><input type="hidden" name="comentari"><input type="hidden" name="torna" value="grafo"></form>
<form method="post" id="fw-accio-treu" hidden><input type="hidden" name="accio" value="esborrar"><input type="hidden" name="adreca"></form>
EOM

# Datos para el mapa: ip|intentos|al_router|a_traves|zona|tipo|interfaz|puertos|hace|estado|nombre|en_lista
echo "<script type=\"text/plain\" id=\"fw-dades\">"
for v in "${VISTES[@]}"; do
	ip=${v%%|*}
	echo "$v|${A_LLISTA[$ip]%%|*}"
done | tr -d '<>&"'
echo "</script>"
echo "<script type=\"text/plain\" id=\"fw-meva\">$(h "$REMOTE_ADDR")</script>"

######################################################################
###  Tabla de IPs
######################################################################
echo "<div class=\"card\" id=\"ips\"><div class=\"card-head\"><h3>IPs que hacen peticiones</h3><input type=\"search\" id=\"fw-cerca\" placeholder=\"Buscar IP, nombre o puerto\" class=\"fw-cerca\"></div>"
if [ "$n_ips" = 0 ]; then
	echo "<p class=\"muted\">Todavía no se ha visto ninguna conexión nueva en la última hora.</p>"
else
	cat << EOM
<form method="post" id="fw-massiu" class="fw-massiu"><input type="hidden" name="accio" value="massiu">
<span class="muted" id="fw-nsel">Marca varias IPs para:</span>
<button type="submit" name="op" value="b3600" class="btn btn-sm btn-danger">Bloquear 1 h</button>
<button type="submit" name="op" value="b86400" class="btn btn-sm btn-danger">Bloquear 1 día</button>
<button type="submit" name="op" value="b0" class="btn btn-sm btn-danger">Bloquear siempre</button>
<button type="submit" name="op" value="conf" class="btn btn-sm">De confianza</button>
</form>
<div class="taula-scroll"><table class="fw-taula" id="fw-taula"><thead><tr>
<th class="fw-chk"><input type="checkbox" id="fw-tots" title="Marcar todas las visibles" aria-label="Marcar todas"></th>
<th data-ordre="text">IP</th><th data-ordre="text">Origen</th><th data-ordre="num" class="num">Intentos</th>
<th>Al router · a través</th><th>Puertos más pedidos</th><th data-ordre="num">Última vez</th><th data-ordre="text">Estado</th><th></th>
</tr></thead><tbody>
EOM
	max=1
	IFS='|' read -r _ max _ <<< "${VISTES[0]}"
	[ "$max" -gt 0 ] 2>/dev/null || max=1
	for v in "${VISTES[@]:0:500}"; do
		IFS='|' read -r ip tot rt pa zona tip ifc ports fa estat nom <<< "$v"
		chips=""; ptxt=""
		IFS=',' read -r -a pl <<< "$ports"
		for p in "${pl[@]:0:4}"; do
			k=${p%:*}; c=${p##*:}
			chips+="<span class=\"chip\" title=\"$(h "$c") intentos\">$(h "$(fnc_port_txt "$k")")</span>"
			ptxt+="${k#*/} "
		done
		[ "${#pl[@]}" -gt 4 ] && chips+="<span class=\"muted\">+$(( ${#pl[@]} - 4 ))</span>"
		meva=""; [ "$ip" = "$REMOTE_ADDR" ] && meva=" <span class=\"chip chip-t\" title=\"Desde esta IP estás usando el panel\">tú</span>"
		com="Desde Conexiones: $tot intentos${ptxt:+, puertos ${ptxt% }}"
		com=${com:0:80}
		echo "<tr data-tipus=\"$(h "$tip")\" data-fa=\"$(h "$fa")\" data-ip=\"$(h "$ip")\">"
		echo "<td class=\"fw-chk\"><input type=\"checkbox\" name=\"ip\" value=\"$(h "$ip")\" form=\"fw-massiu\" aria-label=\"Marcar $(h "$ip")\"></td>"
		echo "<td data-v=\"$(h "$ip")\"><b class=\"mono\">$(h "$ip")</b>$meva${nom:+<div class=\"muted\">$(h "$nom")</div>}</td>"
		echo "<td><span class=\"fw-pt fw-c-$(h "$tip")\"></span>$(h "$zona")</td>"
		echo "<td class=\"num\" data-v=\"$(h "$tot")\"><div class=\"fw-barra\"><span style=\"width:$(( tot * 100 / max ))%\"></span></div><b>$(fnc_n "$tot")</b></td>"
		echo "<td class=\"mono muted\">$(fnc_n "$rt") · $(fnc_n "$pa")</td>"
		echo "<td>$chips</td>"
		echo "<td data-v=\"$(h "$fa")\" class=\"muted\">$(fnc_fa "$fa")</td>"
		echo "<td data-v=\"$(h "$estat")\">$(fnc_estat_badge "$estat")</td>"
		echo "<td class=\"accions\">"
		if [ "$estat" = "-" ]; then
			cat << EOM
<details class="fw-menu"><summary class="btn btn-sm">Acciones</summary><form method="post"><input type="hidden" name="accio" value="rapid"><input type="hidden" name="adreca" value="$(h "$ip")"><input type="hidden" name="comentari" value="$(h "$com")"><input type="hidden" name="torna" value="ips">
<button type="submit" name="op" value="b3600" class="btn btn-sm btn-danger">Bloquear 1 h</button><button type="submit" name="op" value="b86400" class="btn btn-sm btn-danger">Bloquear 1 día</button><button type="submit" name="op" value="b604800" class="btn btn-sm btn-danger">Bloquear 1 semana</button><button type="submit" name="op" value="b0" class="btn btn-sm btn-danger">Bloquear siempre</button><button type="submit" name="op" value="conf" class="btn btn-sm">Marcar de confianza</button></form></details>
EOM
		elif [ -n "${A_LLISTA[$ip]}" ]; then
			echo "<form method=\"post\" class=\"form-inline\"><input type=\"hidden\" name=\"accio\" value=\"esborrar\"><input type=\"hidden\" name=\"adreca\" value=\"$(h "$ip")\"><button type=\"submit\" class=\"btn btn-sm\">Quitar de la lista</button></form>"
		else
			echo "<a class=\"btn btn-sm\" href=\"#llistes\" title=\"Está dentro de una red de las listas\">Ver en las listas</a>"
		fi
		echo "</td></tr>"
	done
	echo "</tbody></table></div>"
	[ "$n_ips" -gt 500 ] && echo "<p class=\"muted\">Se muestran las 500 IPs con más intentos de $n_ips.</p>"
	echo "<p class=\"muted\">«Intentos» cuenta las conexiones nuevas (también las que se han descartado) desde que la IP apareció; una IP se olvida tras una hora sin conectar. «Al router» son peticiones al propio router (web, DNS, VPN...); «a través», conexiones que lo cruzan (de la LAN a Internet o redirecciones de puertos).</p>"
fi
echo "</div>"

fi

######################################################################
###  Listas de direcciones
######################################################################
cat << EOM
<div class="card" id="llistes"><div class="card-head"><h3>Listas de direcciones</h3>
<a class="btn btn-sm btn-primary" href="firewall_ips.cgi?nou=1#afegir">+ Añadir dirección</a></div>
<div class="fw-filtres">$(fnc_segn f_llista tot tot "Todas" bloqueig "Bloqueo" confianca "Confianza" auto "Automáticas")</div>
EOM
if [ "${#LLISTES[@]}" = 0 ]; then
	echo "<p class=\"muted\">No hay ninguna dirección en las listas. Bloquea IPs desde el mapa o la tabla de arriba, o añádelas a mano.</p>"
else
	echo "<div class=\"taula-scroll\"><table class=\"fw-taula\" id=\"fw-llistes\"><thead><tr><th>Dirección</th><th>Lista</th><th>Alcance</th><th>Caduca</th><th class=\"num\">Descartados</th><th>Comentario</th><th>Creada</th><th>Estado</th><th></th></tr></thead><tbody>"
	for l in "${LLISTES[@]}"; do
		IFS='|' read -r orig llista adr abast caduca actiu creada paq com <<< "$l"
		filtre=$llista; [ "$orig" = auto ] && filtre=auto
		echo "<tr data-llista=\"$filtre\"$([ "$actiu" = 1 ] || echo ' class="fw-off"')>"
		echo "<td><b class=\"mono\">$(h "$adr")</b></td>"
		if [ "$llista" = confianca ]; then
			echo "<td><span class=\"fw-pt fw-c-conf\">✓</span>Confianza</td><td class=\"muted\">nunca se bloquea</td>"
		else
			echo "<td><span class=\"fw-pt fw-c-bloq\">✕</span>Bloqueo$([ "$orig" = auto ] && echo " <span class=\"chip\">auto</span>")</td>"
			echo "<td>$([ "$abast" = tot ] && echo "En los dos sentidos" || echo "Lo que viene de ella")</td>"
		fi
		if [ "$orig" = fixa ]; then echo "<td class=\"muted\">Permanente</td>"; else echo "<td>$(fnc_en "$caduca")</td>"; fi
		if [ "$llista" = confianca ]; then echo "<td class=\"num muted\">—</td>"; else echo "<td class=\"num mono\">$(fnc_n "$paq")</td>"; fi
		echo "<td>$(h "$com")</td>"
		echo "<td class=\"muted\">$(date -d "@$creada" '+%d/%m %H:%M' 2>/dev/null)</td>"
		if [ "$actiu" = 1 ]; then echo "<td><span class=\"badge badge-ok\">Activa</span></td>"; else echo "<td><span class=\"badge badge-off\">Desactivada</span></td>"; fi
		echo "<td class=\"accions\"><form method=\"post\" class=\"form-inline\"><input type=\"hidden\" name=\"adreca\" value=\"$(h "$adr")\"><input type=\"hidden\" name=\"llista\" value=\"$(h "$llista")\">"
		[ "$orig" != auto ] && echo "<a class=\"btn btn-sm\" href=\"firewall_ips.cgi?editar=$(h "$adr")#afegir\">Editar</a>"
		if [ "$orig" = fixa ]; then
			if [ "$actiu" = 1 ]; then echo "<button type=\"submit\" name=\"accio\" value=\"desactivar\" class=\"btn btn-sm\">Desactivar</button>"
			else echo "<button type=\"submit\" name=\"accio\" value=\"activar\" class=\"btn btn-sm btn-primary\">Activar</button>"; fi
		else
			echo "<button type=\"submit\" name=\"accio\" value=\"permanent\" class=\"btn btn-sm\" title=\"Que no caduque y se guarde con Guardar Config\">Hacer permanente</button>"
		fi
		echo "<button type=\"submit\" name=\"accio\" value=\"esborrar\" class=\"btn btn-sm btn-danger\">Quitar</button></form></td></tr>"
	done
	echo "</tbody></table></div>"
fi
echo "<p class=\"muted\">Las permanentes se guardan con «Guardar Config» y viajan en el paquete del TFTP. Las temporales y las automáticas viven en el kernel hasta que caducan (o hasta reiniciar el router). <b>De confianza</b> gana siempre: nunca se bloquea, ni a mano ni de forma automática.</p>"
echo "</div>"

######################################################################
###  Añadir / editar
######################################################################
F_ADR=""; F_LLISTA=bloqueig; F_ABAST=entrada; F_COM=""; F_ORIG=""
if [ -n "$EDITAR" ]; then
	for l in "${LLISTES[@]}"; do
		IFS='|' read -r orig llista adr abast _ _ _ _ com <<< "$l"
		[ "$adr" = "$EDITAR" ] || continue
		F_ADR=$adr; F_LLISTA=$llista; F_ABAST=$abast; F_COM=$com; F_ORIG=$orig
	done
	[ -n "$F_ADR" ] && [ "$F_ORIG" != auto ] || EDITAR=""
fi
if [ -n "$EDITAR" ] || [ "$NOU" = 1 ] || [ "${#LLISTES[@]}" = 0 ]; then
	echo "<div class=\"card\" id=\"afegir\"><div class=\"card-head\"><h3>$([ -n "$EDITAR" ] && echo "Editar $(h "$EDITAR")" || echo "Añadir una dirección")</h3>"
	[ -n "$EDITAR" ] || [ "$NOU" = 1 ] && echo "<a class=\"btn btn-sm\" href=\"firewall_ips.cgi#llistes\">Cancelar</a>"
	echo "</div><form method=\"post\" class=\"form-depen\"><input type=\"hidden\" name=\"accio\" value=\"$([ -n "$EDITAR" ] && echo editar || echo afegir)\"><div class=\"form-grid\">"
	if [ -n "$EDITAR" ]; then
		echo "<label>Dirección</label><b class=\"mono\">$(h "$EDITAR")</b><input type=\"hidden\" name=\"adreca\" value=\"$(h "$EDITAR")\">"
	else
		echo "<label for=\"adreca\">Dirección</label><input type=\"text\" id=\"adreca\" name=\"adreca\" required maxlength=\"18\" placeholder=\"203.0.113.7 o 203.0.113.0/24\" pattern=\"$PATRO_IP(/(3[0-2]|[12]?[0-9]))?\">"
		echo "<div class=\"hint\">Una IP o una red entera (CIDR, como mucho /8). Tu IP ahora mismo: <span class=\"mono\">$(h "$REMOTE_ADDR")</span>.</div>"
	fi
	echo "<label>Lista</label>$(fnc_segn llista "$F_LLISTA" bloqueig "Bloqueo" confianca "Confianza")"
	echo "<div class=\"hint\"><b>Confianza</b>: nunca se bloquea (útil para tu red de administración o la IP de tu oficina).</div>"
	echo "<label data-si=\"llista=bloqueig\">Qué se corta</label><div data-si=\"llista=bloqueig\">$(fnc_segn abast "$F_ABAST" entrada "Lo que viene de ella" tot "En los dos sentidos")</div>"
	echo "<div class=\"hint\" data-si=\"llista=bloqueig\">«Lo que viene de ella»: no puede conectarse al router ni a la red. «En los dos sentidos»: además, ningún equipo de la red (ni el router) puede conectarse a ella.</div>"
	if [ -z "$EDITAR" ]; then
		echo "<label for=\"durada\">Duración</label>$(fnc_select durada 0 0 "Permanente" 600 "10 minutos" 3600 "1 hora" 21600 "6 horas" 86400 "1 día" 604800 "1 semana" 2592000 "30 días")"
	fi
	echo "<label for=\"comentari\">Comentario</label><input type=\"text\" id=\"comentari\" name=\"comentari\" maxlength=\"80\" value=\"$(h "$F_COM")\" placeholder=\"Por qué está en la lista (opcional)\">"
	echo "</div><button type=\"submit\">$([ -n "$EDITAR" ] && echo "Guardar cambios" || echo "Añadir")</button></form></div>"
fi

######################################################################
###  Bloqueo automático
######################################################################
cat << EOM
<div class="card" id="auto"><div class="card-head"><h3>Bloqueo automático</h3>$([ "${A[actiu]}" = 1 ] && echo "<span class=\"badge badge-ok\">Activado</span>" || echo "<span class=\"badge badge-off\">Desactivado</span>")</div>
<p>Si una IP de Internet abre demasiadas conexiones nuevas por minuto (un escaneo de puertos, alguien probando contraseñas...), se bloquea sola durante un tiempo. Solo cuenta las conexiones TCP nuevas (SYN) hacia el propio router que entran por la WAN$([ -n "${A[wan]}" ] && echo " (<span class=\"mono\">$(h "${A[wan]}")</span>)"); solo corta lo que va al router (no las respuestas que lo atraviesan) y nunca bloquea las de confianza, la puerta de enlace, los DNS ni las IPs del router. Ahora hay <b>$(h "${A[bloquejades]:-0}")</b> bloqueadas de forma automática.</p>
<form method="post" class="form-depen"><input type="hidden" name="accio" value="auto"><div class="form-grid">
<label>Estado</label>$(fnc_segn actiu "${A[actiu]:-0}" 0 "Desactivado" 1 "Activado")
<label for="limit" data-si="actiu=1">Límite</label><div data-si="actiu=1"><input type="number" id="limit" name="limit" min="5" max="1000" value="$(h "${A[limit]:-30}")" class="fw-num"> conexiones nuevas por minuto</div>
<div class="hint" data-si="actiu=1">Por IP. Una persona navegando o usando la VPN no llega ni de lejos; un escaneo pasa de cientos. Si tienes servicios publicados con mucho uso, súbelo.</div>
<label for="temps" data-si="actiu=1">Duración del bloqueo</label><div data-si="actiu=1">$(fnc_select temps "${A[temps]:-3600}" 300 "5 minutos" 900 "15 minutos" 3600 "1 hora" 21600 "6 horas" 86400 "1 día" 604800 "1 semana")</div>
</div><button type="submit">Guardar</button></form></div>
EOM

fnc_web_peu
