#!/bin/bash

# Gestión interna → TFTP: servidor para bajar la configuración del router y
# subir una nueva desde un equipo de la VLAN Admin (como el "copy
# running-config tftp:" de un router Cisco)

source ../../scripts/utils/web_lan

ERROR=""
MISSATGE=""

# Texto para la URL (%XX de cada byte)
fnc_url() {
	printf '%s' "$1" | head -c 900 | od -An -tx1 | tr -d ' \n' | sed 's/../%&/g'
}

# Respuesta de una orden: se vuelve a la página por GET (al recargar no se
# repite la acción) con las líneas OK como mensaje y las de error como error.
# $2: sección de la página
fnc_tftp_resposta() {
	local m e
	m=$(grep -v '^Error' <<< "$1" | grep -v '^\s*$')
	e=$(grep '^Error' <<< "$1")
	fnc_web_redirigeix "gestio_tftp.cgi?m=$(fnc_url "$m")&e=$(fnc_url "$e")${2:+#$2}"
}

if [ "$REQUEST_METHOD" = "POST" ]; then
	fnc_web_llegir_post
	if ! fnc_web_mateix_origen; then
		ERROR="Petición rechazada: origen no válido."
	else
		# Campo sin espacios (el CLI separa los parámetros por espacios)
		camp() { fnc_web_camp "$1" | tr -d '[:space:]'; }
		case "$(fnc_web_camp accio)" in
		activar) fnc_tftp_resposta "$(fnc_dvelazquez gestio tftp activar)" ;;
		desactivar) fnc_tftp_resposta "$(fnc_dvelazquez gestio tftp desactivar)" ;;
		aplicar) fnc_tftp_resposta "$(fnc_dvelazquez gestio tftp aplicar)" ;;
		exportar) fnc_tftp_resposta "$(fnc_dvelazquez gestio tftp exportar)" fitxers ;;
		esborrar) fnc_tftp_resposta "$(fnc_dvelazquez gestio tftp esborrar)" fitxers ;;
		switch_baixar)
			# Copia de un switch TP-Link Omada: las contraseñas van codificadas %XX
			# (el CLI separa los parámetros por espacios); el DEBUG-LOG no las guarda
			ordre=(gestio tftp switch baixar "ip=$(camp sw_ip)" "usuari=$(camp sw_usuari)" "clau=$(fnc_url "$(fnc_web_camp sw_clau)")")
			sw_enable=$(fnc_web_camp sw_enable)
			[ -n "$sw_enable" ] && ordre+=("enable=$(fnc_url "$sw_enable")")
			ordre+=("metode=$(camp sw_metode)" "desa=$([ "$(camp sw_desa)" = 1 ] && echo 1 || echo 0)")
			[ -n "$(camp sw_port)" ] && ordre+=("port=$(camp sw_port)")
			fnc_tftp_resposta "$(fnc_dvelazquez "${ordre[@]}")" switch
			;;
		switch_esborrar)
			fnc_tftp_resposta "$(fnc_dvelazquez gestio tftp switch esborrar "$(camp nom)")" switch ;;
		comprovar | ara | guardada)
			fnc_tftp_resposta "$(fnc_dvelazquez gestio tftp importar "$(fnc_web_camp accio)")" fitxers ;;
		desar)
			ip=auto; [ "$(camp ip_mode)" = manual ] && ip=$(camp ip)
			clients=auto; [ "$(camp clients_mode)" = manual ] && clients=$(camp clients)
			rebutja=""
			for o in blksize blksize2 tsize timeout utimeout rollover; do
				[ "$(camp "r_$o")" = 1 ] && rebutja+="${rebutja:+,}$o"
			done
			fnc_tftp_resposta "$(fnc_dvelazquez gestio tftp guardar "ip=${ip:-x}" "port=$(camp port)" "clients=${clients:-x}" \
				"carpeta=$(camp carpeta)" "pujada=$(camp pujada)" "publica=$(camp publica)" \
				"fitxer_baixada=$(camp fitxer_baixada)" "fitxer_pujada=$(camp fitxer_pujada)" "autoaplica=$(camp autoaplica)" \
				"umask=$(camp umask)" "bloc=$(camp bloc)" "reintent=$(camp reintent)" "ports_dades=$(camp ports_dades)" \
				"detall=$(camp detall)" "rebutja=$rebutja" "permissiu=$(camp permissiu)")" configuracio
			;;
		*) ERROR="Acción desconocida." ;;
		esac
	fi
fi

[ -z "$ERROR" ] && ERROR=$(fnc_web_get e)
MISSATGE=$(fnc_web_get m)

######################################################################
###  Datos
######################################################################
declare -A C=() E=()
while IFS='|' read -r clau valor; do [ -n "$clau" ] && C[$clau]="$valor"; done < <(fnc_dvelazquez gestio tftp mostrar)
while IFS='|' read -r clau valor; do [ -n "$clau" ] && E[$clau]="$valor"; done < <(fnc_dvelazquez gestio tftp estat)
mapfile -t FITXERS < <(fnc_dvelazquez gestio tftp fitxers | grep '|')
REGISTRE=$(fnc_dvelazquez gestio tftp registre 30)
declare -A SW=()
while IFS='|' read -r clau valor; do [ -n "$clau" ] && SW[$clau]="$valor"; done < <(fnc_dvelazquez gestio tftp switch mostrar)
mapfile -t COPIES < <(fnc_dvelazquez gestio tftp switch copies | grep '|')

# Red de la VLAN Admin (br0.1)
IFS='|' read -r ADMIN_NOM _ ADMIN_XARXA ADMIN_GW _ <<< "$(fnc_dvelazquez lan configurar vlan mostrar | awk -F'|' '$2 == 1 && ($5 == "br0" || $5 == "") {print; exit}')"
ADMIN_GW=${ADMIN_GW%/*}

IP_SRV="${E[ip]:-${ADMIN_GW:-10.0.1.1}}"
PORT="${C[port]:-69}"
F_BAIXADA="${C[fitxer_baixada]:-dvelazquez-config.tgz}"
F_PUJADA="${C[fitxer_pujada]:-dvelazquez-subida.tgz}"

h() { fnc_web_html "$1"; }

# 12345 -> "12,1 KB"
fnc_mida() {
	local b="$1"
	[[ "$b" =~ ^[0-9]+$ ]] || { echo "—"; return; }
	if [ "$b" -ge 1048576 ]; then
		awk -v b="$b" 'BEGIN { printf "%.1f MB", b / 1048576 }' | tr . ,
	elif [ "$b" -ge 1024 ]; then
		awk -v b="$b" 'BEGIN { printf "%.1f KB", b / 1024 }' | tr . ,
	else
		echo "$b bytes"
	fi
}

fnc_data() {
	[[ "$1" =~ ^[0-9]+$ ]] && date -d "@$1" '+%d/%m/%Y %H:%M:%S' || echo "—"
}

# Botón de acción (formulario POST de un solo botón). $1 acción, $2 texto, $3 clase, $4 confirmación
fnc_boto() {
	echo "<form method=\"post\" action=\"gestio_tftp.cgi\"$([ -n "$4" ] && echo " data-confirm=\"$(h "$4")\"")><input type=\"hidden\" name=\"accio\" value=\"$1\"><button type=\"submit\" class=\"btn-sm ${3:-}\">$2</button></form>"
}

# Control segmentado de dos opciones. $1 nombre, $2 valor actual, $3 valor A, $4 texto A, $5 valor B, $6 texto B
fnc_seg() {
	local a="" b=""
	[ "$2" = "$5" ] && b=" checked" || a=" checked"
	echo "<div class=\"seg\"><input type=\"radio\" id=\"$1-a\" name=\"$1\" value=\"$3\"$a><label class=\"seg-N\" for=\"$1-a\">$4</label><input type=\"radio\" id=\"$1-b\" name=\"$1\" value=\"$5\"$b><label class=\"seg-on\" for=\"$1-b\">$6</label></div>"
}

fnc_web_capcalera "TFTP"
fnc_web_titol "Gestión interna · TFTP" "Servidor TFTP para descargar la configuración del router y subir una nueva. Solo responde a equipos de la VLAN de administración ($(h "${ADMIN_NOM:-Admin}"), br0.1)."

[ -n "$MISSATGE" ] && echo "<div class=\"msg-ok\">$(h "$MISSATGE" | sed 's/$/<br>/' | tr -d '\n' | sed 's/<br>$//')</div>"
[ -n "$ERROR" ] && echo "<div class=\"msg-error\">$(h "$ERROR" | sed 's/$/<br>/' | tr -d '\n' | sed 's/<br>$//')</div>"

######################################################################
###  Estado
######################################################################
if [ "${E[actiu]}" = 1 ]; then badge=$(fnc_web_badge ACTIVAT); else badge=$(fnc_web_badge DESACTIVAT); fi
echo "<div class=\"card\"><div class=\"card-head\"><h3>Servidor TFTP</h3>$badge</div>"
if [ "${E[instalat]}" != 1 ]; then
	echo "<div class=\"msg-error\">Falta el servidor TFTP (paquete <span class=\"mono\">tftpd-hpa</span>). Instálalo con <span class=\"mono\">sudo apt install tftpd-hpa</span> o vuelve a ejecutar el instalador de DVelázquez.</div>"
elif [ "${C[actiu]}" = 1 ] && [ "${E[admin]}" != 1 ]; then
	echo "<div class=\"msg-avis\">El TFTP está activado, pero la LAN está detenida: arrancará al iniciarla (escucha en la VLAN Admin). <a class=\"btn btn-sm\" href=\"/dvelazquez/lan/lan.cgi?comand=iniciar\">Iniciar la LAN</a></div>"
elif [ "${C[actiu]}" = 1 ] && [ "${E[actiu]}" != 1 ]; then
	echo "<div class=\"msg-avis\">El TFTP está activado pero no está en marcha: revisa el registro de abajo y pulsa <b>Reiniciar servidor</b>.</div>"
fi
echo "<div class=\"stat-row\"><span class=\"muted\">Escucha en</span><b class=\"mono\">$(h "${E[ip]:-—}") · UDP $(h "$PORT")</b></div>"
echo "<div class=\"stat-row\"><span class=\"muted\">Equipos que pueden usarlo</span><b class=\"mono\">$(h "${E[clients]:-—}") <span class=\"muted\">por br0.1 (VLAN ${ADMIN_NOM:-Admin})</span></b></div>"
echo "<div class=\"stat-row\"><span class=\"muted\">Carpeta</span><b class=\"mono\">$(h "${C[carpeta]}")</b></div>"
echo "<div class=\"stat-row\"><span class=\"muted\">Descargar la configuración</span><b>$([ "${C[publica]}" = 1 ] && echo "Sí · <span class=\"mono\">$(h "$F_BAIXADA")</span>" || echo "No")</b></div>"
echo "<div class=\"stat-row\"><span class=\"muted\">Subir una configuración</span><b>$([ "${C[pujada]}" = 1 ] && echo "Sí · <span class=\"mono\">$(h "$F_PUJADA")</span>$([ "${C[autoaplica]}" = 1 ] && echo " · se aplica al recibirla")" || echo "No")</b></div>"
echo "<div class=\"form-actions\">"
if [ "${C[actiu]}" = 1 ]; then
	fnc_boto desactivar "Desactivar" "btn-danger"
	fnc_boto aplicar "Reiniciar servidor"
else
	fnc_boto activar "Activar TFTP" "btn-primary"
fi
echo "</div></div>"

######################################################################
###  Cómo acceder desde fuera
######################################################################
host="$IP_SRV"; url="tftp://$IP_SRV"
[ "$PORT" != 69 ] && { host="$IP_SRV $PORT"; url="tftp://$IP_SRV:$PORT"; }
n=0
fnc_ordre() {
	n=$((n + 1))
	echo "<div class=\"ordre\"><span class=\"muted\">$1</span><code id=\"o$n\">$(h "$2")</code><button type=\"button\" class=\"btn-sm\" data-copia=\"o$n\">Copiar</button></div>"
}
echo "<div class=\"card\" id=\"acces\"><h3>Cómo acceder desde un equipo de la VLAN Admin</h3>"
echo "<p class=\"muted\">Conecta el equipo a un puerto con la VLAN <b>$(h "${ADMIN_NOM:-Admin}")</b> sin etiquetar (o a un switch con esa VLAN) y dale una IP de <span class=\"mono\">$(h "${E[clients]:-$ADMIN_XARXA}")</span>. Desde cualquier otra VLAN, desde la WAN o desde otra red, el router descarta las peticiones (cortafuegos, cadena <span class=\"mono\">DVELAZQUEZ_TFTP</span>). TFTP no pide usuario ni contraseña: por eso solo se abre en la VLAN de administración.</p>"
echo "<h4 class=\"stat-label\">Descargar la configuración actual</h4><div class=\"ordres\">"
fnc_ordre "Linux (tftp-hpa)" "tftp -m binary $host -c get $F_BAIXADA"
fnc_ordre "Linux / Windows (curl)" "curl -o $F_BAIXADA $url/$F_BAIXADA"
[ "$PORT" = 69 ] && fnc_ordre "Windows (cliente TFTP)" "tftp -i $IP_SRV GET $F_BAIXADA"
echo "</div>"
[ "${C[publica]}" != 1 ] && echo "<p class=\"muted\">La descarga está desactivada: actívala en <a href=\"#configuracio\">Configuración</a> (Publicar la configuración).</p>"
echo "<h4 class=\"stat-label\" style=\"margin-top:16px\">Subir una configuración</h4><div class=\"ordres\">"
fnc_ordre "Linux (tftp-hpa)" "tftp -m binary $host -c put $F_BAIXADA $F_PUJADA"
fnc_ordre "Linux / Windows (curl)" "curl -T $F_BAIXADA $url/$F_PUJADA"
[ "$PORT" = 69 ] && fnc_ordre "Windows (cliente TFTP)" "tftp -i $IP_SRV PUT $F_BAIXADA $F_PUJADA"
echo "</div>"
if [ "${C[pujada]}" != 1 ]; then
	echo "<p class=\"muted\">La subida está desactivada: actívala en <a href=\"#configuracio\">Configuración</a> (Permitir subir).</p>"
else
	echo "<p class=\"muted\">Solo se acepta el nombre <span class=\"mono\">$(h "$F_PUJADA")</span>: cualquier otra subida se rechaza. $([ "${C[autoaplica]}" = 1 ] && echo "Al recibirlo, DVelázquez lo comprueba y lo <b>aplica solo</b>." || echo "Al recibirlo aparece en <a href=\"#fitxers\">Archivos</a>, donde puedes comprobarlo y aplicarlo.")</p>"
fi
[ "$PORT" != 69 ] && echo "<p class=\"muted\">El cliente TFTP de Windows solo usa el puerto 69: con el puerto $(h "$PORT") usa curl.</p>"
echo "<p class=\"muted\">El cliente TFTP de Windows se activa con <span class=\"mono\">dism /online /Enable-Feature /FeatureName:TFTP</span> (como administrador). El archivo es un <span class=\"mono\">.tgz</span> con la base de datos y los <span class=\"mono\">.conf</span> del router: se puede subir tal como se ha bajado, o el de otro router DVelázquez.</p>"
echo "</div>"

######################################################################
###  Archivos
######################################################################
echo "<div class=\"card\" id=\"fitxers\"><h3>Archivos</h3>"
IFS='|' read -r b_mida b_data <<< "${E[baixada]}"
echo "<div class=\"fitxer-tftp\"><span class=\"chip chip-t\">Descarga</span><span class=\"nom\">$(h "$F_BAIXADA")</span>"
if [ -n "$b_mida" ]; then
	echo "<span class=\"muted\">$(fnc_mida "$b_mida") · configuración en uso del $(fnc_data "$b_data")</span>"
else
	echo "<span class=\"muted\">todavía no se ha publicado</span>"
fi
echo "<span class=\"spacer\"></span>"
fnc_boto exportar "Publicar ahora"
echo "</div>"
echo "<p class=\"muted\">Se publica la configuración <b>en uso</b> al activar el servidor, cada vez que pulsas <b>Guardar Config</b> y con <b>Publicar ahora</b>.</p>"

IFS='|' read -r p_mida p_data <<< "${E[pujada]}"
echo "<div class=\"fitxer-tftp\"><span class=\"chip chip-u\">Subida</span><span class=\"nom\">$(h "$F_PUJADA")</span>"
if [ -n "$p_mida" ]; then
	echo "<span class=\"muted\">$(fnc_mida "$p_mida") · recibido el $(fnc_data "$p_data")</span><span class=\"spacer\"></span>"
	fnc_boto comprovar "Comprobar"
	fnc_boto ara "Aplicar ahora" "btn-primary" "Se pararán WAN, LAN y Enrutar y arrancarán con la configuración del archivo (la conexión con la web se puede cortar unos segundos). ¿Seguir?"
	fnc_boto guardada "Cargar al reiniciar" "" "El archivo pasará a ser la configuración guardada: se cargará la próxima vez que se encienda el router. ¿Seguir?"
	fnc_boto esborrar "Borrar" "btn-danger" "¿Borrar el archivo subido?"
else
	echo "<span class=\"muted\">no se ha recibido ninguno$([ "${C[pujada]}" != 1 ] && echo " (la subida está desactivada)")</span>"
fi
echo "</div>"

IFS='|' read -r d_data d_mode d_res d_msg <<< "${E[darrera]}"
if [ -n "$d_data" ]; then
	case "$d_mode" in ara) t="aplicada al momento" ;; guardada) t="cargada como configuración guardada" ;; auto) t="aplicación automática" ;; *) t="$d_mode" ;; esac
	if [ "$d_res" = ok ]; then
		echo "<div class=\"msg-ok\">Última importación ($(fnc_data "$d_data"), $(h "$t")): $(h "$d_msg")</div>"
	else
		echo "<div class=\"msg-error\">Última importación ($(fnc_data "$d_data"), $(h "$t")): no se ha cargado. $(h "$d_msg")</div>"
	fi
fi

echo "<table><thead><tr><th>Archivo de la carpeta</th><th>Tamaño</th><th>Fecha</th></tr></thead><tbody>"
for f in "${FITXERS[@]}"; do
	IFS='|' read -r nom mida data <<< "$f"
	echo "<tr><td class=\"mono\">$(h "$nom")</td><td>$(fnc_mida "$mida")</td><td>$(fnc_data "$data")</td></tr>"
done
[ ${#FITXERS[@]} -eq 0 ] && echo "<tr><td colspan=\"3\" class=\"muted\">La carpeta está vacía.</td></tr>"
echo "</tbody></table></div>"

######################################################################
###  Copia de un switch TP-Link Omada
######################################################################
sw_metode="${SW[metode]:-ssh}"
cat <<EOM
<div class="card" id="switch"><div class="card-head"><h3>Copia de un switch TP-Link Omada</h3><span class="chip chip-t">SG2210MP</span></div>
<p class="muted">El router entra en el switch por SSH (o Telnet) con el usuario y la contraseña que le digas y le ordena enviar su configuración por TFTP al router. La copia se guarda aquí y la puedes descargar a tu equipo. No hace falta tener activado el servidor TFTP: para cada copia se abre un TFTP aparte que solo acepta ese switch y se cierra al acabar.</p>
<p class="muted">En el switch deben estar activados el SSH (o Telnet) y el usuario debe ser administrador. Lo que hace en el switch: <span class="mono">enable</span> y <span class="mono">copy startup-config tftp ip-address &lt;router&gt; filename &lt;archivo&gt;</span>.</p>
<form method="post" action="gestio_tftp.cgi" id="form-switch" data-espera="Copiando la configuración del switch...">
<input type="hidden" name="accio" value="switch_baixar">
<div class="form-grid">
  <label for="sw_ip">IP del switch</label>
  <input type="text" id="sw_ip" name="sw_ip" class="mono" required pattern="$PATRO_IP" value="$(h "${SW[ip]}")" placeholder="p. ej. 10.0.1.2">
  <div class="hint">La IP de gestión del switch. Debe estar en una VLAN de la LAN del router (lo normal: la VLAN Admin).</div>
  <label for="sw_usuari">Usuario</label>
  <input type="text" id="sw_usuari" name="sw_usuari" required maxlength="32" pattern="[A-Za-z0-9._@-]{1,32}" autocomplete="off" value="$(h "${SW[usuari]}")" placeholder="admin">
  <label for="sw_clau">Contraseña</label>
  <input type="password" id="sw_clau" name="sw_clau" required maxlength="64" autocomplete="new-password">
  <div class="hint">No se guarda en el router: se usa solo para esta copia y no aparece en el DEBUG-LOG.</div>
  <label>Conexión</label>
  $(fnc_seg sw_metode "$sw_metode" ssh "SSH" telnet "Telnet")
  <label for="sw_desa">Antes de copiar</label>
  <div class="checks"><label><input type="checkbox" id="sw_desa" name="sw_desa" value="1"$([ "${SW[desa]}" = 1 ] && echo " checked")>Guardar en el switch los cambios sin guardar</label></div>
  <div class="hint">La copia es la configuración <b>guardada</b> del switch (startup-config). Marca la casilla si has cambiado algo en el switch sin pulsar «Save» (hace <span class="mono">copy running-config startup-config</span>).</div>
</div>
<details class="sw-opcions"><summary>Opciones avanzadas</summary>
<div class="form-grid">
  <label for="sw_port">Puerto</label>
  <input type="number" id="sw_port" name="sw_port" min="1" max="65535" value="$(h "${SW[port]}")" placeholder="22 (SSH) / 23 (Telnet)">
  <label for="sw_enable">Contraseña de enable</label>
  <input type="password" id="sw_enable" name="sw_enable" maxlength="64" autocomplete="new-password" placeholder="solo si el switch la pide">
</div>
</details>
<div class="form-actions"><button type="submit" class="btn-primary">Copiar y guardar la configuración</button></div>
</form>
EOM
if [ "${SW[python]}" != 1 ] || [ "${SW[tftpd]}" != 1 ]; then
	echo "<div class=\"msg-error\">Faltan programas para la copia:$([ "${SW[python]}" != 1 ] && echo " <span class=\"mono\">python3</span>")$([ "${SW[tftpd]}" != 1 ] && echo " <span class=\"mono\">tftpd-hpa</span>"). Vuelve a ejecutar el instalador (<span class=\"mono\">sudo bash install/install_dvz -a</span>).</div>"
fi
echo "<h4 class=\"stat-label\" style=\"margin-top:16px\">Copias guardadas en el router</h4>"
echo "<table class=\"sw-copies\"><thead><tr><th>Switch</th><th>Fecha</th><th>Tamaño</th><th></th></tr></thead><tbody>"
for c in "${COPIES[@]}"; do
	IFS='|' read -r nom mida data cip <<< "$c"
	echo "<tr><td class=\"mono\">$(h "$cip")</td><td>$(fnc_data "$data")</td><td>$(fnc_mida "$mida")</td><td class=\"accions\"><a class=\"btn btn-sm\" href=\"gestio_switch_descarga.cgi?nom=$(h "$nom")\" download>Descargar</a> <form method=\"post\" action=\"gestio_tftp.cgi\" class=\"form-inline\" data-confirm=\"¿Borrar la copia $(h "$nom")?\"><input type=\"hidden\" name=\"accio\" value=\"switch_esborrar\"><input type=\"hidden\" name=\"nom\" value=\"$(h "$nom")\"><button type=\"submit\" class=\"btn-sm btn-danger\">Borrar</button></form></td></tr>"
done
[ ${#COPIES[@]} -eq 0 ] && echo "<tr><td colspan=\"4\" class=\"muted\">Todavía no hay ninguna copia.</td></tr>"
echo "</tbody></table><p class=\"muted\">Se guardan las 30 últimas en <span class=\"mono\">/var/lib/dvelazquez/tftp/switch</span> (solo root). Para volver a cargar una en el switch: en su web, <b>System Tools → Backup &amp; Restore</b>.</p></div>"

######################################################################
###  Configuración
######################################################################
ip_manual=auto; [ "${C[ip]}" != auto ] && ip_manual=manual
cl_manual=auto; [ "${C[clients]}" != auto ] && cl_manual=manual
detall_opts=""
for d in 0 1 2 3 4; do
	case $d in 0) t="Solo errores" ;; 1) t="Normal (cada transferencia)" ;; 2) t="Detallado" ;; 3) t="Muy detallado" ;; 4) t="Depuración" ;; esac
	[ "$d" = "${C[detall]}" ] && sel=" selected" || sel=""
	detall_opts+="<option value=\"$d\"$sel>$d · $t</option>"
done
checks=""
for o in blksize blksize2 tsize timeout utimeout rollover; do
	[[ ",${C[rebutja]}," == *",$o,"* ]] && chk=" checked" || chk=""
	checks+="<label><input type=\"checkbox\" name=\"r_$o\" value=\"1\"$chk>$o</label>"
done
[ "${C[ip]}" = auto ] && v_ip="" || v_ip="${C[ip]}"
[ "${C[clients]}" = auto ] && v_cl="" || v_cl="${C[clients]}"

cat <<EOM
<div class="card" id="configuracio"><h3>Configuración</h3>
<form method="post" action="gestio_tftp.cgi" id="form-tftp">
<input type="hidden" name="accio" value="desar">
<div class="form-grid">
  <h4>Red · siempre en la VLAN Admin ($(h "${ADMIN_XARXA:-br0.1}"))</h4>
  <label>IP del servidor</label>
  $(fnc_seg ip_mode "$ip_manual" auto "La del router ($(h "${ADMIN_GW:-br0.1}"))" manual "Otra IP")
  <label for="ip" id="fila-ip">IP propia del TFTP</label>
  <input type="text" id="ip" name="ip" class="mono" pattern="$PATRO_IP" value="$(h "$v_ip")" placeholder="p. ej. 10.0.1.250">
  <div class="hint" id="fila-ip-hint">Una IP libre de $(h "${ADMIN_XARXA:-la VLAN Admin}"): se añade a br0.1 solo para el TFTP.</div>
  <label for="port">Puerto UDP</label>
  <input type="number" id="port" name="port" min="1" max="65535" required value="$(h "$PORT")">
  <div class="hint">El estándar es el 69 (el cliente de Windows solo usa ese). El 67 y el 68 son del DHCP.</div>
  <label>Equipos que pueden usarlo</label>
  $(fnc_seg clients_mode "$cl_manual" auto "Toda la VLAN Admin" manual "Solo una parte")
  <label for="clients" id="fila-clients">Red o equipo permitido</label>
  <input type="text" id="clients" name="clients" class="mono" pattern="$PATRO_IP/[0-9]{1,2}" value="$(h "$v_cl")" placeholder="p. ej. 10.0.1.10/32">
  <div class="hint" id="fila-clients-hint">En formato CIDR y dentro de $(h "${ADMIN_XARXA:-la VLAN Admin}"): un equipo es <span class="mono">/32</span>.</div>

  <h4>Archivos</h4>
  <label for="carpeta">Carpeta</label>
  <input type="text" id="carpeta" name="carpeta" class="mono" required pattern="/[A-Za-z0-9._/-]+" value="$(h "${C[carpeta]}")">
  <div class="hint">Raíz del TFTP (los clientes no pueden salir de ella). Dentro de <span class="mono">/srv</span> o en <span class="mono">/tftpboot</span>; se crea si no existe.</div>
  <label>Publicar la configuración</label>
  $(fnc_seg publica "${C[publica]}" 0 "No" 1 "Sí, para descargarla")
  <label for="fitxer_baixada" id="fila-fbaixada">Archivo de descarga</label>
  <input type="text" id="fitxer_baixada" name="fitxer_baixada" class="mono" pattern="[A-Za-z0-9][A-Za-z0-9._-]{0,63}" value="$(h "$F_BAIXADA")">
  <label>Permitir subir</label>
  $(fnc_seg pujada "${C[pujada]}" 0 "No" 1 "Sí, un archivo de configuración")
  <label for="fitxer_pujada" id="fila-fpujada">Archivo de subida</label>
  <input type="text" id="fitxer_pujada" name="fitxer_pujada" class="mono" pattern="[A-Za-z0-9][A-Za-z0-9._-]{0,63}" value="$(h "$F_PUJADA")">
  <label id="fila-auto">Al recibirlo</label>
  $(fnc_seg autoaplica "${C[autoaplica]}" 0 "Esperar (aplicar desde aquí)" 1 "Aplicarlo solo")
  <div class="hint" id="fila-auto-hint">«Aplicarlo solo»: en cuanto acaba la subida, DVelázquez comprueba el archivo y, si es válido, para el router y arranca con esa configuración. Cualquiera de la red permitida podría cambiar la configuración: úsalo solo si la VLAN Admin es de confianza.</div>

  <h4>Opciones del servidor (tftpd-hpa)</h4>
  <label for="umask">Umask de los archivos subidos</label>
  <input type="text" id="umask" name="umask" class="mono" required pattern="[0-7]{3}" value="$(h "${C[umask]}")">
  <div class="hint">077 (por defecto): el archivo subido solo lo lee DVelázquez; con 022 los demás clientes también podrían bajarlo.</div>
  <label for="bloc">Tamaño máximo de bloque</label>
  <input type="number" id="bloc" name="bloc" min="0" max="65464" required value="$(h "${C[bloc]}")">
  <div class="hint">Bytes (512-65464); 0 = el que pida el cliente. Bájalo (p. ej. 1468) si hay problemas con la MTU.</div>
  <label for="reintent">Reintento</label>
  <input type="number" id="reintent" name="reintent" min="100" max="60000" required value="$(h "${C[reintent]}")">
  <div class="hint">Milisegundos antes de volver a enviar un paquete sin respuesta (por defecto 1000).</div>
  <label for="ports_dades">Puertos de datos</label>
  <input type="text" id="ports_dades" name="ports_dades" class="mono" pattern="([0-9]{4,5}:[0-9]{4,5})?" value="$(h "${C[ports_dades]}")" placeholder="cualquiera (p. ej. 50000:50100)">
  <div class="hint">Rango UDP de las transferencias (inicio:fin); vacío = cualquiera.</div>
  <label for="detall">Registro</label>
  <select id="detall" name="detall">$detall_opts</select>
  <label>Rechazar opciones</label>
  <div class="checks">$checks</div>
  <div class="hint">Opciones de TFTP (RFC 2347-2349) que el servidor no aceptará. Normalmente ninguna.</div>
  <label>Modo permisivo</label>
  $(fnc_seg permissiu "${C[permissiu]}" 0 "No" 1 "Sí")
  <div class="hint">Desactiva las comprobaciones extra de permisos de tftpd-hpa. Con la subida activada se usa siempre (si no, tftpd-hpa no deja crear el archivo); sin subida, mejor «No».</div>
</div>
<div class="form-actions"><button type="submit">Guardar$([ "${C[actiu]}" = 1 ] && echo " y aplicar")</button></div>
</form>
</div>
EOM

######################################################################
###  Registro
######################################################################
echo "<div class=\"card\" id=\"registre\"><div class=\"card-head\"><h3>Registro del servidor</h3><a class=\"btn btn-sm\" href=\"gestio_tftp.cgi#registre\">Actualizar</a></div>"
if [ -n "$(tr -d '[:space:]' <<< "$REGISTRE")" ]; then
	echo "<pre class=\"registre\">$(h "$REGISTRE")</pre>"
else
	echo "<p class=\"muted\">Todavía no hay nada en el registro.</p>"
fi
echo "</div>"

fnc_web_peu
