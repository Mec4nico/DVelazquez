#!/bin/bash

source ../../scripts/utils/web_lan

MISSATGE=""
ERROR=""

######################################################################
###  Guardar (POST)
######################################################################

ECO=0
if [ "$REQUEST_METHOD" = "POST" ]; then
	fnc_web_llegir_post
	if ! fnc_web_mateix_origen; then
		# No se vuelve a mostrar nada de lo enviado
		ERROR="Petición rechazada: origen no válido."
	else
		ECO=1
		mode=$(fnc_web_camp mode)
		int=$(fnc_web_camp int)
		ip=$(fnc_web_camp ip)
		pe=$(fnc_web_camp pe)
		dns=$(fnc_web_camp dns)
		if [ -z "$int" ]; then
			ERROR="Elige el puerto WAN."
		elif ! fnc_web_valida_iface "$int"; then
			ERROR="Puerto WAN no válido."
		elif [ "$mode" = manual ] && ! { fnc_web_valida_ip_cidr "$ip" && fnc_web_valida_ip "$pe" && fnc_web_valida_ip "$dns"; }; then
			ERROR="IP, puerta de enlace o DNS no válidos."
		elif [ "$mode" != dhcp ] && [ "$mode" != manual ]; then
			ERROR="Error: modo no válido"
		else
			[ "$mode" = dhcp ] && ip="" pe="" dns=""
			# Si va bien, la orden no escribe nada: se comprueba que el servicio
			# responda y que lo guardado sea lo pedido
			if ! fnc_web_ordre - wan configurar guardar "$mode" "$int" ${ip:+"$ip" "$pe" "$dns"}; then
				ERROR="$ERROR_ORDRE"
			else
				read -r g_mode g_int g_ip g_pe g_dns <<< "$(fnc_dvelazquez wan configurar mostrar parametres)"
				if [ "$g_mode $g_int" != "$mode $int" ] || { [ "$mode" = manual ] && [ "$g_ip $g_pe $g_dns" != "$ip $pe $dns" ]; }; then
					ERROR="No se ha podido comprobar que la configuración se haya guardado. $MSG_SENSE_RESPOSTA"
				else
					MISSATGE="Configuración guardada. Si la WAN estaba en marcha, se ha reiniciado con la nueva configuración."
				fi
			fi
		fi
	fi
fi

######################################################################
###  Configuración actual
######################################################################

fnc_lan_carregar
read -r conf_mode conf_int conf_ip conf_pe conf_dns <<< "$(fnc_dvelazquez wan configurar mostrar parametres)"

# Si ha habido un error, se mantienen los valores que se han enviado
# (solo si la petición venía de la propia web)
if [ -n "$ERROR" ] && [ "$ECO" = 1 ]; then
	conf_mode="$mode"; conf_int="$int"; conf_ip="$ip"; conf_pe="$pe"; conf_dns="$dns"
fi

fnc_web_capcalera "Configuración de la WAN"
fnc_web_titol "Configuración de la WAN" "Puerto y direccionamiento de la conexión a Internet"
[ -n "$MISSATGE" ] && fnc_web_ok "$MISSATGE"
[ -n "$ERROR" ] && fnc_web_error "$ERROR"

check_dhcp=""
check_manual=""
if [ "$conf_mode" = "manual" ]; then
	check_manual="checked"
else
	check_dhcp="checked"
fi

echo "<form method=\"POST\" action=\"wan-configurar.cgi\" autocomplete=\"off\">"

# --- Puerto WAN ---
echo "<div class=\"card\">"
echo "  <div class=\"card-head\"><h3>Puerto WAN</h3><span class=\"muted\">Haz clic en el puerto conectado a Internet</span></div>"
echo "  <div class=\"faceplate\" data-editor=\"wan\">"
for p in "${PORT_IFACES[@]}"; do
	if [ "$p" = "$conf_int" ]; then
		fnc_lan_port button "$p" W "WAN" "" "is-sel"
	else
		fnc_lan_port button "$p" N " "
	fi
done
echo "  </div>"
echo "  <input type=\"hidden\" id=\"wan-int\" name=\"int\" value=\"$(fnc_web_html "$conf_int")\">"
echo "  <p class=\"muted\" style=\"margin:0\">El puerto WAN queda fuera del bridge LAN aunque tenga VLANs configuradas.</p>"
echo "</div>"

# --- Direccionamiento ---
/bin/cat <<EOM
<div class="card">
  <h3>Direccionamiento</h3>
  <div class="form-grid">
    <label>Modo</label>
    <div class="seg">
      <input type="radio" id="mode-dhcp" name="mode" value="dhcp" $check_dhcp><label class="seg-on" for="mode-dhcp">DHCP</label>
      <input type="radio" id="mode-manual" name="mode" value="manual" $check_manual><label class="seg-on" for="mode-manual">Manual</label>
    </div>
  </div>
  <div class="form-grid" id="seccio-manual">
    <label for="ip">Dirección IP (CIDR)</label>
    <input type="text" id="ip" name="ip" value="$(fnc_web_html "$conf_ip")" pattern="$PATRO_CIDR" placeholder="192.168.1.10/24">
    <label for="pe">Puerta de enlace</label>
    <input type="text" id="pe" name="pe" value="$(fnc_web_html "$conf_pe")" pattern="$PATRO_IP" placeholder="192.168.1.1">
    <label for="dns">Servidor DNS</label>
    <input type="text" id="dns" name="dns" value="$(fnc_web_html "$conf_dns")" pattern="$PATRO_IP" placeholder="1.1.1.1">
  </div>
</div>

<div class="form-actions">
  <button type="submit">Guardar</button>
  <a class="btn" href="wan.cgi?comand=estat">Cancelar</a>
</div>
</form>
EOM

fnc_web_peu
