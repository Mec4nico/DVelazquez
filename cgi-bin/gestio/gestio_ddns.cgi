#!/bin/bash

# Gestión interna → DNS dinámico: un nombre (p. ej. mirouter.duckdns.org) que
# apunta siempre a la IP pública del router. DuckDNS (recomendado, gratis y sin
# caducidad) u otro proveedor con el protocolo dyndns2 (Dynu, No-IP, deSEC...)

source ../../scripts/utils/web_lan

ERROR=""

# Texto para la URL (%XX de cada byte)
fnc_url() {
	printf '%s' "$1" | head -c 900 | od -An -tx1 | tr -d ' \n' | sed 's/../%&/g'
}

fnc_ddns_resposta() {
	local m e
	m=$(grep -v '^Error' <<< "$1" | grep -v '^\s*$')
	e=$(grep '^Error' <<< "$1")
	fnc_web_redirigeix "gestio_ddns.cgi?m=$(fnc_url "$m")&e=$(fnc_url "$e")${2:+#$2}"
}

if [ "$REQUEST_METHOD" = "POST" ]; then
	fnc_web_llegir_post
	if ! fnc_web_mateix_origen; then
		ERROR="Petición rechazada: origen no válido."
	else
		camp() { fnc_web_camp "$1" | tr -d '[:space:]'; }
		case "$(fnc_web_camp accio)" in
		activar) fnc_ddns_resposta "$(fnc_dvelazquez gestio ddns activar)" estat ;;
		desactivar) fnc_ddns_resposta "$(fnc_dvelazquez gestio ddns desactivar)" estat ;;
		actualitzar) fnc_ddns_resposta "$(fnc_dvelazquez gestio ddns actualitzar)" estat ;;
		desar)
			prov=$(camp proveidor)
			ordre=(gestio ddns guardar "proveidor=$prov" "dominis=$(camp dominis)" "ip=$(camp ip)" "interval=$(camp interval)")
			if [ "$prov" = dyndns2 ]; then
				ordre+=("servidor=$(camp servidor)" "usuari=$(camp usuari)")
			fi
			# El token / contraseña va codificado %XX (vacío: no se cambia); el DEBUG-LOG no lo guarda
			token=$(fnc_web_camp token)
			[ -n "$token" ] && ordre+=("token=$(fnc_url "$token")")
			fnc_ddns_resposta "$(fnc_dvelazquez "${ordre[@]}")" configuracio
			;;
		*) ERROR="Acción desconocida." ;;
		esac
	fi
fi

[ -z "$ERROR" ] && ERROR=$(fnc_web_get e)
MISSATGE=$(fnc_web_get m)

declare -A C=() E=()
while IFS='|' read -r k v; do [ -n "$k" ] && C[$k]="$v"; done < <(fnc_dvelazquez gestio ddns mostrar)
while IFS='|' read -r k v; do [ -n "$k" ] && E[$k]="$v"; done < <(fnc_dvelazquez gestio ddns estat)
mapfile -t REGISTRE < <(fnc_dvelazquez gestio ddns registre 20 | grep '|')

h() { fnc_web_html "$1"; }
fnc_data() { [[ "$1" =~ ^[0-9]+$ ]] && date -d "@$1" '+%d/%m/%Y %H:%M:%S' || echo "—"; }
fnc_boto() {
	echo "<form method=\"post\" action=\"gestio_ddns.cgi\" class=\"form-inline\"><input type=\"hidden\" name=\"accio\" value=\"$1\"><button type=\"submit\" class=\"btn-sm ${3:-}\">$2</button></form>"
}
fnc_seg() {
	local a="" b=""
	[ "$2" = "$5" ] && b=" checked" || a=" checked"
	echo "<div class=\"seg\"><input type=\"radio\" id=\"$1-a\" name=\"$1\" value=\"$3\"$a><label class=\"seg-N\" for=\"$1-a\">$4</label><input type=\"radio\" id=\"$1-b\" name=\"$1\" value=\"$5\"$b><label class=\"seg-on\" for=\"$1-b\">$6</label></div>"
}
# Tipo de una IP: publica | privada | cgnat
fnc_tipus() {
	local a b
	IFS=. read -r a b _ <<< "$1"
	[[ "$a" =~ ^[0-9]+$ ]] || return
	if [ "$a" = 10 ] || { [ "$a" = 172 ] && [ "$b" -ge 16 ] && [ "$b" -le 31 ]; } || { [ "$a" = 192 ] && [ "$b" = 168 ]; }; then echo privada
	elif [ "$a" = 100 ] && [ "$b" -ge 64 ] && [ "$b" -le 127 ]; then echo cgnat
	else echo publica; fi
}

IFS='|' read -r d_t d_res d_ip d_msg <<< "${E[darrera]}"
IFS='|' read -r ok_t ok_ip <<< "${E[darrera_ok]}"
noms=${E[noms]//,/, }
prim=${E[noms]%%,*}

if [ "${E[actiu]}" = 1 ] && [ "$d_res" != error ]; then badge=$(fnc_web_badge ACTIVAT)
elif [ "${C[actiu]}" = 1 ] && { [ "$d_res" = error ] || [ -n "${E[falta]}" ] || { [ "${E[wan]}" = 1 ] && [ "${E[actiu]}" != 1 ]; }; }; then badge="<span class=\"badge badge-err\">Error</span>"
else badge=$(fnc_web_badge DESACTIVAT); fi

fnc_web_capcalera "DNS dinámico"
fnc_web_titol "Gestión interna · DNS dinámico" "Un nombre (p. ej. mirouter.duckdns.org) que apunta siempre a la IP pública del router, aunque el operador la cambie: para entrar desde Internet (VPN) sin saberse la IP."
[ -n "$MISSATGE" ] && echo "<div class=\"msg-ok\">$(h "$MISSATGE" | sed 's/$/<br>/' | tr -d '\n' | sed 's/<br>$//')</div>"
[ -n "$ERROR" ] && echo "<div class=\"msg-error\">$(h "$ERROR" | sed 's/$/<br>/' | tr -d '\n' | sed 's/<br>$//')</div>"

######################################################################
###  Estado
######################################################################
echo "<div class=\"card\" id=\"estat\"><div class=\"card-head\"><h3>DNS dinámico</h3>$badge</div>"
if [ "${C[actiu]}" = 1 ] && [ -n "${E[falta]}" ]; then
	echo "<div class=\"msg-error\">Activado pero no puede funcionar: $(h "${E[falta]}"). Complétalo en <a href=\"#configuracio\">Configuración</a>.</div>"
elif [ "${C[actiu]}" = 1 ] && [ "${E[wan]}" != 1 ]; then
	echo "<div class=\"msg-avis\">Activado, pero la WAN está detenida: arrancará al iniciarla.</div>"
fi
echo "<div class=\"stat-row\"><span class=\"muted\">Nombre</span><b class=\"mono\">$(h "${noms:-—}")</b></div>"
echo "<div class=\"stat-row\"><span class=\"muted\">Proveedor</span><b>$([ "${C[proveidor]}" = dyndns2 ] && h "dyndns2 · ${C[servidor]:-sin servidor}" || echo "DuckDNS")</b></div>"
echo "<div class=\"stat-row\"><span class=\"muted\">IP publicada</span><b class=\"mono\">$(h "${ok_ip:-—}")$([ -n "$ok_t" ] && echo " <span class=\"muted\">· $(fnc_data "$ok_t")</span>")</b></div>"
if [ -n "$prim" ]; then
	if [ -z "${E[resolta]}" ]; then r="<span class=\"muted\">no resuelve (todavía)</span>"
	elif [ -n "$ok_ip" ] && [ "${E[resolta]}" = "$ok_ip" ]; then r="$(h "${E[resolta]}") <span class=\"badge badge-ok\">coincide</span>"
	else r="$(h "${E[resolta]}") <span class=\"badge badge-warn\">aún no coincide</span>"; fi
	echo "<div class=\"stat-row\"><span class=\"muted\">Qué dice el DNS de $(h "$prim")</span><b class=\"mono\">$r</b></div>"
fi
if [ -n "$d_t" ]; then
	[ "$d_res" = ok ] && rr="<span class=\"badge badge-ok\">OK</span>" || rr="<span class=\"badge badge-err\">Error</span>"
	echo "<div class=\"stat-row\"><span class=\"muted\">Última actualización</span><b>$(fnc_data "$d_t") $rr <span class=\"muted\">$(h "$d_msg")</span></b></div>"
fi
[ -n "${E[proper]}" ] && echo "<div class=\"stat-row\"><span class=\"muted\">Próxima comprobación</span><b>$(fnc_data "${E[proper]}") <span class=\"muted\">(cada ${C[interval]} min; solo avisa si la IP cambia)</span></b></div>"
tw=$(fnc_tipus "${E[ip_wan]}")
echo "<div class=\"stat-row\"><span class=\"muted\">IP de la WAN</span><b class=\"mono\">$(h "${E[ip_wan]:-—}")</b></div>"
if [ "$tw" = privada ] || [ "$tw" = cgnat ]; then
	echo "<div class=\"msg-avis\">La WAN tiene una IP $([ "$tw" = cgnat ] && echo "CGNAT (100.64.0.0/10): el operador comparte tu IP pública con otros clientes y desde Internet no se puede entrar; pide al operador una IP pública" || echo "privada: el router está detrás de otro router (el del operador). El nombre apuntará a la IP pública de ese router: para entrar desde Internet, abre (redirige) en él los puertos hacia $(h "${E[ip_wan]}")"). Usa «IP: la que vea el proveedor».</div>"
fi
echo "<div class=\"form-actions\">"
if [ "${C[actiu]}" = 1 ]; then
	fnc_boto desactivar "Desactivar" btn-danger
	fnc_boto actualitzar "Actualizar ahora"
else
	fnc_boto activar "Activar DNS dinámico" btn-primary
fi
echo "</div>"
[ -n "$prim" ] && echo "<p class=\"muted\">Para la VPN: pon <span class=\"mono\">$(h "$prim")</span> como <b>Dirección pública</b> en <a href=\"gestio_vpn.cgi#configuracio\">VPN → Configuración</a>; así los clientes siguen conectando aunque cambie la IP.</p>"
echo "</div>"

######################################################################
###  Cómo conseguir el nombre
######################################################################
cat <<EOM
<div class="card" id="duckdns"><h3>Cómo conseguir un nombre gratis con DuckDNS</h3>
<ol class="passos">
  <li>Entra en <a href="https://www.duckdns.org" target="_blank" rel="noopener noreferrer">www.duckdns.org</a> e inicia sesión (con una cuenta de GitHub, Google, Reddit o X). Es gratis, sin caducidad y no hay que confirmar nada cada mes.</li>
  <li>Escribe un subdominio libre (p. ej. <span class="mono">mirouter</span>) y pulsa <b>add domain</b>: tu nombre será <span class="mono">mirouter.duckdns.org</span>. Puedes tener hasta 5.</li>
  <li>Copia el <b>token</b> que sale arriba (tiene este aspecto: <span class="mono">a1b2c3d4-e5f6-...</span>) y pégalo abajo en <b>Token</b> junto con el subdominio. Pulsa <b>Guardar</b> y luego <b>Activar</b>.</li>
</ol>
<p class="muted">¿Otro proveedor? Elige «Otro (dyndns2)»: <b>Dynu</b> (gratis, sin confirmaciones; servidor <span class="mono">api.dynu.com</span>), <b>deSEC</b> (<span class="mono">update.dedyn.io</span>, usuario = el nombre, contraseña = el token) o <b>No-IP</b> (<span class="mono">dynupdate.no-ip.com</span>; el plan gratis pide confirmar el nombre cada 30 días).</p>
</div>
EOM

######################################################################
###  Configuración
######################################################################
[ "${C[token]}" = 1 ] && ph_tok="guardado · déjalo vacío para no cambiarlo" || ph_tok="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
cat <<EOM
<div class="card" id="configuracio"><h3>Configuración</h3>
<form method="post" action="gestio_ddns.cgi" id="form-ddns" class="form-depen">
<input type="hidden" name="accio" value="desar">
<div class="form-grid">
  <label>Proveedor</label>
  $(fnc_seg proveidor "${C[proveidor]}" duckdns "DuckDNS (recomendado)" dyndns2 "Otro (dyndns2)")
  <label for="dominis">Nombre</label>
  <input type="text" id="dominis" name="dominis" class="mono" maxlength="300" value="$(h "${C[dominis]}")" placeholder="p. ej. mirouter">
  <div class="hint" data-si="proveidor=duckdns">El subdominio de DuckDNS, sin <span class="mono">.duckdns.org</span>. Varios, separados por comas (hasta 5).</div>
  <div class="hint" data-si="proveidor=dyndns2">El nombre completo (p. ej. <span class="mono">mirouter.dynu.net</span>). Varios, separados por comas.</div>
  <label for="servidor" data-si="proveidor=dyndns2">Servidor del proveedor</label>
  <input type="text" id="servidor" name="servidor" class="mono" list="ddns-servidors" data-si="proveidor=dyndns2" value="$(h "${C[servidor]}")" placeholder="api.dynu.com">
  <datalist id="ddns-servidors"><option value="api.dynu.com">Dynu</option><option value="update.dedyn.io">deSEC</option><option value="dynupdate.no-ip.com">No-IP</option></datalist>
  <label for="usuari" data-si="proveidor=dyndns2">Usuario</label>
  <input type="text" id="usuari" name="usuari" maxlength="64" autocomplete="off" data-si="proveidor=dyndns2" value="$(h "${C[usuari]}")">
  <label for="token">Token / contraseña</label>
  <input type="password" id="token" name="token" class="mono" maxlength="128" autocomplete="new-password" placeholder="$(h "$ph_tok")">
  <div class="hint">Se guarda solo en el router (<span class="mono">/etc/dvelazquez/ddns</span>, solo root): no sale en el DEBUG-LOG ni en el paquete de configuración del TFTP.</div>
  <label>IP que se publica</label>
  $(fnc_seg ip "${C[ip]}" auto "La que vea el proveedor" wan "La de la interfaz WAN")
  <div class="hint">«La que vea el proveedor» (recomendado) funciona aunque el router esté detrás del router del operador. «La de la WAN» solo si la WAN tiene IP pública.</div>
  <label for="interval">Comprobar cada</label>
  <input type="number" id="interval" name="interval" min="1" max="60" required value="$(h "${C[interval]}")">
  <div class="hint">Minutos (1-60). Solo se avisa al proveedor si la IP ha cambiado (y una vez al día).</div>
</div>
<div class="form-actions"><button type="submit">Guardar$([ "${C[actiu]}" = 1 ] && echo " y aplicar")</button></div>
</form>
</div>
EOM

######################################################################
###  Registro
######################################################################
echo "<div class=\"card\" id=\"registre\"><div class=\"card-head\"><h3>Últimas actualizaciones</h3><a class=\"btn btn-sm\" href=\"gestio_ddns.cgi#registre\">Actualizar</a></div>"
if [ ${#REGISTRE[@]} -eq 0 ]; then
	echo "<p class=\"muted\">Todavía no se ha avisado nunca al proveedor.</p>"
else
	echo "<table><thead><tr><th>Fecha</th><th>Resultado</th><th>IP</th><th>Mensaje</th></tr></thead><tbody>"
	for l in "${REGISTRE[@]}"; do
		IFS='|' read -r t res ip msg <<< "$l"
		[ "$res" = ok ] && rr="<span class=\"badge badge-ok\">OK</span>" || rr="<span class=\"badge badge-err\">Error</span>"
		echo "<tr><td>$(fnc_data "$t")</td><td>$rr</td><td class=\"mono\">$(h "${ip:-—}")</td><td>$(h "$msg")</td></tr>"
	done
	echo "</tbody></table>"
fi
echo "<p class=\"muted\">Solo se apuntan los avisos al proveedor: las comprobaciones sin cambios no.</p></div>"

fnc_web_peu
