#!/bin/bash

# Gestión interna → VPN: servidor WireGuard en el router para entrar a la red
# desde Internet (portátiles, móviles u otra sede). Cada cliente tiene su IP en
# la red de la VPN y solo llega a lo que se le permita (VLANs, router, Internet)

source ../../scripts/utils/web_lan

ERROR=""
MISSATGE=""
REGEX_NOM='^[A-Za-z0-9][A-Za-z0-9_.-]{0,31}$'
# Crear clientes y cambiar sus claves: solo la cuenta admin. Con la clave
# pública que quiera, otra cuenta podría quedarse con la IP y el acceso de
# un cliente que ya existe (o darse acceso a sí misma a la red)
ES_ADMIN=0
[ "$REMOTE_USER" = admin ] && ES_ADMIN=1
MSG_NOMES_ADMIN="Error: solo la cuenta admin puede crear clientes de la VPN o cambiar sus claves."

# fnc_url (texto %XX para la URL o una orden) está en web_comu

# Respuesta de una orden: se vuelve a la página por GET con las líneas OK como
# mensaje y las de error como error. $2: parámetros extra, $3: sección
fnc_vpn_resposta() {
	local m e
	m=$(grep -v '^Error' <<< "$1" | grep -v '^\s*$')
	e=$(grep '^Error' <<< "$1")
	fnc_web_redirigeix "gestio_vpn.cgi?m=$(fnc_url "$m")&e=$(fnc_url "$e")${2:+&$2}${3:+#$3}"
}

if [ "$REQUEST_METHOD" = "POST" ]; then
	fnc_web_llegir_post
	if ! fnc_web_mateix_origen; then
		ERROR="Petición rechazada: origen no válido."
	else
		# Campo sin espacios (el CLI separa los parámetros por espacios)
		camp() { fnc_web_camp "$1" | tr -d '[:space:]'; }
		accio=$(fnc_web_camp accio)
		[ "$(fnc_web_get detectar)" = 1 ] && accio=ippublica
		nom=$(camp nom)
		[[ "$nom" =~ $REGEX_NOM ]] || nom=""
		case "$accio" in
		client_nou | client_clau | client_claus)
			[ "$ES_ADMIN" = 1 ] || fnc_vpn_resposta "$MSG_NOMES_ADMIN" "" clients ;;
		esac
		case "$accio" in
		activar | desactivar | aplicar)
			fnc_vpn_resposta "$(fnc_dvelazquez gestio vpn "$accio")" "" estat ;;
		ippublica)
			r=$(fnc_dvelazquez gestio vpn ippublica)
			ip=$(sed -n 's/^ip|//p' <<< "$r")
			if [ -n "$ip" ]; then
				fnc_web_redirigeix "gestio_vpn.cgi?ipp=$ip#configuracio"
			else
				fnc_vpn_resposta "$r" "" configuracio
			fi ;;
		endpoint)
			fnc_vpn_resposta "$(fnc_dvelazquez gestio vpn guardar "endpoint=$(camp endpoint)")" "" configuracio ;;
		desar)
			fnc_vpn_resposta "$(fnc_dvelazquez gestio vpn guardar "endpoint=$(camp endpoint)" "port=$(camp port)" \
				"xarxa=$(camp xarxa)" "interficie=$(camp interficie)" "dns=$(camp dns)" "mtu=$(camp mtu)" \
				"keepalive=$(camp keepalive)" "entre_clients=$(camp entre_clients)" "lan_inicia=$(camp lan_inicia)" \
				"mss=$(camp mss)" "ipv6=$(camp ipv6)")" "" configuracio ;;
		claus_servidor)
			fnc_vpn_resposta "$(fnc_dvelazquez gestio vpn claus)" "" configuracio ;;
		client_nou | client_editar)
			# Acceso: casillas "a_<destino>" (router, inet, br0.1...)
			acces=""
			while IFS= read -r a; do
				a=${a#a_}
				[[ "$a" =~ ^(router|inet|br[0-9]{1,2}\.[0-9]{1,4})$ ]] && acces+="${acces:+,}$a"
			done < <(tr '&' '\n' <<< "$POST_DATA" | sed -n 's/^\(a_[^=]*\)=1$/\1/p' | sed 's/%2E/./gI')
			ip=auto; [ "$(camp ip_mode)" = manual ] && ip=$(camp ip)
			args=("ip=${ip:-x}" "psk=$(camp psk)" "keepalive=$(camp keepalive)" "tunel=$(camp tunel)"
				"acces=$acces" "remotes=$(camp remotes)" "actiu=$(camp actiu)")
			if [ "$accio" = client_nou ]; then
				clau=router
				[ "$(camp origen)" = client ] && clau=$(camp clau_publica)
				r=$(fnc_dvelazquez gestio vpn client afegir "nom=$(camp nom)" "clau=${clau:-x}" "${args[@]}")
				if grep -q '^OK' <<< "$r" && [ -n "$nom" ]; then
					fnc_vpn_resposta "$r" "client=$nom" client
				else
					fnc_vpn_resposta "$r" "nou=1" form-client
				fi
			else
				r=$(fnc_dvelazquez gestio vpn client modificar "nom=${nom:-x}" "${args[@]}")
				if grep -q '^OK' <<< "$r"; then
					fnc_vpn_resposta "$r" "" clients
				else
					fnc_vpn_resposta "$r" "editar=$nom" form-client
				fi
			fi ;;
		client_activar | client_desactivar | client_esborrar)
			fnc_vpn_resposta "$(fnc_dvelazquez gestio vpn client "${accio#client_}" "${nom:-x}")" "" clients ;;
		client_claus | client_oblida)
			fnc_vpn_resposta "$(fnc_dvelazquez gestio vpn client "${accio#client_}" "${nom:-x}")" "client=$nom" client ;;
		client_clau)
			fnc_vpn_resposta "$(fnc_dvelazquez gestio vpn client clau "${nom:-x}" "$(camp clau_publica)")" "client=$nom" client ;;
		*) ERROR="Acción desconocida." ;;
		esac
	fi
fi

[ -z "$ERROR" ] && ERROR=$(fnc_web_get e)
MISSATGE=$(fnc_web_get m)

######################################################################
###  Datos
######################################################################
declare -A C=() E=() NOM_DE=() XARXA_DE=()
while IFS='|' read -r clau valor; do [ -n "$clau" ] && C[$clau]="$valor"; done < <(fnc_dvelazquez gestio vpn mostrar)
while IFS='|' read -r clau valor; do [ -n "$clau" ] && E[$clau]="$valor"; done < <(fnc_dvelazquez gestio vpn estat)
mapfile -t CLIENTS < <(fnc_dvelazquez gestio vpn clients | grep '|')
mapfile -t REQUISITS < <(fnc_dvelazquez gestio vpn requisits | grep '|')

# VLANs: interfaz → nombre y red
VLANS=()
while IFS='|' read -r v_nom v_vid v_xarxa _ v_br _; do
	[ -n "$v_vid" ] || continue
	ifl="${v_br:-br0}.$v_vid"
	NOM_DE[$ifl]=$v_nom
	XARXA_DE[$ifl]=$v_xarxa
	VLANS+=("$ifl")
done < <(fnc_dvelazquez lan configurar vlan mostrar | grep '|')

PORT="${C[port]:-51820}"
CLIENT_VEURE=$(fnc_web_get client); [[ "$CLIENT_VEURE" =~ $REGEX_NOM ]] || CLIENT_VEURE=""
CLIENT_EDITAR=$(fnc_web_get editar); [[ "$CLIENT_EDITAR" =~ $REGEX_NOM ]] || CLIENT_EDITAR=""
IP_PUBLICA=$(fnc_web_get ipp); [[ "$IP_PUBLICA" =~ ^[0-9.]{7,15}$ ]] || IP_PUBLICA=""

h() { fnc_web_html "$1"; }

fnc_mida() {
	local b="$1"
	[[ "$b" =~ ^[0-9]+$ ]] || { echo "—"; return; }
	if [ "$b" -ge 1073741824 ]; then
		awk -v b="$b" 'BEGIN { printf "%.1f GB", b / 1073741824 }' | tr . ,
	elif [ "$b" -ge 1048576 ]; then
		awk -v b="$b" 'BEGIN { printf "%.1f MB", b / 1048576 }' | tr . ,
	elif [ "$b" -ge 1024 ]; then
		awk -v b="$b" 'BEGIN { printf "%.1f KB", b / 1024 }' | tr . ,
	else
		echo "$b B"
	fi
}

# Hace cuánto (epoch)
fnc_fa() {
	local s
	[[ "$1" =~ ^[1-9][0-9]*$ ]] || { echo "nunca"; return; }
	s=$(($(date +%s) - $1))
	[ "$s" -lt 0 ] && s=0
	if [ "$s" -lt 60 ]; then echo "hace $s s"
	elif [ "$s" -lt 3600 ]; then echo "hace $((s / 60)) min"
	elif [ "$s" -lt 86400 ]; then echo "hace $((s / 3600)) h"
	else echo "hace $((s / 86400)) días"
	fi
}

# Texto de un acceso: router, inet, br0.1 → nombres
fnc_text_acces() {
	local a t=()
	for a in ${1//,/ }; do
		case "$a" in
		router) t+=("Router") ;;
		inet) t+=("Internet") ;;
		*) t+=("${NOM_DE[$a]:-$a (ya no existe)}") ;;
		esac
	done
	[ ${#t[@]} -eq 0 ] && { echo "Nada"; return; }
	local IFS=,
	echo "${t[*]}" | sed 's/,/, /g'
}

# Botón de acción (formulario POST). $1 acción, $2 texto, $3 clase, $4 confirmación, $5 cliente
fnc_boto() {
	echo "<form method=\"post\" action=\"gestio_vpn.cgi\"$([ -n "$4" ] && echo " data-confirm=\"$(h "$4")\"")><input type=\"hidden\" name=\"accio\" value=\"$1\">$([ -n "$5" ] && echo "<input type=\"hidden\" name=\"nom\" value=\"$(h "$5")\">")<button type=\"submit\" class=\"btn-sm ${3:-}\">$2</button></form>"
}

# Control segmentado de dos opciones. $1 nombre, $2 valor actual, $3 valor A, $4 texto A, $5 valor B, $6 texto B
fnc_seg() {
	local a="" b=""
	[ "$2" = "$5" ] && b=" checked" || a=" checked"
	echo "<div class=\"seg\"><input type=\"radio\" id=\"$1-a\" name=\"$1\" value=\"$3\"$a><label class=\"seg-N\" for=\"$1-a\">$4</label><input type=\"radio\" id=\"$1-b\" name=\"$1\" value=\"$5\"$b><label class=\"seg-on\" for=\"$1-b\">$6</label></div>"
}

n_copia=0
fnc_copiable() {
	n_copia=$((n_copia + 1))
	echo "<div class=\"ordre ordre-vpn\"><span class=\"muted\">$1</span><code id=\"c$n_copia\">$(h "$2")</code><button type=\"button\" class=\"btn-sm\" data-copia=\"c$n_copia\">Copiar</button></div>"
}

fnc_web_capcalera "VPN"
fnc_web_titol "Gestión interna · VPN WireGuard" "Entra a la red de casa o de la empresa desde Internet (portátil, móvil u otra sede). Cada cliente solo llega a lo que le permitas: las VLANs que elijas, el propio router y/o Internet a través del router."

[ -n "$MISSATGE" ] && echo "<div class=\"msg-ok\">$(h "$MISSATGE" | sed 's/$/<br>/' | tr -d '\n' | sed 's/<br>$//')</div>"
[ -n "$ERROR" ] && echo "<div class=\"msg-error\">$(h "$ERROR" | sed 's/$/<br>/' | tr -d '\n' | sed 's/<br>$//')</div>"

######################################################################
###  Estado
######################################################################
if [ "${E[actiu]}" = 1 ]; then badge=$(fnc_web_badge ACTIVAT); else badge=$(fnc_web_badge DESACTIVAT); fi
echo "<div class=\"card\" id=\"estat\"><div class=\"card-head\"><h3>Servidor VPN</h3>$badge</div>"
if [ "${E[instalat]}" != 1 ]; then
	echo "<div class=\"msg-error\">Falta WireGuard (paquete <span class=\"mono\">wireguard-tools</span>). Instálalo con <span class=\"mono\">sudo apt install wireguard-tools qrencode</span> o vuelve a ejecutar el instalador de DVelázquez.</div>"
elif [ "${C[actiu]}" = 1 ] && [ "${E[lan]}" != 1 ]; then
	echo "<div class=\"msg-avis\">La VPN está activada, pero la LAN está detenida: arrancará al iniciarla. $(fnc_web_boto_accio /dvelazquez/lan/lan.cgi iniciar "Iniciar la LAN")</div>"
elif [ "${C[actiu]}" = 1 ] && [ "${E[actiu]}" != 1 ]; then
	echo "<div class=\"msg-avis\">La VPN está activada pero no está en marcha: mira <a href=\"#requisits\">Qué hace falta</a> y pulsa <b>Reiniciar VPN</b>.</div>"
fi
echo "<div class=\"stat-row\"><span class=\"muted\">Interfaz</span><b class=\"mono\">$(h "${E[interficie]}") · $(h "${E[ip_router]}")/$(h "${E[xarxa]#*/}") <span class=\"muted\">(red $(h "${E[xarxa]}"))</span></b></div>"
echo "<div class=\"stat-row\"><span class=\"muted\">Escucha en</span><b class=\"mono\">UDP $(h "$PORT") <span class=\"muted\">en todas las IPs del router (entra por la WAN)</span></b></div>"
if [ -n "${C[endpoint]}" ]; then
	echo "<div class=\"stat-row\"><span class=\"muted\">Los clientes se conectan a</span><b class=\"mono\">$(h "${C[endpoint]}"):$(h "$PORT")</b></div>"
else
	echo "<div class=\"stat-row\"><span class=\"muted\">Los clientes se conectan a</span><b class=\"txt-err\">Falta la dirección pública · <a href=\"#configuracio\">configurarla</a></b></div>"
fi
echo "<div class=\"stat-row\"><span class=\"muted\">Clientes</span><b>$(h "${E[clients]:-0}") en total · $(h "${E[actius]:-0}") activos · $(h "${E[connectats]:-0}") conectados ahora</b></div>"
[ -n "${E[clau_publica]}" ] && echo "<div class=\"stat-row\"><span class=\"muted\">Clave pública del servidor</span><b class=\"mono\">$(h "${E[clau_publica]}")</b></div>"
echo "<div class=\"form-actions\">"
if [ "${C[actiu]}" = 1 ]; then
	fnc_boto desactivar "Desactivar" "btn-danger" "Los clientes conectados perderán la conexión. ¿Desactivar la VPN?"
	fnc_boto aplicar "Reiniciar VPN"
else
	fnc_boto activar "Activar VPN" "btn-primary"
fi
echo "<a class=\"btn btn-sm\" href=\"/dvelazquez/firewall/firewall.cgi?taula=inet+dvelazquez_vpn#regles\" title=\"Reglas nftables de la VPN (tabla inet dvelazquez_vpn)\">Ver reglas del cortafuegos</a>"
echo "</div></div>"

######################################################################
###  Qué hace falta
######################################################################
WAN_IP=${E[wan_ip]%/*}
fnc_req_ico() {
	case "$1" in
	ok) echo "<span class=\"req-ico req-ok\" title=\"Correcto\">&#10003;</span>" ;;
	error) echo "<span class=\"req-ico req-error\" title=\"Error\">&#10007;</span>" ;;
	avis) echo "<span class=\"req-ico req-avis\" title=\"Aviso\">!</span>" ;;
	fora) echo "<span class=\"req-ico req-fora\" title=\"Hay que hacerlo fuera de DVelázquez\">&#8599;</span>" ;;
	*) echo "<span class=\"req-ico req-info\" title=\"Información\">i</span>" ;;
	esac
}
n_err=0; n_fora=0; nat=0
for r in "${REQUISITS[@]}"; do
	case "${r%%|*}" in error) n_err=$((n_err + 1)) ;; fora) n_fora=$((n_fora + 1)) ;; esac
	[[ "$r" == fora\|nat\|* ]] && nat=1
done
echo "<div class=\"card\" id=\"requisits\"><div class=\"card-head\"><h3>Qué hace falta</h3>"
if [ "$n_err" -gt 0 ]; then echo "<span class=\"badge badge-err\">$n_err por resolver</span>"; else echo "<span class=\"badge badge-ok\">Router listo</span>"; fi
echo "</div>"

# Camino de la conexión
echo "<div class=\"vpn-cami\">"
echo "<div class=\"vpn-node\"><b>Cliente</b><span class=\"muted\">móvil / portátil<br>en Internet</span></div><div class=\"vpn-fletxa\">UDP $(h "$PORT") &#8594;</div>"
if [ "$nat" = 1 ]; then
	echo "<div class=\"vpn-node vpn-node-fora\"><b>Router del operador</b><span class=\"muted\">redirige UDP $(h "$PORT")<br>a $(h "$WAN_IP")</span></div><div class=\"vpn-fletxa\">&#8594;</div>"
fi
echo "<div class=\"vpn-node vpn-node-dvz\"><b>DVelázquez</b><span class=\"muted\">WAN $(h "${WAN_IP:-sin IP}")<br>$(h "${E[interficie]}") $(h "${E[ip_router]}")</span></div><div class=\"vpn-fletxa\">&#8594;</div>"
echo "<div class=\"vpn-node\"><b>Red</b><span class=\"muted\">las VLANs, el router<br>e Internet que permitas</span></div>"
echo "</div>"

echo "<h4 class=\"stat-label\">En DVelázquez</h4><ul class=\"req-llista\">"
for r in "${REQUISITS[@]}"; do
	IFS='|' read -r niv codi text <<< "$r"
	[ "$niv" = fora ] && continue
	echo "<li>$(fnc_req_ico "$niv")<span>$(h "$text")</span></li>"
done
echo "</ul>"
echo "<h4 class=\"stat-label\" style=\"margin-top:14px\">Fuera de DVelázquez (lo tienes que hacer tú)</h4>"
if [ "$nat" = 1 ]; then
	cat <<EOM
<div class="vpn-nat">
<p><b>Regla a crear en el router del operador</b> <span class="muted">(suele estar en «NAT», «Port forwarding», «Redirección de puertos» o «Servidor virtual»; se entra con su IP, normalmente <span class="mono">$(h "${E[wan_gw]:-192.168.1.1}")</span>, desde un equipo conectado a él)</span></p>
<table><thead><tr><th>Nombre</th><th>Protocolo</th><th>Puerto externo</th><th>IP interna (destino)</th><th>Puerto interno</th></tr></thead>
<tbody><tr><td class="mono">DVelazquez-VPN</td><td class="mono">UDP</td><td class="mono">$(h "$PORT")</td><td class="mono">$(h "$WAN_IP")</td><td class="mono">$(h "$PORT")</td></tr></tbody></table>
</div>
EOM
fi
echo "<ul class=\"req-llista\">"
for r in "${REQUISITS[@]}"; do
	IFS='|' read -r niv codi text <<< "$r"
	[ "$niv" = fora ] || continue
	echo "<li>$(fnc_req_ico "$niv")<span>$(h "$text")</span></li>"
done
echo "</ul></div>"

######################################################################
###  Clientes
######################################################################
echo "<div class=\"card\" id=\"clients\"><div class=\"card-head\"><h3>Clientes</h3><a class=\"btn btn-sm btn-primary\" href=\"gestio_vpn.cgi?nou=1#form-client\">+ Añadir cliente</a></div>"
if [ ${#CLIENTS[@]} -eq 0 ]; then
	echo "<p class=\"muted\">Todavía no hay ningún cliente. Añade uno por cada equipo que se vaya a conectar (cada uno con sus propias claves): así puedes quitarle el acceso a uno sin tocar a los demás.</p>"
else
	echo "<div class=\"taula-scroll\"><table><thead><tr><th>Cliente</th><th>IP en la VPN</th><th>Puede entrar a</th><th>Túnel</th><th>Estado</th><th>Tráfico</th><th></th></tr></thead><tbody>"
	ara=$(date +%s)
	for l in "${CLIENTS[@]}"; do
		IFS='|' read -r c_nom c_ip c_clau c_psk c_ka c_tunel c_acces c_rem c_actiu c_origen c_priv c_hs c_rx c_tx c_ep <<< "$l"
		if [ "$c_actiu" != 1 ]; then
			estat="<span class=\"badge badge-off\">Desactivado</span>"
		elif [[ "$c_hs" =~ ^[1-9] ]] && [ $((ara - c_hs)) -le 180 ]; then
			estat="<span class=\"badge badge-ok\">Conectado</span> <span class=\"muted\">$(fnc_fa "$c_hs")${c_ep:+ · desde $(h "${c_ep%:*}")}</span>"
		elif [[ "$c_hs" =~ ^[1-9] ]]; then
			estat="<span class=\"muted\">Último saludo $(fnc_fa "$c_hs")</span>"
		else
			estat="<span class=\"muted\">Nunca se ha conectado</span>"
		fi
		[ "$c_tunel" = complet ] && t_tunel="Completo" || t_tunel="Dividido"
		echo "<tr><td><b>$(h "$c_nom")</b>$([ "$c_origen" = client ] && echo " <span class=\"chip\" title=\"La clave privada la tiene el cliente\">clave propia</span>")</td>"
		echo "<td class=\"mono\">$(h "$c_ip")$([ -n "$c_rem" ] && echo "<br><span class=\"muted\">+ $(h "${c_rem//,/, }")</span>")</td>"
		echo "<td>$(h "$(fnc_text_acces "$c_acces")")</td><td>$t_tunel</td><td>$estat</td>"
		echo "<td class=\"mono\">&#8595; $(fnc_mida "$c_rx")<br>&#8593; $(fnc_mida "$c_tx")</td>"
		echo "<td class=\"accions\"><a class=\"btn btn-sm btn-primary\" href=\"gestio_vpn.cgi?client=$(h "$c_nom")#client\">Configuración</a> <a class=\"btn btn-sm\" href=\"gestio_vpn.cgi?editar=$(h "$c_nom")#form-client\">Editar</a>"
		if [ "$c_actiu" = 1 ]; then
			fnc_boto client_desactivar "Desactivar" "" "" "$c_nom"
		else
			fnc_boto client_activar "Activar" "" "" "$c_nom"
		fi
		fnc_boto client_esborrar "Borrar" "btn-danger" "¿Borrar el cliente $c_nom? Ya no podrá conectarse y se borran sus claves." "$c_nom"
		echo "</td></tr>"
	done
	echo "</tbody></table></div>"
fi
echo "</div>"

######################################################################
###  Configuración de un cliente (archivo y QR)
######################################################################
if [ -n "$CLIENT_VEURE" ] && [ "$REMOTE_USER" != admin ]; then
	# La configuración de un cliente lleva su clave privada: solo la cuenta admin
	echo "<div class=\"card\" id=\"client\"><div class=\"msg-error\">Solo la cuenta admin puede ver la configuración de los clientes (lleva la clave privada).</div></div>"
elif [ -n "$CLIENT_VEURE" ]; then
	fila=""
	for l in "${CLIENTS[@]}"; do [ "${l%%|*}" = "$CLIENT_VEURE" ] && fila=$l; done
	if [ -n "$fila" ]; then
		IFS='|' read -r c_nom c_ip c_clau c_psk c_ka c_tunel c_acces c_rem c_actiu c_origen c_priv _ <<< "$fila"
		CONF=$(fnc_dvelazquez gestio vpn client config "$c_nom")
		echo "<div class=\"card\" id=\"client\"><div class=\"card-head\"><h3>Configuración de $(h "$c_nom")</h3><a class=\"btn btn-sm\" href=\"gestio_vpn.cgi#clients\">Cerrar</a></div>"
		if [[ "$CONF" == Error* ]]; then
			echo "<div class=\"msg-error\">$(h "$CONF")</div>"
		else
			[ -z "${C[endpoint]}" ] && echo "<div class=\"msg-avis\">Falta la dirección pública del router: el archivo no sabe a dónde conectarse. Ponla en <a href=\"#configuracio\">Configuración</a> antes de pasárselo al cliente.</div>"
			if [ "$c_priv" = 1 ]; then
				echo "<div class=\"msg-avis\">Este archivo y el QR llevan la <b>clave privada</b> del cliente: quien los tenga puede entrar a la red. Pásalos por un canal seguro y, cuando el cliente ya lo tenga, puedes pulsar <b>Olvidar la clave privada</b> para que no quede guardada en el router.</div>"
			else
				echo "<div class=\"msg-avis\">El router no guarda la clave privada de este cliente: en el archivo pone <span class=\"mono\">&lt;pega aquí la clave privada…&gt;</span>. En el cliente, crea el túnel con su propia clave (en la app: «Crear desde cero») y copia el resto de datos de aquí.</div>"
			fi
			echo "<div class=\"vpn-client\">"
			echo "<div><pre class=\"vpn-conf\" id=\"conf-client\">$(h "$CONF")</pre>"
			echo "<div class=\"form-actions\"><a class=\"btn btn-primary\" href=\"gestio_vpn_descarga.cgi?client=$(h "$c_nom")\">Descargar $(h "$c_nom").conf</a><button type=\"button\" class=\"btn-sm\" data-copia=\"conf-client\">Copiar</button></div></div>"
			if [ "$c_priv" = 1 ]; then
				QR=$(fnc_dvelazquez gestio vpn client qr "$c_nom")
				if [[ "$QR" == *"<svg"* ]]; then
					echo "<div class=\"vpn-qr\"><div class=\"vpn-qr-img\">$(sed -n '/<svg/,/<\/svg>/p' <<< "$QR")</div><span class=\"muted\">Escanéalo con la app WireGuard del móvil<br>(+ → Escanear desde código QR)</span></div>"
				else
					echo "<div class=\"vpn-qr\"><span class=\"muted\">$(h "$QR")</span></div>"
				fi
			fi
			echo "</div>"
			cat <<EOM
<h4 class="stat-label" style="margin-top:16px">Cómo usarlo</h4>
<ul class="req-llista">
<li>$(fnc_req_ico info)<span><b>Móvil (Android / iPhone):</b> instala la app «WireGuard», pulsa + → «Escanear desde código QR» y activa el túnel.</span></li>
<li>$(fnc_req_ico info)<span><b>Windows / macOS:</b> instala WireGuard (wireguard.com/install), «Importar túnel desde archivo» con <span class="mono">$(h "$c_nom").conf</span> y «Activar».</span></li>
<li>$(fnc_req_ico info)<span><b>Linux:</b> <span class="mono">sudo cp $(h "$c_nom").conf /etc/wireguard/ &amp;&amp; sudo wg-quick up $(h "$c_nom")</span> (el nombre del archivo debe tener como máximo 15 caracteres).</span></li>
</ul>
EOM
		fi
		echo "<h4 class=\"stat-label\" style=\"margin-top:16px\">Claves</h4>"
		echo "<div class=\"stat-row\"><span class=\"muted\">Clave pública del cliente</span><b class=\"mono\">$(h "$c_clau")</b></div>"
		echo "<div class=\"stat-row\"><span class=\"muted\">Clave privada</span><b>$([ "$c_priv" = 1 ] && echo "guardada en el router (la ha creado él)" || echo "solo la tiene el cliente")</b></div>"
		echo "<div class=\"stat-row\"><span class=\"muted\">Clave precompartida</span><b>$([ "$c_psk" = 1 ] && echo "sí (capa extra, resistente a ordenadores cuánticos)" || echo "no")</b></div>"
		echo "<div class=\"form-actions\">"
		fnc_boto client_claus "Generar claves nuevas" "" "Se crean claves nuevas en el router: la configuración que tiene ahora el cliente deja de funcionar y hay que pasarle la nueva. ¿Seguir?" "$c_nom"
		[ "$c_priv" = 1 ] && fnc_boto client_oblida "Olvidar la clave privada" "btn-danger" "El router borrará la clave privada de $c_nom: ya no podrás volver a descargar su archivo ni ver el QR (el cliente seguirá funcionando). ¿Seguir?" "$c_nom"
		echo "</div>"
		cat <<EOM
<form method="post" action="gestio_vpn.cgi" class="form-inline-vpn" data-confirm="El router usará esta clave pública para $(h "$c_nom") y borrará la privada que tuviera. ¿Seguir?">
<input type="hidden" name="accio" value="client_clau"><input type="hidden" name="nom" value="$(h "$c_nom")">
<label for="clau_publica_c">Usar la clave del propio cliente</label>
<input type="text" id="clau_publica_c" name="clau_publica" class="mono" required pattern="[A-Za-z0-9+/]{42}[AEIMQUYcgkosw048]=" placeholder="clave pública del cliente (44 caracteres, acaba en =)">
<button type="submit" class="btn-sm">Usar esta clave</button>
</form>
<p class="muted">Para que la clave privada no pase nunca por el router: créala en el cliente (en la app de WireGuard, «Crear desde cero» la genera; en Linux <span class="mono">wg genkey | tee privada | wg pubkey</span>) y pega aquí su clave pública.</p>
EOM
		echo "</div>"
	fi
fi

######################################################################
###  Formulario de cliente (nuevo / editar)
######################################################################
if [ -z "$CLIENT_EDITAR" ] && [ "$ES_ADMIN" != 1 ]; then
	[ "$(fnc_web_get nou)" = 1 ] && echo "<div class=\"card\" id=\"form-client\"><div class=\"msg-avis\">Solo la cuenta admin puede añadir clientes a la VPN.</div></div>"
elif [ -n "$CLIENT_EDITAR" ] || [ "$(fnc_web_get nou)" = 1 ] || [ ${#CLIENTS[@]} -eq 0 ]; then
	declare -A F=([nom]="" [ip]="" [psk]=1 [keepalive]="${C[keepalive]:-25}" [tunel]=complet [acces]="router,br0.1,inet" [remotes]="" [actiu]=1)
	editant=""
	if [ -n "$CLIENT_EDITAR" ]; then
		for l in "${CLIENTS[@]}"; do
			if [ "${l%%|*}" = "$CLIENT_EDITAR" ]; then
				IFS='|' read -r 'F[nom]' 'F[ip]' _ 'F[psk]' 'F[keepalive]' 'F[tunel]' 'F[acces]' 'F[remotes]' 'F[actiu]' _ <<< "$l"
				editant=1
			fi
		done
	fi
	checks="<label><input type=\"checkbox\" name=\"a_router\" value=\"1\"$([[ ",${F[acces]}," == *",router,"* ]] && echo " checked")>El propio router <span class=\"muted\">(panel web, ping…)</span></label>"
	for ifl in "${VLANS[@]}"; do
		checks+="<label><input type=\"checkbox\" name=\"a_$ifl\" value=\"1\"$([[ ",${F[acces]}," == *",$ifl,"* ]] && echo " checked")>VLAN $(h "${NOM_DE[$ifl]}") <span class=\"muted\">$(h "${XARXA_DE[$ifl]}")</span></label>"
	done
	checks+="<label><input type=\"checkbox\" name=\"a_inet\" value=\"1\"$([[ ",${F[acces]}," == *",inet,"* ]] && echo " checked")>Internet <span class=\"muted\">(saliendo por el router)</span></label>"
	ip_mode=auto; [ -n "$editant" ] && ip_mode=manual
	echo "<div class=\"card\" id=\"form-client\"><div class=\"card-head\"><h3>$([ -n "$editant" ] && echo "Editar el cliente $(h "${F[nom]}")" || echo "Añadir un cliente")</h3>$([ ${#CLIENTS[@]} -gt 0 ] && echo "<a class=\"btn btn-sm\" href=\"gestio_vpn.cgi#clients\">Cancelar</a>")</div>"
	echo "<form method=\"post\" action=\"gestio_vpn.cgi\" class=\"form-depen\">"
	echo "<input type=\"hidden\" name=\"accio\" value=\"$([ -n "$editant" ] && echo client_editar || echo client_nou)\">"
	echo "<div class=\"form-grid\">"
	echo "<h4>Cliente</h4>"
	if [ -n "$editant" ]; then
		echo "<label>Nombre</label><b class=\"mono\">$(h "${F[nom]}")</b><input type=\"hidden\" name=\"nom\" value=\"$(h "${F[nom]}")\">"
	else
		echo "<label for=\"nom\">Nombre</label><input type=\"text\" id=\"nom\" name=\"nom\" required maxlength=\"32\" pattern=\"[A-Za-z0-9][A-Za-z0-9_.\-]{0,31}\" placeholder=\"p. ej. movil-ana, portatil, sede2\">"
		echo "<div class=\"hint\">Letras, cifras, . _ - (sin espacios). Es también el nombre del archivo .conf: en Linux, máximo 15 caracteres.</div>"
	fi
	echo "<label>IP en la VPN</label>$(fnc_seg ip_mode "$ip_mode" auto "La primera libre" manual "Elegirla")"
	echo "<label for=\"ip\" data-si=\"ip_mode=manual\">IP</label><input type=\"text\" id=\"ip\" name=\"ip\" class=\"mono\" data-si=\"ip_mode=manual\" pattern=\"$PATRO_IP\" value=\"$(h "${F[ip]}")\" placeholder=\"p. ej. $(h "${E[ip_router]%.*}").10\">"
	echo "<div class=\"hint\" data-si=\"ip_mode=manual\">Dentro de $(h "${C[xarxa]}"); la $(h "${E[ip_router]}") es del router.</div>"
	if [ -z "$editant" ]; then
		echo "<h4>Claves</h4>"
		echo "<label>Quién crea las claves</label>$(fnc_seg origen router router "El router (archivo y QR listos)" client "El cliente (más seguro)")"
		echo "<div class=\"hint\" data-si=\"origen=router\">El router crea el par de claves y te da el archivo .conf y el QR: lo más cómodo. La clave privada queda guardada en el router (solo root) hasta que pulses «Olvidar la clave privada».</div>"
		echo "<label for=\"clau_publica\" data-si=\"origen=client\">Clave pública del cliente</label><input type=\"text\" id=\"clau_publica\" name=\"clau_publica\" class=\"mono\" data-si=\"origen=client\" pattern=\"[A-Za-z0-9+/]{42}[AEIMQUYcgkosw048]=\" placeholder=\"44 caracteres, acaba en =\">"
		echo "<div class=\"hint\" data-si=\"origen=client\">La clave privada no sale nunca del cliente. Créala allí (app WireGuard → «Crear desde cero», o <span class=\"mono\">wg genkey | tee privada | wg pubkey</span>) y pega su clave pública.</div>"
	fi
	echo "<label>Clave precompartida</label>$(fnc_seg psk "${F[psk]}" 0 "No" 1 "Sí (recomendado)")"
	echo "<div class=\"hint\">Una segunda clave secreta compartida solo entre este cliente y el router (PresharedKey): añade protección extra, también frente a futuros ordenadores cuánticos.</div>"
	echo "<h4>A dónde puede entrar</h4>"
	echo "<label>Acceso</label><div class=\"checks checks-vpn\">$checks</div>"
	echo "<div class=\"hint\">El cortafuegos de la VPN descarta todo lo demás. Marca solo lo que necesite: p. ej. un técnico de SCADA, solo esa VLAN. Para usar el panel web de DVelázquez por la VPN, marca «El propio router».</div>"
	echo "<label>Túnel</label>$(fnc_seg tunel "${F[tunel]}" dividit "Dividido" complet "Completo")"
	echo "<div class=\"hint\"><b>Completo</b>: todo el tráfico del cliente va por la VPN (sale a Internet por el router; útil en wifis públicas; marca «Internet» en Acceso). <b>Dividido</b>: solo van por la VPN las redes a las que puede entrar; el resto sale por su conexión normal.</div>"
	echo "<label for=\"keepalive\">Keepalive</label><input type=\"number\" id=\"keepalive\" name=\"keepalive\" min=\"0\" max=\"65535\" required value=\"$(h "${F[keepalive]}")\">"
	echo "<div class=\"hint\">Segundos entre paquetes para mantener abierta la conexión si el cliente está detrás de un NAT (móviles, wifis): 25 es lo habitual; 0 = no enviar.</div>"
	echo "<label for=\"remotes\">Redes detrás de este cliente</label><input type=\"text\" id=\"remotes\" name=\"remotes\" class=\"mono\" value=\"$(h "${F[remotes]}")\" placeholder=\"vacío (p. ej. 192.168.50.0/24 para otra sede)\">"
	echo "<div class=\"hint\">Solo si el cliente es el router de otra sede (VPN sede a sede): redes CIDR separadas por comas que se llegan a través de él. Para un móvil o portátil, déjalo vacío.</div>"
	echo "<label>Estado</label>$(fnc_seg actiu "${F[actiu]}" 0 "Desactivado" 1 "Activo")"
	echo "</div>"
	echo "<div class=\"form-actions\"><button type=\"submit\" class=\"btn-primary\">$([ -n "$editant" ] && echo "Guardar cambios" || echo "Añadir cliente")</button></div>"
	echo "</form></div>"
fi

######################################################################
###  Configuración del servidor
######################################################################
if [ -n "$IP_PUBLICA" ]; then
	cat <<EOM
<div class="msg-ok" id="ip-publica">La IP pública con la que sale el router es <b class="mono">$(h "$IP_PUBLICA")</b>.
<form method="post" action="gestio_vpn.cgi" style="display:inline"><input type="hidden" name="accio" value="endpoint"><input type="hidden" name="endpoint" value="$(h "$IP_PUBLICA")"><button type="submit" class="btn-sm btn-primary">Usarla como dirección pública</button></form>
<br><span class="muted">Si tu operador te la cambia de vez en cuando (IP dinámica), mejor usa un nombre DDNS.</span></div>
EOM
fi
cat <<EOM
<div class="card" id="configuracio"><h3>Configuración del servidor</h3>
<form method="post" action="gestio_vpn.cgi">
<input type="hidden" name="accio" value="desar">
<div class="form-grid">
  <h4>Conexión desde Internet</h4>
  <label for="endpoint">Dirección pública</label>
  <div class="camp-boto"><input type="text" id="endpoint" name="endpoint" class="mono" maxlength="253" value="$(h "${C[endpoint]}")" placeholder="IP pública o nombre DDNS (p. ej. casa.duckdns.org)"><button type="submit" class="btn-sm" formaction="gestio_vpn.cgi?detectar=1" formnovalidate>Detectar IP pública</button></div>
  <div class="hint">A dónde se conectan los clientes: la IP pública de tu conexión o, mejor, un nombre DDNS que la siga si cambia. «Detectar» pregunta la IP a un servicio de Internet (api.ipify.org).</div>
  <label for="port">Puerto UDP</label>
  <input type="number" id="port" name="port" min="1" max="65535" required value="$(h "$PORT")">
  <div class="hint">51820 es el estándar de WireGuard. Si cambias el puerto, cámbialo también en la redirección del router del operador.</div>

  <h4>Red de la VPN</h4>
  <label for="xarxa">Red</label>
  <input type="text" id="xarxa" name="xarxa" class="mono" required pattern="$PATRO_CIDR" value="$(h "${C[xarxa]}")">
  <div class="hint">Red privada solo para la VPN (de /16 a /29), distinta de las VLANs y de la WAN. El router usa la primera IP (.1) y los clientes las siguientes; si la cambias, los clientes conservan su número.</div>
  <label for="interficie">Interfaz</label>
  <input type="text" id="interficie" name="interficie" class="mono" required pattern="wg[0-9]{1,2}" value="$(h "${C[interficie]}")">
  <label for="mtu">MTU</label>
  <input type="number" id="mtu" name="mtu" min="0" max="1500" required value="$(h "${C[mtu]}")">
  <div class="hint">0 = automática (1420, lo normal). Bájala (p. ej. 1380 o 1280) si las webs se quedan cargando por la VPN (conexiones PPPoE o móviles).</div>

  <h4>Opciones para los clientes</h4>
  <label for="dns">DNS</label>
  <input type="text" id="dns" name="dns" class="mono" pattern="[0-9.,]*" value="$(h "${C[dns]}")" placeholder="vacío = el que ya tenga el cliente">
  <div class="hint">Servidores DNS que usan los clientes con la VPN activa (hasta 4, separados por comas). Con túnel completo conviene ponerlos.</div>
  <label for="keepalive_def">Keepalive por defecto</label>
  <input type="number" id="keepalive_def" name="keepalive" min="0" max="65535" required value="$(h "${C[keepalive]}")">
  <div class="hint">Valor inicial al añadir un cliente (segundos; 0 = no).</div>
  <label>IPv6 con túnel completo</label>
  $(fnc_seg ipv6 "${C[ipv6]}" 0 "Dejarlo salir fuera" 1 "Bloquearlo (sin fugas)")
  <div class="hint">La VPN es solo IPv4. «Bloquearlo» manda también el IPv6 al túnel (<span class="mono">::/0</span>), donde se descarta: así ninguna conexión sale fuera de la VPN.</div>

  <h4>Cortafuegos de la VPN</h4>
  <label>Clientes entre ellos</label>
  $(fnc_seg entre_clients "${C[entre_clients]}" 0 "No se ven" 1 "Se pueden conectar")
  <label>Desde la LAN hacia la VPN</label>
  $(fnc_seg lan_inicia "${C[lan_inicia]}" 0 "Solo respuestas" 1 "La LAN puede abrir conexiones")
  <div class="hint">«Solo respuestas»: los equipos de la LAN contestan a los clientes pero no pueden empezar una conexión hacia ellos. Para una VPN sede a sede, normalmente «La LAN puede abrir conexiones».</div>
  <label>Ajustar el MSS</label>
  $(fnc_seg mss "${C[mss]}" 0 "No" 1 "Sí (recomendado)")
  <div class="hint">Ajusta el tamaño de los paquetes TCP a la MTU del túnel: evita páginas que se quedan cargando.</div>
</div>
<div class="form-actions"><button type="submit">Guardar$([ "${C[actiu]}" = 1 ] && echo " y aplicar")</button></div>
</form>
<h4 class="stat-label" style="margin-top:18px">Clave del servidor</h4>
EOM
if [ -n "${E[clau_publica]}" ]; then
	fnc_copiable "Clave pública" "${E[clau_publica]}"
	echo "<div class=\"form-actions\">"
	fnc_boto claus_servidor "Generar clave nueva" "btn-danger" "Todos los clientes dejarán de poder conectarse hasta que les pases su configuración nueva. ¿Generar una clave nueva para el servidor?"
	echo "</div>"
else
	echo "<p class=\"muted\">Se crea al activar la VPN o al añadir el primer cliente.</p>"
fi
echo "<p class=\"muted\">Las claves privadas (la del servidor y las que crea el router para los clientes) están en <span class=\"mono\">/etc/dvelazquez/wireguard</span>, solo para root. No van en «Guardar Config» ni en el paquete del TFTP, ni se escriben en el DEBUG-LOG.</p>"
echo "</div>"

fnc_web_peu
