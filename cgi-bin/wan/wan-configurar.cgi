#!/bin/bash

source ../../scripts/utils/web_lan

MISSATGE=""
ERROR=""

######################################################################
###  Guardar (POST)
######################################################################

if [ "$REQUEST_METHOD" = "POST" ]; then
	fnc_web_llegir_post
	mode=$(fnc_web_camp mode)
	int=$(fnc_web_camp int)
	ip=$(fnc_web_camp ip)
	pe=$(fnc_web_camp pe)
	dns=$(fnc_web_camp dns)

	if ! fnc_web_mateix_origen; then
		ERROR="Petición rechazada: origen no válido."
	elif [ -z "$int" ]; then
		ERROR="Elige el puerto WAN."
	elif ! [[ "$int" =~ ^[A-Za-z0-9][A-Za-z0-9._-]{0,14}$ ]]; then
		ERROR="Puerto WAN no válido."
	elif [ "$mode" = manual ] && ! [[ "$ip" =~ ^[0-9./]{7,18}$ && "$pe" =~ ^[0-9.]{7,15}$ && "$dns" =~ ^[0-9.]{7,15}$ ]]; then
		ERROR="IP, puerta de enlace o DNS no válidos."
	else
		case "$mode" in
		dhcp) resposta=$(fnc_dvelazquez wan configurar guardar dhcp "$int") ;;
		manual) resposta=$(fnc_dvelazquez wan configurar guardar manual "$int" "$ip" "$pe" "$dns") ;;
		*) resposta="Error: modo no válido" ;;
		esac
		if grep -qi "error" <<< "$resposta"; then
			ERROR="$resposta"
		else
			MISSATGE="Configuración guardada. Detén e inicia de nuevo la WAN para que se aplique."
		fi
	fi
fi

######################################################################
###  Configuración actual
######################################################################

fnc_lan_carregar
read -r conf_mode conf_int conf_ip conf_pe conf_dns <<< "$(fnc_dvelazquez wan configurar mostrar parametres)"

# Si ha habido un error, se mantienen los valores que se han enviado
if [ -n "$ERROR" ]; then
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
